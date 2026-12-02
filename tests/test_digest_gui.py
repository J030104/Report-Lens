"""Changes-only viewer boundaries, immutable sessions, and async UI behavior."""
import json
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
from urllib.request import Request, urlopen

from reportlens.server import make_server
from reportlens.service import Service


class DigestServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.service = Service(self.temp.name)
        self.built = []
        def build(directory, manifest):
            self.built.append(directory)
            return {'format': 'reportlens-digest', 'version': 1, 'entries': [],
                    'before': {'label': manifest['label']}, 'notes': []}
        self.module = SimpleNamespace(DIGEST_VERSION=1, build_digest=Mock(side_effect=build),
                                      validate_digest=Mock())
        self.modules = patch.dict(sys.modules, {'reportlens.digest': self.module})
        self.modules.start()
        self.server = make_server(self.service)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = self.server.url.split('/?')[0]
        self.token = self.server.url.split('token=')[1]
        self.activate('one')

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        self.modules.stop(); self.temp.cleanup()

    def activate(self, name):
        directory = Path(self.temp.name) / name
        directory.mkdir()
        for side in ('before', 'after', 'diff'):
            (directory / f'{side}.pdf').write_bytes(b'%PDF ' + name.encode() + b' ' + side.encode())
        self.service.activate(directory, {'label': name})
        return directory

    def get(self, route, session=1):
        return urlopen(f'{self.base}{route}?session={session}&token={self.token}')

    def test_validated_digest_cache_is_outside_snapshot_and_pinned(self):
        directory = self.service.current
        original = {p.name: p.read_bytes() for p in directory.iterdir()}
        with self.get('/api/digest') as response:
            first = response.read()
            self.assertEqual(response.headers['Content-Type'], 'application/json')
            self.assertIn("img-src 'self' data:", response.headers['Content-Security-Policy'])
        with self.get('/api/digest') as response:
            self.assertEqual(first, response.read())
        self.assertEqual(len(self.built), 1)
        self.module.validate_digest.assert_called_once()
        self.assertEqual(original, {p.name: p.read_bytes() for p in directory.iterdir()})
        self.activate('two')
        with self.get('/api/digest', 2) as response:
            self.assertEqual(json.load(response)['before']['label'], 'two')
        with self.get('/api/digest', 1) as response:
            self.assertEqual(json.load(response)['before']['label'], 'one')
        self.assertEqual(len(self.built), 2)

    def test_auth_and_session_bounds_apply_to_every_digest_route(self):
        for route in ('/api/digest', '/view/before', '/view/after'):
            for suffix, headers in [('', {}), ('?token=wrong', {}),
                                     ('?token=' + self.token, {'Origin': 'https://example.com'}),
                                     ('?token=' + self.token, {'Host': 'example.com'})]:
                with self.subTest(route=route, suffix=suffix, headers=headers):
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(Request(self.base + route + suffix, headers=headers))
                    self.assertEqual(caught.exception.code, 403)
            with self.subTest(route=route, missing=True):
                with self.assertRaises(HTTPError) as caught:
                    self.get(route, 999)
                self.assertEqual(caught.exception.code, 400)
        self.assertEqual(self.built, [])

    def test_digest_json_is_finite_and_has_an_explicit_size_limit(self):
        with patch('reportlens.server.MAX_DIGEST_JSON', 8):
            with self.assertRaises(HTTPError) as caught:
                self.get('/api/digest')
            self.assertEqual(caught.exception.code, 400)
            self.assertIn('viewer limit', json.load(caught.exception)['error'])
        self.module.build_digest.return_value = {'bad': float('nan')}
        self.module.build_digest.side_effect = None
        with self.assertRaises(HTTPError) as caught:
            self.get('/api/digest')
        self.assertEqual(caught.exception.code, 400)
        self.assertIn('JSON compliant', json.load(caught.exception)['error'])

    def test_failed_digest_build_is_not_cached_and_retry_succeeds(self):
        self.module.build_digest.side_effect = RuntimeError('Synthetic extraction failure')
        with self.assertRaises(HTTPError) as caught:
            self.get('/api/digest')
        self.assertEqual(caught.exception.code, 400)
        self.assertIn('Synthetic extraction failure', json.load(caught.exception)['error'])
        self.module.build_digest.side_effect = None
        self.module.build_digest.return_value = {'entries': [], 'marker': 'complete retry'}
        with self.get('/api/digest') as response:
            self.assertEqual(json.load(response)['marker'], 'complete retry')
        self.assertEqual(self.module.build_digest.call_count, 2)

    def test_original_source_views_remain_inline(self):
        for side in ('before', 'after'):
            with self.get(f'/view/{side}') as response:
                self.assertEqual(response.read(), b'%PDF one ' + side.encode())
                self.assertEqual(response.headers['Content-Disposition'], f'inline; filename="{side}.pdf"')


@unittest.skipUnless(shutil.which('node'), 'Node unavailable for JavaScript regressions')
class DigestJavascriptTests(unittest.TestCase):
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
const body=fs.readFileSync(0,'utf8');
vm.runInContext(body,context).then(result=>console.log(JSON.stringify(result))).catch(e=>{console.error(e);process.exitCode=1;});
"""
        result = subprocess.run([shutil.which('node'), '-e', prelude,
                                 str(Path(__file__).parents[1] / 'reportlens/web/app.js')],
                                input=body, text=True, encoding='utf-8', capture_output=True, check=True)
        return json.loads(result.stdout)

    def test_late_digest_response_cannot_replace_a_new_present_generation(self):
        result = self.run_script(r"""(async()=>{
          const pending=[];api=()=>new Promise(resolve=>pending.push(resolve));view='changes';
          manifest={session:1,pairs:[]};renderDigest();
          manifest={session:2,pairs:[]};renderDigest();
          const empty={entries:[],context_words:30,notes:[]};
          pending[0]({...empty,marker:'old'});await Promise.resolve();
          const stale=digestState.data;
          pending[1]({...empty,marker:'new'});await Promise.resolve();
          return {stale,marker:digestState.data.marker,session:digestState.session};
        })()""")
        self.assertEqual(result, {'stale': None, 'marker': 'new', 'session': 2})

    def test_text_is_literal_and_source_button_restores_exact_full_pair(self):
        result = self.run_script(r"""(async()=>{
          manifest={session:7,pairs:[{id:4,before:5,after:6}]};view='changes';
          digestState={session:7,data:{context_words:30,notes:[],entries:[{
            id:'change-1',type:'text',title:'<img src=x onerror=alert(1)>',pair_ids:[4],
            leading_omitted:true,trailing_omitted:true,runs:[
              {kind:'equal',text:'Plain'},{kind:'removed',text:'<script>bad()</script>'},
              {kind:'added',text:'safe & literal'}]}]}};
          renderDigest();
          const all=[];function walk(n){all.push({tag:n.tag,text:n.textContent});n.children.forEach(walk);}
          walk($('digest-panel'));
          const links=[];function collect(n){if(n.tag==='a')links.push(n.href);n.children.forEach(collect);}
          collect($('digest-panel'));
          const prose=$('digest-panel').children[1].children[1].children.map(n=>n.textContent).join('');
          filterPages=()=>{};openDigestPair(4);
          return {all,links,prose,view,selected,filter:$('filter').value,search:$('search').value};
        })()""")
        self.assertIn({'tag': 'del', 'text': '<script>bad()</script>'}, result['all'])
        self.assertIn({'tag': 'ins', 'text': 'safe & literal'}, result['all'])
        self.assertFalse(any(n['tag'] == 'script' for n in result['all']))
        self.assertEqual(result['prose'], '… Plain <script>bad()</script> safe & literal …')
        self.assertEqual(result['links'], [], 'The digest view must not offer PDF downloads.')
        self.assertEqual((result['view'], result['selected'], result['filter'], result['search']), ('diff', 4, 'all', ''))


    def test_full_page_fallbacks_are_collapsed_but_known_visuals_stay_visible(self):
        result = self.run_script(r"""(async()=>{
          manifest={session:1,pairs:[{id:0,before:1,after:1}]};view='changes';
          const image={kind:'removed',side:'before',page:1,pair_id:0,
            image:'data:image/png;base64,synthetic',width:100,height:100,complete_page:true};
          digestState={session:1,data:{context_words:30,notes:[],entries:[
            {id:'change-1',type:'fallback',title:'Full-page fallback',pair_ids:[0],
             reason:'Uncertain visual boundary',visuals:[image]},
            {id:'change-2',type:'visual',title:'Complete visual change',pair_ids:[0],
             visuals:[{...image,complete_page:false}]},
            {id:'change-3',type:'text',title:'Later text change',pair_ids:[0],
             runs:[{kind:'removed',text:'old'},{kind:'added',text:'new'}]}
          ]}};
          renderDigest();
          const cards=$('digest-panel').children.slice(1,4),fallback=cards[0];
          const details=fallback.children.find(n=>n.tag==='details');
          return {open:details.open,summary:details.children[0].textContent,
            reasonOutside:fallback.children[1].textContent,
            sourceOutside:fallback.children[0].children[1].children[0].textContent,
            fullImagesRetained:details.children[1].children.length,
            knownVisualCollapsed:cards[1].children.some(n=>n.tag==='details'),
            knownVisualImages:cards[1].children[1].children.length,
            laterText:cards[2].children[1].children.map(n=>n.textContent).join('')};
        })()""")
        self.assertEqual(result, {'open': False, 'summary': 'Show complete source pages',
                                 'reasonOutside': 'Uncertain visual boundary',
                                 'sourceOutside': 'Open page 1 → 1', 'fullImagesRetained': 1,
                                 'knownVisualCollapsed': False, 'knownVisualImages': 1,
                                 'laterText': 'old new'})
