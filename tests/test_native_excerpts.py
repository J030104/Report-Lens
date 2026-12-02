from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import unittest

import pdfplumber
import pypdfium2 as pdfium
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfdoc

from reportlens.latex import MARKUP, protect_visuals, restore_visuals, mark_unlocated_changes
from reportlens.native_excerpts import locate_native_excerpts, PROVENANCE


class MarkedPDF:
    """Small PDF producer with real named destinations/link annotations."""
    def __init__(self, path):
        self.pdf = canvas.Canvas(str(path), pagesize=(600, 800))
        self.names = {}

    def destination(self, name, top):
        self.pdf._code.append('% provenance destination')
        self.names[name] = self.pdf.bookmarkPage(name, fit='XYZ', left=0, top=800-top, zoom=0)

    def text(self, marker, top, text='Actual changed text'):
        self.destination(marker, top)
        self.pdf.drawString(60, 800-top-12, text)
        self.pdf._addAnnotation(pdfdoc.LinkAnnotation(
            Rect=[60, 800-top-15, 450, 800-top], Contents='',
            Destination=pdfdoc.PDFString(marker), Border='[0 0 0]'))

    def finish(self):
        pairs = []
        for name, destination in sorted(self.names.items()):
            pairs.extend([pdfdoc.PDFString(name), destination])
        self.pdf._doc.Catalog.Names = pdfdoc.PDFDictionary({
            'Dests': pdfdoc.PDFDictionary({'Names': pdfdoc.PDFArray(pairs)})})
        self.pdf.save()


class NativeExcerptTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'native.pdf'
        self.manifest = {'pairs': [{'id': 0, 'changed': True}]}

    def tearDown(self):
        self.temp.cleanup()

    def test_sparse_changes_do_not_select_original_red_green_text(self):
        doc = MarkedPDF(self.path)
        doc.destination(PROVENANCE, 40)
        count = 0
        for page in range(12):
            doc.pdf.setFillColorRGB(0.7098, 0.1647, 0.2314)
            doc.pdf.drawString(60, 700, 'Original unchanged red heading')
            doc.pdf.setFillColorRGB(0.0314, 0.4667, 0.2902)
            doc.pdf.drawString(60, 660, 'Original unchanged green content')
            doc.pdf.setFillColorRGB(0, 0, 0)
            if page in (2, 9):
                count += 1
                doc.text(f'reportlens-text-{count}-add', 400)
            if page == 11:
                doc.destination('reportlens-native-count-2', 750)
            doc.pdf.showPage()
        doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertEqual([r['page'] for r in result['regions']], [3, 10])
        self.assertTrue(all(r['bbox'][3]-r['bbox'][1] < 100 for r in result['regions']))
        self.assertFalse(result['coverage']['fallback'])
        self.assertEqual(result['coverage']['text_markers'], 2)

    def test_neighboring_contexts_merge_but_distant_changes_do_not(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        for number, top in enumerate((200, 240, 650), 1):
            doc.text(f'reportlens-text-{number}-del', top)
        doc.destination('reportlens-native-count-3', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertEqual(len(result['regions']), 2)
        self.assertEqual(len(result['regions'][0]['marker_ids']), 2)

    def test_complete_object_keeps_full_table_and_caption(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        key = 'reportlens-object-' + 'a'*40 + '-before'
        doc.destination(key+'-start', 150)
        doc.pdf.drawString(60, 620, 'Complete table heading')
        doc.pdf.rect(60, 350, 400, 240)
        doc.pdf.drawString(60, 330, 'Full caption and bottom legend')
        doc.destination(key+'-end', 480)
        doc.destination(key+'-expected', 750)
        doc.destination('reportlens-native-count-0', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest, context_points=0)
        region = result['regions'][0]
        self.assertTrue(region['contains_complete_visual'])
        self.assertLessEqual(region['bbox'][1], 150)
        self.assertGreaterEqual(region['bbox'][3], 480)
        self.assertLess(region['bbox'][3]-region['bbox'][1], 500)

    def test_multipage_object_retains_every_page_and_boundary(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        key = 'reportlens-object-' + 'b'*40 + '-after'
        doc.destination(key+'-start', 500); doc.pdf.drawString(50, 250, 'Beginning')
        doc.pdf.showPage(); doc.pdf.drawString(50, 400, 'Middle'); doc.pdf.showPage()
        doc.pdf.drawString(50, 700, 'Ending'); doc.destination(key+'-end', 160)
        doc.destination(key+'-expected', 750)
        doc.destination('reportlens-native-count-0', 750); doc.finish()
        regions = locate_native_excerpts(self.path, self.manifest)['regions']
        self.assertEqual([r['page'] for r in regions], [1, 2, 3])
        self.assertEqual(regions[1]['bbox'], [0.0, 0.0, 600.0, 800.0])

    def test_missing_text_annotation_falls_back_without_silent_omission(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        doc.text('reportlens-text-1-add', 300)
        doc.destination('reportlens-text-2-del', 500)
        doc.destination('reportlens-native-count-2', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertTrue(result['coverage']['fallback'])
        self.assertEqual(result['regions'][0]['bbox'], [0.0, 0.0, 600.0, 800.0])
        self.assertIn('incomplete', result['coverage']['reason'])

    def test_missing_object_end_falls_back(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        key = 'reportlens-object-' + 'c'*40 + '-before'
        doc.destination(key+'-start', 250); doc.destination(key+'-expected', 750)
        doc.destination('reportlens-native-count-0', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertTrue(result['coverage']['fallback'])
        self.assertIn('visual', result['coverage']['reason'])

    def test_legacy_pdf_is_explicit_fallback_and_no_change_is_empty(self):
        doc = MarkedPDF(self.path); doc.pdf.drawString(60, 700, 'Legacy native PDF'); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertEqual(result['provenance'], 'legacy-unlocated')
        self.assertEqual(result['regions'][0]['kind'], 'fallback')
        self.assertEqual(locate_native_excerpts(self.path, {'pairs': []})['regions'], [])

    def test_layout_only_change_falls_back_and_no_change_is_empty(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        doc.destination('reportlens-native-count-0', 750); doc.finish()
        self.assertTrue(locate_native_excerpts(self.path, self.manifest)['coverage']['fallback'])
        self.assertEqual(locate_native_excerpts(self.path, {'pairs': []})['regions'], [])

    def test_unlocated_command_retains_affected_page_not_entire_document(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        doc.text('reportlens-text-1-add', 200)
        doc.pdf.showPage()
        doc.destination('reportlens-unlocated-1-start', 200)
        doc.pdf.drawString(60, 570, 'Changed command content without inline markup')
        doc.destination('reportlens-unlocated-1-end', 250)
        doc.destination('reportlens-unlocated-1-expected', 750)
        doc.destination('reportlens-native-count-1', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertEqual([r['kind'] for r in result['regions']], ['excerpt', 'fallback'])
        self.assertEqual(result['coverage']['unlocated_blocks'], 1)
        self.assertEqual(result['regions'][1]['bbox'], [0.0, 0.0, 600.0, 800.0])

    def test_mixed_preamble_and_text_change_retains_all_pages(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        doc.text('reportlens-text-1-add', 200); doc.pdf.showPage()
        doc.destination('reportlens-native-uncertain-preamble', 750)
        doc.destination('reportlens-native-count-1', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertEqual(len(result['regions']), 2)
        self.assertTrue(all(r['kind'] == 'fallback' for r in result['regions']))
        self.assertIn('preamble', result['coverage']['reason'])

    def test_unmarked_source_command_records_explicit_boundary_provenance(self):
        old = r'\documentclass{article}\begin{document}Old\end{document}'
        new = old.replace('Old', 'New')
        marked = (r'\begin{document}\DIFdelbegin\DIFdel{Old}\DIFdelend'
                  r'\DIFaddbegin\DIFadd{New}\DIFaddend'
                  '\\DIFdelbegin %DIFDELCMD < \\finding{Original finding}\n\\DIFdelend'
                  r'\DIFaddbegin\finding{New finding}\DIFaddend\end{document}')
        result, identifiers, preamble = mark_unlocated_changes(old, new, marked)
        self.assertFalse(preamble)
        self.assertEqual(len(identifiers), 2)
        self.assertIn('reportlens-unlocated-1-start', result)
        self.assertIn('reportlens-unlocated-2-end', result)
        self.assertNotIn('reportlens-unlocated-3', result)
        _, _, preamble = mark_unlocated_changes(old, new.replace('{article}', '[12pt]{article}'), marked)
        self.assertTrue(preamble)

    def test_huge_claimed_marker_count_has_bounded_fallback(self):
        doc = MarkedPDF(self.path); doc.destination(PROVENANCE, 40)
        doc.destination('reportlens-native-count-9999999999999999999', 750); doc.finish()
        result = locate_native_excerpts(self.path, self.manifest)
        self.assertTrue(result['coverage']['fallback'])
        self.assertIn('safe limit', result['coverage']['reason'])

    def test_display_math_blocks_do_not_add_spacing_affecting_anchors(self):
        source = r'\documentclass{article}\begin{document}content\end{document}'
        marked = (r'\begin{document}Before display. \DIFdelbegin \['
                  r'\DIFdel{x=\frac{1}{2}}\]\DIFdelend \DIFaddbegin \['
                  r'\DIFadd{x=\frac{3}{4}}\]\DIFaddend Following prose.'
                  r'\DIFdelbegin\begin{align*}\DIFdel{x}&\DIFdel{=1}\\'
                  r'\DIFdel{y}&\DIFdel{=2}\end{align*}\DIFdelend\end{document}')
        result, identifiers, preamble = mark_unlocated_changes(source, source, marked)
        self.assertFalse(preamble)
        self.assertEqual(identifiers, [])
        self.assertEqual(result, marked)

    def test_invalid_context_is_rejected(self):
        for value in (-1, 201, True, float('nan'), float('inf'), '20'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                locate_native_excerpts(self.path, self.manifest, value)


@unittest.skipUnless(os.environ.get('REPORTLENS_TEST_LATEX') == '1', 'Set REPORTLENS_TEST_LATEX=1 with LaTeX installed')
class NativeProvenanceIntegrationTests(unittest.TestCase):
    def compile(self, root, engine, name, source):
        (root/(name+'.tex')).write_text(source, encoding='utf-8')
        result = subprocess.run([engine, '-interaction=nonstopmode', '-halt-on-error', name+'.tex'],
                                cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode, 0, result.stdout[-5000:])
        return root/(name+'.pdf')

    def test_real_mixed_style_and_text_changes_have_safe_fallback(self):
        from reportlens.latex import build_latex_diff
        from reportlens.repository import Config, Repository
        for mode in ('preamble', 'body-command'):
            with self.subTest(mode=mode), TemporaryDirectory() as temp:
                root = Path(temp); repo = root/'repo'; repo.mkdir()
                def git(*args):
                    return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.STDOUT).decode().strip()
                git('init', '-b', 'main'); git('config', 'user.name', 'Synthetic test')
                git('config', 'user.email', 'test@example.invalid')
                source = (r'\documentclass[10pt]{article}\begin{document}The value is old.'
                          r'\newpage\fontsize{12}{14}\selectfont Stable text on another page.\end{document}')
                (repo/'main.tex').write_text(source); git('add', '.'); git('commit', '-m', 'before')
                before = git('rev-parse', 'HEAD')
                updated = source.replace('old.', 'new.')
                updated = updated.replace('[10pt]', '[12pt]') if mode == 'preamble' else updated.replace('{12}{14}', '{14}{16}')
                (repo/'main.tex').write_text(updated); git('add', '.'); git('commit', '-m', 'after')
                config = Config(str(repo), source='main.tex', output_directory=str(root/'out'))
                pdf = build_latex_diff(Repository(config), before, git('rev-parse', 'HEAD'))
                result = locate_native_excerpts(pdf, {'pairs': [{'id': 0, 'changed': True}]})
                self.assertTrue(result['coverage']['fallback'])
                if mode == 'preamble':
                    self.assertTrue(all(r['kind'] == 'fallback' for r in result['regions']))
                else:
                    self.assertIn('preamble', result['coverage']['reason'])
                    self.assertTrue(all(r['kind'] == 'fallback' for r in result['regions']))

    def test_pdflatex_and_xelatex_marker_geometry_and_unchanged_appearance(self):
        for engine in ('pdflatex', 'xelatex'):
            if not shutil.which(engine):
                continue
            with self.subTest(engine=engine), TemporaryDirectory() as temp:
                root = Path(temp)
                prefix = (r'\documentclass[12pt]{article}\usepackage[normalem]{ulem}'
                          r'\newcommand{\DIFadd}[1]{#1}\newcommand{\DIFdel}[1]{#1}'
                          r'\newcommand{\DIFdelbegin}{}\newcommand{\DIFdelend}{}' + MARKUP +
                          r'\begin{document}\hypertarget{reportlens-native-excerpts-v1}{}')
                body = (r'\section*{Synthetic sparse native changes}'
                        r'Original {\color{ReportLensRemoved}red} and {\color{ReportLensAdded}green} are unchanged.'
                        r'\par Before context. \DIFdel{Old value}\DIFadd{New value}. After context.'
                        r'\par Inline formula \DIFdel{$x^2+\frac{1}{2}$}\DIFadd{$x^2+\frac{3}{4}$}.'
                        r'\[\DIFdel{x^2+\frac{1}{2}=y}\DIFadd{x^2+\frac{3}{4}=y}\]'
                        r'\newpage\section*{Unchanged page} Original colored {\color{ReportLensRemoved}text}.'
                        r'\newpage\DIFadd{A changed paragraph.\par A second changed paragraph.}'
                        r'\par\DIFadd{' + ('This changed sentence crosses page boundaries without losing its provenance. '*150) + '}'
                        r'\hypertarget{reportlens-native-count-\arabic{ReportLensChange}}{}\end{document}')
                marked = self.compile(root, engine, 'marked', prefix+r'\ReportLensTrackChangestrue'+body)
                baseline = self.compile(root, engine, 'baseline', prefix+r'\ReportLensTrackChangesfalse'+body)
                result = locate_native_excerpts(marked, {'pairs': [{'id': 0, 'changed': True}]})
                self.assertEqual(result['coverage']['math_pages'], [1])
                self.assertEqual(result['regions'][0]['kind'], 'fallback')
                self.assertEqual(result['coverage']['text_markers'], 8)
                self.assertNotIn(2, [r['page'] for r in result['regions']])
                with pdfplumber.open(marked) as a, pdfplumber.open(baseline) as b:
                    self.assertEqual(len(a.pages), len(b.pages))
                    for pa, pb in zip(a.pages, b.pages):
                        self.assertEqual([(c['text'], round(c['x0'], 2), round(c['top'], 2)) for c in pa.chars],
                                         [(c['text'], round(c['x0'], 2), round(c['top'], 2)) for c in pb.chars])
                with pdfium.PdfDocument(str(marked)) as a, pdfium.PdfDocument(str(baseline)) as b:
                    for number in range(len(a)):
                        page_a, page_b = a[number], b[number]
                        bitmap_a, bitmap_b = page_a.render(scale=1), page_b.render(scale=1)
                        self.assertEqual(bitmap_a.to_pil().tobytes(), bitmap_b.to_pil().tobytes())
                        bitmap_a.close(); bitmap_b.close(); page_a.close(); page_b.close()


if __name__ == '__main__':
    unittest.main()
