"""First-time users can compare their own PDFs through the local browser API."""
import json
import socket
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from unittest.mock import patch

from reportlab.pdfgen import canvas
from reportlens.server import make_server
from reportlens.service import Service
from reportlens.repository import Config


class PdfUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.start_server()
        self.pdfs = []
        for i, text in enumerate(('The sample is red.', 'The sample is green.')):
            path = self.root / f'{i}.pdf'
            document = canvas.Canvas(str(path), invariant=1)
            document.drawString(60, 700, text)
            document.save()
            self.pdfs.append(path.read_bytes())

    def start_server(self, config=None):
        self.service = Service(self.root / 'viewer', config)
        self.server = make_server(self.service)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base, self.token = self.server.url.split('/?token=')
    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def tearDown(self):
        self.stop_server()
        self.temp.cleanup()

    def post(self, before=None, after=None, **query):
        before = self.pdfs[0] if before is None else before
        after = self.pdfs[1] if after is None else after
        parameters = {'token': self.token, 'before_size': len(before),
                      'before_name': '舊 draft.pdf', 'after_name': 'new draft.pdf', **query}
        request = Request(self.base + '/api/compare-pdfs?' + urlencode(parameters),
                          data=before + after, headers={'Content-Type': 'application/octet-stream'})
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    def wait(self):
        deadline = time.monotonic() + 10
        while self.service.state['busy'] and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertFalse(self.service.state['busy'], 'Comparison did not finish')

    def test_browser_comparison_preserves_files_and_original_labels(self):
        self.assertEqual(self.post(), {'ok': True})
        self.wait()
        self.assertIsNone(self.service.state['error'])
        self.assertEqual(self.service.manifest['summary']['added_words'], 1)
        self.assertEqual(self.service.manifest['before']['label'], '舊 draft.pdf')
        self.assertEqual(self.service.manifest['after']['label'], 'new draft.pdf')
        for side, data in zip(('before', 'after'), self.pdfs):
            self.assertEqual((self.service.current / f'{side}.pdf').read_bytes(), data)
        self.assertTrue((self.service.root / 'pdf-comparison.reportlens').is_file())
        self.assertEqual(list((self.service.root / 'uploads').iterdir()), [])

    def test_bad_pdf_keeps_existing_review_and_allows_retry(self):
        self.post()
        self.wait()
        current = self.service.current
        self.post(before=b'This is not a PDF')
        self.wait()
        self.assertTrue(self.service.state['error'])
        self.assertEqual(self.service.current, current)
        self.assertEqual(list((self.service.root / 'uploads').iterdir()), [])
        self.post()
        self.wait()
        self.assertIsNone(self.service.state['error'])
        self.assertEqual(self.service.state['generation'], 2)

    def test_invalid_upload_metadata_and_oversize_are_rejected(self):
        for query in ({'before_size': 0}, {'before_size': 'oops'},
                      {'before_size': 999999999}, {'before_name': 'notes.txt'}):
            with self.subTest(query=query), self.assertRaises(HTTPError) as caught:
                self.post(**query)
            self.assertEqual(caught.exception.code, 400)
        with patch('reportlens.server.MAX_PDF_UPLOAD', 10):
            with self.assertRaises(HTTPError) as caught:
                self.post()
            self.assertEqual(caught.exception.code, 400)
        self.assertEqual(self.service.state['generation'], 0)

    def test_rejected_upload_is_consumed_before_returning_error(self):
        # Exercise the handler seam: Windows can reset the socket if it closes
        # with unread upload bytes, even after the error response was written.
        handler = object.__new__(self.server.RequestHandlerClass)
        body = b'not a pair of PDFs'
        handler.headers = {'Content-Length': str(len(body))}
        handler.path = '/api/compare-pdfs?before_size=0'
        handler.rfile = BytesIO(body)
        handler.connection = type('Connection', (), {'settimeout': lambda *_: None})()
        handler.authorized = lambda: True
        responses = []
        handler.respond = lambda data, **kwargs: responses.append((data, kwargs, handler.rfile.tell()))
        handler.do_POST()
        self.assertEqual(responses[0][1]['status'], 400)
        self.assertEqual(responses[0][2], len(body))
        self.assertEqual(handler.unread_body, 0)

    def test_pdf_upload_requires_viewer_token(self):
        with self.assertRaises(HTTPError) as caught:
            self.post(token='wrong')
        self.assertEqual(caught.exception.code, 403)

    def test_pdf_picker_works_in_a_native_latex_repository_viewer(self):
        self.stop_server()
        self.start_server(Config(repository=str(Path(__file__).parents[1]), source='report.tex'))
        self.assertEqual(self.service.pdf_layout, 'latex')
        self.post()
        self.wait()
        self.assertIsNone(self.service.state['error'])
        self.assertEqual(self.service.manifest['pdf_export']['layout'], 'merged')
        self.assertEqual(self.service.pdf_layout, 'latex', 'Repository comparisons must retain their native layout')

    def test_interrupted_upload_is_removed_and_viewer_stays_ready(self):
        address = self.server.server_address
        query = urlencode({'token': self.token, 'before_size': 100})
        with socket.create_connection(address, timeout=5) as connection:
            connection.sendall((f'POST /api/compare-pdfs?{query} HTTP/1.0\r\n'
                                f'Host: 127.0.0.1:{address[1]}\r\nContent-Length: 200\r\n\r\n').encode() + b'incomplete')
            connection.shutdown(socket.SHUT_WR)
            response = b''
            while data := connection.recv(4096):
                response += data
        self.assertIn(b'400 Bad Request', response)
        self.assertIn(b'upload was interrupted', response)
        self.assertEqual(list((self.service.root / 'uploads').iterdir()), [])
        self.assertEqual(self.service.state['generation'], 0)
        self.assertFalse(self.service.state['busy'])

    def test_explicit_demo_is_optional(self):
        with urlopen(self.server.url.replace('/?', '/api/status?')) as response:
            self.assertFalse(json.load(response)['has_demo'])
        request = Request(self.base + '/api/demo?token=' + self.token, data=b'{}')
        with self.assertRaises(HTTPError) as caught:
            urlopen(request)
        self.assertEqual(caught.exception.code, 400)

