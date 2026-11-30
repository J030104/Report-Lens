# Portable packaging validation

## Local development build — 2026-11-30 16:22 SGT (UTC+08:00)

This records an observed **pre-commit working-tree build**, based on repository
HEAD `754aa46748f4c6ecfe4fea7bfbdf4f9381c1b42e` with uncommitted 0.2.0 changes.
It does not identify a released commit or establish that later working-tree
changes have been tested. `BUILD_INFO.json` in this development archive records
the base HEAD; it must not be interpreted as proof of a clean build of that HEAD.

Host: macOS 26.6.2 (25G83), Apple Silicon arm64, Python 3.13.14,
PyInstaller 6.22.3. The existing project environment was reused. The locally
created `dist/ReportLens-0.2.0-macos-arm64.tar.gz` was approximately 31 MB.
Its SHA-256 for this run was
`50c1711789a524c5ca47383b56b9d45563d4da8cecca3e5a88004aa7241180f8`.
A final rebuilt/released archive can have a different checksum.

Commands completed successfully:

```sh
.venv/bin/python packaging/build.py --platform macos-arm64
.venv/bin/python packaging/smoke.py dist/ReportLens-0.2.0-macos-arm64.tar.gz
```

The smoke script extracted the archive into a temporary path containing spaces
and invoked the extracted executable, rather than importing application code
from the checkout.

| Check | Observed result |
| --- | --- |
| CLI help and bundled Python/PDF libraries | Passed with Python environment variables removed and PATH set to an empty directory |
| Public PDF pair with `auto`, `merged`, and `pages` | Three comparisons produced usable packages and PDFs; changes were detected |
| Package PDF export with `auto`, `merged`, and `pages` | All nine combinations produced PDF files |
| AI `compare --json` | One JSON result contained absolute, existing artifact paths |
| Local viewer for generated PDF and existing native-LaTeX packages | HTML, CSS, JavaScript, manifest and rendered page image requests passed |
| Viewer downloads | Before/After/Diff PDFs and `.reportlens` package downloads passed |
| Local viewer authorization | Tokenless manifest access returned HTTP 403 |
| AI `present` into an existing `--session-file` viewer | Completed and advanced the displayed generation |
| Existing native-LaTeX package without Git/TeX/Perl on PATH | Opened successfully; default PDF export was byte-identical to its embedded PDF |
| Input preservation | Both demo input PDF hashes remained unchanged |
| Frozen executable calling installed Git | Two committed synthetic PDFs compared successfully; repeated comparison exercised cache reuse and the dirty source checkout stayed unchanged |
| Actual `Start-ReportLens.command` and no-argument executable | Requested a browser URL that served the public demo; an explicit harmless browser probe replaced the real browser |
| Archive contents | Executable launcher permission, Python/PDFium notices, third-party notices and build provenance were present |

The Git phase restores the host PATH because Git is deliberately external.
The launcher phase uses the host Python solely to implement the harmless browser
probe; this does not test an actual browser or Finder security approval. The
PDF/viewer phases above independently run with an empty PATH.

YAML syntax for all three workflows, Python syntax for the packaging scripts,
and whitespace checks also passed. No Windows or Intel Mac executable was run
locally. This record contains no claim that a remote CI run has succeeded.

## Gates configured for final publication

The release workflow requires a tag equal to the project version. It then runs
source tests on Linux, Windows Server 2022 and macOS 15 arm64/x64 with Python 3.11
and 3.13, plus native LaTeX integration and wrapper regressions on Linux. Three
native build jobs must each pass the extracted-archive smoke script before the
workflow publishes the Mac arm64, Mac x64 and Windows x64 archives and checksums.
These are configured gates, not results of an observed run in this entry.

The local smoke does not compile new native LaTeX differences from the frozen
executable, automate browser controls, test Gatekeeper/SmartScreen approval,
or prove every report/font/OS combination. macOS releases are ad-hoc signed,
not Apple Developer ID signed/notarized; Windows releases are unsigned.
Git, the report's TeX toolchain, latexdiff and Perl remain external dependencies
for the corresponding source workflows. A final frozen build must be rechecked
after code freeze, and remote job/release evidence must be recorded separately.

## Final local working-tree validation — 2026-11-30 16:28 SGT (UTC+08:00)

After the application/GUI/AI changes were frozen, the macOS arm64 archive was
rebuilt and the full extracted-archive smoke passed again. The build now records
`working_tree_dirty: true` in `BUILD_INFO.json`, alongside base HEAD
`754aa46748f4c6ecfe4fea7bfbdf4f9381c1b42e`. It is a local development artifact,
not a published clean-tag release.

Final local artifact: `dist/ReportLens-0.2.0-macos-arm64.tar.gz`, 32,698,223 bytes.
SHA-256: `04a05e497e2f9e7e2de20ecd5bd8b16be723ee6725c08e8e0a4c0efe01baece5`.
This supersedes the earlier local development archive checksum above.

Additional command completed successfully:

```sh
.venv/bin/python packaging/native_smoke.py dist/ReportLens-0.2.0-macos-arm64.tar.gz --report output/packaging-final-native.json
```

The executable extracted from this archive called the host's real Git,
`pdflatex`, `latexdiff` and Perl successfully. Three entirely synthetic fixtures
passed: the public garden report, a changed deferred landscape figure, and a
deleted deferred landscape figure. Each produced a three-page native diff.
Assertions checked expected complete captions/content, no unresolved markers,
landscape rotation for the deferred cases, unchanged dirty source files/Git
status, cache reuse without rewriting the package, and byte-identical default
PDF export. Each newly generated package also passed GUI resources/downloads,
local authorization and AI `present` checks with an empty PATH and Python
environment variables removed. Host `pdfplumber` inspected the resulting PDFs;
application comparisons themselves ran through the frozen executable.

The machine-readable native result is retained locally in ignored
`output/packaging-final-native.json`. No private report was used or bundled.
Windows and Intel Mac binary validation, remote CI and release publication
remain unperformed in this local record. Workflow definitions are available,
but no claim of a successful remote run is made. Whitespace checks passed after
these packaging changes.
