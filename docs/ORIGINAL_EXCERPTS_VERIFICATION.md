# Original-appearance excerpts — local verification

[繁體中文首頁](../README.md) · [English](../README.en.md) · [Usage](USAGE.md#original-excerpts)

Verified 2026-12-02, Asia/Singapore. This is an **unpublished local feature**, not part of the v0.3.0 downloads. No new tag, Release or portable build was published.

## Actual outputs

The existing synthetic Edge Sensor Recorder has 12 pages in each original report.
Its compiled native inline diff has 18 pages. The new focused output contains
**12 entries: 7 cropped excerpts and 5 explicitly retained complete pages**, packed
into 10 PDF pages. The full-page fallbacks protect complete equations and unlocated
source-command changes. They may retain substantial whitespace. This is a coverage
choice, not a guarantee that every report becomes shorter.

- [Complete focused PDF](original-excerpts-preview.pdf)
- [Actual offline HTML screenshot](original-excerpts-preview.jpg)
- [Full native diff for comparison](../examples/mock-technical-report/artifacts/full-inline-diff.pdf)
- [Original synthetic source and history](../examples/mock-technical-report/README.md)

A separate 12-page sparse PDF-only fixture has two edits on source pages 3 and 10.
It produces two Before/After entries on one PDF sheet, preserving actual Times
text. It does not pretend to create a native single-stream inline diff.

## Evidence and regression checks

- The complete source suite passed **161 tests** on this Apple Silicon Mac with
  native LaTeX enabled. Subsequent provenance fixes passed targeted native/wrapper
  tests, and the final vector exporter passed its **12 targeted tests**. Counts
  overlap; they are not added together.
- Native engine 9 uses exact PDF link/destination provenance, not red/green color
  detection. Its 18 complete pages are pixel-identical to the existing published
  native example at 108 dpi. All 12 selected regions passed a glyph-boundary audit.
- PDF-only tests cover sparse and adjacent changes, unchanged colored originals,
  actual color changes, insertions/deletions, no changes, graphics fallback and
  cropped-page geometry. Rendered excerpt images match the corresponding source
  regions exactly.
- Native tests cover pdflatex and XeLaTeX, multiline/multipage text, complete
  visual boundaries, missing markers, layout/preamble changes and legacy PDFs.
  Both the native build cache identity and comparison directory include engine 9,
  so older unmarked PDFs cannot satisfy a new-build cache lookup.
- Edge exercised Original excerpts, expanded formula/legacy fallbacks, PDF source
  jumps to the correct native page, and `present` updating the same selected view.
  GUI and HTML had no horizontal overflow at 600 px. Final screenshots matched
  the images in the final JSON.
- Offline HTML has inline PNGs and local PDF links, with no external scripts or
  fonts. Browser automation used a temporary loopback HTTP server because direct
  `file://` navigation is restricted by that tool. Direct file opening is not
  claimed as browser-tested. Temporary services and private session files were
  cleaned up.

## Boundaries

PDF copies original vector/font objects where supported; rotated, offset or
unavailable sources have explicitly labeled image fallbacks. HTML uses 180 dpi
image previews, so its report text is not selectable. Neither format re-typesets
report content. PDF clipping is **not redaction**; partially clipped or nested
objects may retain hidden source text. Sharing the output folder includes the
complete original reports.

Legacy native packages without exact provenance show full native pages; rebuild
the comparison with this local code for compact locations. Some formulas and
unknown LaTeX commands also retain complete pages. Preamble/global style changes
can require all native body pages. Diff page numbers are separate from Before/
After page numbers; no unsupported mapping is inferred. This mode preserves what
the native diff actually typeset and cannot recover source content omitted by an
unsupported LaTeX macro in the native comparison itself.

The existing v0.3.0 Apple Silicon portable executable also exported the new
comparison package native PDF byte-for-byte unchanged. This verifies package
compatibility, not portable support for the new mode.

The new feature has not been tested on Windows, Intel Mac or Linux, and no new
frozen portable build was tested. Existing CI definitions now include the native
locator tests, but remote CI was not dispatched. Chinese report limitations
remain in [CHINESE_SUPPORT.md](CHINESE_SUPPORT.md).
