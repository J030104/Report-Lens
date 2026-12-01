"""Original-excerpt commands, session boundaries and browser rendering behavior."""
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, build_opener, ProxyHandler

import pdfplumber
from reportlab.pdfgen import canvas

from reportlens.package import save_package
from reportlens.present import present_package
from reportlens.server import make_server
from reportlens.service import Service

ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attributes):
        if tag == 'a':
            self.hrefs.extend(value for name, value in attributes if name == 'href' and value)


class FocusCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory(prefix='reportlens-focus-fixture-')
        cls.root = Path(cls.temp.name)
        for side in ('before', 'after'):
            pdf = canvas.Canvas(str(cls.root / f'{side}.pdf'), pagesize=(500, 650), invariant=1)
            for page in range(1, 4):
                pdf.setFont('Times-Roman', 13)
                pdf.drawString(40, 580, f'Chapter {page}: unchanged heading')
                pdf.drawString(40, 470, 'Stable preceding context is retained nearby.')
                interval = 'daily' if side == 'after' and page == 2 else 'weekly'
                pdf.drawString(40, 450, f'Calibration interval is {interval}.')
                pdf.drawString(40, 430, 'Stable following context is retained nearby.')
                pdf.drawString(40, 160, 'Unrelated conclusion stays in the original report.')
                pdf.showPage()
            pdf.save()
        service = Service(cls.root / 'comparison')
        service.compare_files(cls.root / 'before.pdf', cls.root / 'after.pdf')
        cls.package = service.root / 'pdf-comparison.reportlens'
        (service.current / 'diff.pdf').unlink()
        cls.legacy = save_package(service.current, cls.root / 'legacy-without-diff.reportlens')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.output = TemporaryDirectory(prefix='reportlens-focus-review-')
        self.addCleanup(self.output.cleanup)
        self.destination = Path(self.output.name)

    def invoke(self, package, output, *arguments):
        env = os.environ.copy()
        env['PATH'] = str(self.destination / 'no-external-tools')
        return subprocess.run([sys.executable, '-m', 'reportlens', 'focus', str(package),
                               '--output', str(output), *arguments], cwd=ROOT, env=env,
                              capture_output=True, text=True, encoding='utf-8', timeout=90)

    def test_real_cli_outputs_original_regions_and_complete_offline_links(self):
        original = hashlib.sha256(self.package.read_bytes()).hexdigest()
        result = self.invoke(self.package, self.destination / 'review', '--json', '--context-points', '18.5')
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = json.loads(result.stdout)
        self.assertEqual(paths['context_points'], 18.5)
        self.assertEqual(paths['mode'], 'original-pairs')
        for key in ('pdf', 'html', 'manifest', 'before_pdf', 'after_pdf', 'full_pdf'):
            self.assertTrue(Path(paths[key]).is_absolute())
            self.assertTrue(Path(paths[key]).is_file())
        data = json.loads(Path(paths['manifest']).read_text())
        self.assertEqual(data['format'], 'reportlens-focus')
        self.assertEqual(data['summary'], paths['summary'])
        self.assertTrue(data['entries'])
        for entry in data['entries']:
            for snippet in entry['snippets']:
                self.assertEqual(snippet['page'], 2)
                self.assertLess(snippet['bbox'][3] - snippet['bbox'][1], 250)
        with pdfplumber.open(paths['pdf']) as document:
            text = '\n'.join(page.extract_text() or '' for page in document.pages)
        self.assertIn('weekly', text)
        self.assertIn('daily', text)
        # Vector clipping preserves appearance, not redaction; some extractors
        # can still recover source text outside a visible crop.
        self.assertIn('Visual crops, not redaction', text)
        links = Links(); links.feed(Path(paths['html']).read_text())
        self.assertTrue(any('#page=2' in href for href in links.hrefs))
        for href in links.hrefs:
            split = urlsplit(href)
            self.assertFalse(split.scheme)
            self.assertFalse(split.netloc)
            if split.path:
                self.assertTrue((Path(paths['directory']) / unquote(split.path)).is_file(), href)
        self.assertEqual(hashlib.sha256(self.package.read_bytes()).hexdigest(), original)

    def test_legacy_package_without_full_pdf_still_exports(self):
        result = self.invoke(self.legacy, self.destination / 'legacy', '--json', '--context-points', '0')
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = json.loads(result.stdout)
        self.assertIsNone(paths['full_pdf'])
        self.assertNotIn('href="full-diff.pdf', Path(paths['html']).read_text())
        self.assertTrue(Path(paths['pdf']).is_file())

    def test_invalid_context_and_existing_output_are_preserved(self):
        for context in ('-1', '145', 'nan', 'inf', 'hello'):
            with self.subTest(context=context):
                result = self.invoke(self.package, self.destination / 'invalid', '--context-points', context)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.destination / 'invalid').exists())
        target = self.destination / 'existing'; target.mkdir()
        (target / 'keep.txt').write_text('keep')
        result = self.invoke(self.package, target)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((target / 'keep.txt').read_text(), 'keep')
        result = self.invoke(self.package, self.package)
        self.assertNotEqual(result.returncode, 0)

    def test_failed_export_does_not_publish_partial_folder(self):
        from reportlens.cli import _write_focus
        target = self.destination / 'failed'
        with patch('reportlens.focus_export.export_focused_pdf', side_effect=RuntimeError('Synthetic export failure')):
            with self.assertRaisesRegex(RuntimeError, 'Synthetic'):
                _write_focus(self.package, target, 24)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.destination.glob('.reportlens-focus-*')), [])

    def test_present_refreshes_focused_data_while_old_session_stays_available(self):
        service = Service(self.destination / 'viewer')
        server = make_server(service)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        session = self.destination / 'session.json'; session.write_text(json.dumps({'url': server.url}))
        opener = build_opener(ProxyHandler({}))
        def focused(number):
            address = server.url.replace('/?', f'/api/focus?session={number}&')
            with opener.open(address, timeout=30) as response:
                return json.load(response)
        try:
            first = present_package(self.package, session, 30)
            old = focused(first['generation'])
            second = present_package(self.legacy, session, 30)
            current = focused(second['generation'])
            self.assertEqual(second['generation'], first['generation'] + 1)
            self.assertEqual(current['summary'], old['summary'])
            self.assertEqual(focused(first['generation']), old)
        finally:
            service.stop.set(); server.shutdown(); server.server_close(); thread.join()


class FocusServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.service = Service(self.temp.name)
        directory = Path(self.temp.name) / 'snapshot'; directory.mkdir()
        (directory / 'before.pdf').write_bytes(b'%PDF before')
        (directory / 'after.pdf').write_bytes(b'%PDF after')
        self.service.activate(directory, {'label': 'snapshot'})
        self.exports = []
        def export(data, source, target, **kwargs):
            self.exports.append((source, kwargs)); Path(target).write_bytes(b'%PDF focused')
        self.focus = SimpleNamespace(build_focused=Mock(return_value={
            'format': 'reportlens-focus', 'version': 1, 'entries': [], 'notes': [], 'mode': 'original-pairs'}))
        self.export = SimpleNamespace(validate_focused=Mock(), export_focused_pdf=Mock(side_effect=export))
        self.modules = patch.dict(sys.modules, {'reportlens.focus': self.focus, 'reportlens.focus_export': self.export})
        self.modules.start(); self.addCleanup(self.modules.stop)
        self.server = make_server(self.service)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True); self.thread.start()
        self.addCleanup(self.stop)
        self.base = self.server.url.split('/?')[0]; self.token = self.server.url.split('token=')[1]
        self.opener = build_opener(ProxyHandler({}))

    def stop(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()

    def get(self, route, session=1):
        return self.opener.open(f'{self.base}{route}?session={session}&token={self.token}', timeout=10)

    def test_cache_preserves_snapshot_and_share_download_has_no_private_links(self):
        directory = self.service.current
        original = {p.name: p.read_bytes() for p in directory.iterdir()}
        for _ in range(2):
            with self.get('/api/focus') as response:
                self.assertEqual(json.load(response)['mode'], 'original-pairs')
        self.assertEqual(self.focus.build_focused.call_count, 1)
        for _ in range(2):
            with self.get('/download/focus') as response:
                self.assertEqual(response.headers['Content-Disposition'], 'attachment; filename="focused.pdf"')
                self.assertNotIn(self.token.encode(), response.read())
        self.assertEqual(self.exports, [(directory, {})])
        self.assertEqual(original, {p.name: p.read_bytes() for p in directory.iterdir()})

    def test_auth_session_size_and_finite_json_guards(self):
        for route in ('/api/focus', '/download/focus'):
            for suffix, headers in [('', {}), ('?token=wrong', {}),
                                    ('?token=' + self.token, {'Origin': 'https://example.com'}),
                                    ('?token=' + self.token, {'Host': 'example.com'})]:
                with self.subTest(route=route, suffix=suffix, headers=headers):
                    with self.assertRaises(HTTPError) as caught:
                        self.opener.open(Request(self.base + route + suffix, headers=headers), timeout=10)
                    self.assertEqual(caught.exception.code, 403)
            with self.assertRaises(HTTPError) as caught:
                self.get(route, 999)
            self.assertEqual(caught.exception.code, 400)
        with patch('reportlens.server.MAX_FOCUS_JSON', 8):
            with self.assertRaises(HTTPError) as caught:
                self.get('/api/focus')
            self.assertIn('viewer limit', json.load(caught.exception)['error'])
        self.focus.build_focused.return_value = {'bad': float('nan')}
        with self.assertRaises(HTTPError) as caught:
            self.get('/api/focus')
        self.assertIn('JSON compliant', json.load(caught.exception)['error'])

    def test_failed_download_is_not_cached_and_retry_succeeds(self):
        def fail(data, source, target):
            Path(target).write_bytes(b'incomplete')
            raise RuntimeError('Synthetic export failure')
        self.export.export_focused_pdf.side_effect = fail
        with self.assertRaises(HTTPError):
            self.get('/download/focus')
        self.export.export_focused_pdf.side_effect = lambda data, source, target: Path(target).write_bytes(b'%PDF retry')
        with self.get('/download/focus') as response:
            self.assertEqual(response.read(), b'%PDF retry')
        self.assertEqual(self.export.export_focused_pdf.call_count, 2)


@unittest.skipUnless(shutil.which('node'), 'Node unavailable for JavaScript regressions')
class FocusJavascriptTests(unittest.TestCase):
    def run_script(self, body):
        prelude = r"""
const vm=require('node:vm'),fs=require('node:fs'),nodes=new Map();
function node(tag='div'){
  const value={tag,children:[],value:'',className:'',textContent:'',replaceChildren(){this.children=[];},
    append(...items){this.children.push(...items);},setAttribute(){},classList:{toggle(){},remove(){}},scrollTop:0};
  Object.defineProperty(value,'innerHTML',{set(){throw new Error('Unsafe HTML insertion');}});
  return value;
}
const document={getElementById(id){if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);},
  createElement:node,querySelectorAll(){return [];},querySelector(){return node();},addEventListener(){}};
const context=vm.createContext({document,URL,location:{href:'http://127.0.0.1/?token=test-token'},
  window:{addEventListener(){}},fetch:()=>new Promise(()=>{}),setTimeout(){}});
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
vm.runInContext(fs.readFileSync(0,'utf8'),context).then(result=>console.log(JSON.stringify(result))).catch(e=>{console.error(e);process.exitCode=1;});
"""
        result = subprocess.run([shutil.which('node'), '-e', prelude, str(ROOT / 'reportlens/web/app.js')],
                                input=body, text=True, encoding='utf-8', capture_output=True, check=True)
        return json.loads(result.stdout)

    def test_late_focus_response_cannot_replace_present_generation(self):
        result = self.run_script(r"""(async()=>{
          const pending=[];api=()=>new Promise(resolve=>pending.push(resolve));view='focus';
          manifest={session:1,pairs:[]};renderFocus();
          manifest={session:2,pairs:[]};renderFocus();
          const empty={entries:[],notes:[],mode:'native'};
          pending[0]({...empty,marker:'old'});await Promise.resolve();const stale=focusState.data;
          pending[1]({...empty,marker:'new'});await Promise.resolve();
          return {stale,marker:focusState.data.marker,session:focusState.session};
        })()""")
        self.assertEqual(result, {'stale': None, 'marker': 'new', 'session': 2})

    def test_original_images_exact_source_links_and_collapsed_fallback(self):
        result = self.run_script(r"""(async()=>{
          manifest={session:7,pairs:[{id:4,before:5,after:6}]};view='focus';
          const snippet={source:'diff',page:9,bbox:[0,100,500,230],page_size:[500,650],image:'data:image/png;base64,actual'};
          focusState={session:7,data:{mode:'native',notes:[],entries:[
            {id:'focus-1',kind:'excerpt',label:'<script>literal</script>',pair_ids:[4],snippets:[snippet]},
            {id:'focus-2',kind:'fallback',label:'Fallback',reason:'Uncertain',pair_ids:[4],snippets:[{...snippet,page:10}]}
          ]}};renderFocus();
          const panel=$('focus-panel'),card=panel.children[1],fallback=panel.children[2];
          const link=card.children[0].children[1].children[0];
          const details=fallback.children.find(n=>n.tag==='details');
          const image=card.children[1].children[0].children[1];
          filterPages=()=>{};card.children[0].children[1].children[1].onclick();
          return {title:card.children[0].children[0].textContent,image:image.src,href:link.href,rel:link.rel,
            download:panel.children[0].children[1].href,collapsed:details.open===false,
            fullImages:details.children[1].children.length,reason:fallback.children[1].textContent,
            view,selected,filter:$('filter').value};
        })()""")
        self.assertEqual(result, {'title': '<script>literal</script>', 'image': 'data:image/png;base64,actual',
                                 'href': '/view/diff?session=7&token=test-token#page=9', 'rel': 'noopener noreferrer',
                                 'download': '/download/focus?session=7&token=test-token', 'collapsed': True,
                                 'fullImages': 1, 'reason': 'Uncertain', 'view': 'diff', 'selected': 4, 'filter': 'all'})

    def test_refresh_clears_pending_states_and_keeps_full_diff_link_current(self):
        result = self.run_script(r"""(async()=>{
          filterPages=()=>{};$('stats').children=[{},{}];
          focusState={session:1,data:{marker:'old'}};digestState={session:1,data:{marker:'old'}};
          api=async()=>({session:2,summary:{},before:{label:'old'},after:{label:'new'},notes:[],pdf_export:{layout:'latex'}});
          await load();return {focusState,digestState,focusDisabled:$('focus-view').disabled,
            text:$('read-pdf').textContent,href:$('read-pdf').href};
        })()""")
        self.assertEqual(result, {'focusState': None, 'digestState': None, 'focusDisabled': False,
                                 'text': 'Full diff ↗', 'href': '/view/diff?session=2&token=test-token'})
