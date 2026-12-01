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

In the v0.4.0 candidate, choose two PDFs in the browser yourself or let your coding
assistant create comparisons. You review the results in the same local browser.
Use the complete diff for report context or original excerpts to focus on changes
without re-typesetting their contents. Before/After/Diff remain available for
original-page checks. ReportLens does not include or contact an AI model.

## Choose how to review

| Reading mode | What you receive | Availability / input |
| --- | --- | --- |
| **Full diff** — “Show the whole report's changes.” | A complete comparison PDF. Native LaTeX retains report styling and inline markup; PDF-only `merged` reflows text, while `pages` retains complete source images. | Stable v0.3.0; two PDFs, Git revisions or a `.reportlens` package |
| **Original excerpts** — “Collect edits with context, keeping their appearance.” | Actual regions from the native diff, or separate original Before/After regions for PDF-only input. Uncertain boundaries retain complete pages. | [v0.4.0 candidate](#original-excerpts); not in the v0.3.0 downloads |

Diagrams, tables and formulas are content in these reading modes. PDF, offline
HTML and `.reportlens` are output/share choices, not different comparison engines.
The v0.3.0 **Changes only** digest remains as **Reflowed text (legacy)** locally;
its extracted text is re-typeset and does not preserve original fonts or layout.

| Workflow | Requirements and behavior |
| --- | --- |
| Compare saved drafts | Two finished PDFs; no Git or TeX, including uncommitted drafts. Scans have no OCR. |
| Compare committed versions | Git and committed PDFs, or LaTeX source with its compiler/packages. Native inline diff also needs latexdiff and Perl. |
| Keep reviewing while AI writes | A running viewer; AI compares meaningful checkpoints and uses `present` to refresh it. |
| Watch report commits | A configured local Git ref and running GUI. It does not watch uncommitted edits or fetch GitHub. |
| Find a change | Original-page views offer filters, search, zoom and arrow-key navigation. Revision selectors require Git configuration. |
| Continue on another computer | Open `.reportlens` with ReportLens and a browser; source repository and TeX are unnecessary for existing packages. |
| Keep the report untouched | Read-only Git snapshots and cached builds. ReportLens does not stage, commit, push or edit the report checkout. |

## Get ReportLens

Download and extract the stable archive for your computer from
[v0.3.0 Releases](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0).
These portable downloads include the reflowed **Changes only** viewer and `digest`
CLI. They do **not** include the unpublished **Original excerpts** / `focus` mode:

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

### v0.4.0 candidate

The candidate adds **Compare PDFs**, **Try an example**, **Original excerpts**, and a
Mac `ReportLens.app`. It is being prepared locally; the v0.3.0 download links above
remain the published stable release until a new release is verified.

With a candidate portable build, extract the archive, then open `ReportLens.app`
on Mac or `Start-ReportLens.cmd` on Windows. Keep the Windows terminal running.
The Mac app manages the local viewer; use **ReportLens → Quit ReportLens** when done.
No Python, Git or TeX is required for the PDF workflow.

1. Choose **Compare PDFs** in the browser.
2. Select the earlier file as **Before PDF** and the revised file as **After PDF**.
3. Choose **Compare** and wait for the result. Both original files stay unchanged.
4. Use **Original excerpts** to read changed regions with their appearance retained,
   or **Full diff** for the complete comparison. Before/After/Diff show the source pages.
5. Save a PDF for ordinary reading, or choose **Save .reportlens** for interactive review.

**Try an example** opens the included fictional garden report. **Open comparison**
loads a `.reportlens` from someone else. A browser tab can be closed and reopened
while ReportLens is running; quitting the app/terminal stops the local viewer.
Each PDF selected in the browser is limited to 128 MiB. Password-protected PDFs
must first be saved as unlocked copies in a PDF application you trust.

### Install from source

Install **Python 3.11+**, then clone or extract the candidate source. Double-click
`Start-ReportLens.command` on Mac or `Start-ReportLens.cmd` on Windows in the
checkout root. The first launch creates or reuses `.venv` and installs the PDF
libraries, so it needs internet access. Later launches reuse the installed
environment and work offline unless the checkout location or dependency setup
changes. Keep the launcher terminal running; Ctrl+C stops the viewer. No virtual-
environment activation or PowerShell policy change is needed.

These launchers are in the v0.4.0 candidate; public main gains them when that code
is published. To set up manually, use the commands below. Git is needed for the
clone command; a downloaded source ZIP also works.

macOS or Linux:

```sh
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m reportlens gui
```

Windows PowerShell:

```powershell
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m reportlens gui
```

If `python3` or `py` is unavailable, install Python 3.11 or later from
[python.org](https://www.python.org/downloads/), then reopen the terminal. If `git`
is unavailable, install [Git](https://git-scm.com/downloads) or download and extract
the repository's source ZIP, open a terminal in that folder, and start at the
virtual-environment command. On Windows, if the Python launcher is unavailable
but `python --version` reports Python 3.11+, use `python -m venv .venv` instead.

Keep the source GUI terminal running. Ctrl+C stops it. For later launches, run the
last command again from the checkout. In the command examples below, replace
`reportlens` with `.venv/bin/python -m reportlens` on Mac/Linux or
`.\.venv\Scripts\python.exe -m reportlens` on Windows. Installed portable binaries
use `./reportlens` or `.\reportlens.exe` instead.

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

The comparison browser updates in place; select **Full diff** in the v0.4.0 candidate
(v0.3.0: **Read inline diff**) for the current prepared PDF in a separate tab. An already-open PDF tab stays on that
version, so select the link again after an update. In v0.3.0 with the `pages` layout, the link reads **Read comparison PDF** because
that layout uses consecutive pages.
`compare --json` returns `summary`, `package`, `pdf`
and `manifest`; `present` waits until the viewer loads the package and returns
JSON. Keep the GUI process running. Keep the session file private: it contains the
local viewer's access URL. Do not share it with the report.

Keep the same baseline to review the whole writing session, or preserve the
accepted revision as the next baseline. **Git mode compares committed content;
uncommitted work belongs in the explicit PDF workflow above.**

### Original excerpts

**v0.4.0 candidate feature:** stable v0.3.0 does not include this mode. Check
`reportlens focus --help` on the candidate executable or source checkout in use.
The stable archive remains unchanged until a new release is published.

Select **Original excerpts** in the v0.4.0 candidate viewer. It collects regions from the
actual PDF without changing their visible fonts, formulas or layout. **Full diff**
opens the complete comparison; **Export original excerpts PDF** saves this view.
AI `present` updates refresh the viewer, while exports remain snapshots.

```sh
reportlens focus review/pdf-comparison.reportlens --output review/revision-1-focus --context-points 24 --json
```

Choose a new output directory. The output contains `focused.pdf`, `focused.html`,
`focused.json`, both complete source PDFs, and `full-diff.pdf` if present in the
package. The PDF reuses original fonts/vector content and selectable text when
available. Rotated/offset pages use explicitly labeled image excerpts with no
selectable text. HTML uses embedded original-appearance images, normally 180 dpi, with
source-PDF/page links and expandable fallbacks; the image text is not selectable.
The default 24-point context is vertical space (72 points = one inch), not words.
Adjacent regions merge; context grows when necessary to retain complete content.

- **Native LaTeX:** regions come from the compiled inline diff. New local
  comparisons carry reliable change provenance; old packages without it keep
  complete report-body pages. Regenerate with this implementation and a fresh
  configured output directory for compact native excerpts. Diff page numbers
  and Before/After source page numbers are different references.
- **PDF-only:** separate original Before/After regions, not a single-flow native
  inline diff. Graphics, formula strokes, scans, page geometry changes and
  inserted/deleted pages conservatively retain complete pages when boundaries
  cannot be established reliably. Colored source text alone is not an edit.

Share the PDF for ordinary reading, or the whole folder/ZIP for offline HTML and
working source links. **The folder includes both complete original reports;
vector crops can retain hidden/off-crop content and are not redaction.**
Old `.reportlens` packages remain readable, but v0.3.0 viewers cannot display the
new mode. Details and JSON fields: [AI original-excerpts workflow](AI_WORKFLOW.md#original-excerpts).

### Changes-only digest

This is the legacy reflowed mode, not original excerpts.

For a long report, read just the changed passages with a little surrounding text,
plus detected old/new visual regions. Grouping is heuristic and may split a table;
return to original pages for complete object context. This is a **reflowed reading copy derived
from the original PDFs**. The full inline report, including its native LaTeX PDF
when present, remains available separately.

Available in **ReportLens v0.3.0 and later**, in both portable and Python
installations. Select **Changes only** in v0.3.0 or **Reflowed text (legacy)**
in the v0.4.0 candidate viewer, then **Export changes PDF** to share it. To generate an offline digest from an existing comparison:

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
For offline HTML use `focus` in the v0.4.0 candidate or `digest` in v0.3.0; share the full output
folder or ZIP so source-PDF links work. HTML snapshots do not update automatically.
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
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python examples/make_demo.py
# With TeX, latexdiff and Perl installed:
.venv/bin/python examples/make_latex_demo.py
```

On Windows, substitute `.\.venv\Scripts\python.exe` for `.venv/bin/python`.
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
Original excerpts preserve source appearance; this does not establish complete
Chinese change detection. [Chinese report checks and limits](CHINESE_SUPPORT.md).
