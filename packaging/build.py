"""Build and archive one native portable distribution (no cross-compilation)."""
import argparse
from importlib import metadata
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import sysconfig
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def collect_notices(destination):
    license_root = destination / "licenses"
    license_root.mkdir()
    shutil.copytree(ROOT / "packaging" / "licenses", license_root / "Python-incorporated-software")
    notices = ["ReportLens portable distribution — third-party notices", "",
               "These copies retain the license texts supplied with the installed",
               "runtime, dependencies and build tools. Some build-only tools are",
               "listed for provenance and are not part of the executable.", ""]
    versions = {}
    for dist in sorted(metadata.distributions(), key=lambda item: item.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        if name.lower().replace("_", "-") == "report-lens":
            continue
        versions[name] = dist.version
        copied = []
        for item in dist.files or []:
            # Include entire license directories (e.g. PDFium's third-party
            # notices), not only the distribution's top-level license.
            if not any("license" in part.lower() or "copying" in part.lower()
                       or part.lower().startswith("notice") for part in item.parts):
                continue
            source = Path(dist.locate_file(item))
            if not source.is_file():
                continue
            # Strip parent traversal present in wheel RECORD paths.
            relative = Path(*[part for part in item.parts if part not in ("..", ".")])
            target = license_root / name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            copied.append(target.relative_to(destination).as_posix())
        notices += [f"{name} {dist.version}", f"  Home: {dist.metadata.get('Home-page', '')}"]
        notices += [f"  {item}" for item in copied] or ["  See installed package metadata for licensing."]
        notices.append("")
    python_candidates = [Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
                         Path(sys.base_prefix) / "LICENSE.txt",
                         Path(sys.base_prefix) / "LICENSE"]
    python_license = next((path for path in python_candidates if path.is_file()), None)
    if python_license is None:
        raise RuntimeError("Python's LICENSE.txt was not found; refusing an incomplete binary distribution")
    shutil.copyfile(python_license, license_root / "Python-LICENSE.txt")
    notices += [f"Python {platform.python_version()}", "  licenses/Python-LICENSE.txt", "  licenses/Python-incorporated-software/", "",
                "PDFium's license and third-party notices are included under licenses/pypdfium2/",
                "and/or inside _internal/pypdfium2_raw, as provided by the installed wheel."]
    (destination / "THIRD_PARTY_NOTICES.txt").write_text("\n".join(notices) + "\n", encoding="utf-8")
    return versions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("macos-arm64", "macos-x64", "windows-x64"), required=True)
    args = parser.parse_args()
    actual = ("macos" if sys.platform == "darwin" else "windows" if sys.platform == "win32" else sys.platform)
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64", "amd64": "x64"}.get(platform.machine().lower())
    if args.platform != f"{actual}-{arch}":
        parser.error(f"Native build required: requested {args.platform}, running {actual}-{arch}")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    name = f"ReportLens-{version}-{args.platform}"
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(ROOT / "build" / "frozen"),
                    "--workpath", str(ROOT / "build" / "pyinstaller"),
                    str(ROOT / "packaging" / "reportlens.spec")], cwd=ROOT, check=True)
    staging = ROOT / "build" / "portable" / name
    if staging.exists():
        shutil.rmtree(staging)
    shutil.copytree(ROOT / "build" / "frozen" / "reportlens", staging, symlinks=True)
    demo = staging / "public-demo"
    demo.mkdir()
    for source in (ROOT / "examples" / "public-demo").iterdir():
        if source.is_file() and source.suffix in (".pdf", ".reportlens", ".tex"):
            shutil.copyfile(source, demo / source.name)
    for source in (ROOT / "LICENSE", ROOT / "packaging" / "GETTING_STARTED.txt"):
        shutil.copyfile(source, staging / source.name)
    launcher_name = "Start-ReportLens.command" if sys.platform == "darwin" else "Start-ReportLens.cmd"
    launcher = staging / launcher_name
    shutil.copyfile(ROOT / "packaging" / launcher_name, launcher)
    if sys.platform == "darwin":
        launcher.chmod(0o755)
    dependencies = collect_notices(staging)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, text=True, capture_output=True, check=True).stdout)
    (staging / "BUILD_INFO.json").write_text(json.dumps({"version": version, "platform": args.platform,
        "python": platform.python_version(), "build_os": platform.platform(), "commit": commit,
        "working_tree_dirty": dirty,
        "dependencies": dependencies}, indent=2) + "\n", encoding="utf-8")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    archive_format = "gztar" if sys.platform == "darwin" else "zip"
    archive = shutil.make_archive(str(dist / name), archive_format, staging.parent, name)
    print(f"Portable directory: {staging}")
    print(f"Release asset: {archive}")


if __name__ == "__main__":
    main()
