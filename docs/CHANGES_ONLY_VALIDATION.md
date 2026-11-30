# Changes-only digest validation

Verified 2026-11-30, Asia/Singapore, before the v0.3.0 release. The checks below
record the local feature validation; the release workflow separately gates
publication on source tests and three native portable builds. The digest is
available from v0.3.0 and is not included in v0.2.0.

## Behavior and entry points

The viewer's **Changes only** view groups inline text edits in document order,
with short context and source-page buttons that return to the full report.
Adjacent context windows merge. Complete detected old/new diagrams and tables
remain visible. Uncertain changes have an explicit reason and expandable source
pages; PDF exports move these complete pages to a linked appendix so they do not
interrupt the inline reading flow. AI `present` updates the same digest view.

```sh
python -m reportlens digest comparison.reportlens --output new-review-folder --context-words 30 --json
```

This produces PDF, offline HTML and JSON, plus both original PDFs and an embedded
full comparison when available. Existing output paths are refused; input packages
are unchanged. GUI PDF exports contain no live-viewer token or loopback links.
Sharing a whole CLI output folder shares both complete original reports.

## Executed checks

Final source command:

```sh
REPORTLENS_TEST_LATEX=1 .venv/bin/python -m unittest discover -s tests -v
```

**117 tests passed in 23.621 seconds; no skips** on this Apple Silicon Mac.
The 40 new digest tests cover core extraction/rendering (15), CLI (8), GUI/server
(9), and independent regressions (8). Existing PDF/Git/native LaTeX tests also ran.
Log: `output/digest-review/full-suite-final.log`.

Real browser checks passed: Changes only selection, AI refresh across mixed,
unchanged and compact comparisons, exact source-page return, fallback expansion,
complete chart/table rendering, literal HTML handling and a 390-pixel layout.
All final mixed PDF pages 1–13 and compact page 1 were individually inspected:
no overlap, clipping, missing complete visual content or heading-only appendix
sheets were observed. The independent review also checked exact legend pixels,
PDF internal destinations, HTML collapse behavior and shareable-export links.

| Synthetic fixture | Observed result |
| --- | --- |
| 30-page prose report; edits on pages 4 and 27 | One digest page, two groups; nearby edits merged; all three additions/deletions retained |
| 12-page mixed report; ten changed page pairs | Seven text groups, two complete visual groups, four explicit fallbacks; five reading pages plus eight full-source appendix pages |
| Same mixed report with context reduced from 30 to 8 words | Context words reduced from 377 to 113; four reading pages plus the same eight source pages |
| Insertions, deletions, scanned/image-only, layout-only and unchanged inputs | Source coverage/fallback or explicit no-change result tested |
| Unsupported Unicode in source labels | PDF uses visible Unicode escapes; HTML/JSON preserve original labels; unsupported body text retains source images |

Preview PDFs: `output/digest-review/compact/digest-30.pdf` and
`output/digest-review/digest-30.pdf`. Individual render paths, hashes, counts and
all-page visual results: `output/digest-review/final-review-results.json`.
All preview reports are invented public examples, not private report material.

## Limits and release boundary

This is a reflowed reading copy derived from the original PDFs, not a shortened
native LaTeX source diff. Extraction, page alignment and visual boundaries remain
heuristic. Pixel checks retain unexplained changes as complete-page fallbacks;
style/geometry changes within an already changed text band are not guaranteed to
be isolated. No OCR, semantic chart interpretation or multi-page table stitching
is supplied. Large rewrites/fallback appendices may still produce a long PDF.
The GUI digest has a 64 MB JSON limit. Use the full original views when needed.

The v0.3.0 release workflow runs the source matrix on Windows, Linux and both
Mac architectures, then builds and smoke-tests all three extracted portable
archives. Frozen checks cover the digest CLI outputs, authenticated GUI digest
API/PDF and continued AI updates. Consult the release's Actions run for its
actual platform results; the local checks above do not substitute for that run.
The historical v0.2.0 verification applies only to the prior release.

## Completed v0.3.0 release gate

[Release run 46401541297](https://github.com/J030104/Report-Lens/actions/runs/46401541297)
completed successfully for tag commit `e8b09b5a1eaa49193e5c12129c72a74bb962239a`.
All eight OS/Python combinations, Linux native LaTeX and three native portable
build/smoke jobs passed. The frozen checks include the new digest CLI, offline
outputs, GUI authorization and current/previous sessions across AI updates.
[Release v0.3.0](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)
was published on 30 November 2026 at 18:44:43 SGT. The v0.2.0 tag/assets remain
unchanged. Interactive OS security dialogs and Windows/Intel Chinese layout
checks are outside this verification scope.
