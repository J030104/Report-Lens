# Release validation — 2026-11-30

This record separates tests run for this release from earlier verification notes.
It is a bounded verification of the listed cases, not a guarantee that arbitrary
PDF layouts, LaTeX macros or operating-system configurations will work.

## Local source checks

The local test host was macOS 26.6.2 on Apple silicon, Python 3.13.14,
TeX Live 2025 (pdfTeX 1.40.27), latexdiff 1.3.4 and Perl 5.40.2.

```sh
REPORTLENS_TEST_LATEX=1 .venv/bin/python -m unittest discover -s tests -v
git diff --check
```

The full suite passed with native LaTeX integration enabled. It includes the
core cases below plus CLI/AI session tests. Native tests are explicitly skipped
unless `REPORTLENS_TEST_LATEX=1` is set; a run with those skips does not validate
source compilation. GUI API tests need permission to bind a loopback socket.

| Feature | Concrete evidence in this release |
| --- | --- |
| PDF/PDF comparison | Identical files, replacements, inserted/deleted pages, document-wide reflow, visual-only changes and original PDF byte preservation. |
| Complete visuals | Whole-page figure/table context; merged exports retain complete changed diagrams, disconnected panels and multiline captions, with conservative full-page table fallback. |
| Git input and history | Real temporary Git repositories verify tracked-PDF commits, reversed revisions, notes-only filtering, dirty-worktree preservation, exact committed bytes under `autocrlf`, cached builds and revision option rejection. |
| Watch new local commits | Deterministic monitor-loop test verifies oldest-first catch-up across two unseen report-changing commits. This is local polling while the GUI runs, not a hosted watcher or Git fetch. |
| Cache and outputs | Tests verify build-configuration changes do not reuse an incompatible comparison package and a cached comparison restores a missing companion PDF. |
| Portable packages | Round-trip originals and metadata; corruption, traversal and invalid page references rejected before extraction. A legacy package opens in a local copy without changing its source bytes. |
| Search | New packages retain complete extracted page text. Legacy packages reconstruct search text from their included PDFs in the local copy; regression searches beyond the 100-character page title. No OCR is added. |
| Export layouts | Original-page export, merged selectable prose, insert/delete/reflow, unchanged text once, and export from an existing package. Native export is reused byte-for-byte without TeX when the package contains it. |
| Native LaTeX | Real three-pass compilation verifies prose edits, whole tables, changed image bytes, fonts, numbering, links, cross-references, cache reuse and dirty-source preservation. |
| Deferred/landscape figures | Separate synthetic regressions compile changed and entirely removed deferred landscape figures; both versions, original rotation, captions and current figure numbering are checked. |
| Local HTTP boundary | Loopback host, capability token, Origin checks and old-session asset isolation. Browser interaction checks are recorded separately from these API tests. |
| Frozen external tools | Unit tests verify child environment cleanup and Windows DLL-path restoration immediately after launch, including failure. Native Windows/macOS packaged runs must be checked separately; these mocks are not platform execution evidence. |
| Missing tools/build diagnostics | Missing Git/build commands produce installation/PATH guidance. Failed tools retain stdout fatal errors alongside stderr warnings. |

## Native export failure investigation

A previously failing private report comparison was reproduced without editing
its repository. A changed figure lived inside `afterpage` and `landscape`.
latexdiff commented the removed wrapper and placeholder; restoring the multiline
figure left its beginning commented but its caption active, causing
`caption outside float`.

A small invented document reproduced the same error before the fix. ReportLens
now tells latexdiff that `afterpage` contains text, preserves removed landscape
delimiters, and refuses unsafe commented visual placeholders rather than
expanding a partial float. The native engine cache version was increased.

The original comparison then compiled in three passes to 117 pages. Extracted
text contained no unresolved-reference markers or visual placeholders; the final
pass had no undefined-reference, rerun-cross-reference or fatal-error marker.
Complete old/new object labels and rotated pages were present. This was a build
and structural check, not a page-by-page editorial review. Private source,
configuration, report images, logs and PDFs are not published here; only the
synthetic regression is in the repository.

## Remaining boundaries

- Source compilation requires trusted Git/LaTeX sources and locally installed
  build tools. A temporary directory is not an operating-system sandbox.
- Native LaTeX parsing supports ordinary literal includes and common complete
  visual environments. Dynamic/custom wrappers can still require adaptation or
  an explicit `pages`/`merged` export. Failures are reported, never silently
  changed to a different layout.
- PDF page alignment and visual-region detection are heuristic. Complex columns,
  formulas, scans and major reordering need comparison with the original pages.
- Frozen Windows DLL behavior has local unit coverage; actual Windows execution,
  macOS Intel execution, package builds and release-asset smoke results must come
  from their platform CI jobs and release checks. Historical CI success does not
  establish the status of the current release.
- Packaged application signing/notarization and first-launch security prompts
  are independent of source tests and are described in the release instructions.
