# ReportLens

![ReportLens — your AI writes, you see what changed](docs/reportlens-hero.png)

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

| Use | What you get | Extra requirements beyond ReportLens + a browser |
| --- | --- | --- |
| **AI edit → compare → review** | Compare built PDFs after meaningful edits and refresh the same viewer with `present`. JSON results give the AI output paths and change counts. | Two PDF files; your existing report build tool, if needed |
| **PDF ↔ PDF** | Compare any two PDFs, including uncommitted drafts and visually scanned pages. | None; no OCR is performed |
| **Git PDF revisions** | Compare two commits, branches or tags, or the latest two report-changing commits. | Git; PDFs committed in the report repository |
| **Git LaTeX revisions** | Build committed snapshots and produce a native diff using the report's class, fonts and page geometry. | Git, TeX, latexdiff and Perl; the report's TeX packages |
| **Watch local commits** | Generate comparisons and refresh the viewer as report commits appear; skip commits outside configured paths. | A configured Git repository; keep the GUI process running |
| **Review the changes** | Read inline diff PDF, plus Before/After/Diff; green additions and red removals; full original pages and whole diagrams/tables. | None when opening a prepared `.reportlens` file |
| **Find your place** | Changed/all/text/figures-and-tables/visual filters, text search, zoom, arrow-key navigation and revision selectors. | Git configuration only for revision selectors |
| **Choose a diff PDF** | `latex`: native source diff; `merged`: selectable reflowed reading copy; `pages`: original Before/After page images. `auto` picks LaTeX for `.tex` repositories, merged otherwise. | Native LaTeX creation needs its source/build tools; embedded native PDFs need none to view or export |
| **Share a review** | Self-contained `.reportlens` with both complete reports and the diff; PDF export for any PDF reader. | Recipients use ReportLens for the interactive package, any PDF reader for the PDF |
| **Keep sources intact** | Read-only Git snapshots, cached builds, and local-only processing. No checkout, stage, commit, push or report edits. | Build only source repositories and commands you trust |

## Get ReportLens

Download and extract the archive for your computer from [v0.2.0 Releases](https://github.com/J030104/Report-Lens/releases/tag/v0.2.0):

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.2.0/ReportLens-0.2.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.2.0/ReportLens-0.2.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.2.0/ReportLens-0.2.0-windows-x64.zip)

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

Use the [AI workflow guide](docs/AI_WORKFLOW.md) for configuration, error handling,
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
[full configuration and build instructions](docs/AI_WORKFLOW.md#configure-a-git-report).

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
[limits, privacy and dependencies](docs/AI_WORKFLOW.md#limits-and-trust),
[package format](docs/FORMAT.md), and [verification evidence](docs/VERIFICATION.md).

## Development

```sh
python -m unittest discover -s tests -v
python examples/make_demo.py
# With TeX, latexdiff and Perl installed:
python examples/make_latex_demo.py
```

Set `REPORTLENS_TEST_LATEX=1` to include the native LaTeX integration test.
Platform results and release checks belong in the
[verification record](docs/VERIFICATION.md); CI configuration alone is not proof
that a platform passed. Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

Built with [pdfplumber](https://github.com/jsvine/pdfplumber),
[pypdfium2](https://github.com/pypdfium2-team/pypdfium2),
[Pillow](https://python-pillow.github.io/), and
[ReportLab](https://www.reportlab.com/opensource/).
ReportLens is [MIT licensed](LICENSE); bundled dependencies retain their own licenses.
