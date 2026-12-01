# Chinese report support audit

Checked 30 November 2026 on Apple Silicon macOS with synthetic material only.
Chinese documentation does not imply full Chinese report support. No application
code was changed, dependencies installed, or release published for this audit.

## PDF comparison and changes-only digest

A one-page before/after fixture contains extractable Traditional Chinese without
spaces, replacements, a deleted/inserted passage, and mixed English/Chinese text.
Its embedded LiHei Pro font rendered correctly and every input line round-tripped
through pdfplumber text extraction.

Both local source and the downloaded v0.2.0 Apple Silicon executable generated a
comparison successfully. Manifest JSON preserves Chinese text and correct page
references. However, the extractor treats each uninterrupted Chinese line in
this fixture as a token: changing 三十 to 五十 marks the whole sentence, not just
the changed characters. The reported +5/-5 counts are extracted tokens, not
Chinese character counts. Mixed English words can be located more narrowly in
the manifest, but that does not guarantee a text-based merged PDF.

The merged PDF embeds Vera, which lacks Chinese glyphs. Chinese-containing lines
are therefore kept as source-image strips, including mixed-language lines.
All four output pages (two merged, two digest) were visually inspected: Chinese
body text is readable, but it is not selectable Chinese inline red/green text.
The digest tested before v0.3.0 has four visual entries and zero text entries for
this fixture; its HTML and JSON likewise carry these edits as images, not Chinese
text runs. It is not yet a Chinese inline-text digest.

Chinese filenames exposed a separate confirmed v0.2.0 defect: the merged PDF's
Before/After labels show missing-glyph boxes, and their extracted text contains
NULs. ASCII filenames are a temporary workaround for these labels. The local
digest instead displays explicit Unicode escapes in PDF labels and preserves the
original labels in HTML/JSON. Installing a system Chinese font does not by itself
change the application's embedded Vera font or tokenization behavior.

Evidence is kept locally under `output/chinese-audit/pdf/`: `result.json`,
`released-result.json`, rendered PNGs, original PDFs, packages and digest outputs.
These are focused capability checks, not a new cross-platform regression run.

## Scope and remaining work

Scanned documents remain visual comparisons: no OCR is performed. Fonts must
render correctly in the original PDF; these tests used an embedded Chinese font.
Chinese character-aware matching, suitable embedded output fonts and wrapping,
text-based digest handling, and source-label rendering need deliberate support
and regression tests before claiming complete Chinese inline diff support.
Windows, Intel Mac, uncommon Chinese glyphs, vertical text and complex Chinese
layouts were not tested in this audit. The changes-only feature is available from v0.3.0; it is not part of v0.2.0
downloads. These Chinese limitations remain relevant to v0.3.0.

## README language selection

The default README is Traditional Chinese (`README.md`), with English at
`README.en.md` and an explicit language switch. The old `README.zh-TW.md` URL
continues to point readers to the current Chinese homepage. GitHub's official [README documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
documents selection by directory precedence (.github, root, docs), and relative
links. It does not provide a supported setting to select a repository README by
a visitor's browser language. We therefore offer manual language selection and
do not promise automatic locale switching or create a separate website.

## Browser checks on this Mac

Microsoft Edge displayed readable Chinese in Before/After/Diff and in the three
removed/added text groups. Searching 五十 retained the correct page pair. The
changes-only view showed four complete-visual cards containing eight source-line
images and no text cards. This confirms usable Chinese original-page review and
text-list inspection, not Chinese character-level inline digest support.
Browser evidence is under `output/chinese-audit/gui/`.

The offline HTML checks also passed in Edge, including the actual Chinese
filenames 中文報告_修改前.pdf and 中文報告_修改後.pdf. Chinese content in the
digest was visible in its source images; filenames remained real DOM text.
`output/chinese-audit/gui/observations.json` records the checks and screenshots.
All audit browser tabs and temporary servers were closed after verification.

## Native LaTeX Git comparison

The local application and the downloaded v0.2.0 Apple Silicon binary both passed
native comparison of two synthetic Git commits using XeLaTeX, xeCJK, latexdiff,
Perl and explicitly configured existing font files. The final fixture used
LiHeiPro.ttf for Chinese and lmroman10-regular.otf for Latin text, with fontspec
Path options. Before/after have two pages each; the native diff has three pages.
All source pages and diff pages were visually inspected. Release renders match
source renders pixel-for-pixel. Extracted CJK sequences match the input sources;
there are no NUL, replacement or missing-glyph markers, and fonts are embedded.
Chinese red deletions/green additions, mixed-language numeric edits and complete
old/new tables render correctly in this configured native workflow.

This is not a blanket Chinese layout pass: a changed long Chinese paragraph
produces a 31.51031 pt overfull hbox and extends into the right margin. No text was
cut off the physical page in this fixture. Initial font-family lookup and fontspec
path-syntax failures were configuration issues; an intermediate Fandol font
compiled but lacked several Traditional Chinese glyphs. Compilation alone was
therefore insufficient. Use a font covering the actual report and inspect the
result; installing any nominally Chinese font does not guarantee correct output.

LuaLaTeX was not tested. Native Chinese creation requires the external TeX/Git
configuration and fonts above; viewing an already prepared PDF/package does not.
Detailed native fixtures, commands and intermediate/final evidence are under
`output/chinese-audit/native/`, with the final result in `RESULTS.md`.
