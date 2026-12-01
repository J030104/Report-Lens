"""Start a source checkout without requiring virtual-environment activation."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.version_info < (3, 11):
        raise RuntimeError("ReportLens needs Python 3.11 or newer. Install it from python.org, then launch again.")
    environment = ROOT / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        print("Preparing ReportLens's local Python environment...", flush=True)
        venv.EnvBuilder(with_pip=True).create(environment)
    check = subprocess.run([str(python), "-c", "import sys; raise SystemExit(sys.version_info < (3, 11))"], check=False)
    if check.returncode:
        raise RuntimeError("The existing .venv uses an incompatible Python. Rename that .venv folder, then launch again with Python 3.11+.")
    identity = {"project": str(ROOT), "pyproject_sha256": hashlib.sha256((ROOT / "pyproject.toml").read_bytes()).hexdigest()}
    marker = environment / "reportlens-source-install.json"
    try:
        installed = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        installed = None
    if installed != identity:
        pip = subprocess.run([str(python), "-m", "pip", "--version"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if pip.returncode:
            print("Preparing pip in ReportLens's existing local environment...", flush=True)
            subprocess.run([str(python), "-m", "ensurepip", "--upgrade"], check=True)
        print("Installing ReportLens and its PDF libraries (internet required on first launch)...", flush=True)
        subprocess.run([str(python), "-m", "pip", "install", "-e", str(ROOT)], check=True)
        marker.write_text(json.dumps(identity) + "\n", encoding="utf-8")
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "--config":
        command = ["gui", *arguments]
    elif arguments:
        command = ["gui", *arguments, "--output", str(ROOT / ".reportlens" / "viewer")]
    else:
        command = ["gui", "--output", str(ROOT / ".reportlens" / "viewer"),
                   "--demo-package", str(ROOT / "examples" / "public-demo" / "garden-review.reportlens")]
    raise SystemExit(subprocess.call([str(python), "-m", "reportlens", *command]))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ReportLens setup failed: {error}\nInstall Python 3.11+ and check your internet connection, then try again.\nManual setup: python -m venv .venv, then use that environment's Python to run: -m pip install -e .", file=sys.stderr)
        raise SystemExit(1)
