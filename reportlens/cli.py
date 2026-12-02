import argparse
import json
from pathlib import Path
import sys

from .repository import Config
from .service import Service


def _digest_context_words(value):
    try:
        count = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Context words must be an integer from 0 to 100.") from error
    if not 0 <= count <= 100:
        raise argparse.ArgumentTypeError("Context words must be an integer from 0 to 100.")
    return count


def _write_digest(package, output, context_words):
    """Create a new review folder without modifying an input or existing output."""
    from contextlib import redirect_stdout
    from tempfile import TemporaryDirectory
    import os
    import shutil
    from zipfile import BadZipFile

    source = Path(package).resolve()
    requested = Path(output).absolute()
    destination = requested.resolve()
    if destination == source:
        raise ValueError("The digest output must be a new directory, not the input package.")
    if os.path.lexists(requested) or destination.exists():
        raise ValueError("Digest output already exists. Choose a new directory to preserve existing files.")
    from .digest import build_digest, render_digest_html, export_digest_pdf
    from .package import load_package

    # Keep package extraction and generation away from the originals. Publish
    # the complete folder only after every output has been written successfully.
    with TemporaryDirectory(prefix="reportlens-digest-input-") as extracted:
        directory = Path(extracted)
        with redirect_stdout(sys.stderr):
            try:
                manifest = load_package(source, directory)
            except BadZipFile as error:
                raise ValueError("Could not read comparison package: provide a valid .reportlens ZIP file.") from error
            data = build_digest(directory, manifest, context_words=context_words)
        has_full_pdf = (directory / "diff.pdf").is_file()
        links = {"before": "before.pdf", "after": "after.pdf"}
        if has_full_pdf:
            links["full"] = "full-diff.pdf"
        else:
            data["notes"].append("This package has no embedded full diff PDF; the original before and after reports are linked.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".reportlens-digest-", dir=destination.parent) as staging:
            staged = Path(staging) / "review"
            staged.mkdir()
            for name in ("before.pdf", "after.pdf"):
                shutil.copyfile(directory / name, staged / name)
            if has_full_pdf:
                shutil.copyfile(directory / "diff.pdf", staged / "full-diff.pdf")
            with redirect_stdout(sys.stderr):
                export_digest_pdf(data, staged / "digest.pdf", links=links)
                html = render_digest_html(data, links=links)
            (staged / "digest.html").write_text(html, encoding="utf-8")
            (staged / "digest.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if os.path.lexists(requested) or destination.exists():
                raise ValueError("Digest output appeared during generation. Choose a new directory; existing files were preserved.")
            staged.rename(destination)
    return {"summary": data["summary"], "context_words": data["context_words"],
            "directory": str(destination), "pdf": str(destination / "digest.pdf"),
            "html": str(destination / "digest.html"), "manifest": str(destination / "digest.json"),
            "before_pdf": str(destination / "before.pdf"), "after_pdf": str(destination / "after.pdf"),
            "full_pdf": str(destination / "full-diff.pdf") if has_full_pdf else None,
            "source_package": str(source)}



def _focus_context_points(value):
    import math
    try:
        count = float(value)
    except (TypeError, ValueError) as error:
        raise argparse.ArgumentTypeError("Context points must be a finite number from 0 to 144.") from error
    if not math.isfinite(count) or not 0 <= count <= 144:
        raise argparse.ArgumentTypeError("Context points must be a finite number from 0 to 144.")
    return count


def _write_focus(package, output, context_points):
    """Publish an original-appearance review folder after every artifact succeeds."""
    from contextlib import redirect_stdout
    from tempfile import TemporaryDirectory
    import os
    import shutil
    from zipfile import BadZipFile
    from .focus import build_focused
    from .focus_export import export_focused_pdf, render_focused_html, validate_focused
    from .package import load_package

    source = Path(package).resolve()
    requested = Path(output).absolute()
    destination = requested.resolve()
    if destination == source:
        raise ValueError("The focused output must be a new directory, not the input package.")
    if os.path.lexists(requested) or destination.exists():
        raise ValueError("Focused output already exists. Choose a new directory to preserve existing files.")
    with TemporaryDirectory(prefix="reportlens-focus-input-") as extracted:
        directory = Path(extracted)
        with redirect_stdout(sys.stderr):
            try:
                manifest = load_package(source, directory)
            except BadZipFile as error:
                raise ValueError("Could not read comparison package: provide a valid .reportlens ZIP file.") from error
            data = build_focused(directory, manifest, context_points=context_points)
            validate_focused(data)
        has_full_pdf = (directory / "diff.pdf").is_file()
        links = {"before": "before.pdf", "after": "after.pdf"}
        if has_full_pdf:
            links["full"] = "full-diff.pdf"
        else:
            data["notes"].append("This package has no embedded full diff PDF; use the linked original before and after reports.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".reportlens-focus-", dir=destination.parent) as staging:
            staged = Path(staging) / "review"
            staged.mkdir()
            for name in ("before.pdf", "after.pdf"):
                shutil.copyfile(directory / name, staged / name)
            if has_full_pdf:
                shutil.copyfile(directory / "diff.pdf", staged / "full-diff.pdf")
            with redirect_stdout(sys.stderr):
                export_focused_pdf(data, directory, staged / "focused.pdf", links=links)
                html = render_focused_html(data, links=links)
            (staged / "focused.html").write_text(html, encoding="utf-8")
            (staged / "focused.json").write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            if os.path.lexists(requested) or destination.exists():
                raise ValueError("Focused output appeared during generation. Choose a new directory; existing files were preserved.")
            staged.rename(destination)
    return {"summary": data["summary"], "mode": data["mode"], "context_points": context_points,
            "directory": str(destination), "pdf": str(destination / "focused.pdf"),
            "html": str(destination / "focused.html"), "manifest": str(destination / "focused.json"),
            "before_pdf": str(destination / "before.pdf"), "after_pdf": str(destination / "after.pdf"),
            "full_pdf": str(destination / "full-diff.pdf") if has_full_pdf else None,
            "source_package": str(source)}


def main():
    parser = argparse.ArgumentParser(prog="reportlens", description="Compare committed reports or PDF files without editing them.")
    sub = parser.add_subparsers(dest="action", required=True)
    gui = sub.add_parser("gui", help="Open the local read-only comparison GUI")
    gui.add_argument("package", nargs="?", help="A .reportlens file to open")
    gui.add_argument("--config", help="Trusted local repository configuration")
    gui.add_argument("--port", type=int, default=0)
    gui.add_argument("--no-browser", action="store_true")
    gui.add_argument("--no-watch", action="store_true")
    gui.add_argument("--demo-package", help=argparse.SUPPRESS)
    gui.add_argument("--output", default=".reportlens")
    gui.add_argument("--session-file", help="Write a private local session file for AI-driven present commands")
    compare = sub.add_parser("compare", help="Generate .reportlens and PDF outputs")
    compare.add_argument("--json", action="store_true", help="Print one JSON result with absolute output paths")
    compare.add_argument("--config")
    compare.add_argument("--before", help="Old Git revision")
    compare.add_argument("--after", help="New Git revision")
    compare.add_argument("--before-pdf")
    compare.add_argument("--after-pdf")
    compare.add_argument("--output", default=".reportlens")
    present = sub.add_parser("present", help="Refresh an existing viewer with a comparison package")
    present.add_argument("package")
    present.add_argument("--session", required=True, help="Session file written by gui --session-file")
    present.add_argument("--timeout", type=float, default=120, help="Seconds to wait for the viewer (default 120)")
    focus = sub.add_parser("focus", help="Collect original-appearance changed regions in PDF, offline HTML and JSON")
    focus.add_argument("package", help="Existing .reportlens package; read without modifying it")
    focus.add_argument("--output", required=True, help="New destination folder; existing paths are never overwritten")
    focus.add_argument("--context-points", type=_focus_context_points, default=24, metavar="0..144",
                       help="Vertical PDF-point context around changed regions (default: 24; 72 points = 1 inch)")
    focus.add_argument("--json", action="store_true", help="Print one JSON result with summary, source mode and absolute artifact paths")
    digest = sub.add_parser("digest", help="Create the legacy reflowed-text digest in PDF, HTML and JSON")
    digest.add_argument("package", help="Existing comparison package; read without modifying it")
    digest.add_argument("--output", required=True, help="New destination directory; existing paths are never overwritten")
    digest.add_argument("--context-words", type=_digest_context_words, default=30, metavar="0..100",
                        help="Unchanged words around each text change (default: 30)")
    digest.add_argument("--json", action="store_true", help="Print one JSON result with counts and absolute artifact paths")
    export = sub.add_parser("export", help="Export a PDF from an existing .reportlens package")
    export.add_argument("package")
    export.add_argument("--output", required=True, help="Destination PDF filename")
    for command in (gui, compare, export):
        command.add_argument("--pdf-layout", choices=("auto", "latex", "merged", "pages"), default="auto",
                             help="Default: native LaTeX for .tex repositories, merged for PDFs; pages retains the original-page alternative")
    args = parser.parse_args()
    try:
        if args.action == "focus":
            result = _write_focus(args.package, args.output, args.context_points)
            if args.json:
                print(json.dumps(result))
            else:
                print(json.dumps(result["summary"], indent=2))
                print(f"Original excerpts PDF: {result['pdf']}")
                print(f"Offline HTML: {result['html']}")
                print(f"Review folder: {result['directory']}")
            return
        if args.action == "digest":
            result = _write_digest(args.package, args.output, args.context_words)
            if args.json:
                print(json.dumps(result))
            else:
                print(json.dumps(result["summary"], indent=2))
                print(f"Digest PDF: {result['pdf']}")
                print(f"Offline HTML: {result['html']}")
                print(f"Review folder: {result['directory']}")
            return
        if args.action == "present":
            from .present import present_package
            print(json.dumps(present_package(args.package, args.session, args.timeout)))
            return
        if args.action == "export":
            from tempfile import TemporaryDirectory
            from .package import load_package
            from .export import export_pdf
            if Path(args.output).resolve() == Path(args.package).resolve():
                parser.error("The PDF output must differ from the input package.")
            with TemporaryDirectory(prefix="reportlens-export-") as folder:
                manifest = load_package(args.package, folder)
                export_pdf(folder, manifest, args.output, layout=args.pdf_layout)
            print(f"PDF: {Path(args.output).resolve()}")
            return
        config = Config.load(args.config) if args.config else None
        output = config.output_directory if config else args.output
        service = Service(output, config, pdf_layout=args.pdf_layout)
        service.update = lambda message: print(message, file=sys.stderr if getattr(args, "json", False) else sys.stdout, flush=True)
        if args.action == "compare":
            if args.before_pdf or args.after_pdf:
                if not args.before_pdf or not args.after_pdf or args.before or args.after or config:
                    parser.error("Use both PDF inputs, without a repository configuration or revisions.")
                service.compare_files(args.before_pdf, args.after_pdf)
            elif config:
                if bool(args.before) != bool(args.after):
                    parser.error("Select both --before and --after, or omit both for the default pair.")
                service.compare_git(args.before, args.after)
            else:
                parser.error("Provide --config, or both --before-pdf and --after-pdf.")
            if args.json:
                latest = json.loads((service.root / "latest.json").read_text(encoding="utf-8"))
                print(json.dumps({"summary": service.manifest["summary"],
                                  "package": str(service.root / latest["package"]),
                                  "pdf": str(service.root / latest["pdf"]),
                                  "manifest": str(service.current / "manifest.json")}))
            else:
                print(json.dumps(service.manifest["summary"], indent=2))
                print(f"Outputs: {service.root}")
        else:
            from .server import serve
            if args.demo_package:
                service.demo_package = Path(args.demo_package).resolve()
            else:
                demo = Path(__file__).resolve().parent.parent / "examples" / "public-demo" / "garden-review.reportlens"
                if demo.is_file():
                    service.demo_package = demo
            service.update = lambda message: service.state.update(message=message)
            if args.package:
                service.open_package(args.package)
            elif config:
                service.execute(service.compare_git)
            service.monitor = bool(config and not args.no_watch)
            if config:
                versions = service.repo.versions()
                service.monitor_seen = versions[0]["commit"] if versions else None
            serve(service, args.port, not args.no_browser, args.session_file)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"ReportLens: {error}", file=sys.stderr)
        raise SystemExit(1)
