# ReportLens

[English](README.md) | [繁體中文](README.zh-TW.md)

**See what changed in your report while you work with AI.**

Code review makes inline edits easy to inspect. A typical report build produces
a new PDF without a readable record of its changes, leaving you to work out what
was edited. ReportLens brings inline text changes and complete before/after
diagrams and tables into a readable comparison, so you can review the AI's work
as the report evolves.

Your AI assistant prepares the comparison. You read the changes, check the original
pages when needed, and share a PDF with someone else. Everything runs locally;
ReportLens does not include or contact an AI model.

![Real ReportLens changes-only preview with inline additions and deletions](docs/changes-only-preview.png)

**Changes only is available in v0.3.0 — shown here with a fictional report.**
[Open the actual preview PDF](docs/changes-only-preview.pdf).

## What would you like to see?

| Your question | How ReportLens helps |
| --- | --- |
| **“AI edited my report. What changed?”** | Read the full inline diff, with red deletions and green additions together in one report. Before/After/Diff keeps the original pages available. |
| **“This report is long. Show me only this revision.”** | **Changes only** shows changed passages with a little context. Complete source-page fallbacks expand on demand or live in the PDF appendix, so you can read the edits first. |
| **“Did the diagram or table change correctly?”** | Inspect complete old/new visuals, then return to the original page for more context. |
| **“Send this review to my teacher or colleague.”** | Export a PDF for any PDF reader, or share a `.reportlens` package for interactive review. |

Start from two PDFs or report versions in Git. Your AI can keep the same viewer
updated as you write; a running viewer can also watch new local report commits.
ReportLens uses read-only snapshots and leaves the report checkout untouched.
Comparison is heuristic, and a digest is not guaranteed to have fewer total pages.

## Get started

Download the stable **v0.3.0** build for your computer:

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-windows-x64.zip)

1. Extract the whole folder and keep its contents together.
2. Open `Start-ReportLens.command` on Mac or `Start-ReportLens.cmd` on Windows to
   try the fictional garden-report demo. Keep the terminal window running.
3. Choose **Open comparison** to load a `.reportlens` file from your assistant or
   a collaborator.

The downloads include Python and PDF libraries. A browser is all you need to view
packages or compare PDFs; Git/LaTeX workflows need extra tools. The builds are
unsigned and not notarized on Mac, so your OS may require first-launch approval.
Choose **Changes only** for a focused review, or **Read inline diff** for the full
report.

[Detailed setup, features and sharing](docs/USAGE.md) ·
[v0.3.0 release notes](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)

**For AI assistants:** [commands and the continuous review workflow](docs/AI_WORKFLOW.md).

Sharing a `.reportlens` package shares both complete reports, including unchanged
pages. [Usage and limitations](docs/USAGE.md#what-to-expect) ·
[Verification](docs/VERIFICATION.md) · [MIT license](LICENSE).

## Chinese reports

Chinese report support is incomplete. Unspaced text can be treated as whole-line
edits, Chinese body text in reflowed PDFs may become images, and Chinese filenames
can appear as boxes in merged PDF labels. Use ASCII filenames such as
`before.pdf` and `after.pdf` as a temporary workaround for those labels.
[Chinese report checks and limits](docs/CHINESE_SUPPORT.md).
