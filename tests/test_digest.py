"""Behavioral tests for bounded changes-only reading copies."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import json
import unittest

import pdfplumber
from reportlab.pdfgen import canvas

from reportlens.compare import create_comparison
from reportlens.digest import build_digest, render_digest_html, export_digest_pdf, validate_digest


def text_pdf(path, words, *, x=45):
    pdf = canvas.Canvas(str(path), invariant=1)
    pdf.setFont('Helvetica', 10)
    for index in range(0, len(words), 12):
        pdf.drawString(x, 770 - (index // 12) * 12, ' '.join(words[index:index + 12]))
    pdf.showPage()
    pdf.save()


def visual_pdf(path, color):
    pdf = canvas.Canvas(str(path), invariant=1)
    pdf.drawString(60, 750, 'Unchanged introductory prose.')
    pdf.setFillColorRGB(*color)
    pdf.rect(60, 440, 350, 70, fill=1)
    pdf.setFillColorRGB(0, 0, 0)
    pdf.drawString(80, 470, 'Complete upper panel')
    pdf.rect(60, 300, 350, 70)
    pdf.drawString(80, 330, 'Complete lower panel')
    pdf.drawString(60, 275, 'Figure 1. Both complete panels')
    pdf.showPage()
    pdf.save()


class DigestTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.before = self.root / 'before.pdf'
        self.after = self.root / 'after.pdf'
        self.directory = self.root / 'comparison'

    def tearDown(self):
        self.temp.cleanup()

    def compare_words(self, before, after):
        text_pdf(self.before, before)
        text_pdf(self.after, after)
        return create_comparison(self.before, self.after, self.directory)

    def test_one_edit_in_a_long_paragraph_retains_only_bounded_context(self):
        words = [f'w{index:04}' for index in range(600)]
        revised = words.copy()
        revised[300] = 'REPLACED'
        manifest = self.compare_words(words, revised)
        original_manifest = deepcopy(manifest)
        original_files = {p.relative_to(self.directory): p.read_bytes() for p in self.directory.rglob('*') if p.is_file()}
        data = build_digest(self.directory, manifest)
        self.assertEqual(manifest, original_manifest)
        self.assertEqual(original_files, {p.relative_to(self.directory): p.read_bytes() for p in self.directory.rglob('*') if p.is_file()})
        self.assertEqual(data['summary']['fallback_entries'], 0)
        self.assertEqual(data['summary']['text_entries'], 1)
        self.assertEqual(data['summary']['included_context_words'], 60)
        entry = data['entries'][0]
        self.assertTrue(entry['leading_omitted'])
        self.assertTrue(entry['trailing_omitted'])
        self.assertEqual(entry['before_pages'], [1])
        self.assertEqual(entry['after_pages'], [1])
        changed = [(run['kind'], run['text']) for run in entry['runs'] if run['kind'] != 'equal']
        self.assertEqual(changed, [('removed', 'w0300'), ('added', 'REPLACED')])
        self.assertNotIn('w0000', ' '.join(run['text'] for run in entry['runs']))
        json.dumps(data)
        result = export_digest_pdf(data, self.root / 'digest.pdf', links={'before': 'before.pdf', 'after': 'after.pdf', 'full': 'full.pdf'})
        with pdfplumber.open(result) as doc:
            self.assertLessEqual(len(doc.pages), 2)
            text = '\n'.join(page.extract_text() or '' for page in doc.pages)
            self.assertIn('w0300 REPLACED', text)
            self.assertIn('Before source p. 1', text)
            self.assertNotIn('w0000', text)
            colors = {tuple(round(component, 5) for component in char['non_stroking_color'])
                      for page in doc.pages for char in page.chars
                      if isinstance(char['non_stroking_color'], (list, tuple))}
            self.assertIn(tuple(round(v / 255, 5) for v in (181, 42, 59)), colors)
            self.assertIn(tuple(round(v / 255, 5) for v in (8, 119, 74)), colors)
            self.assertTrue(any(page.lines for page in doc.pages))

    def test_near_hunks_merge_and_far_hunks_keep_document_order(self):
        words = [f't{index:03}' for index in range(120)]
        revised = words.copy()
        for index in (20, 26, 100):
            revised[index] = 'new' + str(index)
        manifest = self.compare_words(words, revised)
        data = build_digest(self.directory, manifest, context_words=5)
        entries = [entry for entry in data['entries'] if entry['type'] == 'text']
        self.assertEqual(len(entries), 2)
        text = [' '.join(run['text'] for run in entry['runs']) for entry in entries]
        self.assertIn('new20', text[0])
        self.assertIn('new26', text[0])
        self.assertNotIn('new100', text[0])
        self.assertIn('new100', text[1])
        self.assertLessEqual(data['summary']['included_context_words'], 30)
        zero = build_digest(self.directory, manifest, context_words=0)
        self.assertEqual(zero['summary']['text_entries'], 3)
        self.assertEqual(zero['summary']['included_context_words'], 0)

    def test_large_changed_run_is_never_truncated_to_the_context_limit(self):
        manifest = self.compare_words([f'old{i:04}' for i in range(600)],
                                      [f'new{i:04}' for i in range(600)])
        data = build_digest(self.directory, manifest, context_words=0)
        runs = [run for entry in data['entries'] if entry['type'] == 'text' for run in entry['runs']]
        self.assertEqual(sum(len(run['text'].split()) for run in runs if run['kind'] == 'removed'), 600)
        self.assertEqual(sum(len(run['text'].split()) for run in runs if run['kind'] == 'added'), 600)
        result = export_digest_pdf(data, self.root / 'rewrite.pdf')
        with pdfplumber.open(result) as doc:
            text = '\n'.join(page.extract_text() or '' for page in doc.pages)
            self.assertIn('old0599', text)
            self.assertIn('new0599', text)

    def test_addition_and_deletion_have_actual_inline_words(self):
        words = [f't{index:03}' for index in range(40)]
        revised = words[:15] + ['ADDED', 'WORDS'] + words[15:30] + words[32:]
        manifest = self.compare_words(words, revised)
        data = build_digest(self.directory, manifest, context_words=3)
        runs = [run for entry in data['entries'] if entry['type'] == 'text' for run in entry['runs']]
        self.assertEqual(' '.join(run['text'] for run in runs if run['kind'] == 'added'), 'ADDED WORDS')
        self.assertEqual(' '.join(run['text'] for run in runs if run['kind'] == 'removed'), 't030 t031')

    def test_localized_chart_change_keeps_both_complete_panels_without_full_pages(self):
        visual_pdf(self.before, (1, 0, 0))
        visual_pdf(self.after, (0, 1, 0))
        manifest = create_comparison(self.before, self.after, self.directory)
        self.assertEqual(manifest['pairs'][0]['kind'], 'visual / layout')
        data = build_digest(self.directory, manifest)
        self.assertEqual(data['summary']['fallback_entries'], 0)
        self.assertEqual(data['summary']['visual_entries'], 1)
        entry = data['entries'][0]
        self.assertEqual([v['side'] for v in entry['visuals']], ['before', 'after'])
        self.assertTrue(all(v['height'] > 230 for v in entry['visuals']))
        self.assertTrue(all(not v['complete_page'] for v in entry['visuals']))
        self.assertTrue(all(base64.b64decode(v['image'].split(',', 1)[1]).startswith(b'\x89PNG') for v in entry['visuals']))
        html = render_digest_html(data)
        self.assertEqual(html.count('<img '), 2)
        self.assertNotIn('<details>', html)
        result = export_digest_pdf(data, self.root / 'visuals.pdf')
        with pdfplumber.open(result) as doc:
            self.assertEqual(sum(len(page.images) for page in doc.pages), 2)

    def test_labeled_legend_and_note_remain_inside_complete_visual_crops(self):
        for path, color in ((self.before, (1, 0, 0)), (self.after, (0, 1, 0))):
            pdf = canvas.Canvas(str(path), invariant=1)
            pdf.setFillColorRGB(*color)
            pdf.rect(60, 440, 350, 70, fill=1)
            pdf.setFillColorRGB(0, 0, 0)
            pdf.rect(60, 300, 350, 70)
            pdf.drawString(60, 275, 'Figure 1. Both complete panels')
            pdf.setFont('Helvetica', 9)
            pdf.drawString(60, 250, 'Bottom legend: red and green identify the revised measurement.')
            pdf.drawString(60, 228, 'Note: both panels share this scale.')
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(self.before, self.after, self.directory)
        data = build_digest(self.directory, manifest)
        self.assertEqual(data['summary']['visual_entries'], 1)
        self.assertEqual(data['summary']['fallback_entries'], 0)
        visuals = data['entries'][0]['visuals']
        # Crop starts above y=510 and ends below y=228: both the disconnected
        # panels, caption, smaller-font legend and note must remain visible.
        self.assertTrue(all(visual['height'] > 290 for visual in visuals))
        self.assertEqual(data['summary']['text_entries'], 0)

    def test_pure_layout_change_has_an_explicit_full_page_fallback(self):
        words = ['Same', 'prose', 'moved', 'horizontally.']
        text_pdf(self.before, words, x=45)
        text_pdf(self.after, words, x=90)
        manifest = create_comparison(self.before, self.after, self.directory)
        data = build_digest(self.directory, manifest)
        self.assertEqual(data['summary']['text_entries'], 0)
        self.assertEqual(data['summary']['fallback_entries'], 1)
        entry = data['entries'][0]
        self.assertIn('layout', entry['reason'])
        self.assertEqual(len(entry['visuals']), 2)
        self.assertTrue(all(v['complete_page'] for v in entry['visuals']))
        self.assertEqual(data['page_pairs'][0]['entry_ids'], [entry['id']])

    def test_fallback_pages_follow_late_inline_edits_in_pdf_and_are_collapsed_in_html(self):
        for path, x, word in ((self.before, 60, 'LATEOLD'), (self.after, 110, 'LATENEW')):
            pdf = canvas.Canvas(str(path), invariant=1)
            pdf.drawString(x, 700, 'Same words moved on the first page.')
            pdf.showPage()
            pdf.drawString(60, 700, 'Later inline change: ' + word + ' remains readable.')
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(self.before, self.after, self.directory)
        data = build_digest(self.directory, manifest)
        original = deepcopy(data)
        self.assertEqual(data['entries'][0]['type'], 'fallback')
        html = render_digest_html(data)
        self.assertIn('<details><summary>Show complete source pages (2)</summary>', html)
        self.assertNotIn('<details open', html)
        hidden = html.split('<details>', 1)[1].split('</details>', 1)[0]
        self.assertEqual(hidden.count('<img '), 2)
        self.assertIn('LATEOLD', html.split('</details>', 1)[1])
        result = export_digest_pdf(data, self.root / 'appendix.pdf')
        with pdfplumber.open(result) as doc:
            texts = [page.extract_text() or '' for page in doc.pages]
            text = '\n'.join(texts)
            self.assertLess(text.index('LATEOLD LATENEW'), text.index('Full source page appendix'))
            late_page = next(i for i, value in enumerate(texts) if 'LATEOLD LATENEW' in value)
            image_pages = [i for i, page in enumerate(doc.pages) if page.images]
            self.assertTrue(all(index > late_page for index in image_pages))
            self.assertEqual(sum(len(page.images) for page in doc.pages), 2)
            appendix_start = next(i for i, value in enumerate(texts) if 'Full source page appendix' in value)
            self.assertEqual(len(doc.pages) - appendix_start, 2)
            self.assertTrue(all(len(page.images) == 1 for page in doc.pages[appendix_start:]))
            self.assertIn('View complete source pages in appendix', text)
            self.assertTrue(any(page.annots for page in doc.pages))
        self.assertEqual(data, original)

    def test_unlocated_table_retains_both_full_pages(self):
        for path, value in ((self.before, '10'), (self.after, '15')):
            pdf = canvas.Canvas(str(path), invariant=1)
            pdf.drawString(60, 700, 'Table 1. Borderless observations')
            pdf.drawString(60, 670, 'Alpha ' + value)
            pdf.drawString(60, 645, 'Beta 20')
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(self.before, self.after, self.directory)
        data = build_digest(self.directory, manifest)
        self.assertEqual(data['summary']['fallback_entries'], 1)
        self.assertIn('boundaries', data['entries'][0]['reason'])
        self.assertEqual(len(data['entries'][0]['visuals']), 2)

    def test_layout_beyond_a_located_text_edit_is_not_silently_omitted(self):
        for path, edit, position in ((self.before, 'old', 60), (self.after, 'new', 110)):
            pdf = canvas.Canvas(str(path), invariant=1)
            pdf.drawString(60, 700, 'The ' + edit + ' observation changed.')
            pdf.drawString(position, 300, 'Unchanged words moved elsewhere.')
            pdf.showPage()
            pdf.save()
        manifest = create_comparison(self.before, self.after, self.directory)
        data = build_digest(self.directory, manifest)
        self.assertEqual(data['summary']['text_entries'], 1)
        self.assertEqual(data['summary']['fallback_entries'], 1)
        self.assertIn('beyond', next(e['reason'] for e in data['entries'] if e['type'] == 'fallback'))

    def test_no_changes_is_explicit_and_does_not_include_unchanged_reports(self):
        manifest = self.compare_words(['A', 'stable', 'report.'], ['A', 'stable', 'report.'])
        data = build_digest(self.directory, manifest)
        self.assertEqual(data['entries'], [])
        self.assertEqual(data['summary']['included_context_words'], 0)
        self.assertIn('No changes detected', render_digest_html(data))
        result = export_digest_pdf(data, self.root / 'empty.pdf')
        with pdfplumber.open(result) as doc:
            self.assertEqual(len(doc.pages), 1)
            self.assertIn('No changes detected', doc.pages[0].extract_text())

    def test_context_bounds_reject_invalid_values(self):
        for context in (True, False, -1, 101, 2.5, '30', None):
            with self.subTest(context=context), self.assertRaisesRegex(ValueError, '0 to 100'):
                build_digest(self.directory, {}, context_words=context)

    def test_renderer_escapes_document_text_and_links(self):
        manifest = self.compare_words(['Old'], ['<script>alert(1)</script>', '&', 'new'])
        data = build_digest(self.directory, manifest)
        html = render_digest_html(data, links={'before': 'before.pdf?x=1&y=2', 'full': 'full.pdf'})
        self.assertNotIn('<script>alert', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertIn('before.pdf?x=1&amp;y=2#page=1', html)
        self.assertIn('href="full.pdf"', html)
        self.assertNotIn('full.pdf#page', html)
        with self.assertRaisesRegex(ValueError, 'URLs'):
            render_digest_html(data, links={'full': 'javascript:alert(1)'})

    def test_pdf_metadata_labels_escape_unsupported_glyphs_without_changing_data(self):
        manifest = self.compare_words(['Old'], ['New'])
        manifest['before']['label'] = '報告_before.pdf'
        manifest['after']['label'] = 'Δ_🛰_after.pdf'
        data = build_digest(self.directory, manifest)
        result = export_digest_pdf(data, self.root / 'unicode-labels.pdf')
        with pdfplumber.open(result) as doc:
            text = '\n'.join(page.extract_text() or '' for page in doc.pages)
        self.assertNotIn('\x00', text)
        self.assertIn('\\u5831\\u544A_before.pdf', text)
        self.assertIn('\\U0001F6F0_after.pdf', text)
        self.assertIn('Original labels are preserved in the HTML and JSON digest.', ' '.join(text.split()))
        self.assertEqual(data['before']['label'], '報告_before.pdf')
        self.assertEqual(data['after']['label'], 'Δ_🛰_after.pdf')
        self.assertIn('報告_before.pdf', render_digest_html(data))
        self.assertIn('Δ_🛰_after.pdf', render_digest_html(data))

    def test_validation_rejects_missing_coverage_and_unsafe_image_data(self):
        visual_pdf(self.before, (1, 0, 0))
        visual_pdf(self.after, (0, 1, 0))
        manifest = create_comparison(self.before, self.after, self.directory)
        data = build_digest(self.directory, manifest)
        invalid = deepcopy(data)
        invalid['entries'][0]['visuals'][0]['image'] = 'data:image/svg+xml,<svg/>'
        with self.assertRaisesRegex(ValueError, 'PNG'):
            validate_digest(invalid)
        invalid = deepcopy(data)
        invalid['page_pairs'][0]['entry_ids'] = []
        with self.assertRaisesRegex(ValueError, 'missing'):
            validate_digest(invalid)


if __name__ == '__main__':
    unittest.main()
