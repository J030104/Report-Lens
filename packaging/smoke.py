"""Exercise the extracted release itself, with no Python/Git/TeX on its PATH."""
import argparse
import hashlib
from html.parser import HTMLParser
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
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import Request, urlopen
import zipfile


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_pdf(path):
    require(path.is_file() and path.stat().st_size > 1000, f"Missing/empty PDF: {path}")
    require(path.read_bytes().startswith(b"%PDF-"), f"Invalid PDF: {path}")



class DigestLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
        self.images = []

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "a" and values.get("href"):
            self.hrefs.append(values["href"])
        if tag == "img":
            self.images.append(values.get("src", ""))


def check_digest_data(data):
    require(data["format"] == "reportlens-digest" and data["version"] == 1, "Invalid digest schema")
    summary = data["summary"]
    require(summary["entries"] == len(data["entries"]), "Digest entry count does not match its contents")
    require(sum(summary[name] for name in ("text_entries", "visual_entries", "fallback_entries")) == summary["entries"],
            "Digest entry type counts are inconsistent")


def check_digest(binary, package, root, env, context_words=30, expect_changes=True):
    """Exercise the public digest command with the packaged executable only."""
    root.mkdir(parents=True, exist_ok=True)
    destination = root / "offline review"
    original = hashlib.sha256(package.read_bytes()).hexdigest()
    command = [str(binary), "digest", str(package), "--output", str(destination),
               "--context-words", str(context_words), "--json"]
    result = subprocess.run(command, cwd=root, env=env, capture_output=True,
                            text=True, encoding="utf-8", timeout=120)
    require(result.returncode == 0, f"Frozen digest command failed: {result.stderr}")
    output = json.loads(result.stdout)  # Any diagnostic on stdout is a failure.
    require(output["context_words"] == context_words, "Digest ignored its context limit")
    require(output["directory"] == str(destination.resolve()), "Digest directory is not an absolute output path")
    require(output["source_package"] == str(package.resolve()), "Digest source package path changed")
    for key in ("pdf", "html", "manifest", "before_pdf", "after_pdf", "full_pdf"):
        path = Path(output[key])
        require(path.is_absolute() and path.is_file(), f"Digest output path is unusable: {key}")
        require(path.parent == destination.resolve(), f"Digest output escaped its review folder: {key}")
    check_pdf(Path(output["pdf"]))
    data = json.loads(Path(output["manifest"]).read_text(encoding="utf-8"))
    check_digest_data(data)
    require(data["summary"] == output["summary"], "Digest JSON stdout and manifest disagree")
    require(data["context_words"] == context_words, "Digest manifest context limit changed")
    require(bool(data["entries"]) == expect_changes, "Digest did not reflect whether the reports changed")
    with zipfile.ZipFile(package) as source:
        for key, member in (("before_pdf", "before.pdf"), ("after_pdf", "after.pdf"), ("full_pdf", "diff.pdf")):
            require(Path(output[key]).read_bytes() == source.read(member), f"Digest rewrote its {member} source copy")
    html = Path(output["html"]).read_text(encoding="utf-8")
    links = DigestLinks()
    links.feed(html)
    linked_files = set()
    for href in links.hrefs:
        target = urlsplit(href)
        require(not target.scheme and not target.netloc, "Offline digest contains a nonlocal report link")
        if target.path:
            filename = unquote(target.path)
            require((destination / filename).is_file(), "Offline digest has a broken report link")
            linked_files.add(filename)
    require({"before.pdf", "after.pdf", "full-diff.pdf"} <= linked_files, "Offline digest is missing original/full-report links")
    require(all(value.startswith("data:image/png;base64,") for value in links.images),
            "Offline digest has an external or missing visual")
    if not expect_changes:
        require("No changes detected" in html, "Unchanged digest has no clear empty state")
    saved = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in destination.iterdir()}
    refused = subprocess.run(command, cwd=root, env=env, capture_output=True,
                             text=True, encoding="utf-8", timeout=30)
    require(refused.returncode != 0 and not refused.stdout and "already exists" in refused.stderr,
            "Frozen digest silently overwrote an existing output directory")
    require(saved == {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in destination.iterdir()},
            "Refused digest command still changed existing outputs")
    refused = subprocess.run([str(binary), "digest", str(package), "--output", str(package), "--json"],
                             cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
    require(refused.returncode != 0 and not refused.stdout and "input package" in refused.stderr,
            "Frozen digest accepted its input package as output")
    require(hashlib.sha256(package.read_bytes()).hexdigest() == original, "Digest modified its original package")
    return data


def check_focus(binary, package, root, env):
    """PDF generation remains a CLI workflow when GUI PDF downloads are absent."""
    original = hashlib.sha256(package.read_bytes()).hexdigest()
    destination = root / "original excerpts"
    result = subprocess.run([str(binary), "focus", str(package), "--output", str(destination), "--json"],
                            cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    require(result.returncode == 0, f"Frozen focus command failed: {result.stderr}")
    output = json.loads(result.stdout)
    check_pdf(Path(output["pdf"]))
    data = json.loads(Path(output["manifest"]).read_text(encoding="utf-8"))
    require(data["format"] == "reportlens-focus" and data["summary"] == output["summary"],
            "Original-excerpts CLI outputs disagree")
    require(data["summary"]["entries"] == len(data["entries"]), "Original-excerpts entry count is inconsistent")
    links = DigestLinks()
    links.feed(Path(output["html"]).read_text(encoding="utf-8"))
    require(all(value.startswith("data:image/png;base64,") for value in links.images),
            "Original-excerpts HTML uses an external or missing image")
    for href in links.hrefs:
        target = urlsplit(href)
        require(not target.scheme and not target.netloc, "Original-excerpts HTML contains a nonlocal report link")
        if target.path:
            require((destination / unquote(target.path)).is_file(), "Original-excerpts HTML has a broken source link")
    with zipfile.ZipFile(package) as source:
        for key, member in (("before_pdf", "before.pdf"), ("after_pdf", "after.pdf"), ("full_pdf", "diff.pdf")):
            path = Path(output[key])
            require(path.is_absolute() and path.parent == destination.resolve(), "Original-excerpts artifact has an unusable path")
            require(path.read_bytes() == source.read(member), f"Original excerpts changed its {member} source copy")
    require(hashlib.sha256(package.read_bytes()).hexdigest() == original, "Original-excerpts CLI changed its source package")


def check_gui(binary, package, root, env, replacement_package=None):
    root.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([str(binary), "gui", str(package), "--no-browser", "--no-watch",
                             "--output", str(root / "viewer"), "--session-file", str(root / "viewer-session.json")], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=env, cwd=root)
    lines = queue.Queue()
    reader = threading.Thread(target=lambda: [lines.put(line) for line in proc.stdout], daemon=True)
    reader.start()
    try:
        url = None
        startup_output = []
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=.5)
            except queue.Empty:
                require(proc.poll() is None, "Bundled GUI exited before becoming ready:\n" + "".join(startup_output[-20:]))
                continue
            startup_output.append(line)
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
        viewer_html = get("/")
        require(b"ReportLens" in viewer_html and b'id="focus-view"' in viewer_html
                and b'id="changes-view"' in viewer_html, "Missing bundled original-excerpts/digest viewer controls")
        viewer_script = get("/app.js")
        require(len(viewer_script) > 1000 and b"/api/digest" in viewer_script, "Missing bundled digest JavaScript")
        for removed_route in (b"/download/diff", b"/download/before", b"/download/after", b"/download/focus", b"/download/digest"):
            require(removed_route not in viewer_html + viewer_script, "GUI still links to a removed PDF download")
        require(b'id="download-pdf"' not in viewer_html, "GUI still contains the removed PDF export control")
        require(len(get("/style.css")) > 100, "Missing bundled CSS")
        status = json.loads(get("/api/status"))
        require(not status["error"] and not status["busy"], "GUI did not open package")
        manifest = json.loads(get("/api/manifest"))
        require(manifest and manifest["pairs"], "GUI manifest has no page pairs")
        image_name = next(iter((root / "viewer" / "opened").glob("*/assets/*.png"))).name
        require(get(f"/assets/{manifest['session']}/{image_name}").startswith(b"\x89PNG"), "Page rendering unavailable")
        for name in ("before", "after", "diff"):
            require(get(f"/view/{name}").startswith(b"%PDF-"), f"{name} inline reading unavailable")
        for name in ("diff", "before", "after", "focus", "digest"):
            try:
                get(f"/download/{name}")
                raise RuntimeError("Removed GUI PDF download route is still active")
            except HTTPError as error:
                require(error.code == 404, "Removed GUI PDF download route did not return 404")
        require(get("/download/package").startswith(b"PK"), "Package download unavailable")
        session_query = f"?session={manifest['session']}"
        with urlopen(origin + "/view/diff" + session_query + "&" + parts.query, timeout=15) as response:
            require(response.headers.get_content_type() == "application/pdf", "Inline diff is not a PDF response")
            disposition = response.headers.get("Content-Disposition", "").lower()
            require(disposition.startswith("inline"), "Inline diff does not request browser display")
            inline_pdf = response.read()
        with zipfile.ZipFile(package) as source:
            require(inline_pdf == source.read("diff.pdf"), "Inline diff differs from its package's prepared PDF")
        old_digest = get("/api/digest" + session_query)
        digest_data = json.loads(old_digest)
        check_digest_data(digest_data)
        require(digest_data["context_words"] == 30, "Viewer digest has an unexpected context limit")
        for key in ("added_words", "removed_words", "changed_pairs", "page_pairs"):
            require(digest_data["summary"][key] == manifest["summary"][key], "Viewer digest does not match its report session")
        replacement = replacement_package or package
        presented = subprocess.run([str(binary), "present", str(replacement), "--session",
                                    str(root / "viewer-session.json")], cwd=root, env=env,
                                   capture_output=True, text=True, encoding="utf-8", timeout=45)
        require(presented.returncode == 0, f"AI present command failed: {presented.stderr}")
        result = json.loads(presented.stdout)
        require(result["generation"] > manifest["session"], "AI present did not refresh existing viewer")
        current_manifest = json.loads(get("/api/manifest"))
        require(current_manifest["session"] == result["generation"], "Viewer generation does not match completed present")
        current_digest = json.loads(get("/api/digest"))
        check_digest_data(current_digest)
        for key in ("added_words", "removed_words", "changed_pairs", "page_pairs"):
            require(current_digest["summary"][key] == current_manifest["summary"][key], "Digest kept the previous report after present")
        if replacement_package is not None and replacement_package.resolve() != package.resolve():
            require(current_digest != digest_data, "Presenting different reports did not replace the current digest data")
        require(get("/api/digest" + session_query) == old_digest, "Old pinned digest data changed after present")
        require(get("/view/diff" + session_query) == inline_pdf, "Old pinned inline PDF changed after present")
        focused = json.loads(get("/api/focus"))
        require(focused["format"] == "reportlens-focus" and "entries" in focused,
                "Bundled original-excerpts data is unavailable")
        with zipfile.ZipFile(package) as source:
            before_pdf, after_pdf = source.read("before.pdf"), source.read("after.pdf")
        upload_query = urlencode({"before_size": len(before_pdf), "before_name": "earlier draft.pdf",
                                  "after_name": "later draft.pdf"})
        upload_url = origin + "/api/compare-pdfs?" + upload_query + "&" + parts.query
        request = Request(upload_url, data=before_pdf + after_pdf,
                          headers={"Content-Type": "application/octet-stream", "Origin": origin}, method="POST")
        with urlopen(request, timeout=15) as response:
            require(json.load(response)["ok"], "Two-PDF upload was rejected")
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            status = json.loads(get("/api/status"))
            if not status["busy"]:
                require(not status["error"], f"Two-PDF comparison failed: {status['error']}")
                break
            time.sleep(.1)
        else:
            raise RuntimeError("Two-PDF comparison did not finish")
        uploaded = json.loads(get("/api/manifest"))
        require(uploaded["session"] > current_manifest["session"], "Two-PDF upload did not activate a fresh comparison")
        require(uploaded["before"]["label"] == "earlier draft.pdf"
                and uploaded["after"]["label"] == "later draft.pdf", "Two-PDF upload lost the user's filenames")
        require(get("/view/before") == before_pdf and get("/view/after") == after_pdf,
                "Two-PDF upload changed its source reports")
        require(get("/view/diff").startswith(b"%PDF-") and get("/download/package").startswith(b"PK"),
                "Two-PDF comparison cannot be read or saved as a package")
        require(not any((root / "viewer" / "uploads").iterdir()), "Two-PDF temporary uploads were not removed")
        for route in ("/api/digest", "/api/focus", "/view/diff", "/download/package"):
            for suffix, headers in (("?token=wrong", {}), ("?" + parts.query, {"Origin": "https://example.invalid"}),
                                    ("?" + parts.query, {"Host": "example.invalid"})):
                try:
                    urlopen(Request(origin + route + suffix, headers=headers), timeout=10)
                    raise RuntimeError("Digest route accepted an invalid token, origin, or host")
                except HTTPError as error:
                    require(error.code == 403, "Unexpected digest authorization response")
        for private_path in ("/api/manifest", "/view/diff", "/view/before", "/view/after", "/api/digest", "/api/focus", "/download/package"):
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
            require(json.load(response) is None, "Default launcher skipped the start screen")
        origin = f"{parts.scheme}://{parts.netloc}"
        with urlopen(origin + "/api/status?" + parts.query, timeout=10) as response:
            require(json.load(response)["has_demo"], "Default launcher did not offer its optional example")
        request = Request(origin + "/api/demo?" + parts.query, data=b"{}",
                          headers={"Content-Type": "application/json", "Origin": origin}, method="POST")
        with urlopen(request, timeout=10) as response:
            require(json.load(response)["ok"], "Optional demo request failed")
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            with urlopen(origin + "/api/status?" + parts.query, timeout=10) as response:
                status = json.load(response)
            if not status["busy"]:
                require(not status["error"], f"Optional demo failed: {status['error']}")
                break
            time.sleep(.1)
        with urlopen(origin + "/api/manifest?" + parts.query, timeout=10) as response:
            require(json.load(response)["pairs"], "Optional demo did not open")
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
            app = bundle / "ReportLens.app"
            require(app.is_dir(), "Finder app is missing")
            subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
            subprocess.run([str(app / "Contents" / "MacOS" / "ReportLens"), "--check"], check=True)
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
        unchanged = json.loads(run("compare", "--before-pdf", demo / "before.pdf", "--after-pdf", demo / "before.pdf",
                                   "--output", root / "compare-unchanged", "--json"))
        unchanged_package = Path(unchanged["package"])
        check_digest(binary, unchanged_package, root / "digest-unchanged", env, context_words=0, expect_changes=False)
        check_focus(binary, unchanged_package, root, env)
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
                check_digest(binary, package, root / "digest-pdf", env, context_words=5)
                focus_root = root / "focus-pdf"
                focus_root.mkdir()
                check_focus(binary, package, focus_root, env)
                check_gui(binary, package, root, env, replacement_package=unchanged_package)
        # Existing native-LaTeX packages include their PDF; viewing/exporting
        # them must not invoke Git, Perl, latexdiff or a compiler.
        native = demo / "latex-review.reportlens"
        native_copy = root / "native-export.pdf"
        run("export", native, "--output", native_copy)
        check_pdf(native_copy)
        with zipfile.ZipFile(native) as contents:
            require(native_copy.read_bytes() == contents.read("diff.pdf"), "Native package export changed the embedded PDF")
        check_digest(binary, native, root / "digest-native", env)
        focus_native_root = root / "focus-native"
        focus_native_root.mkdir()
        check_focus(binary, native, focus_native_root, env)
        check_gui(binary, native, root / "native", env, replacement_package=unchanged_package)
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
    print("      package GUI/static/assets/save-package/inline-PDF/token checks; AI JSON/present; native package without TeX;")
    print("      digest PDF/HTML/JSON + original copies + overwrite refusal; changed/native/unchanged packages;")
    print("      digest HTTP authorization + immutable sessions across present; Git/PDF snapshots/cache;")
    print("      original-excerpts JSON and CLI PDF/HTML/JSON; removed GUI PDF downloads return 404;")
    print("      two-PDF GUI upload/compare/read/save-package and upload cleanup;")
    print("      unchanged inputs; license/provenance checks; start screen and optional demo with browser probe.")


if __name__ == "__main__":
    main()
