"""Original-appearance exports retain source shapes, fonts, and safe navigation."""
from contextlib import closing
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import re
import unittest

from PIL import Image
import pdfplumber
import pypdfium2 as pdfium
from reportlab.pdfgen import canvas

from reportlens.focus_export import export_focused_pdf, render_focused_html, validate_focused


def make_source(path):
    pdf = canvas.Canvas(str(path), pagesize=(500, 700), invariant=1)
    pdf.setFont('Times-Roman', 14)
    pdf.drawString(45, 600, 'KEEP original serif typography')
    pdf.setFillColorRGB(.8, 0, 0)
    pdf.drawString(45, 578, 'OLD sampling rate 250 Hz')
    pdf.line(45, 583, 210, 583)
    pdf.setFillColorRGB(0, .5, 0)
    pdf.drawString(45, 556, 'NEW sampling rate 500 Hz')
    pdf.setFillColorRGB(0, 0, 0)
    pdf.setFont('Courier', 12)
    pdf.drawString(45, 380, 'f_s = 1 / T_s = 500 Hz')
    pdf.rect(40, 310, 420, 90)
    pdf.setFillColorRGB(0, .3, .8)
    pdf.rect(70, 325, 120, 25, fill=1, stroke=0)
    pdf.setFillColorRGB(1, 0, 1)
    pdf.rect(30, 30, 440, 80, fill=1, stroke=0)
    pdf.drawString(45, 60, 'OUTSIDE crop must not be painted')
    pdf.showPage()
    pdf.save()


def snippet(path, box, *, source='diff', page=1):
    with pdfium.PdfDocument(path) as document:
        with closing(document[page - 1]) as pdf_page:
            bitmap = pdf_page.render(scale=2)
            image = bitmap.to_pil().copy()
            bitmap.close()
    image = image.crop(tuple(int(value * 2) for value in box))
    binary = BytesIO()
    image.save(binary, format='PNG')
    return {'source': source, 'page': page, 'bbox': list(box), 'page_size': [500, 700],
            'image': 'data:image/png;base64,' + base64.b64encode(binary.getvalue()).decode('ascii')}


class FocusExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        for side in ('before', 'after', 'diff'):
            make_source(self.root / (side + '.pdf'))
        self.data = {'format': 'reportlens-focus', 'version': 1, 'mode': 'native',
                     'before': {'label': '/private/report.pdf', 'secret': 'PRIVATE_TOKEN'},
                     'after': {'label': 'after.pdf'}, 'summary': {}, 'notes': [],
                     'entries': [self.entry(1, [30, 80, 470, 160]), self.entry(2, [30, 290, 470, 400])]}

    def tearDown(self):
        self.temp.cleanup()

    def entry(self, index, box, *, kind='excerpt'):
        return {'id': f'focus-{index}', 'kind': kind, 'label': 'Changed technical passage', 'reason': '',
                'pair_ids': [index - 1], 'before_pages': [1], 'after_pages': [1],
                'snippets': [snippet(self.root / 'diff.pdf', box)]}

    def test_vector_fonts_selectable_text_and_multiple_excerpts_pack_on_one_page(self):
        target = export_focused_pdf(self.data, self.root, self.root / 'focus.pdf',
                                    links={'before': 'before.pdf', 'after': 'after.pdf', 'full': 'full-diff.pdf'})
        with pdfplumber.open(target) as document:
            self.assertEqual(len(document.pages), 1)
            page = document.pages[0]
            text = page.extract_text()
            self.assertIn('KEEP original serif typography', text)
            self.assertIn('f_s = 1 / T_s = 500 Hz', text)
            self.assertIn('Native diff p. 1', text)
            self.assertIn('Visual crops, not redaction', text)
            self.assertEqual(page.images, [])
            keep = [char for char in page.chars if 'Times' in char['fontname']]
            self.assertTrue(keep)
            self.assertTrue(all(abs(char['size'] - 14) < .01 for char in keep))
            self.assertTrue(any('Courier' in char['fontname'] for char in page.chars))
            uris = [annotation.get('uri') for annotation in page.annots]
            self.assertIn('full-diff.pdf#page=1', uris)
            self.assertIn('before.pdf#page=1', uris)
            self.assertIn('after.pdf#page=1', uris)
            self.assertNotIn('PRIVATE_TOKEN', text)
            self.assertNotIn('/private/report.pdf', text)

    def test_vector_clip_preserves_inside_colours_and_does_not_paint_outside(self):
        target = export_focused_pdf(self.data, self.root, self.root / 'focus.pdf')
        with pdfium.PdfDocument(target) as document:
            with closing(document[0]) as page:
                bitmap = page.render(scale=2)
                pixels = bitmap.to_pil().convert('RGB')
                bitmap.close()
        colours = pixels.getcolors(pixels.width * pixels.height)
        self.assertGreater(sum(count for count, (r, g, b) in colours if r < 30 and 50 < g < 120 and b > 170), 5000)
        self.assertGreater(sum(count for count, (r, g, b) in colours if r > 150 and g < 40 and b < 40), 50)
        self.assertGreater(sum(count for count, (r, g, b) in colours if r < 40 and g > 90 and b < 40), 50)
        self.assertEqual(sum(count for count, (r, g, b) in colours if r > 240 and g < 20 and b > 240), 0)

    def test_full_page_fallback_is_retained_unsplit_and_labelled(self):
        self.data['entries'].append(self.entry(3, [0, 0, 500, 700], kind='fallback'))
        self.data['entries'][-1]['reason'] = 'The visual boundary is uncertain; retain the complete page.'
        target = export_focused_pdf(self.data, self.root, self.root / 'fallback.pdf')
        with pdfplumber.open(target) as document:
            self.assertEqual(len(document.pages), 2)
            text = document.pages[1].extract_text()
            self.assertIn('visual boundary is uncertain', text)
            self.assertIn('OUTSIDE crop must not be painted', text)
            # The complete page is uniformly scaled into a single usable area.
            source_chars = [char for char in document.pages[1].chars if 'Times' in char['fontname']]
            self.assertTrue(source_chars)
            self.assertGreater(min(char['top'] for char in source_chars), 70)
            self.assertLess(max(char['bottom'] for char in source_chars), document.pages[1].height - 45)

    def test_self_contained_html_uses_real_crops_details_and_distinct_page_links(self):
        self.data['entries'][1]['kind'] = 'fallback'
        self.data['entries'][1]['reason'] = '<uncertain> & retained'
        html = render_focused_html(self.data, links={'full': 'full-diff.pdf', 'before': 'before.pdf'})
        self.assertEqual(html.count('<img '), 2)
        self.assertEqual(html.count('<details>'), 1)
        self.assertIn('full-diff.pdf#page=1', html)
        self.assertIn('Native diff p. 1', html)
        self.assertIn('Before source p. 1', html)
        self.assertIn('&lt;uncertain&gt; &amp; retained', html)
        self.assertIn('Offline snapshot', html)
        self.assertIn('not selectable or searchable', html)
        self.assertNotIn('<script', html)
        self.assertNotIn('/private/report.pdf', html)
        self.assertNotIn('PRIVATE_TOKEN', html)
        self.assertTrue(all(value.startswith('data:image/png;base64,') for value in re.findall(r'<img src="([^"]+)"', html)))

    def test_pdf_only_keeps_old_new_source_labels_without_claiming_native_inline(self):
        self.data['mode'] = 'original-pairs'
        for index, source in enumerate(('before', 'after')):
            self.data['entries'][index]['snippets'][0]['source'] = source
        html = render_focused_html(self.data, links={'before': 'before.pdf', 'after': 'after.pdf'})
        self.assertIn('does not provide a native single-flow inline diff', html)
        self.assertIn('before.pdf#page=1', html)
        self.assertIn('after.pdf#page=1', html)
        target = export_focused_pdf(self.data, self.root, self.root / 'pairs.pdf')
        with pdfplumber.open(target) as document:
            text = document.pages[0].extract_text()
            self.assertIn('Before source p. 1', text)
            self.assertIn('After source p. 1', text)

    def test_missing_source_uses_explicit_nonselectable_image_not_retypeset_text(self):
        (self.root / 'diff.pdf').unlink()
        target = export_focused_pdf(self.data, self.root, self.root / 'raster.pdf')
        with pdfplumber.open(target) as document:
            page = document.pages[0]
            self.assertEqual(len(page.images), 2)
            self.assertIn('image excerpt; text not selectable', page.extract_text())
            self.assertNotIn('KEEP original serif typography', page.extract_text())

    def test_rotated_source_uses_image_fallback_to_keep_display_coordinates(self):
        source = self.root / 'diff.pdf'
        with pdfium.PdfDocument(source) as document:
            with closing(document[0]) as page:
                page.set_rotation(90)
            document.save(self.root / 'rotated.pdf')
        source.write_bytes((self.root / 'rotated.pdf').read_bytes())
        with pdfium.PdfDocument(source) as document:
            with closing(document[0]) as page:
                bitmap = page.render(scale=2)
                image = bitmap.to_pil().copy()
                bitmap.close()
        binary = BytesIO()
        image.save(binary, format='PNG')
        self.data['entries'] = [self.data['entries'][0]]
        self.data['entries'][0]['snippets'][0].update(
            bbox=[0, 0, 700, 500], page_size=[700, 500],
            image='data:image/png;base64,' + base64.b64encode(binary.getvalue()).decode('ascii'))
        target = export_focused_pdf(self.data, self.root, self.root / 'rotated-focus.pdf')
        with pdfplumber.open(target) as document:
            self.assertEqual(len(document.pages[0].images), 1)
            self.assertIn('image excerpt; text not selectable', document.pages[0].extract_text())

    def test_empty_comparison_is_a_valid_readable_output(self):
        self.data['entries'] = []
        self.assertIn('No changes detected', render_focused_html(self.data))
        target = export_focused_pdf(self.data, self.root, self.root / 'empty.pdf')
        with pdfplumber.open(target) as document:
            self.assertEqual(len(document.pages), 1)
            self.assertIn('No changes detected', document.pages[0].extract_text())

    def test_invalid_bounds_source_ids_and_png_are_rejected(self):
        mutations = [lambda data: data['entries'][0]['snippets'][0].update(bbox=[-1, 0, 10, 10]),
                     lambda data: data['entries'][0]['snippets'][0].update(bbox=[0, 0, 501, 10]),
                     lambda data: data['entries'][0]['snippets'][0].update(bbox=[0, 0, float('nan'), 10]),
                     lambda data: data['entries'][0]['snippets'][0].update(source='../../secrets'),
                     lambda data: data['entries'][0]['snippets'][0].update(image='data:image/png;base64,bm90IHBuZw=='),
                     lambda data: data['entries'][0].update(id='x" onclick="alert(1)'),
                     lambda data: data['entries'][1].update(id='focus-1'),
                     lambda data: data['entries'][0].update(snippets=[])]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                modified = deepcopy(self.data)
                mutation(modified)
                with self.assertRaises(ValueError):
                    validate_focused(modified)

    def test_unsafe_links_are_rejected_and_query_ampersands_escaped(self):
        for url in ('javascript:alert(1)', '//example.com/file.pdf', 'file:///private/report.pdf',
                    'https://user:secret@example.com/file.pdf', 'C:\\private\\report.pdf', 'bad\nlink'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                render_focused_html(self.data, links={'full': url})
        html = render_focused_html(self.data, links={'diff': 'full.pdf?x=1&y=2'})
        self.assertIn('full.pdf?x=1&amp;y=2#page=1', html)

    def test_page_reference_mismatch_fails_without_replacing_existing_output(self):
        output = self.root / 'existing.pdf'
        output.write_bytes(b'keep existing output')
        self.data['entries'][0]['snippets'][0]['page'] = 2
        with self.assertRaisesRegex(ValueError, 'missing source page'):
            export_focused_pdf(self.data, self.root, output)
        self.assertEqual(output.read_bytes(), b'keep existing output')
        self.data['entries'][0]['snippets'][0]['page'] = 1
        self.data['entries'][0]['snippets'][0]['page_size'] = [501.5, 700]
        with self.assertRaisesRegex(ValueError, 'page size'):
            export_focused_pdf(self.data, self.root, output)
        self.assertEqual(output.read_bytes(), b'keep existing output')

    def test_export_does_not_modify_inputs_or_sources(self):
        original = deepcopy(self.data)
        source_bytes = {side: (self.root / (side + '.pdf')).read_bytes() for side in ('before', 'after', 'diff')}
        export_focused_pdf(self.data, self.root, self.root / 'export.pdf')
        render_focused_html(self.data)
        self.assertEqual(self.data, original)
        for side, binary in source_bytes.items():
            self.assertEqual((self.root / (side + '.pdf')).read_bytes(), binary)


if __name__ == '__main__':
    unittest.main()
