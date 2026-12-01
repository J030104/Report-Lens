# ReportLens

[繁體中文](README.md) | [English](README.en.md)

![ReportLens: AI writes, you see what changed](docs/reportlens-hero.png)

**See what changed in your report while you work with AI.**

Code review makes inline edits easy to inspect. A typical report build produces
a new PDF without a readable record of its changes, leaving you to work out what
was edited. ReportLens brings inline text changes and complete before/after
diagrams and tables into a readable comparison, so you can review the AI's work
as the report evolves.

Your AI assistant prepares the comparison. You read the changes, check the original
pages when needed, and share a PDF with someone else. Everything runs locally;
ReportLens does not include or contact an AI model.

## Tell your writing AI what you need

One fictional **Edge Sensor Recorder** report, two revisions, four real outputs
from ReportLens v0.3.0. All data is synthetic. The illustration above
shows the workflow; the previews below are actual PDF renders and an HTML browser capture.

| Review the whole report | Skip to this revision |
| --- | --- |
| **“After updating the buffer and test results, show me the full inline diff.”** | **“Collect only this revision's changes, with a little context.”** |
| [![Actual full inline diff](examples/mock-technical-report/previews/full.png)](examples/mock-technical-report/artifacts/full-inline-diff.pdf) | [![Actual changes-only digest](examples/mock-technical-report/previews/digest.png)](examples/mock-technical-report/digest/digest.pdf) |
| AI compares the committed LaTeX versions and returns a report with red deletions and green additions. [View full PDF](examples/mock-technical-report/artifacts/full-inline-diff.pdf). | AI returns focused excerpts and source-page references. [View full digest PDF](examples/mock-technical-report/digest/digest.pdf). |
| **Check diagrams and tables** | **Share the review** |
| **“Show me exactly what changed in the latency chart, workflow and results table.”** | **“Prepare files I can give my supervisor to review.”** |
| [![Complete old and new latency charts](examples/mock-technical-report/previews/visuals.png)](examples/mock-technical-report/artifacts/visual-review.pdf) | [![Actual offline HTML digest in a browser](examples/mock-technical-report/previews/share.png)](examples/mock-technical-report/digest/digest.html) |
| AI returns complete old/new visuals with original-page links. [View all three comparisons](examples/mock-technical-report/artifacts/visual-review.pdf). | AI hands back a [normal PDF](examples/mock-technical-report/artifacts/full-inline-diff.pdf) and optional [interactive package](examples/mock-technical-report/artifacts/comparison.reportlens). An [offline HTML digest](examples/mock-technical-report/digest/digest.html) is also available; only the package needs ReportLens. |

**Try all four cases:** [download the complete offline demo](examples/mock-technical-report/mock-technical-report.zip),
extract it and open `index.html` for a compact four-tab walkthrough. Read the offline HTML digest in a browser; share the whole output folder or ZIP to preserve links back to the complete PDFs.
[Before PDF](examples/mock-technical-report/artifacts/before.pdf) · [After PDF](examples/mock-technical-report/artifacts/after.pdf) ·
[Source, exact workflow and results](examples/mock-technical-report/README.md).
The assistant needs access to your files and tools; ReportLens itself does not write or judge the report.

Start from two PDFs or report versions in Git. Your AI can keep the same viewer
updated as you write; a running viewer can also watch new local report commits.
ReportLens uses read-only snapshots and leaves the report checkout untouched.
Digest extraction is heuristic: tables may be split into regions. Check the original pages or full diff for complete tables; a digest is not guaranteed to have fewer total pages.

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
