"""Exercise the extracted release itself, with no Python/Git/TeX on its PATH."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import shlex
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen
import zipfile


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_pdf(path):
    require(path.is_file() and path.stat().st_size > 1000, f"Missing/empty PDF: {path}")
    require(path.read_bytes().startswith(b"%PDF-"), f"Invalid PDF: {path}")


def check_gui(binary, package, root, env):
    root.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([str(binary), "gui", str(package), "--no-browser", "--no-watch",
                             "--output", str(root / "viewer"), "--session-file", str(root / "viewer-session.json")], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=env, cwd=root)
    lines = queue.Queue()
    reader = threading.Thread(target=lambda: [lines.put(line) for line in proc.stdout], daemon=True)
    reader.start()
    try:
        url = None
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=.5)
            except queue.Empty:
                require(proc.poll() is None, "Bundled GUI exited before becoming ready")
                continue
            if line.startswith("ReportLens is ready: "):
                url = line.strip().split(": ", 1)[1]
                break
        require(url, "Bundled GUI did not announce its local URL")
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        def get(path):
            request_url = origin + path + ("&" if "?" in path else "?") + parts.query
            with urlopen(request_url, timeout=15) as response:
                return response.read()
        require(b"ReportLens" in get("/"), "Missing bundled viewer HTML")
        require(len(get("/app.js")) > 1000, "Missing bundled JavaScript")
        require(len(get("/style.css")) > 100, "Missing bundled CSS")
        status = json.loads(get("/api/status"))
        require(not status["error"] and not status["busy"], "GUI did not open package")
        manifest = json.loads(get("/api/manifest"))
        require(manifest and manifest["pairs"], "GUI manifest has no page pairs")
        image_name = next(iter((root / "viewer" / "opened").glob("*/assets/*.png"))).name
        require(get(f"/assets/{manifest['session']}/{image_name}").startswith(b"\x89PNG"), "Page rendering unavailable")
        for name in ("before", "after", "diff"):
            require(get(f"/download/{name}").startswith(b"%PDF-"), f"{name} download unavailable")
        require(get("/download/package").startswith(b"PK"), "Package download unavailable")
        session_query = f"?session={manifest['session']}"
        with urlopen(origin + "/view/diff" + session_query + "&" + parts.query, timeout=15) as response:
            require(response.headers.get_content_type() == "application/pdf", "Inline diff is not a PDF response")
            disposition = response.headers.get("Content-Disposition", "").lower()
            require(disposition.startswith("inline"), "Inline diff does not request browser display")
            inline_pdf = response.read()
        require(inline_pdf == get("/download/diff" + session_query),
                "Inline diff differs from the downloadable PDF for the same session")
        presented = subprocess.run([str(binary), "present", str(package), "--session",
                                    str(root / "viewer-session.json")], cwd=root, env=env,
                                   capture_output=True, text=True, encoding="utf-8", timeout=45)
        require(presented.returncode == 0, f"AI present command failed: {presented.stderr}")
        result = json.loads(presented.stdout)
        require(result["generation"] > manifest["session"], "AI present did not refresh existing viewer")
        for private_path in ("/api/manifest", "/view/diff"):
            try:
                urlopen(origin + private_path, timeout=10)
                raise RuntimeError("GUI exposed report data without capability token")
            except HTTPError as error:
                require(error.code == 403, "Unexpected tokenless access response")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        proc.stdout.close()
        reader.join(timeout=2)



def check_launcher(bundle, root):
    """Run the real double-click launcher; substitute a harmless browser probe."""
    root.mkdir()
    probe = root / "browser-probe.py"
    result = root / "browser-url.txt"
    probe.write_text("from pathlib import Path\nimport sys\nPath(sys.argv[1]).write_text(sys.argv[2])\n")
    env = os.environ.copy()
    env["BROWSER"] = shlex.join([sys.executable, str(probe), str(result)]) + " %s"
    env["HOME"] = str(root / "home")
    env["LOCALAPPDATA"] = str(root / "local-app-data")
    Path(env["HOME"]).mkdir()
    if sys.platform == "win32":
        command = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", str(bundle / "Start-ReportLens.cmd")]
    else:
        command = [str(bundle / "Start-ReportLens.command")]
    proc = subprocess.Popen(command, cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 45
        while not result.is_file() and time.monotonic() < deadline:
            require(proc.poll() is None, "Default launcher exited before opening its browser")
            time.sleep(.1)
        require(result.is_file(), "Default launcher did not request a browser")
        url = result.read_text()
        with urlopen(url, timeout=10) as response:
            require(b"ReportLens" in response.read(), "Default launch URL does not serve the viewer")
        parts = urlsplit(url)
        with urlopen(f"{parts.scheme}://{parts.netloc}/api/manifest?{parts.query}", timeout=10) as response:
            require(json.load(response)["pairs"], "Default launcher did not open the public demo")
    finally:
        if sys.platform == "win32" and proc.poll() is None:
            subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"),
                            "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        proc.stderr.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    archive = args.archive.resolve()
    with tempfile.TemporaryDirectory(prefix="reportlens portable smoke ") as temp:
        root = Path(temp)
        if archive.name.endswith(".tar.gz"):
            with tarfile.open(archive) as source:
                source.extractall(root, filter="data")
        else:
            with zipfile.ZipFile(archive) as source:
                source.extractall(root)
        bundle = next(path for path in root.iterdir() if path.is_dir())
        binary = bundle / ("reportlens.exe" if sys.platform == "win32" else "reportlens")
        require(binary.is_file(), "Executable missing from archive")
        require((bundle / "licenses" / "Python-LICENSE.txt").is_file(), "Python license missing")
        require(list((bundle / "licenses").rglob("pdfium.txt")), "PDFium third-party notices missing")
        require((bundle / "THIRD_PARTY_NOTICES.txt").is_file(), "Third-party notices missing")
        require((bundle / "BUILD_INFO.json").is_file(), "Build provenance missing")
        build_info = json.loads((bundle / "BUILD_INFO.json").read_text())
        if build_info["platform"] == "macos-x64":
            openssl = build_info.get("native_dependencies", {}).get("OpenSSL-static", {})
            require(openssl.get("version") and openssl.get("license_files"), "Static OpenSSL provenance missing")
            require((bundle / "licenses" / "OpenSSL-static" / "LICENSE.txt").is_file(), "Static OpenSSL license missing")
            require(all((bundle / path).is_file() for path in openssl["license_files"]), "Static OpenSSL notices incomplete")
        launcher = bundle / ("Start-ReportLens.cmd" if sys.platform == "win32" else "Start-ReportLens.command")
        require(launcher.is_file(), "Double-click launcher missing")
        if sys.platform == "darwin":
            require(os.access(launcher, os.X_OK), "Mac launcher lost executable permission")
            subprocess.run(["/bin/sh", "-n", str(launcher)], check=True)
        env = os.environ.copy()
        for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
            env.pop(name, None)
        no_tools = root / "empty-path"
        no_tools.mkdir()
        env["PATH"] = str(no_tools)
        def run(*arguments, active_env=None):
            result = subprocess.run([str(binary), *map(str, arguments)], cwd=root, env=active_env or env,
                                    capture_output=True, text=True, encoding="utf-8", timeout=120)
            require(result.returncode == 0, f"Bundled command failed ({arguments[0]}): {result.stderr}\n{result.stdout}")
            return result.stdout
        require("compare" in run("--help"), "CLI help unavailable")
        demo = bundle / "public-demo"
        before_hash = hashlib.sha256((demo / "before.pdf").read_bytes()).hexdigest()
        after_hash = hashlib.sha256((demo / "after.pdf").read_bytes()).hexdigest()
        for layout in ("auto", "merged", "pages"):
            output = root / f"compare-{layout}"
            compared = json.loads(run("compare", "--before-pdf", demo / "before.pdf", "--after-pdf", demo / "after.pdf",
                "--output", output, "--pdf-layout", layout, "--json"))
            require(Path(compared["package"]).is_absolute() and Path(compared["manifest"]).is_file(),
                    "AI JSON output paths are not usable")
            latest = json.loads((output / "latest.json").read_text())
            package = output / latest["package"]
            check_pdf(output / latest["pdf"])
            require(package.is_file(), "Comparison package missing")
            with zipfile.ZipFile(package) as contents:
                manifest = json.loads(contents.read("manifest.json"))
                require(manifest["pairs"] and manifest["edits"], "Sample comparison did not detect changes")
            for export_layout in ("auto", "merged", "pages"):
                target = root / f"export-{layout}-{export_layout}.pdf"
                run("export", package, "--output", target, "--pdf-layout", export_layout)
                check_pdf(target)
            if layout == "auto":
                check_gui(binary, package, root, env)
        # Existing native-LaTeX packages include their PDF; viewing/exporting
        # them must not invoke Git, Perl, latexdiff or a compiler.
        native = demo / "latex-review.reportlens"
        native_copy = root / "native-export.pdf"
        run("export", native, "--output", native_copy)
        check_pdf(native_copy)
        with zipfile.ZipFile(native) as contents:
            require(native_copy.read_bytes() == contents.read("diff.pdf"), "Native package export changed the embedded PDF")
        check_gui(binary, native, root / "native", env)
        require(hashlib.sha256((demo / "before.pdf").read_bytes()).hexdigest() == before_hash, "Before input changed")
        require(hashlib.sha256((demo / "after.pdf").read_bytes()).hexdigest() == after_hash, "After input changed")
        # A second phase verifies real Git subprocesses in the frozen app.
        # Only this phase restores the host PATH; no Python command is invoked.
        if not shutil.which("git"):
            raise RuntimeError("Git is required on the build/test host for frozen Git smoke coverage")
        repository = root / "git fixture"
        repository.mkdir()
        def git(*arguments):
            return subprocess.run(["git", "-C", str(repository), *arguments], capture_output=True,
                                  text=True, check=True).stdout
        git("init", "--quiet")
        git("config", "user.name", "ReportLens Smoke Test")
        git("config", "user.email", "smoke@example.invalid")
        for name in ("before", "after"):
            shutil.copyfile(demo / f"{name}.pdf", repository / "report.pdf")
            git("add", "report.pdf")
            git("commit", "--quiet", "-m", name)
        (repository / "untracked.txt").write_text("Keep this user file.\n")
        original_status = git("status", "--porcelain")
        config = root / "repository.json"
        output = root / "git-output"
        config.write_text(json.dumps({"repository": str(repository), "source": "report.pdf",
                                      "output_directory": str(output)}), encoding="utf-8")
        run("compare", "--config", config, active_env=os.environ.copy())
        latest = json.loads((output / "latest.json").read_text())
        check_pdf(output / latest["pdf"])
        run("compare", "--config", config, active_env=os.environ.copy())
        require(git("status", "--porcelain") == original_status, "Frozen Git comparison changed source checkout")
        check_launcher(bundle, root / "launcher")
    print("PASS: extracted portable binary; help; PDF auto/merged/pages comparisons; nine PDF exports;")
    print("      package GUI/static/assets/downloads/inline-PDF/token checks; AI JSON/present; native package without TeX;")
    print("      Git/PDF snapshots and cache; unchanged inputs; license/provenance checks; real default launcher with browser probe.")


if __name__ == "__main__":
    main()
