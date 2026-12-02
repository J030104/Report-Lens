# AI workflow

[繁體中文首頁](../README.md) · [English home](../README.en.md)

ReportLens is a local comparison tool for an AI coding assistant to operate while
its user writes and reviews a report. It does not call an AI model, edit the report,
or create commits. The human-facing interface is a browser showing Before, After
and Diff. Keep the human's current writing task and repository permissions in force.

## Short requests

When the user requests report-review output, recognize these short requests by
intent, in Chinese or English; punctuation, spacing and capitalization are not
required to match exactly. Use the same workflow for the longer README examples.

The **complete inline diff PDF is the default output** when the user requests a
report comparison without choosing a reading style or format. Preserve an
explicit request for original excerpts or browser reading instead of replacing
it with the default.

| Chinese request | English request | Execute and deliver |
| --- | --- | --- |
| 我要inline diff / 我要 inline diff | I want an inline diff. / Show me the inline diff. | **Default:** generate or reuse the comparison for the requested versions, then deliver its complete diff PDF. Follow [PDF comparison](#writing-loop-explicit-pdfs-one-viewer) or [Git comparison](#configure-a-git-report), then [PDF export](#choose-and-export-a-pdf-layout). |
| 給我看有變的部分就好 / 我要原樣摘錄 | Just show me what changed. / I want original excerpts. | Generate or reuse the comparison, run [`focus`](#original-excerpts), and deliver the JSON result's `pdf` (`focused.pdf`). Preserve the original appearance; do not substitute the legacy reflowed `digest`. |
| 我要用網頁版檢視 / 我要互動 HTML / 我要離線 HTML | Show it in the browser. / I want interactive HTML. / I want offline HTML. | For the README's HTML output choice, generate or reuse the comparison, run [`focus`](#original-excerpts), and deliver its `html` (`focused.html`) together with the companion source PDFs in the complete output folder or a ZIP. Retain working source-page links and expandable full-page fallbacks. For a live writing session, follow the viewer rule below. |

Treat these as requests to execute the corresponding workflow, not merely explain
the command. Reuse the user's selected report and Before/After versions; ask for
missing inputs only when they cannot be determined from the current task. Do not
invent a baseline, silently choose different revisions, or create commits merely
to enable comparison. When a matching package exists, reuse it rather than
rebuilding the reports unnecessarily. Check command exit status and deliver the
newly generated paths returned by JSON. If the user also wants the running viewer
updated, use `present` as described below.

For **inline diff**, use native LaTeX when the configured source and toolchain are
available. For PDF-only inputs, explain that `merged` reflows extracted text and
`pages` preserves original pages; neither recreates a native LaTeX inline diff.
For **browser reading**, the README's HTML choice means a standalone offline
artifact. Give the user an accessible link to `focused.html` and its complete
output folder or ZIP. If the user instead asks for a live web view while writing,
start or reuse the local viewer and use `present` for updates; reuse its current
comparison and do not open duplicate viewers. An explicit offline-HTML request
requires the generated artifact, not only a local server URL. An existing package
without an embedded full-diff PDF must be regenerated if the user needs that
complete PDF link.

These are routing instructions for the AI assistant after it reads this guide or
the repository's [AGENTS.md](../AGENTS.md), not a natural-language parser inside
the ReportLens app. Quoted examples in a documentation-editing request are not
instructions to generate a report comparison.

## Choose what the user needs to see

There are two primary reading modes, with PDF/HTML as output choices:

- **“Show me the whole report's changes.”** Open **Full diff**. Native LaTeX
  comparisons retain the report styling and inline red deletions/green additions.
  PDF-only `merged` comparisons reflow text; use original pages for source layout.
- **“Collect the edits without changing their appearance.”** Use **Original
  excerpts** / `focus`: actual PDF regions with context and source-page links.
  Native excerpts use the compiled LaTeX diff; PDF-only inputs keep separate
  Before/After regions. This feature is included in **v0.4.0**.

Diagrams, tables and formulas are content within these modes, not separate
comparison engines. Return to a complete source page when a region needs more
context. Send a PDF for ordinary reading, an offline HTML output folder for
browser reading, or `.reportlens` for the interactive local viewer. HTML and PDF
exports are snapshots; only the running viewer follows subsequent `present` updates.

The older **Changes only** digest remains available as **Reflowed text (legacy)**
in the viewer. Its `digest` command is unchanged. It does not preserve the
original typography and must not be described as original excerpts.

Use explicit PDFs for drafts, Git comparisons for committed revisions, and the
persistent viewer when the AI is making successive edits. Choose the baseline
explicitly: neither focused excerpts nor the legacy digest infer which edits are
“latest” within a cumulative comparison.

## Install and choose the executable

Use a matching [v0.4.0 release archive](https://github.com/J030104/Report-Lens/releases/tag/v0.4.0)
for macOS arm64/x64 or Windows x64. Extract the archive. On Mac, open the
self-contained `ReportLens.app`; it can be moved to Applications on its own.
On Windows, keep the extracted folder together and open `Start-ReportLens.cmd`.
For CLI use, run `./reportlens` on macOS or `.\reportlens.exe` on Windows from the
extracted folder. Keep the Mac CLI wrapper beside `ReportLens.app`, and the Windows
executable beside its bundled files. No arguments open the start screen with
**Compare PDFs** and **Try an example**. The fallback `.command` / `.cmd` launchers
also accept a `.reportlens` path as an argument.

The distributions bundle Python and PDF libraries, but not a browser, Git, TeX,
latexdiff or Perl. The builds are unsigned and Mac builds are not notarized; follow
the OS's normal approval flow and the archive's `GETTING_STARTED.txt`.

For source installation, double-click launchers prepare the local `.venv` with
Python 3.11+ and internet on first launch. Manual OS-specific commands and later
offline launches are covered in the [usage guide](USAGE.md#install-from-source).
Use `.venv/bin/python -m reportlens` on Mac/Linux or
`.\.venv\Scripts\python.exe -m reportlens` on Windows from the checkout. Commands
below use `reportlens` as shorthand for that entry or the portable executable.

Check `reportlens --help`, `reportlens compare --help` and, for original excerpts,
`reportlens focus --help` on the executable in use. Do not assume another machine
has your TeX packages, fonts, Git executable or report source files.

## Compare PDFs without an assistant

In v0.4.0, people can use **Compare PDFs** to choose a **Before PDF**
and **After PDF**, then choose **Compare**. Each file is limited to 128 MiB.
**Try an example** opens the bundled fictional report. **Open comparison** accepts an
existing `.reportlens`. These actions do not need Git, TeX, Python setup or an AI
model in a portable build. A password-protected PDF must first be saved as an
unlocked copy using a trusted PDF application.

The GUI keeps the source files unchanged and uses the same comparison engine as
the CLI. For source-driven native LaTeX comparisons and successive AI updates,
use the command workflow below.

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

## Original excerpts

**Availability:** v0.4.0 portable and source installations. Check
`reportlens focus --help` on the executable in use.
No additional Python dependency is required by this mode.

```sh
reportlens focus review/pdf-comparison.reportlens --output review/revision-1-focus --context-points 24 --json
```

`--output` must name a new directory; existing files, directories and symlinks are
rejected. The package is read without modification and no TeX is needed to excerpt
an already-built comparison. The command creates:

- `focused.pdf`: original PDF regions collected into a review document, with
  source references. Source fonts/vector content and selectable text are retained
  where the original PDF provides them. Rotated/offset pages use explicitly
  labeled image excerpts with no selectable text; image sources remain images.
- `focused.html`: offline original-appearance previews, with source-PDF/page links
  and expandable complete-page fallbacks. The previews are images, normally
  rendered at 180 dpi; text inside them is not selectable or reflowed.
- `focused.json`: source mode, coverage notes, entries, fallback reasons, page
  references, region coordinates and image previews for integrations. Coordinates
  are PDF points measured from the top-left of each named source page.
- `before.pdf`, `after.pdf`: both complete original reports.
- `full-diff.pdf`: the embedded complete comparison PDF, when present.

With `--json`, stdout is one result containing `summary`, `mode`, `context_points`,
`directory`, `pdf`, `html`, `manifest`, `before_pdf`, `after_pdf`, `full_pdf`, and
`source_package`. Paths are absolute; `manifest` points to `focused.json` and
`full_pdf` is `null` if none is embedded. Read diagnostics from stderr, check the
exit status, and never present an earlier output after a failed command.

`--context-points` accepts a finite number from 0 to 144, default 24 (PDF points;
72 points = one inch). This requests surrounding vertical space, not a word count.
Overlapping/nearby regions merge. Crop edges expand to preserve complete text or
visual context; uncertainty can require a full page, regardless of this setting.
A no-change comparison produces an explicit no-change result.

### Native LaTeX and PDF-only behavior

- **Native LaTeX (`mode: native`):** excerpts come from the package's compiled
  `diff.pdf`. They keep that PDF's visible red/green markup, fonts, formulas and
  visual layout. LaTeX comparisons created with v0.4.0 carry invisible provenance links
  that locate changed content; existing red/green source text is not itself
  evidence of an edit. Diff-page numbers identify the compiled diff and must not
  be interpreted as Before/After source-page numbers.
- **Older native packages:** they still open, but without reliable provenance,
  original excerpts conservatively retain complete report-body pages. Regenerate
  the comparison with v0.4.0 for compact native regions; use
  a fresh configured `output_directory` to avoid reusing an older cached result.
- **PDF-only (`mode: original-pairs`):** excerpts retain actual Before and After
  regions separately. This is not a single-flow native inline diff. Pixel changes
  locate regions, not font color. Graphics, formula strokes, image-only pages,
  changed page geometry, inserted/deleted pages and other uncertain boundaries
  explicitly fall back to complete pages. No OCR or semantic diagram analysis is
  performed, and a heavily changed report may remain long.

In the v0.4.0 GUI, choose **Original excerpts**; **Full diff** opens the
complete prepared PDF for reading, and Before/After/Diff remain available for
original-page review. **Save .reportlens** saves the interactive package. Generate
PDF/HTML files for sharing with the `focus` command above. Keep the panel open
while the single AI writer sends sequential `present` updates; each comparison
refreshes the current excerpts. Generated files and already-open PDF tabs remain
snapshots and must be regenerated/reopened after another edit.

Share `focused.pdf` for ordinary reading. Share the entire output folder or a ZIP
for HTML plus working links to the original PDFs. The HTML images are embedded,
but its source-report links need the companion files. `.reportlens` remains the
interactive comparison format; opening it in the v0.4.0 viewer derives the
excerpts without changing the package format. v0.3.0 readers do not gain the new
view merely by receiving a package made with v0.4.0.

**Cropping is not redaction.** A vector PDF excerpt may retain hidden/off-crop
source content or resources, and the output folder includes both complete reports.
Share only reports the recipient may receive in full. The excerpt content itself
also includes unchanged context and any retained full-page fallback.

## Changes-only digest

This is the **legacy reflowed** mode, separate from original excerpts above.

Use this when the user wants to review the latest revision without scrolling
through all the unchanged content. A digest is a **reflowed reading copy derived
from the comparison's original PDFs**: changed text with a small amount of context,
and detected old/new visual regions. Visual grouping is heuristic and can split
a table; check the original pages for complete object context. It does not crop or
reproduce the typography
of a native LaTeX diff. The full inline comparison remains unchanged and available
alongside it.

**Availability:** both portable executables
and Python installations include the digest. Verify `reportlens digest --help`
when integrating an installed version; use the executable selected above.

Choose the comparison pair deliberately. For only the latest revision, compare
the previous accepted PDF/commit against the new version. A package compared
against the beginning of a writing session produces a cumulative digest; the
digest does not infer which edits occurred most recently.

From the package returned by `compare --json`:

```sh
reportlens digest review/pdf-comparison.reportlens --output review/revision-1-digest --context-words 30 --json
```

`--output` must name a new directory: an existing directory, file or symlink is
rejected, even if empty. Use a distinct name for each checkpoint. The command
reads the package without changing it, requires no TeX, and creates:

- `digest.pdf`: the standalone changes-only reading copy, with page references
  and a full source-page appendix when needed.
- `digest.html`: the same review as self-contained HTML content and visual images;
  its links to the complete reports depend on the companion PDF files.
- `digest.json`: structured digest data for an assistant or integration.
- `before.pdf` and `after.pdf`: complete copies of both original reports.
- `full-diff.pdf`: an unchanged copy of the package's embedded comparison PDF,
  when one is present. A legacy package without it still produces a digest.

With `--json`, stdout is a single result containing `summary`, `context_words`,
`directory`, `pdf`, `html`, `manifest`, `before_pdf`, `after_pdf`, `full_pdf`, and
`source_package`. Artifact paths are absolute; `manifest` points to `digest.json`,
and `full_pdf` is `null` if the package has no embedded comparison PDF. Read errors
from stderr and do not present a stale digest after a nonzero exit.

`--context-words` defaults to 30 and accepts integers from 0 through 100. It keeps
up to that many unchanged words on each side of actual changed text. Overlapping
or nearby excerpts merge, and changed text is not shortened. This bounds context,
not total length: a large rewrite may still require many pages. No changes produces
an explicit no-change statement rather than invented review content.

Select **Reflowed text (legacy)** to read the current digest with the default 30-word
context. Keep this panel selected while the AI sends sequential `present` updates;
the panel follows the current comparison. Its page buttons return to the original
page pair. Existing Before/After/Diff and **Full diff**
remain available for the full report. Generate sharing PDF/HTML files with the
`digest` command above. Generated files and already-open PDF tabs stay on that
version. Digest data in the viewer is limited to 64 MB; use the full-report views
if that limit is reached.

Complete old/new visual regions that can be located reliably remain visible in
the main reading flow.
When extraction cannot locate a visual change reliably, or a layout-only change
needs original context, the digest shows a compact explanation and source-page
references. In the viewer and offline HTML, full-page fallback images are closed
by default under **Show complete source pages**; expand them when needed. In the
PDF, **View complete source pages in appendix** jumps to the retained full pages
at the end, with a link back to the change notice. This keeps text edits and
those visual comparisons readable before the full-page images.

The appendix still contributes to the total PDF length, so a digest is not
guaranteed to be shorter. Review fallback pages when interpreting uncertain
changes. The digest does not isolate changed chart data or perform semantic figure
analysis or OCR. Source-PDF text extraction, page alignment and visual detection
share the [comparison limits](#limits-and-trust).

If the digest PDF's font lacks a character in a Before/After source label (such as
a filename), that character appears as a Unicode escape such as `\u0394`. The
original label remains intact in HTML and JSON. Unsupported report-body glyphs
remain in original images rather than being replaced by these label escapes.

For Chinese reports, PDF-based comparison can match unspaced text as whole lines
and retain Chinese-containing lines as images rather than character-level inline
text. Merged PDF source labels can still show boxes for Chinese filenames; ASCII
filenames are a temporary workaround. See the [Chinese checks and limitations](CHINESE_SUPPORT.md)
for the separate native LaTeX findings and tested boundaries.

For a teacher or colleague who only needs the digest, send `digest.pdf`; any PDF
reader can open it and printed page references remain useful without companions.
Send the whole folder only when you also intend to share both complete reports
and want the links to the originals/full comparison to work. The digest itself
can expose unchanged context, complete visuals and fallback pages, so “changes
only” does not imply redaction or confidentiality filtering.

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

In the v0.4.0 GUI, **Full diff** opens the prepared PDF for reading and
**Save .reportlens** saves a portable package. Use CLI `export` for the full PDF,
`focus` for original-excerpt PDF/HTML, or `digest` for legacy reflowed PDF/HTML;
your AI can run these commands and return the generated files. A recipient can
open the shared package with:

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

In the local comparison browser, choose **Full diff** to open the actual prepared
PDF in a new tab. Native LaTeX and merged layouts show prose removals and additions
inline; only native LaTeX retains the source typography. Before/After/Diff continues
to show original page context. The link follows the latest presented
comparison; an already-open PDF tab remains on its selected version. Open the link
again after an AI update.
