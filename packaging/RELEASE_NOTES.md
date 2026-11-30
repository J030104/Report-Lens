# ReportLens v0.3.0

Code review makes inline edits easy to inspect. A typical report build produces a
new PDF without a readable change record. ReportLens brings those edits back into
a reviewable report, so you can see what the AI changed instead of only receiving
a new document.

**Changes only** lets you read a report's actual edits before scrolling through
complete source pages. Your AI assistant prepares comparisons while you review
text changes and whole before/after visuals in a local browser. Full inline PDFs
and the original Before/After/Diff views remain available.

## What's new

- **Changes only in the viewer.** Read changed passages with up to 30 unchanged
  words on each side. Located complete visual regions remain visible. Uncertain
  changes keep their reason and source references in view; expand **Show complete
  source pages** when needed. The selection follows sequential AI `present`
  updates and watched local report commits.
- **Share a changes PDF.** **Export changes PDF** keeps text edits and located
  visuals in the main reading flow, with whole-page fallbacks in a linked appendix.
  It contains no live viewer URL or session token. An appendix or a large rewrite
  can still make the PDF long; fewer total pages are not guaranteed.
- **Offline digests for AI and terminal workflows.** Generate PDF, self-contained
  HTML content and structured JSON from an existing `.reportlens` package without
  TeX or the source repository:

  ```sh
  reportlens digest review/pdf-comparison.reportlens --output review/revision-1-digest --context-words 30 --json
  ```

  Use a new output directory. Context accepts 0–100 words; changed text is not
  truncated. The folder contains `digest.pdf`, `digest.html`, `digest.json`, both
  complete original PDFs and the embedded full comparison PDF when available.
  Send just `digest.pdf` for ordinary reading, or the folder to preserve links
  to the originals. Sharing the folder discloses both complete reports.
- **Clearer English and Traditional Chinese entry pages.** The homepages show
  real output and everyday review scenarios. Detailed installation and usage
  instructions, the AI workflow and focused validation records have separate pages.

PDF/PDF comparison, Git PDF/LaTeX revisions, cached read-only snapshots, package
sharing, full PDF layouts and the persistent AI-operated viewer remain supported.
Git monitoring observes local committed history only while the viewer is running;
uncommitted drafts use the explicit PDF comparison workflow.

## Downloads

- **ReportLens-0.3.0-macos-arm64.tar.gz:** Apple silicon Mac; extract and open `Start-ReportLens.command`.
- **ReportLens-0.3.0-macos-x64.tar.gz:** Intel Mac; extract and open `Start-ReportLens.command`.
- **ReportLens-0.3.0-windows-x64.zip:** 64-bit Windows; extract all files and open `Start-ReportLens.cmd`.
- **SHA256SUMS.txt:** SHA-256 checksums for the three portable archives.

Keep each extracted folder together. It includes Python, PDF libraries, a fictional
garden-report demo and third-party license notices. `reportlens` / `reportlens.exe`
is also the CLI. Viewing packages, comparing PDFs, digest generation and PDF export
need no separate Python installation, Git or TeX; a browser is required for the
viewer. Git comparisons/watch need Git. Creating native LaTeX differences additionally
needs the report's TeX toolchain, packages/fonts, latexdiff and Perl. Those external
tools are not bundled. Linux uses the Python 3.11+ source installation.

The builds are not publisher-signed or Apple-notarized. Gatekeeper/SmartScreen may
require first-launch approval; managed device policies may block unsigned apps.
See the included `GETTING_STARTED.txt` for the normal per-app approval route.

## Known limits

Comparison, reading order, page pairing and visual detection are heuristic. There
is no OCR or semantic chart analysis. A digest is a reflowed reading copy, not an
AI-written summary or a reconstruction of native LaTeX typography. Review original
pages when interpreting uncertain changes. Packages contain both complete reports,
including unchanged content. Source build commands run with your user permissions;
use only trusted repositories and commands.

Chinese report support is incomplete. Unspaced Chinese may be matched as whole-line
edits. In PDF-based merged/digest output, Chinese-containing lines can be retained
as original images rather than selectable, character-level inline text. Merged PDF
source labels can show boxes for Chinese filenames; use ASCII filenames as a
temporary workaround. Digest PDF labels instead use explicit Unicode escapes when
the embedded font lacks a glyph; HTML/JSON preserve the original labels. Installing
a system Chinese font alone does not change these PDF-output limits.

A configured XeLaTeX/xeCJK workflow rendered Chinese inline edits and complete tables
in a local Mac fixture, but a changed long paragraph overflowed the text margin.
This is not a general Chinese layout guarantee. See the
[Chinese report audit](https://github.com/J030104/Report-Lens/blob/v0.3.0/docs/CHINESE_SUPPORT.md)
for the tested configuration, observations and remaining gaps.

## Validation and publication

The v0.3.0 release run completed successfully: all eight OS/Python source-test
combinations, Linux native LaTeX, and all three extracted-binary smoke checks
passed before publication. Local pre-release validation also passed 117 tests
with native LaTeX enabled.

The release pipeline requires a matching version tag, source regression tests on
Windows/Linux and both Mac architectures, Linux native-LaTeX integration, and
extracted portable-binary smoke checks on macOS 15 arm64/x64 and Windows Server
2022 x64 before publishing the assets. Check the
[Actions run for this release](https://github.com/J030104/Report-Lens/actions/runs/46401541297)
for the completed result; the workflow definition itself is not a test result.
CI does not exercise interactive Gatekeeper/SmartScreen dialogs or guarantee every
report or OS version. Focused local checks and their limits are recorded in
[changes-only validation](https://github.com/J030104/Report-Lens/blob/v0.3.0/docs/CHANGES_ONLY_VALIDATION.md).

Start with the [English homepage](https://github.com/J030104/Report-Lens/blob/v0.3.0/README.md)
or [繁體中文首頁](https://github.com/J030104/Report-Lens/blob/v0.3.0/README.zh-TW.md).
[Usage](https://github.com/J030104/Report-Lens/blob/v0.3.0/docs/USAGE.md) and
[AI workflow](https://github.com/J030104/Report-Lens/blob/v0.3.0/docs/AI_WORKFLOW.md)
provide the commands and dependencies. GitHub-generated source archives are separate
from the three portable application downloads. The existing v0.2.0 release remains
unchanged.
