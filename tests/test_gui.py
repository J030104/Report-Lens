"""Exercise the browser's search/filter logic without a JS dependency install.

Node is only a development test runner; ReportLens itself does not require it.
Actual image rendering and controls are separately checked in GUI_VALIDATION.md.
"""
import json
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node is unavailable for JavaScript GUI regression checks")
class GuiSearchTests(unittest.TestCase):
    def search(self, manifest, queries):
        script = r"""
const vm = require('node:vm'), fs = require('node:fs');
const input=JSON.parse(fs.readFileSync(0,'utf8')), elements=new Map();
const element=()=>({value:'',children:[],replaceChildren(){this.children=[];},
  append(...items){this.children.push(...items);},setAttribute(){}});
const document={getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);},
  createElement:element,querySelectorAll(){return [];},addEventListener(){}};
const context=vm.createContext({document,URL,location:{href:'http://127.0.0.1/'},
  window:{addEventListener(){}},fetch:()=>new Promise(()=>{}),setTimeout(){}});
vm.runInContext(fs.readFileSync(input.source,'utf8'),context);
context.input=input;
console.log(JSON.stringify(vm.runInContext(`
  manifest=input.manifest; render=()=>{};
  input.queries.map(({search,filter='all'})=>{
    $('search').value=search; $('filter').value=filter; filterPages(true);
    return visible.map(p=>p.id);
  });`,context)));
"""
        result = subprocess.run(
            [shutil.which("node"), "-e", script],
            input=json.dumps({"source": str(Path(__file__).parents[1] / "reportlens/web/app.js"),
                              "manifest": manifest, "queries": queries}),
            text=True, encoding="utf-8", capture_output=True, check=True,
        )
        return json.loads(result.stdout)

    @staticmethod
    def pair(index, before, after, *, changed=True, hints=None):
        return {"id": index, "before": before, "after": after, "title": "Opening title",
                "changed": changed, "added": int(changed), "removed": 0,
                "hints": hints or [], "kind": "text change" if changed else "unchanged"}

    def test_full_page_search_in_both_versions_and_filters(self):
        manifest = {
            "pages": {
                "before": [{"text": "An unchanged sentence beyond the truncated title."}, {"text": "Previous appendix wording"}],
                "after": [{"text": "An unchanged sentence beyond the truncated title."}, {"text": "Revised appendix wording"}],
            },
            "pairs": [self.pair(0, 1, 1, changed=False), self.pair(1, 2, 2, hints=["table"])],
            "edits": [{"before_pages": [2], "after_pages": [2], "removed": "Previous", "added": "Revised"}],
        }
        self.assertEqual(self.search(manifest, [
            {"search": "  UNCHANGED SENTENCE  "},
            {"search": "unchanged sentence", "filter": "changed"},
            {"search": "Previous appendix"}, {"search": "Revised appendix"},
            {"search": "appendix", "filter": "objects"},
            {"search": "appendix", "filter": "visual"},
        ]), [[0], [], [1], [1], [1], []])

    def test_legacy_titles_edits_and_missing_side_remain_searchable(self):
        manifest = {
            "pages": {"before": [{"title": "Legacy original title"}],
                      "after": [{"title": "Legacy revised title"}, {"text": "Inserted body text"}]},
            "pairs": [self.pair(0, 1, 1), self.pair(1, None, 2)],
            "edits": [{"before_pages": [1], "after_pages": [1], "removed": "removed phrase", "added": "added phrase"}],
        }
        self.assertEqual(self.search(manifest, [
            {"search": "legacy original"}, {"search": "legacy revised"},
            {"search": "removed phrase"}, {"search": "inserted body"},
            {"search": "2"}, {"search": "not present"},
        ]), [[0], [0], [0], [1], [1], []])

    def test_reader_link_tracks_layout_and_generation(self):
        script = r"""
const vm=require('node:vm'),fs=require('node:fs'),nodes=new Map();
function element(){return {value:'',children:[],replaceChildren(){},append(){},setAttribute(){}};}
const document={getElementById(id){if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);},
  createElement:element,querySelectorAll(){return [];},addEventListener(){}};
document.getElementById('stats').children=[{},{}];
const context=vm.createContext({document,URL,location:{href:'http://127.0.0.1/?token=synthetic-token'},
  window:{addEventListener(){}},fetch:()=>new Promise(()=>{}),setTimeout(){}});
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
vm.runInContext(`(async()=>{
  filterPages=()=>{};
  const result=[];
  for(const [layout,session] of [['latex',1],['pages',2],['merged',3]]){
    api=async()=>({pdf_export:{layout},session,summary:{changed_pairs:1,added_words:1,removed_words:1},
      before:{label:'before'},after:{label:'after'},notes:[]});
    await load();
    result.push({text:$('read-pdf').textContent,href:$('read-pdf').href,hidden:$('read-pdf').hidden});
  }
  return result;
})()`,context).then(result=>console.log(JSON.stringify(result)));
"""
        result = subprocess.run([shutil.which("node"), "-e", script,
                                 str(Path(__file__).parents[1] / "reportlens/web/app.js")],
                                text=True, encoding="utf-8", capture_output=True, check=True)
        links = json.loads(result.stdout)
        self.assertEqual([link['text'] for link in links],
                         ['Read inline diff ↗', 'Read comparison PDF ↗', 'Read inline diff ↗'])
        self.assertEqual([link['href'] for link in links],
                         [f'/view/diff?session={session}&token=synthetic-token' for session in (1, 2, 3)])
        self.assertTrue(all(link['hidden'] is False for link in links))
