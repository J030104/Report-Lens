# ReportLens usage guide

[Home](../README.en.md) · [English](USAGE.md) | [繁體中文](USAGE.zh-TW.md)

Detailed setup, features and command examples follow. For a source installation,
run commands from the Report-Lens checkout root. AI automation details are in the
[AI workflow guide](AI_WORKFLOW.md).

![ReportLens — your AI writes, you see what changed](reportlens-hero.png)

**See what changed in your report while you work with AI.**

Code review makes inline edits easy to inspect. A typical report build produces
a new PDF without a readable record of its changes, leaving you to work out what
was edited. ReportLens brings inline text changes and complete before/after
diagrams and tables into a readable comparison, so you can review the AI's work
as the report evolves.

Your coding assistant creates comparisons; you review **Before · After · Diff**
in a local browser. Select **Read inline diff** to read the prepared PDF with
red deletions and green additions together in one report. Before/After/Diff
keeps the original pages available. See complete diagrams and tables, then
share a comparison package or a PDF. ReportLens provides the tools for your AI
assistant to call; it does not include or contact an AI model.

## Choose how to review

Start with the question you need to answer. The **changes-only digest** is
available in **v0.3.0 and later**, alongside the full-report workflows below.

| When you want to… | Use this | Input / requirements |
| --- | --- | --- |
| **“AI edited my report. What changed?”** | Read the full inline diff: red deletions and green additions together in one report. Keep Before/After/Diff available for original page context. | Two PDFs, Git report revisions, or a prepared `.reportlens` package |
| **“This report is long. Show me only this revision.”** | Use the [changes-only digest](#changes-only-digest): changed passages with a little surrounding text, plus changed visuals. | ReportLens v0.3.0+; an existing comparison |
| **“Did the diagram or table change correctly?”** | Inspect complete old/new diagrams and tables, with original pages available when you need more context. | A comparison; visual detection is heuristic |
| **“Send this review to my teacher or colleague.”** | Export a PDF they can open in any PDF reader. Share a `.reportlens` package when they want the interactive viewer too. | Recipients need ReportLens only for the package |
| **Compare two saved drafts** | Compare PDF ↔ PDF, including drafts that have not been committed and scanned pages. | Two finished PDFs; no Git or TeX required; no OCR |
| **Compare versions already in Git** | Choose two commits, branches or tags, or the latest two report-changing commits. Native LaTeX diff keeps the report's class and typography. | Git; committed PDFs, or LaTeX source with TeX, latexdiff, Perl and its packages |
| **Keep reviewing while AI writes** | AI compares after meaningful edits and uses `present` to update the same browser. JSON output supplies artifact paths and change counts. | Two built PDFs and a running viewer; the report's build tool if needed |
| **Follow new report commits** | Watch the configured local Git ref; generate comparisons automatically and skip commits outside the report paths. | Keep the GUI process running; uncommitted edits are not watched |
| **Find a particular change** | Filter changed/all/text/figures-and-tables/visual pages, search text, zoom and navigate with arrow keys. | A comparison; revision selectors additionally need Git configuration |
| **Choose how the full PDF reads** | `latex` keeps source styling; `merged` reflows selectable text; `pages` preserves original Before/After page images. `auto` chooses LaTeX for `.tex`, merged otherwise. | Native LaTeX creation needs source/build tools; an embedded native PDF needs none to view/export |
| **Continue on another computer** | Open the self-contained `.reportlens` package with both complete reports and the prepared diff. | ReportLens + a browser; no source repository or TeX |
| **Leave the report untouched** | Use read-only Git snapshots, cached builds and local-only processing. ReportLens never checks out, stages, commits, pushes or edits your report. | Build only source repositories and commands you trust |

## Get ReportLens

Download and extract the stable archive for your computer from
[v0.3.0 Releases](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0).
These portable downloads include the changes-only viewer and `digest` CLI:

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-windows-x64.zip)

Keep the extracted folder together. Open `Start-ReportLens.command` on macOS or
`Start-ReportLens.cmd` on Windows to try the invented garden-report demo.
The archives include Python and PDF libraries: **no Python, Git or TeX installation
is needed to open packages, compare PDFs, or export prepared comparisons.**
A browser is still required. The builds are unsigned and the Mac builds are not
notarized; your OS may require explicit approval. See the included
`GETTING_STARTED.txt` and release notes for platform verification and launch details.

For AI/terminal use, run `./reportlens` on macOS or `.\reportlens.exe` on Windows
from that folder. Examples below use `reportlens` as shorthand for that executable
or the installed Python command.

For a Python installation on macOS, Windows or Linux, use **Python 3.11+**:

```sh
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
python -m venv .venv
```

Activate with `source .venv/bin/activate` (macOS/Linux) or
`.venv\Scripts\Activate.ps1` (PowerShell), then:

```sh
python -m pip install -e .
reportlens gui examples/public-demo/latex-review.reportlens
```

## Give this workflow to your AI assistant

Use the [AI workflow guide](AI_WORKFLOW.md) for configuration, error handling,
layout selection and limitations. The shortest writing loop is:

1. Preserve a baseline PDF before editing. Build the revised PDF with the report's
   existing build command after each meaningful group of changes.
2. Start the viewer once in a managed background process or a separate terminal:

   ```sh
   reportlens gui --session-file local.reportlens-session.json --output .reportlens/viewer
   ```

3. Compare the baseline and revised PDFs, then present the returned `package` path
   in that viewer:

   ```sh
   reportlens compare --before-pdf snapshots/before.pdf --after-pdf build/report.pdf --output review --json
   reportlens present review/pdf-comparison.reportlens --session local.reportlens-session.json
   ```

The comparison browser updates in place; select **Read inline diff** for the
current prepared PDF in a separate tab. An already-open PDF tab stays on that
version, so select the link again after an update. With the `pages` layout, the
link reads **Read comparison PDF** because that layout uses consecutive pages.
`compare --json` returns `summary`, `package`, `pdf`
and `manifest`; `present` waits until the viewer loads the package and returns
JSON. Keep the GUI process running. Keep the session file private: it contains the
local viewer's access URL. Do not share it with the report.

Keep the same baseline to review the whole writing session, or preserve the
accepted revision as the next baseline. **Git mode compares committed content;
uncommitted work belongs in the explicit PDF workflow above.**

### Changes-only digest

For a long report, read just the changed passages with a little surrounding text,
plus complete old/new visual regions. This is a **reflowed reading copy derived
from the original PDFs**. The full inline report, including its native LaTeX PDF
when present, remains available separately.

Available in **ReportLens v0.3.0 and later**, in both portable and Python
installations. In the viewer, select **Changes only**, then **Export changes PDF**
to share it. To generate an offline digest from an existing comparison:

```sh
reportlens digest review/pdf-comparison.reportlens --output review/revision-1-digest --context-words 30 --json
```

Choose a new output directory for every digest. The command writes `digest.pdf`,
`digest.html` and `digest.json`, plus copies of both original PDFs and the full
comparison PDF when available. Share `digest.pdf` for ordinary reading; share
the folder to keep links to the complete reports working. **The folder contains
both complete original reports.**

The default keeps up to 30 unchanged words on each side of an edit. The context
limit does not shorten changed text; nearby excerpts merge. Read the text edits
and complete visual comparisons first. Uncertain visual changes show a short
explanation; expand their complete source pages in the viewer/HTML, or follow the
PDF's link to its source-page appendix. Large rewrites and the appendix can still
make the total PDF long. The digest is not an AI-written summary, semantic chart
analysis, or OCR. See the
[digest workflow and limits](AI_WORKFLOW.md#changes-only-digest).

### Connect a Git report

Create `local.reportlens.json` with the report checkout and its main source:

```json
{
  "repository": "/path/to/my-report",
  "source": "report.tex",
  "tracked_paths": ["*.tex", "*.bib", "*.sty", "*.cls", "*.png", "*.jpg", "*.jpeg", "*.pdf", "*.svg", "*.eps"],
  "output_directory": ".reportlens"
}
```

For a committed PDF, use `"source": "report.pdf"` and
`"tracked_paths": ["report.pdf"]`. The output directory is relative to the config
file. Include all report dependencies in the path filters.

```sh
# Keep the viewer open; watch report commits on the local HEAD by default.
reportlens gui --config local.reportlens.json

# Generate the latest pair once, or choose explicit revisions.
reportlens compare --config local.reportlens.json --json
reportlens compare --config local.reportlens.json --before v1 --after v2 --json
```

Monitoring polls every 15 seconds by default and works only while the process
runs. It does not watch unsaved/uncommitted edits, fetch GitHub, or install a
background service. `--no-watch` disables monitoring. See the
[full configuration and build instructions](AI_WORKFLOW.md#configure-a-git-report).

### Share or export

```sh
reportlens gui review/pdf-comparison.reportlens
reportlens export review/pdf-comparison.reportlens --output review.pdf
reportlens export review/pdf-comparison.reportlens --output original-pages.pdf --pdf-layout pages
```

Send the `.reportlens` for interactive review or the `.pdf` for ordinary reading.
Opening a package needs neither its original source repository nor TeX. A native
LaTeX PDF already embedded in a package is preserved by default export.
**A package shares both complete reports, including unchanged pages.**

## What to expect

Comparison is heuristic. Check original pages when a document has large rewrites,
columns, formulas, unusual reading order or complex figures. Scans compare visually
without OCR. `merged` changes source typography; use the viewer or `pages` for
original layout. Native LaTeX keeps the report's styling but review annotations can
change pagination, and some macros/packages need adaptation. Build failures report
an error rather than silently switching layouts.

Processing stays on your computer; the viewer listens only on `127.0.0.1` with a
per-launch access token. It is not an internet-hosted service. Source build commands
run with your user permissions and are not OS-sandboxed. See
[limits, privacy and dependencies](AI_WORKFLOW.md#limits-and-trust),
[package format](FORMAT.md), and [verification evidence](VERIFICATION.md).

## Development

```sh
python -m unittest discover -s tests -v
python examples/make_demo.py
# With TeX, latexdiff and Perl installed:
python examples/make_latex_demo.py
```

Set `REPORTLENS_TEST_LATEX=1` to include the native LaTeX integration test.
Platform results and release checks belong in the
[verification record](VERIFICATION.md); CI configuration alone is not proof
that a platform passed. Contributions: [CONTRIBUTING.md](../CONTRIBUTING.md).

Built with [pdfplumber](https://github.com/jsvine/pdfplumber),
[pypdfium2](https://github.com/pypdfium2-team/pypdfium2),
[Pillow](https://python-pillow.github.io/), and
[ReportLab](https://www.reportlab.com/opensource/).
ReportLens is [MIT licensed](../LICENSE); bundled dependencies retain their own licenses.

## Chinese reports

Chinese report support is incomplete. Unspaced text can be treated as whole-line
edits, Chinese body text in reflowed PDFs may become images, and Chinese filenames
can appear as boxes in merged PDF labels. Use ASCII filenames such as
`before.pdf` and `after.pdf` as a temporary workaround for those labels.
[Chinese report checks and limits](CHINESE_SUPPORT.md).
