# GUI verification — 2026-11-30

This is a record of actual local browser checks for the 0.2.0 release work,
not a claim that every browser, report, or platform has been tested.

Environment: macOS 26.6.2, Python 3.13.14, Ego Lite Chromium 156;
1512 × 873 desktop viewport and 390 × 844 narrow viewport. All reports were
invented public garden examples or temporary synthetic fixtures. No private
report content was used. Source-based/native compilation and packaged-app
checks are recorded separately in the main release validation.

## Verified interactions

| Area | Actual check and result |
| --- | --- |
| Empty startup | `gui --no-browser --session-file ...` shows the welcome screen, with export links and repository controls hidden. |
| AI-driven refresh | `present garden-review.reportlens --session ...` returns a generation and summary; the already-open browser updates its pages and download links without a manual refresh. |
| Before / After / Diff | Original single-page images load in Before and After; Diff loads both highlighted pages and the corresponding textual edits. |
| Complete visuals | Visually inspected the complete three-step workflow and complete old/new table in the public garden example. The page context and unchanged rows remain present. |
| Insertions / deletions | An inserted rainfall page shows an empty Before side and one complete After page; reversing inputs shows the matching removed-page state. |
| Filters | Changed pages and text changes return all three garden changes; Figures & tables returns the two visual pages. A pixel-only fixture appears under Visual / layout and is excluded from Text changes. |
| Unchanged report | An identical-PDF pair has zero changed pages; All pages shows its original page and a no-changes message. |
| Search | Searching the unchanged sentence “We record soil moisture before watering each morning.” finds page 1 of an older public package after local text backfill. Figure text, edits, and page numbers are searchable; an unmatched query gives an explicit empty-search message with disabled navigation. |
| Navigation | Previous/Next and left/right arrow keys select the expected pages. |
| Zoom | Fit width, Fit page, and 50/75/100/150/200 percent all work. The single-page A4 column measures about 397/595/794/1191/1587 CSS pixels at those numeric levels. |
| Narrow window | At 390 CSS pixels, controls wrap, pages stack, and the document width remains 390 pixels. Fit page uses the available column width. |
| Open / save package | File-input opening changes the comparison. A GUI-downloaded `.reportlens` package passes validation and reopens successfully. |
| PDF download | GUI-exported PDF bytes equal the PDF embedded in the package downloaded from that same viewer session. An older merged package may be locally regenerated under the current export version. |
| Native package portability | Opening the prepared `latex-review.reportlens` requires no compiler; the link reads Export LaTeX PDF and the download is byte-identical to the package's embedded native PDF. |
| Invalid package | Uploading a non-ZIP file reports an error and leaves the previous comparison visible; subsequently opening a valid package recovers normally. |
| Git controls | A temporary tracked-PDF repository exposes available commit choices, skips a notes-only latest commit for the default pair, supports Swap / Compare versions, and restores the proper pair with Use latest pair. |
| Monitoring | Watch new commits can be disabled and re-enabled. A new local report commit triggers both outputs and updates the displayed comparison and commit selectors. A pre-existing uncommitted notes edit remains untouched. |

## Regressions fixed during these checks

- Search previously covered the truncated page title and edited words only,
  missing unchanged body text. Full page text is now retained for new comparisons
  and restored from the original PDFs when older packages are opened locally;
  the viewer searches both versions. The input package remains unchanged.
- The single-page reading-width cap previously made 150% and 200% look identical.
  Numeric zoom now uses the requested size. Fit-page sizing also accounts for
  stacked pages in narrow windows.
- Empty searches previously retained a stale page heading. They now say
  “No matching pages” and explain how to clear the search.

`python -m unittest discover -s tests -p test_gui.py -v` passes two focused
regressions that execute the actual JavaScript search/filter functions with a
minimal DOM adapter. They cover full old/new body text, unchanged-page filtering,
legacy titles, edits, missing page sides, and page-number queries. These tests
use Node when it is available and skip otherwise; Node is not an application
runtime requirement. `node --check reportlens/web/app.js` and scoped
`git diff --check` also pass.

These checks do not constitute a Windows desktop GUI run, a Safari/Firefox run,
or a guarantee for every PDF/LaTeX layout. Platform packaging and CI results must
be read separately from this browser evidence.

## Whole-report reader follow-up — 2026-11-30

The GUI now has a prominent **Read inline diff** entry for native LaTeX and
merged reading-copy layouts. It opens the existing prepared `diff.pdf` in a
new browser tab through authenticated `GET /view/diff`, with
`Content-Disposition: inline`. The existing Export action remains a download;
Before, After, and side-by-side Diff remain available.

Actual Chromium checks opened both the native garden report and the merged
PDF-only example in the browser PDF viewer. The report body visibly combines
red struck-through old words and green underlined new words within the same
sentence. For `--pdf-layout pages`, the entry reads **Read comparison PDF** and
opens the original-page comparison instead. The entry remains visible at a
390-pixel window width without document-level horizontal overflow.

After `present` refreshed the main viewer, its reader link pointed to the new
generation. An already-open PDF tab retained its original generation; it does
not automatically refresh. Open the current link again to read the latest PDF.
The server returns exactly the prepared PDF bytes and does not rebuild a report
when the link is opened. Browser PDF-display settings can affect whether a PDF
opens internally or downloads.

Seven focused GUI/server tests passed with
`python -m unittest discover -s tests -p 'test_gui*.py' -v`: the two earlier
search tests, a layout/generation link test, and four inline-server tests covering
response disposition/bytes, stable sessions, token/Host/Origin enforcement, and
rejection of unsupported reader paths. The download endpoint retains attachment
disposition. All browser examples and screenshots contain synthetic content.
