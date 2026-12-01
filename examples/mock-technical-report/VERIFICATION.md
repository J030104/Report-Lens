# Synthetic demonstration verification

Checked on 2026-12-01 (Asia/Singapore). This is a documentation/example update;
ReportLens application code and the published v0.3.0 release are unchanged.

## Real execution

The official v0.3.0 macOS arm64 portable executable generated the Git/LaTeX
comparison, `.reportlens` package, changes-only outputs and `pages` PDF export.
The release archive SHA-256 and the two synthetic report commits are recorded in
`provenance.json`. The supplied `source/history.bundle` contains only those two
report revisions and their before/after tags; `git bundle verify` passed.

Both source snapshots built with three pdfLaTeX passes and remain 12 pages.
The 18-page native inline diff includes the comparison cover and complete old/new
figures and tables. The original report's explicit section page breaks remain,
so some continuation pages are short. The 19-page original-page export contains
its cover and both sides of all nine changed page pairs.

The context-12 digest contains 28 entries: 18 text, 7 visual and 3 explicit
fallback entries. It has 7 reading pages plus 6 complete source-page appendix
pages, for 13 total pages. It therefore concentrates edits without promising a
lower total page count. The interactive GUI uses context 30 by default and
merges these into 27 groups; this is the same comparison with different context.

## Content checks

- Fixed data contract: 8 channels × 2 B + 16 B header = 32 B/frame;
  100 Hz gives 3,200 B/s and 11.52 decimal MB/hour.
- 16/64 KiB gives 512/2,048 frames and 5.12/20.48 seconds from an empty ring.
  Producer budgets 0.22/0.25 ms give 2.2/2.5% of a 10-ms period.
- At 25/50/100 Hz, before latency values 12/20/28 ms and after values 10/14/18 ms
  agree across the source table, prose and plotted coordinates. Both charts use
  the same 0–32 ms axis. Values are stipulated synthetic inputs, not hardware data.
- Stall arrivals are 300/800/1,800 frames. Before rejections are 0/288/1,288;
  after rejections are all zero. Every row has admitted + rejected = arrivals.
- Source pages 2, 6 and 11 are unchanged; pages 1, 3, 4, 5, 7, 8, 9, 10 and 12
  account for all nine changed pairs. Source page 7 has the intended deletion;
  page 8 has the intended addition. All changed pages have digest entries.
- The package checksum validation and bounded extraction passed. Embedded
  before/after/full diff PDFs are byte-identical to their public companion PDFs.
  The Git snapshots are byte-identical to the supplied LaTeX sources.
- Expected buffer, formula, addition and deletion text is present in the full
  PDF. Its extracted glyphs include 1,349 red and 1,355 green characters.
  Final PDFs and package metadata contain no private host path or viewer token.

All final pages of the five distinct PDFs were rendered and visually inspected.
The selected native/digest excerpts and complete diagram/chart/table crops were
also inspected at readable size: no clipped chart axes, missing rows, cut arrows
or glyph boxes were observed. The previews preserve actual content; only crop,
side-by-side placement and source labels outside the crops were added.

## Browser and package checks

Microsoft Edge opened the package in the public frozen v0.3.0 viewer, navigated
to source pages 3, 9 and 10, displayed Changes only, and opened the 18-page inline
PDF in its ordinary PDF reader. A source link in the generated HTML opened the
correct original PDF page. `share.png` is an actual Edge HTML screenshot.

The four-tab index was checked at 1366×768 and 390×844. Only one panel is visible;
keyboard arrows/Home/End update focus and selection. All three visual selectors
load complete images and switch source references to pages 9/3/10. The narrow
layout keeps tabs in their own horizontal scroller, without page-wide horizontal
overflow; images use their natural aspect ratio and can open full outputs.

Browser automation rejected `file://` and supports HTTP(S) only. These browser
checks used temporary loopback-only HTTP services, which were then closed.
No direct automated double-click/file:// test is claimed. Offline portability
was checked through complete-folder packaging, relative-target validation,
absence of external scripts/fonts/image dependencies and ZIP extraction.
Online GitHub guides and re-downloading the ZIP are explicitly separate links.

## Observed limits

The digest's heuristic visual extraction can split a table into text and visual
rows. In this example, the executive summary's p95 row is a visual region while
other cells are represented as text. A “complete visual region” is not proof that
a whole semantic table was recognized. For whole-table review use the full
native diff, original PDFs or the complete-page export; case 3 shows those
complete original visuals. Fallback pages remain available rather than silently
omitting uncertain content. A heading can precede its visual on the next PDF
page; the homepage crops do not imply the later content is absent.

The example does not test OCR, Chinese report handling, another OS, hardware,
or the technical correctness of arbitrary reports. It does not rerun the entire
application/packaging matrix for a documentation-only change. Existing Chinese
and unsigned-build limits still apply.
