"""Portable executable entry point; keep the installed CLI unchanged."""
from pathlib import Path
import multiprocessing
import os
import sys


def main():
    multiprocessing.freeze_support()
    if len(sys.argv) == 1:
        # Finder/Explorer may start us in an unwritable directory. Store viewer
        # sessions outside the application bundle, including when it is read-only.
        if sys.platform == "win32":
            base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        elif sys.platform == "darwin":
            base = Path.home() / "Library" / "Application Support"
        else:
            base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        demo = Path(sys.executable).resolve().parent / "public-demo" / "garden-review.reportlens"
        sys.argv.extend(["gui", "--output", str(base / "ReportLens" / "viewer")])
        if demo.is_file():
            sys.argv.extend(["--demo-package", str(demo)])
    from reportlens.cli import main as cli_main
    cli_main()


if __name__ == "__main__":
    main()
