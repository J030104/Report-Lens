Code review makes inline edits easy to inspect. A typical report build produces a new PDF without a readable record of its changes, making it harder to check what was actually edited. ReportLens brings inline text changes and complete before/after diagrams and tables into a readable comparison, so a person can follow the AI's work as the report evolves.

ReportLens lets an AI compare report revisions while a person reviews Before / After / Diff in a local browser. Use its CLI from an AI writing workflow, or open a shared `.reportlens` package. Choose **Read inline diff** for a complete
report with red removals and green additions together; Before/After stays available.

- **macos-arm64.tar.gz:** Apple Silicon Mac; extract and open `Start-ReportLens.command`.
- **macos-x64.tar.gz:** Intel Mac; extract and open `Start-ReportLens.command`.
- **windows-x64.zip:** 64-bit Windows; extract all files and open `Start-ReportLens.cmd`.
- **SHA256SUMS.txt:** SHA-256 checksums for the three portable archives.

The archives include Python, PDF libraries, a synthetic public demo and third-party license notices. Keep the extracted folder together. The `reportlens` / `reportlens.exe` executable is also the AI/terminal CLI; run it with `--help`. Viewing packages, PDF/PDF comparison and PDF export require no Python installation or TeX. A browser is required. Git comparisons/monitoring need an installed Git; generating native LaTeX differences also needs the report's TeX tools, `latexdiff` and Perl.

These builds are not publisher-signed or Apple-notarized. macOS Gatekeeper or Windows SmartScreen may require user approval. Follow the operating system's per-app approval flow only for a verified download; do not disable system-wide protection. Managed devices may require a source installation instead.

Publication is gated by source regression tests on Windows, Linux and both Mac architectures, the Linux native-LaTeX integration test, and extracted-binary smoke tests on macOS 15 arm64/x64 and Windows Server 2022 x64. Portable smoke tests cover PDF comparisons, export layouts, package viewing/downloads, local HTTP authorization, Git/PDF snapshots and caching with untouched inputs. They do not exercise interactive Gatekeeper/SmartScreen dialogs or promise compatibility with every report/OS. Scanned PDFs have no OCR; visual/layout detection and merged export use heuristics. Review original pages for exact layout.

See [README and the AI workflow](https://github.com/J030104/Report-Lens#readme) for commands, configuration and current limitations. The GitHub-generated source archives are separate from the three portable application downloads.
