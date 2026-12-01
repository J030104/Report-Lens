# ReportLens v0.4.0 candidate

Compare two PDFs directly in the local browser. A new start screen asks for
Before and After PDFs, with an optional example. PDF comparison no longer needs
an AI assistant or terminal command after launching the portable application.

## Changes

- **Compare PDFs in the viewer.** Choose two PDF files, compare them, review the
  originals and prepared difference, and export a PDF or `.reportlens` package.
  Damaged and encrypted inputs have actionable errors; retry in the same viewer.
- **Original excerpts.** Collect actual changed regions from original PDFs or an
  embedded native LaTeX diff, preserving their appearance. Uncertain locations
  retain complete pages. Export this view as PDF, offline HTML and JSON with the
  `focus` command. The existing reflowed digest remains available.
- **Mac application.** Open `ReportLens.app` from Finder, return to its browser
  through the app menu, and quit the app to stop its local server. The app contains
  its runtime and example and can be moved to Applications by itself. The CLI and
  terminal launcher remain available.
- **Source checkout launchers.** Mac and Windows launchers create a local virtual
  environment and install dependencies on first use, without requiring activation.
  This path requires Python 3.11+ and internet during first setup. Portable
  downloads include Python and do not require it installed separately.

## Intended downloads

- `ReportLens-0.4.0-macos-arm64.tar.gz`: Apple silicon Mac; open `ReportLens.app`.
- `ReportLens-0.4.0-macos-x64.tar.gz`: Intel Mac; open `ReportLens.app`.
- `ReportLens-0.4.0-windows-x64.zip`: 64-bit Windows; extract all files and open
  `Start-ReportLens.cmd`.
- `SHA256SUMS.txt`: checksums for the portable archives.

This file describes a candidate. Publication and final verification are pending;
no v0.4.0 release result is claimed here. The existing v0.3.0 release is unchanged.
Mac bundles are ad-hoc signed, not Developer ID signed or notarized; Windows
executables are unsigned. OS approval or managed-device restrictions may apply.
Do not disable system security protections to run the application.

## Requirements and limits

Viewing packages, comparing PDFs and exporting their results needs only the app
and a browser. Git comparisons require Git. Creating native LaTeX differences also
requires the report's TeX toolchain, packages/fonts, latexdiff and Perl; these are
not bundled. Source build commands run with your permissions; trust the source.

Text extraction, page alignment and visual grouping are heuristic. There is no
OCR or semantic chart analysis. Chinese change detection remains incomplete.
Original excerpts preserves source appearance but may retain full-page fallbacks;
shorter output is not guaranteed. HTML previews contain images rather than
selectable report text. PDF crops are not redaction. Packages and full output
folders disclose both complete reports, including unchanged pages.

The release pipeline requires source tests and extracted-binary smoke checks for
all three portable targets before publication. Those checks exercise the start
screen, optional demo, two-PDF upload/comparison/export, original excerpts, legacy
digest, existing packages and CLI workflows. They do not establish interactive
Gatekeeper/SmartScreen approval, every browser or every report/font combination.
Final validation notes must state which platforms were actually exercised.
