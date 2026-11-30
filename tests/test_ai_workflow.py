import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler

from reportlens.present import present_package
from reportlens.server import make_server, serve
from reportlens.service import Service

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples/public-demo/garden-review.reportlens'


class AIWorkflowTests(unittest.TestCase):
    def test_present_refreshes_same_viewer_and_reports_errors(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            service = Service(root / 'viewer')
            server = make_server(service)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            session = root / 'viewer.json'
            session.write_text(json.dumps({'url': server.url}))
            try:
                first = present_package(DEMO, session, 20)
                second = present_package(DEMO, session, 20)
                self.assertEqual(first['generation'], 1)
                self.assertEqual(second['generation'], 2)
                self.assertIn('summary', second)
                corrupt = root / 'bad.reportlens'
                corrupt.write_bytes(b'not a zip')
                with self.assertRaises(RuntimeError):
                    present_package(corrupt, session, 20)
                self.assertEqual(service.state['generation'], 2)
            finally:
                service.stop.set()
                server.shutdown()
                server.server_close()
                thread.join()

    def test_session_rejects_non_loopback_destination(self):
        with TemporaryDirectory() as folder:
            session = Path(folder) / 'session.json'
            for url in ['https://example.com/?token=x', 'http://localhost:8/?token=x',
                        'http://127.0.0.1:8/else?token=x']:
                session.write_text(json.dumps({'url': url}))
                with self.assertRaises(ValueError):
                    present_package(DEMO, session)

    def test_compare_emits_single_json_with_real_artifacts(self):
        from reportlens.package import load_package
        with TemporaryDirectory() as folder:
            root = Path(folder)
            load_package(DEMO, root / 'input')
            result = subprocess.run([sys.executable, '-m', 'reportlens', 'compare',
                '--before-pdf', str(root / 'input/before.pdf'),
                '--after-pdf', str(root / 'input/after.pdf'),
                '--output', str(root / 'output'), '--json'],
                capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            for key in ('package', 'pdf', 'manifest'):
                self.assertTrue(Path(data[key]).is_absolute())
                self.assertTrue(Path(data[key]).is_file())

    @unittest.skipIf(os.name == "nt", "Windows terminate does not deliver Python SIGTERM handlers")
    def test_gui_sigterm_removes_session_and_allows_restart(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            session = root / "session.json"
            command = [sys.executable, "-m", "reportlens", "gui", "--no-browser",
                       "--session-file", str(session), "--output", str(root / "viewer")]
            for attempt in range(2):
                with self.subTest(attempt=attempt):
                    process = subprocess.Popen(command, stdout=subprocess.PIPE,
                                               stderr=subprocess.PIPE, text=True)
                    try:
                        deadline = time.monotonic() + 10
                        ready = False
                        opener = build_opener(ProxyHandler({}))
                        while time.monotonic() < deadline and process.poll() is None:
                            try:
                                session_url = json.loads(session.read_text())["url"]
                                remaining = deadline - time.monotonic()
                                if remaining <= 0:
                                    break
                                # The session file is written before startup is
                                # printed. Wait for the real request loop so an
                                # immediate SIGTERM cannot interrupt that gap.
                                with opener.open(session_url.replace("/?", "/api/status?"),
                                                 timeout=min(1, remaining)) as response:
                                    state = json.load(response)
                                    ready = response.status == 200 and state["generation"] == 0 and not state["busy"]
                            except (OSError, ValueError, KeyError):
                                pass
                            if ready:
                                break
                            time.sleep(0.02)
                        if not ready:
                            if process.poll() is None:
                                process.kill()
                            stdout, stderr = process.communicate(timeout=10)
                            self.fail(f"GUI did not serve authenticated status; exit={process.returncode}; "
                                      f"stdout={stdout!r}; stderr={stderr!r}")
                        self.assertEqual(session.stat().st_mode & 0o777, 0o600)
                        process.terminate()
                        stdout, stderr = process.communicate(timeout=10)
                        self.assertEqual(process.returncode, 0, stderr)
                        self.assertIn("ReportLens is ready:", stdout)
                        self.assertFalse(session.exists(), "Normal termination left a stale session")
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.communicate(timeout=10)

    def test_existing_session_is_preserved_and_server_is_closed(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            session = root / "session.json"
            session.write_text("another viewer's session", encoding="utf-8")
            service = Service(root / "viewer")
            server = Mock(url="http://127.0.0.1:1234/?token=test")
            previous = signal.getsignal(signal.SIGTERM)
            with patch("reportlens.server.make_server", return_value=server):
                with self.assertRaisesRegex(ValueError, "Session file already exists.*new.*stale"):
                    serve(service, open_browser=False, session_file=session)
            self.assertEqual(session.read_text(), "another viewer's session")
            server.server_close.assert_called_once()
            self.assertTrue(service.stop.is_set())
            self.assertEqual(signal.getsignal(signal.SIGTERM), previous)

    def test_browser_start_failure_cleans_session_and_server(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            session = root / "session.json"
            service = Service(root / "viewer")
            server = Mock(url="http://127.0.0.1:1234/?token=test")
            previous = signal.getsignal(signal.SIGTERM)
            with patch("reportlens.server.make_server", return_value=server), \
                    patch("reportlens.server.webbrowser.open", side_effect=OSError("browser failed")), \
                    patch("builtins.print"):
                with self.assertRaisesRegex(OSError, "browser failed"):
                    serve(service, session_file=session)
            self.assertFalse(session.exists())
            server.server_close.assert_called_once()
            server.serve_forever.assert_not_called()
            self.assertTrue(service.stop.is_set())
            self.assertEqual(signal.getsignal(signal.SIGTERM), previous)

    def test_present_rejects_concurrent_generation_changes(self):
        with TemporaryDirectory() as folder:
            session = Path(folder) / "session.json"
            session.write_text(json.dumps({"url": "http://127.0.0.1:1234/?token=test"}))
            for completed, manifest_generation in ((2, 2), (1, 2)):
                with self.subTest(completed=completed, manifest=manifest_generation):
                    # A second writer can finish before the completion poll, or
                    # between that poll and fetching the displayed manifest.
                    values = [
                        {"busy": False, "generation": 0},
                        {"ok": True},
                        {"busy": False, "generation": completed},
                        {"session": manifest_generation, "summary": {"other": "comparison"}},
                    ]
                    opener = Mock()
                    opener.open.side_effect = [io.BytesIO(json.dumps(value).encode()) for value in values]
                    with patch("reportlens.present.build_opener", return_value=opener):
                        with self.assertRaisesRegex(RuntimeError, "changed concurrently"):
                            present_package(DEMO, session, 10)

    def test_loopback_server_works_without_reverse_dns(self):
        with TemporaryDirectory() as folder:
            service = Service(Path(folder) / "viewer")
            # Even an unavailable resolver must not delay or prevent a numeric
            # loopback listener from starting or serving authenticated requests.
            with patch("socket.getfqdn", side_effect=AssertionError("Unexpected FQDN lookup")), \
                    patch("socket.gethostbyaddr", side_effect=AssertionError("Unexpected reverse DNS")):
                server = make_server(service)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                opener = build_opener(ProxyHandler({}))
                try:
                    self.assertEqual(server.server_address[0], "127.0.0.1")
                    self.assertEqual(server.server_name, "127.0.0.1")
                    with opener.open(server.url.replace("/?", "/api/status?"), timeout=2) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(json.load(response)["generation"], 0)
                    with self.assertRaises(HTTPError) as rejected:
                        opener.open(f"http://127.0.0.1:{server.server_port}/api/status", timeout=2)
                    self.assertEqual(rejected.exception.code, 403)
                finally:
                    service.stop.set()
                    server.shutdown()
                    server.server_close()
                    thread.join()
