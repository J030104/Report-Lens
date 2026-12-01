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

Three real outputs from two revisions of the fictional **Edge Sensor Recorder** report. All data is synthetic. Select a preview to get the complete example.

| Full diff PDF | Original excerpts PDF | Interactive HTML |
| --- | --- | --- |
| <a href="examples/mock-technical-report/output-preview/full-diff.pdf"><img src="examples/mock-technical-report/output-preview/full-diff.jpg" width="188" alt="Full PDF with red deletions, green additions and surrounding text"></a> | <a href="examples/mock-technical-report/output-preview/focused.pdf"><img src="examples/mock-technical-report/output-preview/focused.jpg" width="188" alt="Focused PDF with the original chart, formula and typography"></a> | <a href="examples/mock-technical-report/output-preview/offline-preview.zip"><img src="examples/mock-technical-report/output-preview/interactive.jpg" width="188" alt="Offline HTML with an expanded formula page and a source-page link"></a> |
| **Ask your AI**<br>“Show me the full inline diff so I can read each change in context.” | **Ask your AI**<br>“Collect the changed regions with a little context. Keep the original fonts, formulas and figures.” | **Ask your AI**<br>“Give me an offline HTML review where I can expand retained pages and jump to the full PDF.” |
| **You get**<br>A complete diff PDF in report order. In a native LaTeX diff, red deletions and green additions appear directly in the report. | **You get**<br>A PDF that puts changed regions and source-page references together, so you can scan the edits and return to a complete page. | **You get**<br>An offline browser review with expandable complete pages and links back to the source PDFs. Readers can open it without ReportLens. |
| [Open the full diff PDF](examples/mock-technical-report/output-preview/full-diff.pdf) | [Open the original excerpts PDF](examples/mock-technical-report/output-preview/focused.pdf) | [Download the complete offline example](examples/mock-technical-report/output-preview/offline-preview.zip) · [HTML file](examples/mock-technical-report/output-preview/focused.html) |

**v0.4.0 candidate preview.** The original excerpts PDF and this interactive HTML are outside the v0.3.0 downloads. The example keeps 7 cropped regions and 5 complete pages to preserve formulas and changes that could not be located precisely. HTML shows images of the original regions. Extract the ZIP, open `focused.html`, and keep the source PDFs beside it for working page links.

Start from two PDFs or report versions in Git. Your AI can keep the same viewer
updated as you write; a running viewer can also watch new local report commits.
ReportLens uses read-only snapshots and leaves the report checkout untouched.
Digest extraction is heuristic: tables may be split into regions. Check the original pages or full diff for complete tables; a digest is not guaranteed to have fewer total pages.

## Get started

**The v0.4.0 candidate adds a no-command PDF workflow:** open ReportLens, choose
**Compare PDFs**, select the **Before PDF** and **After PDF**, then choose **Compare**. Use
**Try an example** to explore a fictional report first. The candidate includes
**Original excerpts** and a Mac `ReportLens.app`; these changes are not in the
stable v0.3.0 downloads below. [Candidate setup and source installation](docs/USAGE.md#get-reportlens).

With Python 3.11+ installed, candidate source users can double-click
`Start-ReportLens.command` (Mac) or `Start-ReportLens.cmd` (Windows); first launch
installs the dependencies with internet access, then later launches reuse them offline.

Download the stable **v0.3.0** build for your computer:

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-windows-x64.zip)

1. Extract the whole folder and keep its contents together.
2. Open `Start-ReportLens.command` on Mac or `Start-ReportLens.cmd` on Windows to
   try the fictional garden-report demo. Keep the terminal window running.
3. Choose **Open comparison** to load a `.reportlens` file from your assistant or
   a collaborator.

The downloads include Python and PDF libraries. You need a browser to view
packages. In v0.3.0, comparing your own PDFs uses the CLI/AI workflow in the
[usage guide](docs/USAGE.md); the two-PDF picker is in the v0.4.0 candidate.
Git/LaTeX workflows need extra tools. The builds are
unsigned and not notarized on Mac, so your OS may require first-launch approval.
Choose **Changes only** for a focused review, or **Read inline diff** for the full
report.

[Detailed setup, features and sharing](docs/USAGE.md) ·
[v0.3.0 release notes](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)

**For AI assistants:** [commands and the continuous review workflow](docs/AI_WORKFLOW.md).

Sharing a `.reportlens` package or complete output folder shares both complete
reports, including unchanged pages. PDF cropping is not redaction. [Usage and limitations](docs/USAGE.md#what-to-expect) ·
[Verification](docs/VERIFICATION.md) · [MIT license](LICENSE).

## Chinese reports

Chinese report support is incomplete. Unspaced text can be treated as whole-line
edits, Chinese body text in reflowed PDFs may become images, and Chinese filenames
can appear as boxes in merged PDF labels. Use ASCII filenames such as
`before.pdf` and `after.pdf` as a temporary workaround for those labels.
[Chinese report checks and limits](docs/CHINESE_SUPPORT.md).
