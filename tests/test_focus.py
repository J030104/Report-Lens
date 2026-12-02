"""Actual PDF-only region coverage, crop fidelity, and conservative boundaries."""
from base64 import b64decode
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageChops
from reportlab.pdfgen import canvas
import pypdfium2 as pdfium

from reportlens.compare import create_comparison
from reportlens.focus import build_focused, merge_intervals


def report(path, changes=(), count=12, graphic=False, color_change=False):
    doc = canvas.Canvas(str(path), pagesize=(500, 700), invariant=1)
    for page in range(count):
        doc.setFont('Times-Roman', 11)
        for row in range(22):
            # Stable native typography and a colored, unchanged original line.
            doc.setFillColorRGB(0, .45, .2) if row == 0 else doc.setFillColorRGB(0, 0, 0)
            if color_change and row == 0:
                doc.setFillColorRGB(.7, 0, 0)
            text = f'Sensor section {page + 1}, measurement row {row + 1}: stable 100 Hz.'
            if (page, row) in changes:
                text = text.replace('100 Hz', '125 Hz')
            doc.drawString(40, 650 - row * 25, text)
        if graphic:
            doc.rect(38, 150, 425, 350)
            doc.drawString(40, 130, 'Figure 1. Complete frame and caption')
        doc.showPage()
    doc.save()


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); self.root = Path(self.temp.name)
        self.before = self.root / 'before.pdf'; self.after = self.root / 'after.pdf'
        self.directory = self.root / 'comparison'

    def tearDown(self):
        self.temp.cleanup()

    def build(self, **kwargs):
        manifest = create_comparison(self.before, self.after, self.directory)
        original = deepcopy(manifest)
        data = build_focused(self.directory, manifest, **kwargs)
        self.assertEqual(manifest, original)
        return data

    def test_sparse_report_compacts_changes_and_ignores_original_colors(self):
        report(self.before); report(self.after, [(2, 8), (9, 14)])
        data = self.build()
        self.assertEqual(data['mode'], 'original-pairs')
        self.assertEqual(data['summary']['entries'], 2)
        self.assertEqual(data['summary']['fallback_entries'], 0)
        self.assertEqual([e['after_pages'] for e in data['entries']], [[3], [10]])
        for entry in data['entries']:
            self.assertEqual(len(entry['snippets']), 2)
            for snippet in entry['snippets']:
                self.assertLess(snippet['bbox'][3] - snippet['bbox'][1], 100)
                self.assertGreater(snippet['bbox'][1], 100)  # Original colored heading excluded.
                # Preview is exactly the source PDF rendering, not rebuilt words.
                with pdfium.PdfDocument(str(self.directory / (snippet['source'] + '.pdf'))) as pdf:
                    page = pdf[snippet['page'] - 1]
                    x0, y0, x1, y1 = snippet['bbox']; w, h = page.get_size()
                    bitmap = page.render(scale=2.5, crop=(x0, h-y1, w-x1, y0))
                    expected = bitmap.to_pil().convert('RGB').copy()
                    bitmap.close(); page.close()
                actual = Image.open(BytesIO(b64decode(snippet['image'].split(',', 1)[1]))).convert('RGB')
                self.assertEqual(actual.size, expected.size)
                self.assertIsNone(ImageChops.difference(actual, expected).getbbox())

    def test_adjacent_context_merges_but_distant_edits_remain_separate(self):
        report(self.before, count=1); report(self.after, [(0, 3), (0, 4), (0, 17)], count=1)
        data = self.build()
        self.assertEqual(len(data['entries']), 2)
        boxes = [e['snippets'][0]['bbox'] for e in data['entries']]
        self.assertLess(boxes[0][3], boxes[1][1])
        self.assertEqual(merge_intervals([[20, 30], [0, 15], [14, 22], [80, 90]]), [[0, 30], [80, 90]])

    def test_actual_color_change_is_included_without_text_changes(self):
        report(self.before, count=1); report(self.after, count=1, color_change=True)
        data = self.build(context_points=0)
        self.assertEqual(data['summary']['changed_pairs'], 1)
        self.assertEqual(len(data['entries']), 1)
        self.assertLess(data['entries'][0]['snippets'][0]['bbox'][1], 60)

    def test_graphics_keep_complete_page_with_explicit_fallback(self):
        report(self.before, count=1, graphic=True)
        report(self.after, [(0, 10)], count=1, graphic=True)
        data = self.build()
        self.assertEqual(data['summary']['fallback_entries'], 1)
        for snippet in data['entries'][0]['snippets']:
            self.assertEqual(snippet['bbox'], [0, 0, 500, 700])
        self.assertIn('boundaries are uncertain', data['entries'][0]['reason'])

    def test_inserted_and_deleted_pages_are_not_lost(self):
        report(self.before, count=1); report(self.after, count=2)
        data = self.build()
        self.assertTrue(any(e['after_pages'] == [2] for e in data['entries']))
        inserted = [e for e in data['entries'] if e['after_pages'] == [2]][0]
        self.assertEqual(inserted['kind'], 'fallback')
        self.assertEqual([s['source'] for s in inserted['snippets']], ['after'])
        # Reverse the already computed comparison in a separate directory.
        manifest = create_comparison(self.after, self.before, self.root / 'reverse')
        reversed_data = build_focused(self.root / 'reverse', manifest)
        self.assertTrue(any(e['before_pages'] == [2] and e['after_pages'] == [] for e in reversed_data['entries']))

    def test_cropped_source_retains_visible_page_geometry(self):
        report(self.before, count=1); report(self.after, [(0, 4)], count=1)
        for path in (self.before, self.after):
            revised = path.with_suffix('.cropped.pdf')
            with pdfium.PdfDocument(str(path)) as doc:
                page = doc[0]; page.set_cropbox(20, 50, 480, 680); page.close()
                doc.save(str(revised))
            revised.replace(path)
        data = self.build()
        self.assertEqual(data['summary']['fallback_entries'], 1)
        self.assertIn('cropped', data['entries'][0]['reason'])
        for snippet in data['entries'][0]['snippets']:
            self.assertEqual(snippet['bbox'], [0, 0, 460, 630])
            self.assertEqual(snippet['page_size'], [460, 630])

    def test_no_change_and_context_validation(self):
        report(self.before, count=1); self.after.write_bytes(self.before.read_bytes())
        self.assertEqual(self.build()['entries'], [])
        for value in (-1, 145, float('nan'), True, '24'):
            with self.assertRaises(ValueError):
                build_focused(self.directory, {}, context_points=value)
