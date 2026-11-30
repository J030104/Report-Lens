"""Synthetic regression for complete visuals inside deferred LaTeX pages."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import unittest

import pdfplumber

from reportlens.latex import build_latex_diff
from reportlens.repository import Config, Repository


@unittest.skipUnless(os.environ.get('REPORTLENS_TEST_LATEX') == '1',
                     'Set REPORTLENS_TEST_LATEX=1 with LaTeX/latexdiff installed')
class DeferredVisualTests(unittest.TestCase):
    def test_changed_deferred_landscape_figure_keeps_both_captions_and_wrappers(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source_repo = root / 'repo'
            source_repo.mkdir()
            def git(*args):
                return subprocess.check_output(['git', '-C', str(source_repo), *args],
                                               stderr=subprocess.STDOUT).decode().strip()
            git('init', '-b', 'main')
            git('config', 'user.email', 'test@example.invalid')
            git('config', 'user.name', 'ReportLens test')
            source = r'''\documentclass{article}
\usepackage{afterpage,pdflscape}
\begin{document}
\section{Deferred visual}
Unchanged surrounding prose.
\afterpage{%
\begin{landscape}
\begin{figure}[p]
\centering\rule{30mm}{10mm}
\caption{CAPTION}\label{fig:deferred}
\end{figure}
\end{landscape}
}
Figure~\ref{fig:deferred} remains numbered once.
\end{document}'''
            commits = []
            for caption in ('Original complete view', 'Revised complete view'):
                (source_repo / 'main.tex').write_text(source.replace('CAPTION', caption), encoding='utf-8')
                git('add', '.')
                git('commit', '-m', caption)
                commits.append(git('rev-parse', 'HEAD'))
            repository = Repository(Config(str(source_repo), source='main.tex',
                                           output_directory=str(root / 'output')))
            result = build_latex_diff(repository, *commits)
            with pdfplumber.open(result) as doc:
                text = '\n'.join(page.extract_text() or '' for page in doc.pages)
                self.assertTrue(any(page.rotation == 90 for page in doc.pages))
            self.assertIn('Original complete view', text)
            self.assertIn('Revised complete view', text)
            self.assertEqual(text.count('BEFORE / removed - complete object'), 1)
            self.assertEqual(text.count('AFTER / added - complete object'), 1)
            self.assertIn('Figure 1 remains numbered once.', text)
            self.assertNotIn('REPORTLENSOBJECT', text)
            self.assertNotIn('??', text)


    def test_deleted_deferred_landscape_keeps_original_rotation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source_repo = root / 'repo'
            source_repo.mkdir()
            def git(*args):
                return subprocess.check_output(['git', '-C', str(source_repo), *args],
                                               stderr=subprocess.STDOUT).decode().strip()
            git('init', '-b', 'main')
            git('config', 'user.email', 'test@example.invalid')
            git('config', 'user.name', 'ReportLens test')
            visual = (r'\afterpage{\begin{landscape}\begin{figure}[p]'
                      r'\centering\rule{180mm}{10mm}\caption{Complete removed wide view}'
                      r'\end{figure}\end{landscape}}')
            commits = []
            for block in (visual, ''):
                source = (r'\documentclass{article}\usepackage{afterpage,pdflscape}'
                          r'\begin{document}Stable surrounding prose.' + block + r'\end{document}')
                (source_repo / 'main.tex').write_text(source, encoding='utf-8')
                git('add', '.')
                git('commit', '-m', 'Version')
                commits.append(git('rev-parse', 'HEAD'))
            repository = Repository(Config(str(source_repo), source='main.tex',
                                           output_directory=str(root / 'output')))
            result = build_latex_diff(repository, *commits)
            with pdfplumber.open(result) as doc:
                text = '\n'.join(page.extract_text() or '' for page in doc.pages)
                self.assertTrue(any(page.rotation == 90 for page in doc.pages))
            self.assertIn('Complete removed wide view', text)
            self.assertEqual(text.count('BEFORE / removed - complete object'), 1)
            self.assertNotIn('REPORTLENSOBJECT', text)


if __name__ == '__main__':
    unittest.main()
