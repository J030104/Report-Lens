"""Independent digest regressions for source references, literal data and sharing."""
import base64
from copy import deepcopy
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.request import build_opener, ProxyHandler

from PIL import Image, ImageDraw
import pdfplumber
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from reportlens.compare import create_comparison
from reportlens.digest import build_digest, export_digest_pdf, render_digest_html
from reportlens.server import make_server
from reportlens.service import Service


def make_pdf(path, pages):
    pdf = canvas.Canvas(str(path), invariant=1)
    for lines in pages:
        for index, line in enumerate(lines):
            pdf.drawString(54, 740 - index * 24, line)
        pdf.showPage()
    pdf.save()


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attributes = []
        self.text = []
        self.details = []
        self.detail_depth = 0
        self.hidden_images = 0
        self.visible_images = 0
        self.outside_details_text = []

    def handle_starttag(self, tag, attributes):
        self.tags.append(tag)
        self.attributes.extend(attributes)
        if tag == 'details':
            self.details.append(dict(attributes))
            self.detail_depth += 1
        if tag == 'img':
            if self.detail_depth:
                self.hidden_images += 1
            else:
                self.visible_images += 1

    def handle_endtag(self, tag):
        if tag == 'details':
            self.detail_depth -= 1

    def handle_data(self, data):
        self.text.append(data)
        if not self.detail_depth:
            self.outside_details_text.append(data)


class DigestIndependentRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory(prefix='reportlens-digest-independent-')
        cls.root = Path(cls.folder.name)
        cls.cases = {}
        cases = {
            'cross-page': (
                [['Stable context on the first source page.', 'Ending marker OLDLEFT'],
                 ['OLDRIGHT starts the continuation and a stable final sentence.']],
                [['Stable context on the first source page.', 'Ending marker NEWLEFT'],
                 ['NEWRIGHT starts the continuation and a stable final sentence.']]),
            'insert-page': (
                [['Alpha section stable original page.'], ['Gamma section stable final page.']],
                [['Alpha section stable original page.'], ['Beta inserted page contains new observations.'],
                 ['Gamma section stable final page.']]),
        }
        for name, (before, after) in cases.items():
            directory = cls.root / name
            directory.mkdir()
            make_pdf(directory / 'old.pdf', before)
            make_pdf(directory / 'new.pdf', after)
            comparison = directory / 'comparison'
            manifest = create_comparison(directory / 'old.pdf', directory / 'new.pdf', comparison)
            cls.cases[name] = (comparison, manifest)
        directory = cls.root / 'mixed-order'
        directory.mkdir()
        for side in ('old', 'new'):
            pdf = canvas.Canvas(str(directory / f'{side}.pdf'), invariant=1)
            pdf.drawString(54, 740, 'Early reading decision: ' + ('neargold' if side == 'new' else 'nearblue'))
            pdf.showPage()
            pdf.drawString(74 if side == 'new' else 54, 740, 'Unchanged wording with a pure layout shift.')
            pdf.showPage()
            pdf.rect(60, 390, 400, 140)
            pdf.rect(110, 410, 40, 100 if side == 'new' else 70, fill=1)
            pdf.drawString(60, 360, 'Figure 1. Complete chart remains in the main review.')
            pdf.showPage()
            pdf.drawString(54, 740, 'Final decision: ' + ('new-tail-observation' if side == 'new' else 'old-tail-observation'))
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(directory / 'old.pdf', directory / 'new.pdf', directory / 'comparison')
        cls.cases['mixed-order'] = (directory / 'comparison', manifest)
        directory = cls.root / 'separate-legend'
        directory.mkdir()
        for side, bar_height in [('old', 70), ('new', 100)]:
            pdf = canvas.Canvas(str(directory / f'{side}.pdf'), invariant=1)
            pdf.rect(60, 390, 400, 140)
            pdf.rect(110, 410, 40, bar_height, fill=1)
            pdf.setFont('Helvetica', 10)
            pdf.drawString(60, 360, 'Figure 1. Complete fictional chart.')
            pdf.setFont('Helvetica', 9)
            pdf.drawString(60, 335, 'Bottom legend: UNIQUE CONTROL KEY must remain visible.')
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(directory / 'old.pdf', directory / 'new.pdf', directory / 'comparison')
        cls.cases['separate-legend'] = (directory / 'comparison', manifest)
        directory = cls.root / 'image-only'
        directory.mkdir()
        for side, height in [('old', 100), ('new', 160)]:
            image = Image.new('RGB', (400, 500), 'white')
            draw = ImageDraw.Draw(image)
            draw.rectangle((40, 40, 360, 440), outline='black', width=3)
            draw.rectangle((100, 400-height, 180, 400), fill='#31886b')
            buffer = BytesIO()
            image.save(buffer, format='PNG')
            buffer.seek(0)
            pdf = canvas.Canvas(str(directory / f'{side}.pdf'), invariant=1)
            pdf.drawImage(ImageReader(buffer), 54, 200, width=400, height=500)
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(directory / 'old.pdf', directory / 'new.pdf', directory / 'comparison')
        cls.cases['image-only'] = (directory / 'comparison', manifest)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_cross_page_window_merges_edits_and_preserves_source_references(self):
        directory, manifest = self.cases['cross-page']
        data = build_digest(directory, manifest, context_words=30)
        texts = [entry for entry in data['entries'] if entry['type'] == 'text']
        self.assertEqual(len(texts), 1)
        entry = texts[0]
        self.assertEqual(entry['pair_ids'], [0, 1])
        self.assertEqual(entry['before_pages'], [1, 2])
        self.assertEqual(entry['after_pages'], [1, 2])
        words = {kind: ' '.join(run['text'] for run in entry['runs'] if run['kind'] == kind)
                 for kind in ('removed', 'added')}
        for word in ('OLDLEFT', 'OLDRIGHT'):
            self.assertEqual(words['removed'].split().count(word), 1)
        for word in ('NEWLEFT', 'NEWRIGHT'):
            self.assertEqual(words['added'].split().count(word), 1)
        self.assertTrue(all(pair['entry_ids'] for pair in data['page_pairs'] if pair['changed']))

    def test_inserted_page_has_real_source_anchors_without_invented_before_page(self):
        directory, manifest = self.cases['insert-page']
        data = build_digest(directory, manifest, context_words=30)
        self.assertEqual(len(data['entries']), 1)
        entry = data['entries'][0]
        self.assertEqual(entry['before_pages'], [1, 2])
        self.assertEqual(entry['after_pages'], [1, 2, 3])
        changed = [pair for pair in data['page_pairs'] if pair['changed']]
        self.assertEqual(len(changed), 1)
        self.assertIsNone(changed[0]['before'])
        self.assertEqual(changed[0]['after'], 2)
        self.assertEqual(changed[0]['entry_ids'], [entry['id']])
        self.assertFalse(any(run['kind'] == 'removed' for run in entry['runs']))

    def test_image_only_change_is_explicit_full_page_fallback_not_empty_digest(self):
        directory, manifest = self.cases['image-only']
        self.assertEqual(manifest['summary']['added_words'], 0)
        self.assertEqual(manifest['summary']['removed_words'], 0)
        data = build_digest(directory, manifest)
        self.assertEqual(len(data['entries']), 1)
        entry = data['entries'][0]
        self.assertEqual(entry['type'], 'fallback')
        self.assertTrue(entry['reason'])
        self.assertEqual({visual['side'] for visual in entry['visuals']}, {'before', 'after'})
        self.assertTrue(all(visual['complete_page'] for visual in entry['visuals']))

    def test_complete_visual_preserves_exact_pixels_of_separate_bottom_legend(self):
        directory, manifest = self.cases['separate-legend']
        data = build_digest(directory, manifest)
        visuals = [visual for entry in data['entries'] for visual in entry.get('visuals', [])]
        self.assertEqual({visual['side'] for visual in visuals}, {'before', 'after'})
        for visual in visuals:
            metadata = manifest['pages'][visual['side']][visual['page'] - 1]
            with Image.open(directory / metadata['image']) as source:
                # Compare actual full-width rendered rows containing the unique
                # legend, not just a crop-size heuristic or extracted text.
                source = source.convert('RGB')
                top = int((metadata['height'] - 345) / metadata['height'] * source.height)
                bottom = int((metadata['height'] - 330) / metadata['height'] * source.height)
                strip = source.crop((0, top, source.width, bottom))
                self.assertLess(strip.convert('L').getextrema()[0], 50)
            raw = base64.b64decode(visual['image'].split(',', 1)[1])
            with Image.open(BytesIO(raw)) as crop:
                self.assertIn(strip.tobytes(), crop.convert('RGB').tobytes(), visual['side'])

    def test_html_and_pdf_treat_markup_as_literal_and_reject_active_link_schemes(self):
        directory, manifest = self.cases['cross-page']
        data = build_digest(directory, manifest)
        hostile = '<script>alert(1)</script> & <img src=x onerror=alert(2)>'
        data['before']['label'] = hostile
        data['entries'][0]['title'] = hostile
        data['notes'].append(hostile)
        link = 'before.pdf?label="quoted"&test=<literal>'
        html = render_digest_html(data, links={'before': link, 'after': 'after.pdf'})
        parsed = Markup()
        parsed.feed(html)
        self.assertNotIn('script', parsed.tags)
        self.assertNotIn('img', parsed.tags)
        self.assertIn(hostile, ''.join(parsed.text))
        self.assertFalse(any(key.startswith('on') for key, _ in parsed.attributes))
        self.assertIn(('href', link), parsed.attributes)
        with TemporaryDirectory() as output:
            target = Path(output) / 'literal.pdf'
            export_digest_pdf(data, target, links={'before': link})
            with pdfplumber.open(target) as document:
                text = '\n'.join(page.extract_text() or '' for page in document.pages)
            self.assertIn('<script>alert(1)</script>', text)
            for value in ('javascript:alert(1)', 'data:text/html,test', 'vbscript:test',
                          '//example.com/report.pdf', 'https://example.com/\nreport.pdf'):
                for renderer in (lambda: render_digest_html(data, links={'before': value}),
                                 lambda: export_digest_pdf(data, target, links={'before': value})):
                    with self.subTest(link=value):
                        with self.assertRaises(ValueError):
                            renderer()

    def test_late_inline_change_precedes_complete_fallback_appendix_in_pdf(self):
        directory, manifest = self.cases['mixed-order']
        data = build_digest(directory, manifest)
        self.assertTrue(any(entry['type'] == 'fallback' and entry['before_pages'] == [2]
                            for entry in data['entries']))
        with TemporaryDirectory() as output:
            target = Path(output) / 'mixed-order.pdf'
            export_digest_pdf(data, target)
            with pdfplumber.open(target) as document:
                pages = [' '.join((page.extract_text() or '').split()) for page in document.pages]
                appendix = next(index for index, text in enumerate(pages) if 'Full source page appendix' in text)
                late_change = next(index for index, text in enumerate(pages) if 'new-tail-observation' in text)
                self.assertLess(late_change, appendix)
                self.assertGreaterEqual(sum(len(page.images) for page in document.pages[:appendix]), 2,
                                        'Known complete chart versions must remain visible in the main review.')
                self.assertEqual(sum(len(page.images) for page in document.pages[appendix:]), 2,
                                 'Both complete fallback source pages must remain in the appendix.')
                appendix_text = ' '.join(pages[appendix:])
                self.assertIn('BEFORE source p. 2', appendix_text)
                self.assertIn('AFTER source p. 2', appendix_text)

    def test_html_collapses_only_fallback_pages_and_keeps_late_inline_visible(self):
        directory, manifest = self.cases['mixed-order']
        data = build_digest(directory, manifest)
        parsed = Markup()
        parsed.feed(render_digest_html(data))
        self.assertEqual(len(parsed.details), 1)
        self.assertTrue(all('open' not in attributes for attributes in parsed.details))
        self.assertEqual(parsed.hidden_images, 2)
        self.assertEqual(parsed.visible_images, 2)
        self.assertIn('new-tail-observation', ' '.join(parsed.outside_details_text))

    def test_real_viewer_pdf_export_has_no_capability_or_machine_local_links(self):
        directory, manifest = self.cases['cross-page']
        originals = {p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()}
        with TemporaryDirectory() as output:
            service = Service(output)
            service.activate(directory, deepcopy(manifest))
            server = make_server(service)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            opener = build_opener(ProxyHandler({}))
            token = server.url.split('token=', 1)[1]
            try:
                url = server.url.replace('/?', '/download/digest?session=1&')
                with opener.open(url, timeout=15) as response:
                    raw = response.read()
                self.assertTrue(raw.startswith(b'%PDF-'))
                for forbidden in (token.encode(), b'127.0.0.1', b'localhost', b'token='):
                    self.assertNotIn(forbidden, raw)
                with pdfplumber.open(BytesIO(raw)) as document:
                    visible = '\n'.join(page.extract_text() or '' for page in document.pages)
                    annotations = json.dumps([page.annots for page in document.pages], default=str)
                for forbidden in (token, '127.0.0.1', 'localhost', 'token='):
                    self.assertNotIn(forbidden, visible + annotations)
                self.assertEqual(originals, {p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()})
            finally:
                service.stop.set()
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == '__main__':
    unittest.main()
