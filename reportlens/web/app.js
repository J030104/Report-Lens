const token = new URL(location.href).searchParams.get('token') || '';
const $ = id => document.getElementById(id);
let manifest = null, visible = [], selected = 0, view = 'diff', generation = -1, busy = false, statusTimer;
let digestState = null, focusState = null;
let uploading = false, clientError = '';
const url = path => `${path}${path.includes('?')?'&':'?'}token=${encodeURIComponent(token)}`;
async function api(path, data, raw=false) {
  const response = await fetch(url(path), data===undefined ? {} : {method:'POST', headers:raw?{}:{'Content-Type':'application/json'},body:raw?data:JSON.stringify(data)});
  const value = await response.json(); if(!response.ok) throw new Error(value.error || 'Request failed'); return value;
}
function error(e) { clientError=e.message || 'Could not finish. Please try again.'; $('status').textContent=clientError; $('status').className='error'; }
const short = info => info?.commit ? info.commit.slice(0,8) : 'PDF';
async function versions(setDefaults=false) {
  const data = await api('/api/versions');
  for(const side of ['before','after']) {
    const old = $(side).value; $(side).replaceChildren();
    for(const item of data.versions) {
      const option = document.createElement('option'); option.value=item.commit;
      option.textContent=`${item.commit.slice(0,8)} · ${item.label}`; $(side).append(option);
    }
    $(side).value=setDefaults ? (data.defaults[side==='before'?1:0]?.commit || '') : old;
  }
}
function textEdits(pair) {
  return manifest.edits.filter(e => e.before_pages.includes(pair.before) || e.after_pages.includes(pair.after));
}
function searchText(pair) {
  const pages=['before','after'].map(side=>{
    const page=pair[side]===null?null:manifest.pages[side][pair[side]-1];
    return page?.text ?? page?.title ?? '';
  });
  return [pair.title,pair.before??'',pair.after??'',...pages,...textEdits(pair).map(e=>e.added+' '+e.removed)].join(' ').toLocaleLowerCase();
}
function filterPages(reset=false) {
  if(!manifest) return;
  const filter=$('filter').value, search=$('search').value.trim().toLocaleLowerCase();
  visible=manifest.pairs.filter(p => (filter==='all'||filter==='changed'&&p.changed||filter==='text'&&(p.added||p.removed)||filter==='objects'&&p.changed&&p.hints.length||filter==='visual'&&p.kind==='visual / layout') && (!search||searchText(p).includes(search)));
  if(reset || !visible.some(p=>p.id===selected)) selected=visible[0]?.id??-1;
  $('pages').replaceChildren();
  for(const pair of visible) {
    const button=document.createElement('button'); button.className='page-item'+(pair.id===selected?' active':'');
    button.setAttribute('aria-current',pair.id===selected?'true':'false');
    const row=document.createElement('span'); row.className='row';
    const label=document.createElement('span'); label.textContent=`Page ${pair.before??'—'} → ${pair.after??'—'}`;
    const numbers=document.createElement('span'); numbers.className='numbers'; numbers.textContent=`+${pair.added} −${pair.removed}`;
    row.append(label,numbers); const title=document.createElement('span'); title.className='title'; title.textContent=pair.title;
    const tag=document.createElement('span'); tag.className='tag'; tag.textContent=[pair.kind,...pair.hints].join(' · ');
    button.append(row,title,tag); button.onclick=()=>{selected=pair.id;filterPages();}; $('pages').append(button);
  }
  render();
}
function render() {
  document.querySelectorAll('[data-view]').forEach(b=>{b.classList.toggle('selected',b.dataset.view===view);b.setAttribute('aria-pressed',String(b.dataset.view===view));});
  if(!manifest) return;
  const changes=view==='changes', focused=view==='focus', compact=changes||focused;
  $('review').classList.toggle('digest-mode',compact);
  $('digest-panel').hidden=!changes;
  $('focus-panel').hidden=!focused;
  $('canvas').hidden=compact;
  $('page-toolbar').hidden=compact;
  if(focused) {
    $('text-panel').hidden=true;
    $('heading').textContent='Original excerpts';
    $('comparison-label').textContent='ORIGINAL APPEARANCE · FOCUSED REVIEW';
    renderFocus();
    return;
  }
  if(changes) {
    $('text-panel').hidden=true;
    $('heading').textContent='Reflowed text (legacy)';
    $('comparison-label').textContent='REFLOWED TEXT · LEGACY REVIEW';
    renderDigest();
    return;
  }
  const pair=visible.find(p=>p.id===selected);
  $('canvas').replaceChildren(); $('edits').replaceChildren();
  $('position').textContent=`${pair?visible.indexOf(pair)+1:0} / ${visible.length}`;
  $('prev').disabled=!pair||visible.indexOf(pair)===0; $('next').disabled=!pair||visible.indexOf(pair)===visible.length-1;
  $('text-panel').hidden=!pair||view!=='diff';
  if(!pair) {
    $('heading').textContent='No matching pages';
    $('comparison-label').textContent='REPORT COMPARISON';
    const note=document.createElement('p'); note.className='welcome'; note.textContent=$('search').value.trim()?'No pages match this search. Clear the search or choose another filter.':'No pages match this filter. Choose All pages to browse the report.'; $('canvas').append(note); return;
  }
  $('heading').textContent=`Page ${pair.before??'—'} → ${pair.after??'—'}`;
  $('comparison-label').textContent=pair.kind.toUpperCase();
  const sides=view==='diff'?['before','after']:[view];
  const zoom=$('zoom').value;
  $('canvas').className='canvas'+(view!=='diff'?' single':'')+(zoom!=='fit'?' zoomed':'');
  for(const side of sides) {
    const column=document.createElement('div'); column.className='page-column';
    const heading=document.createElement('div'); heading.className='page-label '+(side==='before'?'removed':'added');
    const label=document.createElement('span'); label.textContent=side==='before'?'− BEFORE':'＋ AFTER';
    const hash=document.createElement('span'); hash.className='pill'; hash.textContent=short(manifest[side]); heading.append(label,hash); column.append(heading);
    const number=pair[side];
    if(number!==null) {
      const page=manifest.pages[side][number-1], image=document.createElement('img'); image.className='paper';
      image.alt=`Complete ${side} page ${number}${view==='diff'?', with text changes highlighted':''}`;
      image.src=url('/assets/'+manifest.session+'/'+page[view==='diff'?'diff_image':'image'].split('/').pop());
      if(zoom==='page') {
        const workspace=$('canvas').parentElement;
        const height=Math.max(300,Math.min(window.innerHeight,workspace.clientHeight)-workspace.querySelector('.review-header').offsetHeight-workspace.querySelector('.toolbar').offsetHeight-86);
        const style=getComputedStyle($('canvas')), columns=style.flexDirection==='column'?1:sides.length;
        const width=($('canvas').clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight)-(columns-1)*parseFloat(style.columnGap))/columns;
        column.style.width=`${Math.min(width,height*page.width/page.height)}px`;
      } else if(zoom!=='fit') column.style.width=`${page.width*Number(zoom)/100*96/72}px`;
      column.append(image);
    } else { const empty=document.createElement('div'); empty.className='page-empty'; empty.textContent=side==='before'?'This page was added.':'This page was removed.'; column.append(empty); }
    $('canvas').append(column);
  }
  const edits=textEdits(pair); $('edit-count').textContent=`(${edits.length})`;
  for(const edit of edits) {
    const row=document.createElement('div'); row.className='edit';
    for(const kind of ['removed','added']) {
      const cell=document.createElement('div'), text=document.createElement(kind==='removed'?'del':'ins');
      text.textContent=edit[kind]||'—'; cell.append(text); row.append(cell);
    } $('edits').append(row);
  }
  if(!edits.length) { const note=document.createElement('p'); note.className='empty-edits'; note.textContent=pair.changed?'No extracted text edits on these pages. Inspect the complete Before/After views for visual or layout changes.':'No changes detected on these pages.'; $('edits').append(note); }
  document.querySelectorAll('[data-view]').forEach(b=>{b.classList.toggle('selected',b.dataset.view===view);b.setAttribute('aria-pressed',String(b.dataset.view===view));});
}

function digestNode(tag, className='', text='') {
  const node=document.createElement(tag);
  if(className)node.className=className;
  if(text)node.textContent=text;
  return node;
}
function openDigestPair(id) {
  if(!manifest.pairs.some(pair=>pair.id===id))return;
  view='diff'; selected=id; $('filter').value='all'; $('search').value='';
  filterPages(); document.querySelector('.workspace').scrollTop=0;
}
function digestSourceLinks(entry) {
  const links=digestNode('div','digest-source-links');
  for(const id of entry.pair_ids) {
    const pair=manifest.pairs.find(item=>item.id===id); if(!pair)continue;
    const button=digestNode('button','',`Open page ${pair.before??'—'} → ${pair.after??'—'}`);
    button.onclick=()=>openDigestPair(id); links.append(button);
  }
  return links;
}
function renderDigest() {
  if(!digestState || digestState.session!==manifest.session)digestState={session:manifest.session,data:null,error:null,pending:null};
  const state=digestState, panel=$('digest-panel'); panel.replaceChildren();
  if(state.error) {
    panel.append(digestNode('p','digest-error',state.error));
    const retry=digestNode('button','','Try again');
    retry.onclick=()=>{digestState=null;renderDigest();};panel.append(retry);return;
  }
  if(!state.data) {
    panel.append(digestNode('p','digest-loading','Preparing the legacy reflowed-text review…'));
    if(!state.pending)state.pending=api('/api/digest?session='+state.session).then(data=>{
      if(digestState!==state)return;
      state.data=data;if(view==='changes')renderDigest();
    }).catch(e=>{
      if(digestState!==state)return;
      state.error=e.message;if(view==='changes')renderDigest();
    });
    return;
  }
  const data=state.data, intro=digestNode('div','digest-intro');
  const summary=digestNode('div');
  summary.append(digestNode('h3','',`${data.entries.length} change ${data.entries.length===1?'group':'groups'}`));
  summary.append(digestNode('p','',`About ${data.context_words} words of context around each text edit. Text is retypeset here. Visual grouping is heuristic; inspect source pages for complete tables and figures.`));
  const download=digestNode('a','button secondary','Export changes PDF ↗');download.id='download-digest';
  download.href=url('/download/digest?session='+state.session);intro.append(summary,download);panel.append(intro);
  if(!data.entries.length)panel.append(digestNode('div','digest-empty','No changes detected. The two reports have the same extracted text and rendered pages.'));
  for(const entry of data.entries) {
    const card=digestNode('article','digest-card digest-'+entry.type);card.id='digest-'+entry.id;
    const heading=digestNode('header','digest-card-heading');
    heading.append(digestNode('h3','',entry.title),digestSourceLinks(entry));card.append(heading);
    if(entry.type==='text') {
      const paragraph=digestNode('p','digest-prose');
      if(entry.leading_omitted)paragraph.append(digestNode('span','digest-ellipsis','… '));
      entry.runs.forEach((run,index)=>{
        if(index)paragraph.append(digestNode('span','',' '));
        paragraph.append(digestNode(run.kind==='removed'?'del':run.kind==='added'?'ins':'span','',run.text));
      });
      if(entry.trailing_omitted)paragraph.append(digestNode('span','digest-ellipsis',' …'));
      card.append(paragraph);
    } else {
      if(entry.reason)card.append(digestNode('p','digest-fallback-note',entry.reason));
      const visuals=digestNode('div','digest-visuals');
      for(const visual of entry.visuals) {
        const figure=digestNode('figure','digest-visual '+visual.kind);
        figure.append(digestNode('figcaption','',`${visual.side==='before'?'Before':'After'} · Page ${visual.page}${visual.complete_page?' · Complete page fallback':' · Complete visual'}`));
        const image=document.createElement('img'); image.src=visual.image; image.loading='lazy';
        image.alt=`${visual.complete_page?'Complete page':'Complete visual'} from ${visual.side} page ${visual.page}`;
        image.width=visual.width;image.height=visual.height;figure.append(image);visuals.append(figure);
      }
      if(entry.type==='fallback') {
        const details=digestNode('details','digest-fallback-pages');details.open=false;
        details.append(digestNode('summary','','Show complete source pages'),visuals);
        card.append(details);
      } else card.append(visuals);
    }
    panel.append(card);
  }
  const notes=digestNode('div','digest-notes');for(const note of data.notes)notes.append(digestNode('p','',note));panel.append(notes);
}


function focusSourceLinks(entry, session) {
  const links=digestNode('div','digest-source-links focus-source-links');
  const seen=new Set();
  for(const snippet of entry.snippets) {
    const key=snippet.source+':'+snippet.page; if(seen.has(key))continue;seen.add(key);
    const label=snippet.source==='diff'?'Full diff':snippet.source==='before'?'Before':'After';
    const anchor=digestNode('a','button secondary',`${label} p. ${snippet.page} ↗`);
    anchor.href=url('/view/'+snippet.source+'?session='+session)+'#page='+snippet.page;
    anchor.target='_blank';anchor.rel='noopener noreferrer';links.append(anchor);
  }
  for(const id of entry.pair_ids) {
    const pair=manifest.pairs.find(item=>item.id===id);if(!pair)continue;
    const button=digestNode('button','',`Compare source ${pair.before??'—'} → ${pair.after??'—'}`);
    button.onclick=()=>openDigestPair(id);links.append(button);
  }
  return links;
}
function renderFocus() {
  if(!focusState || focusState.session!==manifest.session)focusState={session:manifest.session,data:null,error:null,pending:null};
  const state=focusState,panel=$('focus-panel');panel.replaceChildren();
  if(state.error) {
    panel.append(digestNode('p','digest-error',state.error));
    const retry=digestNode('button','','Try again');
    retry.onclick=()=>{focusState=null;renderFocus();};panel.append(retry);return;
  }
  if(!state.data) {
    panel.append(digestNode('p','digest-loading','Preparing original-appearance excerpts…'));
    if(!state.pending)state.pending=api('/api/focus?session='+state.session).then(data=>{
      if(focusState!==state || manifest.session!==state.session)return;
      state.data=data;if(view==='focus')renderFocus();
    }).catch(e=>{
      if(focusState!==state || manifest.session!==state.session)return;
      state.error=e.message;if(view==='focus')renderFocus();
    });
    return;
  }
  const data=state.data,intro=digestNode('div','digest-intro');
  const summary=digestNode('div');
  summary.append(digestNode('h3','',`${data.entries.length} original ${data.entries.length===1?'excerpt':'excerpts'}`));
  summary.append(digestNode('p','',data.mode==='native'
    ?'Regions from the compiled inline diff, with their original fonts, formulas and visuals. PDF page numbers below refer to that full diff; source comparison buttons refer to Before / After.'
    :'Original Before / After regions with nearby context. PDF-only comparisons show both versions; they do not create a native single-flow inline diff.'));
  const download=digestNode('a','button secondary','Export original excerpts PDF ↗');download.id='download-focus';
  download.href=url('/download/focus?session='+state.session);intro.append(summary,download);panel.append(intro);
  if(!data.entries.length)panel.append(digestNode('div','digest-empty','No changes detected. There are no changed regions to collect.'));
  for(const entry of data.entries) {
    const card=digestNode('article','digest-card focus-card focus-'+entry.kind);card.id=entry.id;
    const heading=digestNode('header','digest-card-heading');
    heading.append(digestNode('h3','',entry.label),focusSourceLinks(entry,state.session));card.append(heading);
    if(entry.reason)card.append(digestNode('p',entry.kind==='fallback'?'digest-fallback-note':'focus-region-note',entry.reason));
    const native=entry.snippets.every(snippet=>snippet.source==='diff');
    const visuals=digestNode('div','focus-snippets'+(native?' focus-native':''));
    for(const snippet of entry.snippets) {
      const figure=digestNode('figure','digest-visual focus-snippet');
      const label=snippet.source==='diff'?'Full diff':snippet.source==='before'?'Before':'After';
      figure.append(digestNode('figcaption','',`${label} · Page ${snippet.page}${entry.kind==='fallback'?' · Complete page fallback':' · Original region'}`));
      const image=document.createElement('img');image.src=snippet.image;image.loading='lazy';
      image.alt=`${entry.kind==='fallback'?'Complete page fallback':'Original region'} from ${label} page ${snippet.page}`;
      figure.append(image);visuals.append(figure);
    }
    if(entry.kind==='fallback') {
      const details=digestNode('details','digest-fallback-pages');details.open=false;
      details.append(digestNode('summary','','Show complete source pages'),visuals);card.append(details);
    } else card.append(visuals);
    panel.append(card);
  }
  const notes=digestNode('div','digest-notes');
  notes.append(digestNode('p','','These on-screen previews are images of PDF regions. The exported PDF retains source PDF objects where possible; explicitly labeled image fallbacks do not have selectable report text. Cropping is not redaction.'));
  for(const note of data.notes)notes.append(digestNode('p','',note));panel.append(notes);
}

async function load() {
  manifest=await api('/api/manifest'); if(!manifest) return;
  $('review').classList.remove('empty-state');
  $('changes-view').disabled=false;
  $('focus-view').disabled=false;
  $('focus-view').hidden=false;
  if(focusState?.session!==manifest.session)focusState=null;
  if(digestState?.session!==manifest.session)digestState=null;
  const s=manifest.summary; $('count').textContent=s.changed_pairs;
  $('stats').children[0].textContent=`+${s.added_words} added`; $('stats').children[1].textContent=`−${s.removed_words} removed`;
  $('subtitle').textContent=`${manifest.before.label} → ${manifest.after.label}`;
  $('notes').textContent=manifest.notes.join(' ');
  for(const [id,path] of [['download-package','package'],['download-pdf','diff']]) { $(id).href=url('/download/'+path+'?session='+manifest.session); $(id).hidden=false; }
  $('download-pdf').textContent=manifest.pdf_export?.layout==='latex'?'Export LaTeX PDF ↗':'Export PDF ↗';
  $('read-pdf').href=url('/view/diff?session='+manifest.session);
  $('read-pdf').textContent='Full diff ↗';
  $('read-pdf').title=manifest.pdf_export?.layout==='pages'?'Open the full original-page comparison PDF':'Open the full prepared inline diff PDF';
  $('read-pdf').hidden=false;
  if(manifest.before.commit) $('before').value=manifest.before.commit;
  if(manifest.after.commit) $('after').value=manifest.after.commit;
  filterPages(true);
}
async function poll() {
  try {
    const state=await api('/api/status'); busy=state.busy;
    $('status').textContent=state.error||clientError||(uploading?'Reading your PDFs…':state.message+ (state.monitor?' · Watching for report commits':''));
    $('status').className=state.error||clientError?'error':busy||uploading?'busy':'';
    $('revisions').hidden=!state.has_repository; $('watch').checked=state.monitor;
    for(const id of ['compare','latest','swap','open','new-comparison']) $(id).disabled=busy||uploading;
    if($('start-pdfs')) $('start-pdfs').disabled=busy||uploading;
    if($('try-demo')) { $('try-demo').hidden=!state.has_demo; $('try-demo').disabled=busy||uploading; }
    if(state.generation!==generation) { generation=state.generation; await versions(); await load(); }
  } catch(e) {error(e);} finally {statusTimer=setTimeout(poll,2000);}
}
$('compare').onclick=()=>api('/api/compare',{before:$('before').value,after:$('after').value}).catch(error);
$('latest').onclick=async()=>{try{await versions(true);await api('/api/compare',{});}catch(e){error(e);}};
$('swap').onclick=()=>{const old=$('before').value;$('before').value=$('after').value;$('after').value=old;};
$('watch').onchange=()=>api('/api/monitor',{enabled:$('watch').checked}).catch(error);
$('open').onclick=()=>$('file').click();
$('file').onchange=async()=>{if(!$('file').files.length)return;clientError='';try{await api('/api/open',$('file').files[0],true);}catch(e){error(e);}finally{$('file').value='';}};
function choosePdfs() {
  $('pdf-error').hidden=true;
  $('pdf-dialog').showModal();
}
$('new-comparison').onclick=choosePdfs;
$('start-pdfs').onclick=choosePdfs;
$('pdf-cancel').onclick=()=>$('pdf-dialog').close();
$('pdf-dialog').oncancel=e=>{if(uploading)e.preventDefault();};
$('pdf-form').onsubmit=async e=>{
  e.preventDefault();
  if(uploading||busy)return;
  const before=$('before-pdf').files[0], after=$('after-pdf').files[0];
  const problem=(!before||!after)?'Choose both PDF files.':
    [before,after].some(f=>!f.name.toLowerCase().endsWith('.pdf'))?'Choose a .pdf file for both versions.':
    [before,after].some(f=>!f.size||f.size>128*1024*1024)?'Choose two nonempty PDFs up to 128 MB each.':'';
  if(problem){$('pdf-error').textContent=problem;$('pdf-error').hidden=false;return;}
  uploading=true;clientError='';$('pdf-error').hidden=true;
  for(const id of ['before-pdf','after-pdf','pdf-submit','pdf-cancel'])$(id).disabled=true;
  $('pdf-submit').textContent='Reading PDFs…';
  try {
    const query=new URLSearchParams({before_size:String(before.size),before_name:before.name,after_name:after.name});
    await api('/api/compare-pdfs?'+query,new Blob([before,after]),true);
    view='diff';
    $('pdf-dialog').close();
    $('pdf-form').reset();
    $('status').textContent='Comparing your PDFs…';$('status').className='busy';
    // Start polling immediately; do not leave the first upload looking idle.
    clearTimeout(statusTimer);poll();
  } catch(e) {
    $('pdf-error').textContent=e.message||'Could not read these files. Please try again.';
    $('pdf-error').hidden=false;
  } finally {
    uploading=false;
    for(const id of ['before-pdf','after-pdf','pdf-submit','pdf-cancel'])$(id).disabled=false;
    $('pdf-submit').textContent='Compare';
  }
};
$('try-demo').onclick=async()=>{clientError='';try{await api('/api/demo',{});clearTimeout(statusTimer);poll();}catch(e){error(e);}};
$('search').oninput=()=>filterPages(true); $('filter').onchange=()=>filterPages(true); $('zoom').onchange=render;
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{view=b.dataset.view;render();});
function move(offset){if(view==='changes'||view==='focus')return;const i=visible.findIndex(p=>p.id===selected)+offset;if(i>=0&&i<visible.length){selected=visible[i].id;filterPages();}}
$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);
document.addEventListener('keydown',e=>{if(['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return;if(e.key==='ArrowLeft')move(-1);if(e.key==='ArrowRight')move(1);});
window.addEventListener('resize',()=>{if($('zoom').value==='page')render();});
versions(true).then(poll).catch(error);
