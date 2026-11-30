import argparse
import json
from pathlib import Path
import sys

from .repository import Config
from .service import Service


def main():
    parser = argparse.ArgumentParser(prog="reportlens", description="Compare committed reports or PDF files without editing them.")
    sub = parser.add_subparsers(dest="action", required=True)
    gui = sub.add_parser("gui", help="Open the local read-only comparison GUI")
    gui.add_argument("package", nargs="?", help="A .reportlens file to open")
    gui.add_argument("--config", help="Trusted local repository configuration")
    gui.add_argument("--port", type=int, default=0)
    gui.add_argument("--no-browser", action="store_true")
    gui.add_argument("--no-watch", action="store_true")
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
    export = sub.add_parser("export", help="Export a PDF from an existing .reportlens package")
    export.add_argument("package")
    export.add_argument("--output", required=True, help="Destination PDF filename")
    for command in (gui, compare, export):
        command.add_argument("--pdf-layout", choices=("auto", "latex", "merged", "pages"), default="auto",
                             help="Default: native LaTeX for .tex repositories, merged for PDFs; pages retains the original-page alternative")
    args = parser.parse_args()
    try:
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
