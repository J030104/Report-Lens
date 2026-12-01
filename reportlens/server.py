"""Loopback-only GUI. Capability token, host checks and no external resources."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, urlparse
import hmac
import json
import mimetypes
import os
import secrets
import signal
import tempfile
import threading
import uuid
import webbrowser

from .package import MAX_PACKAGE, save_package

MAX_DIGEST_JSON = 64 * 1024 * 1024
MAX_FOCUS_JSON = 64 * 1024 * 1024
MAX_PDF_UPLOAD = 128 * 1024 * 1024


class LoopbackHTTPServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer resolves a display hostname through reverse DNS. This
        # numeric loopback-only listener needs no name lookup, which can block
        # startup on hosts with slow or unavailable resolver configuration.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def make_server(service, port=0):
    token = secrets.token_urlsafe(32)
    web_root = Path(__file__).parent / "web"
    digest_root = service.root / "digests" / uuid.uuid4().hex
    digest_lock = threading.Lock()
    focus_root = service.root / "focused" / uuid.uuid4().hex
    focus_lock = threading.Lock()

    def digest_file(session, pdf=False):
        if session not in service.sessions:
            raise ValueError("Comparison session is unavailable; open a comparison first.")
        from .digest import build_digest, export_digest_pdf, validate_digest, DIGEST_VERSION
        directory, manifest = service.sessions[session]
        with digest_lock:
            cache = digest_root / f"{session}-v{DIGEST_VERSION}"
            data_file = cache / "changes.json"
            if not data_file.is_file():
                data = build_digest(directory, manifest)
                validate_digest(data)
                payload = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
                if len(payload) > MAX_DIGEST_JSON:
                    raise ValueError("The changes-only review exceeds the 64 MB viewer limit. Use the full report views or Read inline diff.")
                cache.mkdir(parents=True, exist_ok=True)
                temporary = data_file.with_suffix(".partial")
                temporary.write_bytes(payload)
                temporary.replace(data_file)
            if not pdf:
                return data_file
            target = cache / "changes.pdf"
            if not target.is_file():
                data = json.loads(data_file.read_text(encoding="utf-8"))
                validate_digest(data)
                # This download may be shared. Never embed the live viewer's
                # capability token or machine-local URLs in the PDF.
                temporary = target.with_suffix(".partial.pdf")
                try:
                    export_digest_pdf(data, temporary)
                    temporary.replace(target)
                finally:
                    temporary.unlink(missing_ok=True)
            return target

    def focus_file(session, pdf=False):
        if session not in service.sessions:
            raise ValueError("Comparison session is unavailable; open a comparison first.")
        from .focus import build_focused
        from .focus_export import export_focused_pdf, validate_focused
        directory, manifest = service.sessions[session]
        with focus_lock:
            cache = focus_root / f"{session}-v1"
            data_file = cache / "focused.json"
            if not data_file.is_file():
                data = build_focused(directory, manifest)
                validate_focused(data)
                payload = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
                if len(payload) > MAX_FOCUS_JSON:
                    raise ValueError("The original excerpts exceed the 64 MB viewer limit. Use the focus CLI command or Full diff.")
                cache.mkdir(parents=True, exist_ok=True)
                temporary = data_file.with_suffix(".partial")
                temporary.write_bytes(payload)
                temporary.replace(data_file)
            if not pdf:
                return data_file
            target = cache / "focused.pdf"
            if not target.is_file():
                data = json.loads(data_file.read_text(encoding="utf-8"))
                validate_focused(data)
                temporary = target.with_suffix(".partial.pdf")
                try:
                    # Shareable downloads must not contain this viewer's token.
                    export_focused_pdf(data, directory, temporary)
                    temporary.replace(target)
                finally:
                    temporary.unlink(missing_ok=True)
            return target

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Do not put capability tokens in access logs.

        def read_body(self, size):
            chunk = self.rfile.read(size)
            self.unread_body -= len(chunk)
            return chunk

        def discard_body(self):
            # Closing a socket with unread request bytes can reset the client's
            # connection on Windows and hide our actionable JSON error. Drain
            # small rejected requests, bounded in both bytes and time.
            remaining = getattr(self, "unread_body", 0)
            if not 0 < remaining <= 1024 * 1024:
                return
            self.connection.settimeout(.5)
            try:
                while self.unread_body:
                    if not self.read_body(min(self.unread_body, 65536)):
                        break
            except (OSError, TimeoutError):
                pass

        def respond(self, data, mime="application/json", status=200, filename=None, inline=False):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            if filename:
                disposition = "inline" if inline else "attachment"
                self.send_header("Content-Disposition", f'{disposition}; filename="{filename}"')
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def authorized(self):
            expected_host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != expected_host:
                self.respond({"error": "Invalid local host"}, status=403); return False
            origin = self.headers.get("Origin")
            if origin and origin != f"http://{expected_host}":
                self.respond({"error": "Cross-origin access is disabled"}, status=403); return False
            query = parse_qs(urlparse(self.path).query)
            supplied = self.headers.get("X-ReportLens-Token", query.get("token", [""])[0])
            # Static CSS/JS contain no user data. Everything else needs a token.
            public_static = self.command == "GET" and urlparse(self.path).path in ("/app.js", "/style.css")
            if not public_static and not hmac.compare_digest(supplied, token):
                self.respond({"error": "Open the full local URL printed by ReportLens"}, status=403); return False
            return True

        def do_GET(self):
            if not self.authorized(): return
            path = urlparse(self.path).path
            try:
                if path in ("/", "/app.js", "/style.css"):
                    file = web_root / ("index.html" if path == "/" else path[1:])
                    self.respond(file.read_bytes(), {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}[file.suffix])
                elif path == "/api/status":
                    self.respond({**service.state, "monitor": service.monitor, "has_repository": bool(service.repo),
                                  "has_demo": bool(service.demo_package and service.demo_package.is_file())})
                elif path == "/api/versions":
                    versions = service.repo.versions(False) if service.repo else []
                    relevant = service.repo.versions() if service.repo else []
                    self.respond({"versions": versions, "defaults": relevant[:2]})
                elif path == "/api/digest":
                    session = int(parse_qs(urlparse(self.path).query).get("session", [service.state["generation"]])[0])
                    self.respond(digest_file(session).read_bytes())
                elif path == "/api/focus":
                    session = int(parse_qs(urlparse(self.path).query).get("session", [service.state["generation"]])[0])
                    self.respond(focus_file(session).read_bytes())
                elif path == "/api/manifest":
                    self.respond({**service.manifest, "session": service.state["generation"]} if service.manifest else None)
                elif path.startswith("/assets/"):
                    _, _, session, image_name = path.split("/", 3)
                    directory, _ = service.sessions[int(session)]
                    if not image_name.replace("-", "").replace(".", "").isalnum():
                        raise ValueError("Invalid image request")
                    file = directory / "assets" / image_name
                    if file.suffix != ".png" or not file.is_file():
                        raise ValueError("Page image is unavailable")
                    self.respond(file.read_bytes(), "image/png")
                elif path.startswith("/download/") or path in ("/view/diff", "/view/before", "/view/after"):
                    session = int(parse_qs(urlparse(self.path).query).get("session", [service.state["generation"]])[0])
                    directory, _ = service.sessions[session]
                    if not directory: raise ValueError("No comparison is open")
                    kind = path.rsplit("/", 1)[-1]
                    if kind == "focus":
                        self.respond(focus_file(session, pdf=True).read_bytes(), "application/pdf", filename="focused.pdf")
                    elif kind == "digest":
                        self.respond(digest_file(session, pdf=True).read_bytes(), "application/pdf", filename="changes.pdf")
                    elif kind == "package":
                        file = directory / "download.reportlens"
                        if not file.is_file(): save_package(directory, file)
                        self.respond(file.read_bytes(), "application/zip", filename="comparison.reportlens")
                    elif kind in ("diff", "before", "after"):
                        file = directory / f"{kind}.pdf"
                        if not file.is_file(): raise ValueError("This package does not contain a diff PDF")
                        self.respond(file.read_bytes(), "application/pdf", filename=f"{kind}.pdf", inline=path in ("/view/diff", "/view/before", "/view/after"))
                    else:
                        raise ValueError("Unknown download")
                else:
                    self.respond({"error": "Not found"}, status=404)
            except Exception as error:
                self.respond({"error": str(error)}, status=400)

        def do_POST(self):
            try:
                self.unread_body = max(0, int(self.headers.get("Content-Length", "0")))
            except ValueError:
                self.unread_body = 0
            if not self.authorized():
                self.discard_body()
                return
            path = urlparse(self.path).path
            try:
                length = int(self.headers.get("Content-Length", "0"))
                limit = MAX_PACKAGE if path == "/api/open" else MAX_PDF_UPLOAD * 2 if path == "/api/compare-pdfs" else 16384
                if length <= 0 or length > limit:
                    raise ValueError("Choose two PDFs up to 128 MB each." if path == "/api/compare-pdfs" else "Empty or oversized request")
                if path == "/api/compare-pdfs":
                    if service.state["busy"]:
                        raise ValueError("Wait for the current comparison to finish.")
                    query = parse_qs(urlparse(self.path).query)
                    try:
                        before_size = int(query.get("before_size", [""])[0])
                    except ValueError as error:
                        raise ValueError("Choose both the Before and After PDF files again.") from error
                    after_size = length - before_size
                    if not 0 < before_size <= MAX_PDF_UPLOAD or not 0 < after_size <= MAX_PDF_UPLOAD:
                        raise ValueError("Choose two nonempty PDFs up to 128 MB each.")
                    labels = []
                    for side in ("before", "after"):
                        label = query.get(side + "_name", [side + ".pdf"])[0].replace("\\", "/").rsplit("/", 1)[-1]
                        if not label.lower().endswith(".pdf") or len(label) > 1024 or any(ord(c) < 32 for c in label):
                            raise ValueError("Choose a .pdf file for both Before and After.")
                        labels.append(label)
                    uploads = service.root / "uploads"
                    uploads.mkdir(exist_ok=True)
                    # The browser sends two raw file streams together, avoiding
                    # multipart/base64 copies of large reports in memory.
                    staged = tempfile.TemporaryDirectory(prefix="pdf-", dir=uploads)
                    try:
                        paths = [Path(staged.name) / f"{side}.pdf" for side in ("before", "after")]
                        self.connection.settimeout(60)
                        for file, size in zip(paths, (before_size, after_size)):
                            with file.open("wb") as stream:
                                remaining = size
                                while remaining:
                                    chunk = self.read_body(min(remaining, 1024 * 1024))
                                    if not chunk:
                                        raise ValueError("The PDF upload was interrupted. Choose the files and try again.")
                                    stream.write(chunk)
                                    remaining -= len(chunk)
                        def compare_uploaded(staged=staged):
                            try:
                                service.compare_files(*paths, before_label=labels[0], after_label=labels[1], pdf_layout="merged")
                            finally:
                                staged.cleanup()
                        service.execute(compare_uploaded)
                    except Exception:
                        staged.cleanup()
                        raise
                elif path == "/api/open":
                    if service.state["busy"]: raise ValueError("Wait for the current comparison to finish")
                    uploads = service.root / "uploads"; uploads.mkdir(exist_ok=True)
                    file = uploads / f"{uuid.uuid4().hex}.reportlens"
                    with file.open("wb") as stream:
                        remaining = length
                        while remaining:
                            chunk = self.read_body(min(remaining, 1024*1024))
                            if not chunk: raise ValueError("Incomplete upload")
                            stream.write(chunk); remaining -= len(chunk)
                    def open_uploaded():
                        try: service.open_package(file)
                        finally: file.unlink(missing_ok=True)
                    service.execute(open_uploaded)
                else:
                    data = json.loads(self.read_body(length))
                    if path == "/api/compare":
                        before, after = data.get("before"), data.get("after")
                        if before is not None and not isinstance(before, str) or after is not None and not isinstance(after, str):
                            raise ValueError("Revisions must be strings")
                        service.execute(lambda: service.compare_git(before or None, after or None))
                    elif path == "/api/monitor":
                        if not service.repo: raise ValueError("No repository configured")
                        service.monitor = data.get("enabled") is True
                    elif path == "/api/demo":
                        if not service.demo_package or not service.demo_package.is_file():
                            raise ValueError("The example is unavailable in this installation. Choose two PDFs to begin.")
                        service.execute(lambda: service.open_package(service.demo_package))
                    else:
                        raise ValueError("Unknown action")
                self.respond({"ok": True})
            except Exception as error:
                self.discard_body()
                self.respond({"error": str(error)}, status=400)

    server = LoopbackHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.url = f"http://127.0.0.1:{server.server_port}/?token={token}"
    return server


def serve(service, port=0, open_browser=True, session_file=None):
    server = make_server(service, port)
    session = None
    session_identity = None
    session_written = False
    previous_sigterm = None

    def stop_requested(_signum, _frame):
        raise KeyboardInterrupt

    try:
        # Background-process tools normally send SIGTERM. Route it through the
        # same cleanup as Ctrl+C; only the main thread can install handlers.
        if threading.current_thread() is threading.main_thread():
            previous_sigterm = signal.signal(signal.SIGTERM, stop_requested)
        session = Path(session_file).resolve() if session_file else None
        if session:
            session.parent.mkdir(parents=True, exist_ok=True)
            # Never truncate a report or another viewer's capability file.
            try:
                stream = session.open("x", encoding="utf-8")
            except FileExistsError as error:
                raise ValueError(
                    f"Session file already exists: {session}. If its viewer is running, "
                    "use that session with present. If it has stopped, choose a new "
                    "--session-file path or remove only the stale session file."
                ) from error
            with stream:
                info = os.fstat(stream.fileno())
                session_identity = (info.st_dev, info.st_ino)
                session.chmod(0o600)
                json.dump({"url": server.url}, stream)
            session_written = True
        print(f"ReportLens is ready: {server.url}", flush=True)
        print("Keep this process running for the GUI and commit monitoring. Ctrl+C stops it.", flush=True)
        threading.Thread(target=service.monitor_loop, daemon=True).start()
        if open_browser:
            webbrowser.open(server.url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.stop.set()
        server.server_close()
        if session_identity is not None:
            try:
                info = session.stat()
                if (info.st_dev, info.st_ino) == session_identity:
                    content = json.loads(session.read_text(encoding="utf-8")) if session_written else None
                    if not session_written or isinstance(content, dict) and content.get("url") == server.url:
                        session.unlink()
            except (OSError, ValueError):
                pass
        if previous_sigterm is not None:
            signal.signal(signal.SIGTERM, previous_sigterm)
