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
        self.service.activate(directory, {})

    def test_reader_is_inline_and_download_remains_attachment(self):
        content = b'%PDF-1.7\nprepared comparison bytes\n%%EOF'
        self.activate('one', content)
        for route, disposition in [('/view/diff', 'inline'), ('/download/diff', 'attachment')]:
            with self.subTest(route=route):
                with urlopen(self.base + route + '?token=' + self.token) as response:
                    self.assertEqual(response.read(), content)
                    self.assertEqual(response.headers['Content-Type'], 'application/pdf')
                    self.assertEqual(response.headers['Content-Disposition'], f'{disposition}; filename="diff.pdf"')
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(response.headers['Referrer-Policy'], 'no-referrer')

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
