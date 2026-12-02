"""Build and archive one native portable distribution (no cross-compilation)."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys
import sysconfig
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def create_macos_app(staging, version):
    """Keep the complete runtime inside a movable, Finder-launchable app."""
    contents = staging / "ReportLens.app" / "Contents"
    resources = contents / "Resources"
    executables = contents / "MacOS"
    executables.mkdir(parents=True)
    resources.mkdir()
    for item in list(staging.iterdir()):
        if item.name != "ReportLens.app":
            shutil.move(str(item), resources / item.name)
    launcher = executables / "ReportLens"
    subprocess.run(["clang", "-fobjc-arc", "-framework", "Cocoa", "-mmacosx-version-min=11.0",
                    str(ROOT / "packaging" / "macos_launcher.m"), "-o", str(launcher)], check=True)
    with (contents / "Info.plist").open("wb") as stream:
        plistlib.dump({"CFBundleName": "ReportLens", "CFBundleDisplayName": "ReportLens",
                       "CFBundleIdentifier": "io.github.j030104.reportlens",
                       "CFBundleExecutable": "ReportLens", "CFBundlePackageType": "APPL",
                       "CFBundleShortVersionString": version, "CFBundleVersion": version,
                       "LSMinimumSystemVersion": "11.0", "NSHighResolutionCapable": True}, stream)
    # PyInstaller signs its own executable/libraries. Sign the app container and
    # native launcher ad hoc; this is not Developer ID signing or notarization.
    subprocess.run(["codesign", "--force", "--sign", "-", str(staging / "ReportLens.app")], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(staging / "ReportLens.app")], check=True)
    wrapper = staging / "reportlens"
    wrapper.write_text('#!/bin/sh\nreportlens_dir=$(CDPATH= cd -- "${0%/*}" && pwd)\nexec "$reportlens_dir/ReportLens.app/Contents/Resources/reportlens" "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    # Keep public resources at their historical paths for CLI users and the
    # cross-platform archive smoke, while the app remains self-contained.
    for name in ("public-demo", "licenses", "LICENSE", "GETTING_STARTED.txt",
                 "THIRD_PARTY_NOTICES.txt", "BUILD_INFO.json", "Start-ReportLens.command"):
        source = resources / name
        if source.is_dir():
            shutil.copytree(source, staging / name)
        else:
            shutil.copy2(source, staging / name)


def check_crypto_linkage():
    """Do not let PyInstaller merge incompatible same-named OpenSSL dylibs."""
    if sys.platform != "darwin":
        return
    from cryptography.hazmat.bindings import _rust
    linkage = subprocess.run(["otool", "-L", _rust.__file__], text=True,
                             capture_output=True, check=True).stdout
    if any("libssl" in line or "libcrypto" in line for line in linkage.splitlines()[1:]):
        raise RuntimeError(
            "Portable macOS builds require cryptography with static OpenSSL. "
            "Reinstall with OPENSSL_STATIC=1 and pip --no-cache-dir --force-reinstall "
            "--no-binary cryptography cryptography, then rebuild. "
            "See packaging/README.md for the Intel Mac build command.")
    print("Verified cryptography does not dynamically depend on libssl/libcrypto", flush=True)


def collect_static_openssl_notices(destination, prefix):
    """Retain the license supplied by the actual static build's OpenSSL provider."""
    source = Path(prefix)
    license_file = source / "LICENSE.txt"
    if not license_file.is_file():
        raise RuntimeError("Static OpenSSL provider has no LICENSE.txt; refusing an incomplete distribution")
    target = destination / "licenses" / "OpenSSL-static"
    target.mkdir(parents=True)
    files = [license_file, *sorted(path for path in source.glob("NOTICE*") if path.is_file())]
    copied = []
    for file in files:
        shutil.copyfile(file, target / file.name)
        copied.append((target / file.name).relative_to(destination).as_posix())
    version = subprocess.run([str(source / "bin" / "openssl"), "version"], check=True,
                             text=True, capture_output=True).stdout.strip()
    return {"version": version, "license_files": copied}


def collect_notices(destination, openssl_prefix=None):
    license_root = destination / "licenses"
    license_root.mkdir()
    shutil.copytree(ROOT / "packaging" / "licenses", license_root / "Python-incorporated-software")
    notices = ["ReportLens portable distribution — third-party notices", "",
               "These copies retain the license texts supplied with the installed",
               "runtime, dependencies and build tools. Some build-only tools are",
               "listed for provenance and are not part of the executable.", ""]
    native_dependencies = {}
    if openssl_prefix:
        openssl = collect_static_openssl_notices(destination, openssl_prefix)
        native_dependencies["OpenSSL-static"] = openssl
        notices += [openssl["version"], *[f"  {path}" for path in openssl["license_files"]], ""]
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
    return versions, native_dependencies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("macos-arm64", "macos-x64", "windows-x64"), required=True)
    args = parser.parse_args()
    actual = ("macos" if sys.platform == "darwin" else "windows" if sys.platform == "win32" else sys.platform)
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64", "amd64": "x64"}.get(platform.machine().lower())
    if args.platform != f"{actual}-{arch}":
        parser.error(f"Native build required: requested {args.platform}, running {actual}-{arch}")
    openssl_prefix = os.environ.get("REPORTLENS_STATIC_OPENSSL_PREFIX")
    if args.platform == "macos-x64" and not openssl_prefix:
        parser.error("Set REPORTLENS_STATIC_OPENSSL_PREFIX to the OpenSSL prefix used for the Intel static cryptography build.")
    check_crypto_linkage()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    name = f"ReportLens-{version}-{args.platform}"
    build_environment = os.environ.copy()
    build_environment.setdefault("PYINSTALLER_CONFIG_DIR", str(ROOT / "build" / "pyinstaller-cache"))
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(ROOT / "build" / "frozen"),
                    "--workpath", str(ROOT / "build" / "pyinstaller"),
                    str(ROOT / "packaging" / "reportlens.spec")], cwd=ROOT, env=build_environment, check=True)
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
    dependencies, native_dependencies = collect_notices(staging, openssl_prefix)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, text=True, capture_output=True, check=True).stdout)
    (staging / "BUILD_INFO.json").write_text(json.dumps({"version": version, "platform": args.platform,
        "python": platform.python_version(), "build_os": platform.platform(), "commit": commit,
        "working_tree_dirty": dirty, "native_dependencies": native_dependencies,
        "dependencies": dependencies}, indent=2) + "\n", encoding="utf-8")
    if sys.platform == "darwin":
        create_macos_app(staging, version)
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    archive_format = "gztar" if sys.platform == "darwin" else "zip"
    archive = shutil.make_archive(str(dist / name), archive_format, staging.parent, name)
    print(f"Portable directory: {staging}")
    print(f"Release asset: {archive}")


if __name__ == "__main__":
    main()
