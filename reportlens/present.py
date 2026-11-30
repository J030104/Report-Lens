"""Refresh a running loopback viewer without giving it report source access."""
import json
from pathlib import Path
import time
from urllib.parse import urlsplit, parse_qs
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError, HTTPError


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def present_package(package, session, timeout=120):
    if not 0 < timeout <= 3600:
        raise ValueError("Timeout must be between 0 and 3600 seconds.")
    data = json.loads(Path(session).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("url"), str):
        raise ValueError("Session must contain a ReportLens loopback URL.")
    url = urlsplit(data["url"])
    token = parse_qs(url.query).get("token", [""])[0]
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or not url.port
            or url.username or url.password or url.path != "/" or not token):
        raise ValueError("Session must contain a ReportLens loopback URL.")
    origin = f"http://127.0.0.1:{url.port}"
    # Never route report bytes through an environment HTTP proxy or redirects.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    deadline = time.monotonic() + timeout

    def request(path, payload=None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("Timed out waiting for viewer; check its status before retrying.")
        req = Request(origin + path, data=payload,
                      headers={"X-ReportLens-Token": token, "Content-Type": "application/octet-stream"})
        try:
            with opener.open(req, timeout=min(remaining, 30)) as response:
                return json.load(response)
        except HTTPError as error:
            try:
                detail = json.loads(error.read()).get("error", str(error.code))
            except ValueError:
                detail = str(error.code)
            raise RuntimeError(f"Viewer rejected the request: {detail}") from error
        except URLError as error:
            raise RuntimeError("Viewer is unavailable; start gui --session-file again.") from error

    status = request("/api/status")
    if status["busy"]:
        raise RuntimeError("Viewer is busy; wait for its current comparison before presenting another.")
    generation = status["generation"]
    from .package import MAX_PACKAGE
    path = Path(package)
    if path.stat().st_size > MAX_PACKAGE:
        raise ValueError("Comparison package is too large.")
    request("/api/open", path.read_bytes())
    while True:
        status = request("/api/status")
        if not status["busy"]:
            if status.get("error"):
                raise RuntimeError(status["error"])
            if status["generation"] > generation:
                expected = generation + 1
                if status["generation"] != expected:
                    raise RuntimeError("Viewer changed concurrently; use one present writer and disable commit monitoring.")
                manifest = request("/api/manifest")
                if manifest.get("session") != expected:
                    raise RuntimeError("Viewer changed concurrently; use one present writer and disable commit monitoring.")
                return {"generation": manifest["session"], "summary": manifest["summary"]}
        time.sleep(min(0.1, max(0, deadline-time.monotonic())))
