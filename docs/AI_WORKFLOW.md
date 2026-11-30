# AI workflow

ReportLens is a local comparison tool for an AI coding assistant to operate while
its user writes and reviews a report. It does not call an AI model, edit the report,
or create commits. The human-facing interface is a browser showing Before, After
and Diff. Keep the human's current writing task and repository permissions in force.

## Install and choose the executable

Use a matching [release archive](https://github.com/J030104/Report-Lens/releases)
for macOS arm64/x64 or Windows x64. Extract the entire folder; do not move its
executable away from `_internal`. Use `./reportlens` on macOS or
`.\reportlens.exe` on Windows. No arguments open the synthetic demo. The included
`Start-ReportLens.command` / `Start-ReportLens.cmd` launchers open the demo;
they also accept a `.reportlens` file path as an argument.
The distributions bundle Python and the PDF libraries, but not a browser, Git,
TeX, latexdiff or Perl. The builds are unsigned/not notarized; follow the OS's
normal approval flow and the archive's `GETTING_STARTED.txt`.

Alternatively, install the repository with Python 3.11+ in a virtual environment:

```sh
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
python -m venv .venv
```

Activate `.venv` using `source .venv/bin/activate` (macOS/Linux) or
`.venv\Scripts\Activate.ps1` (PowerShell), then run
`python -m pip install -e .`. Use `reportlens` in that environment or
`python -m reportlens`. The commands below use `reportlens` for either installation.

Check `reportlens --help` and `reportlens compare --help` when integrating a
particular installed version. Do not assume another machine has your TeX packages,
fonts, Git executable or report source files.

## Writing loop: explicit PDFs, one viewer

Use this mode for edits that are not committed, reports authored outside LaTeX,
or an existing build pipeline. ReportLens receives two finished PDF files; the
assistant remains responsible for building them successfully.

1. Before editing, preserve the baseline PDF at a stable path such as
   `snapshots/before.pdf`. Do not let the next report build overwrite it.
2. Start a long-running viewer process once, using your tool's background-process
   facility or a separate terminal:

   ```sh
   reportlens gui --session-file local.reportlens-session.json --output .reportlens/viewer
   ```

   The viewer opens in the default browser. `--no-browser` suppresses that action;
   open the complete URL printed by the process when needed. The session file
   contains the viewer URL, including its access token. Treat it as a local
   capability, keep it out of version control and shared artifacts, and replace
   it by restarting the viewer if its process has stopped. If an abrupt crash left
   the session file behind, use a new session filename, or remove only that known
   stale file after confirming its viewer process has stopped. ReportLens will
   not overwrite an existing session file.
3. After a meaningful edit or a requested review checkpoint, build the revised
   PDF, wait for the build to finish, and compare:

   ```sh
   reportlens compare --before-pdf snapshots/before.pdf --after-pdf build/report.pdf --output review --json
   ```

4. Parse the single JSON result on stdout. Use its absolute `package` path in:

   ```sh
   reportlens present review/pdf-comparison.reportlens --session local.reportlens-session.json
   ```

   `present` sends the package to the already-running local viewer, waits for it
   to load, and returns JSON with `generation` and `summary`. The browser refreshes
   automatically. Continue writing while the user inspects the result.
5. Keep the original baseline for cumulative review. When the user accepts a
   checkpoint, preserve that revised PDF as the next baseline if an incremental
   review is wanted. Do not overwrite a baseline merely to make the diff smaller.

`compare --json` emits `summary`, `package`, `pdf`, and `manifest` on stdout;
progress goes to stderr. Treat a nonzero exit as failure, inspect the error, and
avoid presenting a stale prior output as if the new comparison succeeded.
`present` also exits nonzero if it cannot contact or load the viewer.

Use one writer per viewer: wait for each `present` call to finish before sending
another, and do not mix these updates with Git commit monitoring or manual
Open/Compare actions in that viewer. Use a separate viewer for those workflows.
Concurrent updates can replace what the human is reviewing; if another completed
update is detected, `present` exits with a concurrent-change error instead of
returning the other comparison's summary. This is a single-writer workflow, not a
queue for multiple assistants.

Default PDF comparison outputs are `review/pdf-comparison.reportlens` and
`review/pdf-comparison.pdf`. The `pages` variant uses `pdf-comparison-pages`.
Each comparison has a separate extracted working directory. Repeated PDF comparisons
replace the named output files, so use distinct output directories to preserve
checkpoints and obtain paths from JSON instead of constructing them in integrations.

A successful comparison does not certify the report's technical correctness or
prove that every edit is intentional. Summarize what changed and let the user
review the relevant original pages.

## Configure a Git report

Git mode takes committed snapshots without changing the working checkout. It
excludes uncommitted files and edits. For review before committing, use the PDF
loop; do not make a commit solely to satisfy ReportLens unless the user authorizes it.

Create a local configuration; this example uses a LaTeX report:

```json
{
  "repository": "/path/to/my-report",
  "source": "report.tex",
  "ref": "HEAD",
  "tracked_paths": ["*.tex", "*.bib", "*.sty", "*.cls", "*.png", "*.jpg", "*.jpeg", "*.pdf", "*.svg", "*.eps"],
  "build_command": ["pdflatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "{source}"],
  "build_passes": 3,
  "output_directory": ".reportlens",
  "poll_seconds": 15
}
```

For a PDF tracked in Git, set `source` to its path and `tracked_paths` to that path.
Git is required, but no TeX compiler runs. The example template is at
[`examples/reportlens.example.json`](../examples/reportlens.example.json).

Configuration rules:

- `repository` and `output_directory` resolve relative to the configuration file.
  When `--config` is supplied, `output_directory` controls output; the CLI's
  `--output` does not override it.
- `source` and optional `output_pdf` are paths relative to the committed snapshot
  root. They must stay inside it. Set `output_pdf` if the compiler writes its PDF
  somewhere other than beside `source`.
- `build_command` is a JSON argument array, not a shell string. `{source}` expands
  to the source filename, and the command runs in the source file's parent
  directory. The default runs pdfLaTeX three times with shell escape disabled.
  A trusted custom command can use latexmk or another compiler; set an absolute
  executable path if the command is not on PATH.
- `tracked_paths` decides which commits count as report changes. Include chapters,
  bibliography, local styles and all image dependencies. Narrow the paths for a
  repository containing several independent reports.
- `ref` defaults to local `HEAD`. `poll_seconds` defaults to 15 and must be at least
  5. Default selection uses the latest two relevant commits on first-parent
  history; fewer than two is an error.

Build and review once:

```sh
reportlens compare --config local.reportlens.json --json
reportlens compare --config local.reportlens.json --before v1 --after v2 --json
```

Both `--before` and `--after` are required when selecting explicit revisions;
resolvable commits, branches and tags work, including reverse comparisons.
The GUI exposes recent commits, including non-report commits:

```sh
reportlens gui --config local.reportlens.json
```

This builds the latest pair and enables local commit monitoring. While the
process runs, new report commits generate both output formats and update the
browser. Multiple newly observed commits are compared in order against their
preceding report-changing commit. Notes-only commits outside `tracked_paths` do
not trigger a comparison. Disable the checkbox or pass `--no-watch` to stop it.

Monitoring does not fetch remote Git, watch working-file edits, install a hook or
background service, or run after the GUI process exits. On restart it generates
the latest pair, rather than replaying every commit missed while closed. Select
older pairs explicitly when needed. A reset/rewrite beyond the remembered history
can also reduce catch-up to the latest pair; do not treat monitoring as an audit log.

PDF builds are cached by commit and build configuration; Git comparison names
also include PDF content and layout identities. Tool versions, installed fonts and
TeX package versions are not part of the build-cache identity. Use a fresh
`output_directory` after changing those dependencies if you need a clean rebuild.
`latest.json` in the output directory records the latest package and PDF filenames.
ReportLens does not stage, commit, push or check out revisions in your report.

## Choose and export a PDF layout

- **`auto`**: native LaTeX for a configured `.tex` source; merged for PDF inputs.
- **`latex`**: compile a native source diff using the report's document class,
  typography and page geometry. Requires committed `.tex` source and its build
  dependencies when creating the comparison. Whole changed figures/tables retain
  old and new versions. A front comparison key and clickable Changed places outline
  identify sections and visuals using compiled numbering and printed page numbers.
  Review annotations can alter pagination. A package already containing this PDF
  can be opened and exported without TeX or source.
- **`merged`**: a reflowed, selectable 12-point reading copy. It changes the report's
  original fonts and layout; visual regions are images. Works from PDFs alone.
- **`pages`**: a summary and complete Before/After images of changed page pairs on
  consecutive sheets. It preserves original page appearance; text in those page
  images is not selectable.

Use `--pdf-layout` with `compare`, `gui`, or `export`. PDF-only inputs cannot create
a native LaTeX diff. Native build failures retain a local log and do not silently
switch to merged/pages. For an existing package, default export preserves its
embedded native PDF; merged/pages can be regenerated from the packaged reports:

```sh
reportlens export review/comparison.reportlens --output review.pdf
reportlens export review/comparison.reportlens --output reading-copy.pdf --pdf-layout merged
reportlens export review/comparison.reportlens --output original-pages.pdf --pdf-layout pages
```

LaTeX creation requires Git, a TeX distribution, latexdiff, Perl and the report's
packages, including `ulem`, `xcolor` and `float` for the diff. Building `.tex`
snapshots with `merged` or `pages` still requires TeX but does not require latexdiff.
A custom compiler and source build can introduce further dependencies.

On Windows, ReportLens can use Git for Windows' bundled Perl with MiKTeX's
standalone `latexdiff-so` script. Alternatively set `latexdiff_command` to a JSON
argument array such as `["perl", "/path/to/latexdiff-so"]`. ReportLens does not
automatically download or install these tools. Do not infer tool availability from
a previous run on another computer.

## Review and share

The browser offers full-page Before/After/Diff, added/removed text, changed/all/text/
figure-and-table/visual filters, text search, fit-width/fit-page/fixed zoom and
arrow-key navigation. Diff shows complete original pages side by side with
highlights; figures and tables remain in context. Revision selectors require a
configured repository. Use Open comparison for another `.reportlens` package.

The GUI downloads the currently prepared PDF through Export PDF/Export LaTeX PDF,
and Save .reportlens downloads a portable package. A recipient can also run:

```sh
reportlens gui review/comparison.reportlens
```

Share the package for interactive review or the PDF for an ordinary PDF reader.
A package contains both complete original PDFs, page images, edits, metadata and
the diff PDF; it does not include the Git repository, LaTeX source or build commands.
The recipient needs ReportLens to open it, but neither the original repository nor
TeX. Sharing also discloses unchanged report pages and any metadata/attachments
inside the original PDFs. Keep session files, personal configs and report artifacts
out of public commits unless their publication is intended.

## Limits and trust

Text is extracted and matched across the whole document before pages are paired.
This reduces false changes from paragraph reflow, but page alignment remains
heuristic. Large rewrites, chapter reordering, columns and one-to-many page splits
may pair imperfectly. Compare against the original pages when interpreting them.

Visual/layout changes mean rendered pixels changed without corresponding extracted
text changes. They include figures, tables, spacing, fonts, running headers, page
numbers and reflow; they are not necessarily substantive edits. Figure/table filters
use caption and geometry hints, rather than semantic object recognition. The merged
layout keeps full-width nearby visual regions with captions; they can include
surrounding material, and shifts/resizes may count as changes. Unlocated captions
and scanned pages fall back to full-page images; unsupported glyphs preserve line
images. There is no multi-page table stitching or OCR. A zero extracted-word count
does not mean a scan is unchanged. Identical raster output and text count as unchanged
even if invisible PDF metadata differs. Merged does not mark every spacing/font
change; use original pages for visual details.

Native source comparison supports UTF-8 and ordinary literal braced `input`/`include`
paths within the snapshot. Dynamic paths, `includeonly`, `subfile` and `import` need
adaptation or a different layout. Keep external images inside figure environments.
Changed image bytes under the same filename are detected. Deleted captions do not
advance current figure/table counters or enter their lists. The revised preamble
supplies the diff's style, so inspect original pages for style-only changes.
Macro-generated headings/captions may have simplified outline names; custom macros
and packages can challenge latexdiff. There is no PDF-to-LaTeX reconstruction.

Resource limits: 500 pages per input PDF, 300,000 extracted words total, 30 megapixels
per rendered page, 512 MB compressed package, and 2 GB expanded package/snapshot.
Further package-validation bounds are specified in [FORMAT.md](FORMAT.md).

The viewer binds only to `127.0.0.1`, checks Host/Origin, uses a per-launch capability
token and loads no third-party scripts. Reports are not sent to a hosted service,
and no account or telemetry is required. Packages are validated against allowed
filenames, size bounds and SHA-256 checksums before extraction. Checksums detect
damage; they do not authenticate the author. Source build commands execute with
your user permissions; temporary directories and disabled shell escape are not an
OS sandbox. Build only repositories and commands you trust. Do not expose the viewer
as an internet service.

## Reading inline differences

In the comparison browser, choose **Read inline diff** to open the actual prepared
PDF in a new tab. Native LaTeX and merged layouts show prose removals and additions
inline. The `pages` layout instead offers **Read comparison PDF**. Before/After/Diff
continues to show original page context. The link follows the latest presented
comparison; an already-open PDF tab remains on its selected version. Open the link
again after an AI update.
