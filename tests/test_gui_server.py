"""The full-report reader serves the prepared PDF within loopback boundaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from reportlens.server import make_server
from reportlens.service import Service


class InlinePdfTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.service = Service(self.temp.name)
        self.server = make_server(self.service)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = self.server.url.split('/?')[0]
        self.token = self.server.url.split('token=')[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def activate(self, name, pdf):
        directory = Path(self.temp.name) / name
        directory.mkdir()
        (directory / 'diff.pdf').write_bytes(pdf)
        for side in ('before', 'after'):
            (directory / f'{side}.pdf').write_bytes(b'%PDF original ' + side.encode())
        self.service.activate(directory, {})

    def test_full_report_and_source_readers_remain_inline(self):
        content = b'%PDF-1.7\nprepared comparison bytes\n%%EOF'
        self.activate('one', content)
        for side in ('diff', 'before', 'after'):
            with self.subTest(side=side):
                with urlopen(self.base + '/view/' + side + '?token=' + self.token) as response:
                    expected = content if side == 'diff' else b'%PDF original ' + side.encode()
                    self.assertEqual(response.read(), expected)
                    self.assertEqual(response.headers['Content-Type'], 'application/pdf')
                    self.assertEqual(response.headers['Content-Disposition'], f'inline; filename="{side}.pdf"')
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(response.headers['Referrer-Policy'], 'no-referrer')

    def test_pdf_download_routes_are_removed_even_with_a_valid_viewer_session(self):
        self.activate('one', b'%PDF full comparison')
        for kind in ('diff', 'before', 'after', 'focus', 'digest'):
            for session in (1, 999):
                with self.subTest(kind=kind, session=session):
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(f'{self.base}/download/{kind}?session={session}&token={self.token}')
                    self.assertEqual(caught.exception.code, 404)
                    self.assertNotIn(b'%PDF', caught.exception.read())

    def test_start_screen_keeps_full_reader_without_pdf_export_controls(self):
        with urlopen(self.server.url) as response:
            html = response.read()
        self.assertIn(b'id="read-pdf"', html)
        self.assertIn(b'id="download-package"', html)
        self.assertNotIn(b'id="download-pdf"', html)
        self.assertNotIn(b'Export PDF', html)

    def test_open_reader_stays_bound_to_its_generation(self):
        self.activate('one', b'%PDF original comparison')
        self.activate('two', b'%PDF newer comparison')
        with urlopen(self.base + '/view/diff?session=1&token=' + self.token) as response:
            self.assertEqual(response.read(), b'%PDF original comparison')
        with urlopen(self.base + '/view/diff?token=' + self.token) as response:
            self.assertEqual(response.read(), b'%PDF newer comparison')

    def test_reader_requires_token_and_rejects_external_origin_or_host(self):
        self.activate('one', b'%PDF synthetic')
        for query, headers in [('', {}), ('?token=wrong', {}),
                               ('?token=' + self.token, {'Origin': 'https://example.com'}),
                               ('?token=' + self.token, {'Host': 'example.com'})]:
            with self.subTest(query=query, headers=headers):
                with self.assertRaises(HTTPError) as caught:
                    urlopen(Request(self.base + '/view/diff' + query, headers=headers))
                self.assertEqual(caught.exception.code, 403)

    def test_reader_does_not_expose_other_paths(self):
        self.activate('one', b'%PDF synthetic')
        for route, expected in [('/view/unknown', 404), ('/view/package', 404),
                                ('/view/diff?session=999&', 400)]:
            with self.subTest(route=route):
                separator = '' if route.endswith('&') else '?'
                with self.assertRaises(HTTPError) as caught:
                    urlopen(self.base + route + separator + 'token=' + self.token)
                self.assertEqual(caught.exception.code, expected)
