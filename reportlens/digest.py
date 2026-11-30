"""Changes-only reading copies from an existing, verified comparison.

Public API: build_digest(directory, manifest, context_words=30) returns a JSON
object; render_digest_html(data, links=None) and export_digest_pdf(data, target,
links=None) render it. Optional links are before/after source PDFs and the full
comparison. Source page references never imply a page number in the full diff.

No source file, package member, manifest or full comparison is modified. Whole
changed text runs are retained; context bounds only the unchanged surrounding
words. Complete visual bands remain intact. Unexplained pixels or uncertain
extraction retain both full source pages with an explicit fallback reason.
"""
from collections import defaultdict
from copy import deepcopy
from html import escape as html_escape
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from xml.sax.saxutils import escape as xml_escape, quoteattr
import base64
import hashlib
import math
import re

from PIL import Image, ImageChops, ImageDraw
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as PDFImage, KeepTogether, PageBreak

from .merged import extract_blocks, fonts, tokens_for, merged_events, RED, GREEN, INK

DIGEST_VERSION = 1
DEFAULT_CONTEXT_WORDS = 30
MAX_IMAGE_PIXELS = 30_000_000
PNG_PREFIX = 'data:image/png;base64,'
NOTES = [
    'A reading copy of actual extracted changes, not an AI summary. Unchanged context is shortened; changed text is not.',
    'Source page numbers refer to the original Before/After PDFs, not pages in the full comparison.',
    'Complete visuals are retained. Uncertain or unexplained changes use full source pages, so some digests remain long.',
    'Text unsupported by the reading-copy font is retained as original images rather than silently discarded.',
    'PDF text order, page pairing and visual boundaries are heuristic. Use the original PDFs and full comparison to verify layout.',
]


def _context(value):
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError('context_words must be an integer from 0 to 100.')
    return value


def _page_image(directory, manifest, side, page):
    metadata = manifest['pages'][side][page - 1]
    with Image.open(Path(directory) / metadata['image']) as source:
        if source.width * source.height > MAX_IMAGE_PIXELS:
            raise ValueError('A digest page image exceeds the 30 megapixel limit.')
        return source.convert('RGB')


def _data_url(raw):
    return PNG_PREFIX + base64.b64encode(raw).decode('ascii')


def _full_visual(directory, manifest, pair, side):
    number = pair[side]
    page = manifest['pages'][side][number - 1]
    image = _page_image(directory, manifest, side, number)
    stream = BytesIO()
    image.save(stream, format='PNG')
    return {'kind': 'removed' if side == 'before' else 'added', 'side': side,
            'page': number, 'pair_id': pair['id'], 'image': _data_url(stream.getvalue()),
            'width': page['width'], 'height': page['height'], 'complete_page': True}


# These labels explicitly identify nearby explanatory material. They are not
# general semantic figure recognition; uncertain/unexplained pixels still fall
# back to source pages below.
ASSOCIATED_TEXT = re.compile(r"^(?:bottom\s+)?(?:legend|notes?|source|key)\s*[:.\-—]", re.I)


def _retain_visual_notes(directory, manifest, side, blocks):
    """Keep labeled legends/notes attached to their complete visual region."""
    consumed = set()
    for index, block in enumerate(blocks):
        if block['type'] != 'visual' or block['fallback']:
            continue
        bottom = block['bottom']
        attached = False
        previous_size = None
        for following_index in range(index + 1, len(blocks)):
            following = blocks[following_index]
            if following['page'] != block['page'] or following['type'] != 'text':
                break
            gap = following['top'] - bottom
            labeled = bool(ASSOCIATED_TEXT.match(' '.join(following['words'])))
            continuation = (attached and previous_size is not None and gap <= 10
                            and abs(following['size'] - previous_size) <= 1.5)
            if gap < -1 or gap > 36 or not (labeled or continuation):
                break
            consumed.add(following_index)
            attached = True
            previous_size = following['size']
            bottom = following['bottom']
        if attached:
            page = manifest['pages'][side][block['page'] - 1]
            block['bottom'] = min(page['height'], bottom + 4)
            block['height'] = block['bottom'] - block['top']
            image = _page_image(directory, manifest, side, block['page'])
            crop = image.crop((0, max(0, int(block['top'] / page['height'] * image.height)),
                               image.width, min(image.height, int(block['bottom'] / page['height'] * image.height) + 1)))
            stream = BytesIO()
            crop.save(stream, format='PNG')
            block['image'] = stream.getvalue()
            block['digest'] = hashlib.sha256(crop.tobytes() + str(crop.size).encode()).hexdigest()
    return [block for index, block in enumerate(blocks) if index not in consumed]


def _references(pair_ids, pairs):
    return {side + '_pages': sorted({pairs[p][side] for p in pair_ids if pairs[p][side] is not None})
            for side in ('before', 'after')}


def _pixel_remainder(directory, manifest, pair, blocks):
    """A conservative full-width mask: anything unexplained needs source pages."""
    if pair['before'] is None or pair['after'] is None:
        return False
    before = _page_image(directory, manifest, 'before', pair['before'])
    after = _page_image(directory, manifest, 'after', pair['after'])
    if before.size != after.size:
        return True
    difference = ImageChops.difference(before, after)
    draw = ImageDraw.Draw(difference)
    for block in blocks:
        page = manifest['pages'][block['side']][block['page'] - 1]
        # A small antialiasing/word-box margin does not remove other paragraphs.
        top = max(0, math.floor(block['top'] / page['height'] * difference.height) - 3)
        bottom = min(difference.height, math.ceil(block['bottom'] / page['height'] * difference.height) + 3)
        draw.rectangle((0, top, difference.width, bottom), fill=(0, 0, 0))
    return difference.getbbox() is not None


def _windows(events, context_words):
    windows = []
    index = 0
    while index < len(events):
        kind, key, _ = events[index]
        if key[0] != 'word' or kind == 'equal':
            index += 1
            continue
        start = index
        while index < len(events) and events[index][1][0] == 'word' and events[index][0] != 'equal':
            index += 1
        end = index
        left, right = start, end
        count = 0
        while left and count < context_words:
            previous = events[left - 1]
            if previous[1][0] != 'word' or previous[0] != 'equal':
                break
            left -= 1
            count += 1
        count = 0
        while right < len(events) and count < context_words:
            following = events[right]
            if following[1][0] != 'word' or following[0] != 'equal':
                break
            right += 1
            count += 1
        if windows and left <= windows[-1][1]:
            windows[-1] = (windows[-1][0], max(right, windows[-1][1]))
        else:
            windows.append((left, right))
    return windows


def build_digest(directory, manifest, context_words=DEFAULT_CONTEXT_WORDS):
    """Build a JSON-safe digest without modifying any source/package files.

    Schema version 1 has text entries with escaped-at-render-time runs and
    visual/fallback entries with self-contained PNG data URLs. Every changed
    page pair has an entry; unchanged pages are included only as nearby context.
    """
    context_words = _context(context_words)
    directory = Path(directory)
    pairs = {pair['id']: pair for pair in manifest['pairs']}
    changed = {key for key, pair in pairs.items() if pair['changed']}
    source_pair = {side: {pair[side]: key for key, pair in pairs.items() if pair[side] is not None}
                   for side in ('before', 'after')}
    entries = []
    fallback = {}
    events = []
    changed_blocks = defaultdict(list)
    notes = NOTES.copy()
    if changed:
        fonts()
        try:
            before_blocks = _retain_visual_notes(directory, manifest, 'before', extract_blocks(directory, manifest, 'before'))
            after_blocks = _retain_visual_notes(directory, manifest, 'after', extract_blocks(directory, manifest, 'after'))
            before = tokens_for(before_blocks, manifest, 'before')
            after = tokens_for(after_blocks, manifest, 'after')
            events = [(kind, key, block) for kind, (key, block) in merged_events(before, after)]
        except (OSError, ValueError, RuntimeError):
            # A verified package can still contain a PDF feature unsupported by
            # the text extractor. Its already-rendered originals remain useful.
            events = []
            fallback = {key: 'Text or visual extraction was unavailable; complete source pages retain this change.'
                        for key in changed}
            notes.append('Some content could not be extracted; full-page fallback was used.')
        for kind, key, block in events:
            pair_id = source_pair[block['side']][block['page']]
            if kind != 'equal' and pair_id in changed:
                changed_blocks[pair_id].append(block)
                if key[0] == 'visual' and block['fallback']:
                    fallback[pair_id] = 'Visual boundaries or readable text could not be located reliably; complete source pages are retained.'
        for pair_id in sorted(changed):
            if pair_id in fallback:
                continue
            if not changed_blocks[pair_id]:
                fallback[pair_id] = 'Rendered layout or source content changed without a reliable inline location; complete source pages are retained.'
            elif _pixel_remainder(directory, manifest, pairs[pair_id], changed_blocks[pair_id]):
                fallback[pair_id] = 'Rendered differences extend beyond the located text or visual edits; complete source pages preserve the remaining layout changes.'

    # Keep the actual event sequence for small inline context. Fallback pages
    # still retain their short located text hunks, but never duplicate crops.
    for start, end in _windows(events, context_words):
        selected = events[start:end]
        actual = [(kind, key, block) for kind, key, block in selected if kind != 'equal']
        if not any(source_pair[block['side']][block['page']] in changed for _, _, block in actual):
            continue
        pair_ids = sorted({source_pair[block['side']][block['page']] for _, _, block in selected})
        runs = []
        for kind, key, _ in selected:
            if runs and runs[-1]['kind'] == kind:
                runs[-1]['text'] += ' ' + key[1]
            else:
                runs.append({'kind': kind, 'text': key[1]})
        first = selected[0][2]
        first_pair = source_pair[first['side']][first['page']]
        entries.append({'type': 'text', 'title': 'Text change', 'pair_ids': pair_ids,
                        **_references(pair_ids, pairs), 'runs': runs,
                        'leading_omitted': start > 0 and events[start - 1][1][0] == 'word',
                        'trailing_omitted': end < len(events) and events[end][1][0] == 'word',
                        '_order': (first_pair, first['top'], start)})

    visual_groups = {}
    for index, (kind, key, block) in enumerate(events):
        if kind == 'equal' or key[0] != 'visual':
            continue
        pair_id = source_pair[block['side']][block['page']]
        if pair_id not in changed or pair_id in fallback:
            continue
        group_key = (pair_id, block['index'])
        if group_key not in visual_groups:
            visual_groups[group_key] = {'type': 'visual', 'title': 'Complete visual change',
                                       'pair_ids': [pair_id], **_references([pair_id], pairs),
                                       'visuals': [], '_order': (pair_id, block['top'], index)}
        visual_groups[group_key]['visuals'].append({
            'kind': kind, 'side': block['side'], 'page': block['page'], 'pair_id': pair_id,
            'image': _data_url(block['image']), 'width': block['width'], 'height': block['height'],
            'complete_page': False})
    entries.extend(visual_groups.values())
    for pair_id, reason in fallback.items():
        pair = pairs[pair_id]
        entries.append({'type': 'fallback', 'title': 'Full-page fallback', 'reason': reason,
                        'pair_ids': [pair_id], **_references([pair_id], pairs),
                        'visuals': [_full_visual(directory, manifest, pair, side)
                                    for side in ('before', 'after') if pair[side] is not None],
                        '_order': (pair_id, -1, -1)})
    entries.sort(key=lambda entry: entry.pop('_order'))
    for index, entry in enumerate(entries, 1):
        entry['id'] = f'change-{index}'
    page_pairs = []
    for pair_id, pair in pairs.items():
        page_pairs.append({key: deepcopy(pair[key]) for key in ('id', 'before', 'after', 'kind', 'changed')})
        page_pairs[-1]['entry_ids'] = [entry['id'] for entry in entries if pair_id in entry['pair_ids']]
    summary = deepcopy(manifest['summary'])
    summary.update(entries=len(entries), text_entries=sum(e['type'] == 'text' for e in entries),
                   visual_entries=sum(e['type'] == 'visual' for e in entries),
                   fallback_entries=sum(e['type'] == 'fallback' for e in entries),
                   included_context_words=sum(len(run['text'].split()) for e in entries if e['type'] == 'text'
                                              for run in e['runs'] if run['kind'] == 'equal'),
                   included_changed_words=sum(len(run['text'].split()) for e in entries if e['type'] == 'text'
                                              for run in e['runs'] if run['kind'] != 'equal'))
    result = {'format': 'reportlens-digest', 'version': DIGEST_VERSION, 'context_words': context_words,
              'before': deepcopy(manifest['before']), 'after': deepcopy(manifest['after']),
              'summary': summary, 'page_pairs': page_pairs, 'entries': entries, 'notes': notes}
    validate_digest(result)
    return result


def _image_bytes(value):
    if not isinstance(value, str) or not value.startswith(PNG_PREFIX):
        raise ValueError('Digest visuals must be embedded PNG images.')
    try:
        raw = base64.b64decode(value[len(PNG_PREFIX):], validate=True)
    except (ValueError, TypeError) as error:
        raise ValueError('Invalid digest image encoding.') from error
    if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Invalid digest PNG signature.')
    return raw


def validate_digest(data):
    """Validate the public JSON schema before serving or rendering it."""
    try:
        if data['format'] != 'reportlens-digest' or data['version'] != DIGEST_VERSION:
            raise ValueError('Unsupported ReportLens digest version.')
        _context(data['context_words'])
        for side in ('before', 'after'):
            if not isinstance(data[side], dict) or not isinstance(data[side].get('label'), str):
                raise ValueError('Invalid digest source metadata.')
        if not isinstance(data['entries'], list) or not isinstance(data['page_pairs'], list):
            raise ValueError('Invalid digest entries or page pairs.')
        pairs = {}
        for pair in data['page_pairs']:
            if type(pair['id']) is not int or pair['id'] < 0 or pair['id'] in pairs or type(pair['changed']) is not bool:
                raise ValueError('Invalid digest page pair.')
            if not isinstance(pair['kind'], str):
                raise ValueError('Invalid digest page pair kind.')
            for side in ('before', 'after'):
                if pair[side] is not None and (type(pair[side]) is not int or pair[side] < 1):
                    raise ValueError('Invalid digest source page.')
            if pair['before'] is None and pair['after'] is None:
                raise ValueError('Empty digest page pair.')
            pairs[pair['id']] = pair
        ids = set()
        for entry in data['entries']:
            if not isinstance(entry['id'], str) or not re.fullmatch(r'change-[1-9]\d*', entry['id']) or entry['id'] in ids:
                raise ValueError('Invalid digest entry identifier.')
            ids.add(entry['id'])
            if entry['type'] not in ('text', 'visual', 'fallback') or not isinstance(entry['title'], str):
                raise ValueError('Invalid digest entry type.')
            pair_ids = entry['pair_ids']
            if not isinstance(pair_ids, list) or not pair_ids or any(type(p) is not int or p not in pairs for p in pair_ids):
                raise ValueError('Invalid digest page pair reference.')
            if any(entry[key] != value for key, value in _references(pair_ids, pairs).items()):
                raise ValueError('Digest source page references do not match their page pairs.')
            if entry['type'] == 'text':
                if not isinstance(entry['runs'], list) or not entry['runs']:
                    raise ValueError('Empty digest text change.')
                for run in entry['runs']:
                    if run['kind'] not in ('equal', 'removed', 'added') or not isinstance(run['text'], str):
                        raise ValueError('Invalid digest text run.')
                if not any(run['kind'] != 'equal' for run in entry['runs']):
                    raise ValueError('Digest text entry contains no changed text.')
                if any(type(entry[key]) is not bool for key in ('leading_omitted', 'trailing_omitted')):
                    raise ValueError('Invalid digest omission markers.')
            else:
                if not isinstance(entry['visuals'], list) or not entry['visuals']:
                    raise ValueError('Empty digest visual change.')
                if entry['type'] == 'fallback' and not isinstance(entry['reason'], str):
                    raise ValueError('Missing digest fallback reason.')
                for visual in entry['visuals']:
                    side = visual['side']
                    if side not in ('before', 'after') or visual['kind'] != ('removed' if side == 'before' else 'added'):
                        raise ValueError('Invalid digest visual side.')
                    if visual['pair_id'] not in pair_ids or visual['page'] != pairs[visual['pair_id']][side]:
                        raise ValueError('Invalid digest visual page.')
                    if type(visual['complete_page']) is not bool:
                        raise ValueError('Invalid digest visual boundary metadata.')
                    if any(type(visual[k]) not in (int, float) or not math.isfinite(visual[k]) or not 0 < visual[k] < 100_000
                           for k in ('width', 'height')):
                        raise ValueError('Invalid digest visual dimensions.')
                    raw = _image_bytes(visual['image'])
                    with Image.open(BytesIO(raw)) as image:
                        if image.width * image.height > MAX_IMAGE_PIXELS:
                            raise ValueError('A digest image exceeds the 30 megapixel limit.')
                        image.verify()
        for pair in pairs.values():
            expected = [entry['id'] for entry in data['entries'] if pair['id'] in entry['pair_ids']]
            if pair['entry_ids'] != expected or (pair['changed'] and not expected):
                raise ValueError('A changed page pair is missing from the digest.')
        for key in ('added_words', 'removed_words', 'changed_pairs', 'page_pairs', 'entries', 'text_entries', 'visual_entries', 'fallback_entries', 'included_context_words', 'included_changed_words'):
            if type(data['summary'][key]) is not int or data['summary'][key] < 0:
                raise ValueError('Invalid digest summary count.')
        if data['summary']['entries'] != len(ids):
            raise ValueError('Digest entry count does not match.')
        if not isinstance(data['notes'], list) or not all(isinstance(note, str) for note in data['notes']):
            raise ValueError('Invalid digest notes.')
    except (KeyError, TypeError, AttributeError, OSError) as error:
        raise ValueError('Malformed ReportLens digest.') from error


def _links(links):
    result = {}
    for key, value in (links or {}).items():
        if key not in ('before', 'after', 'full'):
            continue
        if not isinstance(value, str) or any(ord(char) < 32 for char in value):
            raise ValueError('Digest links must be ordinary local or HTTP(S) URLs.')
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in ('', 'http', 'https', 'file') or (parsed.scheme == 'file' and parsed.netloc not in ('', 'localhost')):
            raise ValueError('Digest links must be local file or HTTP(S) URLs.')
        if parsed.netloc and not parsed.scheme:
            raise ValueError('Use an explicit HTTP(S) scheme in digest links.')
        result[key] = value
    return result


def _source_url(url, page):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, f'page={page}'))


def _source_labels(entry, links, html=False):
    result = []
    for side in ('before', 'after'):
        for page in entry[side + '_pages']:
            label = f'{side.title()} source p. {page}'
            if side in links:
                url = _source_url(links[side], page)
                if html:
                    label = f'<a href="{html_escape(url, quote=True)}">{label}</a>'
                else:
                    label = f'<link href={quoteattr(url)} color="{GREEN}">{label}</link>'
            result.append(label)
    return ' &middot; '.join(result) if html else ' / '.join(result)


def render_digest_html(data, links=None):
    """Return a self-contained offline HTML reading copy; visuals are inline."""
    validate_digest(data)
    links = _links(links)
    summary = data['summary']
    navigation = ' '.join(f'<a href="{html_escape(url, quote=True)}">{label}</a>'
                          for key, label in (('before', 'Before source'), ('after', 'After source'), ('full', 'Full comparison'))
                          if (url := links.get(key)))
    articles = []
    for index, entry in enumerate(data['entries'], 1):
        body = ''
        if entry['type'] == 'text':
            chunks = []
            for run in entry['runs']:
                text = html_escape(run['text'])
                tag = {'equal': 'span', 'removed': 'del', 'added': 'ins'}[run['kind']]
                chunks.append(f'<{tag}>{text}</{tag}>')
            body = '<p class="prose">' + ('<span class="ellipsis">… </span>' if entry['leading_omitted'] else '')
            body += ' '.join(chunks) + ('<span class="ellipsis"> …</span>' if entry['trailing_omitted'] else '') + '</p>'
        else:
            if entry['type'] == 'fallback':
                body += f'<p class="reason">{html_escape(entry["reason"])}</p>'
                body += f'<details><summary>Show complete source pages ({len(entry["visuals"])})</summary>'
            for visual in entry['visuals']:
                label = f'{visual["side"].title()} source p. {visual["page"]} — ' + ('complete source page' if visual['complete_page'] else 'complete visual region')
                body += f'<figure class="{visual["kind"]}"><figcaption>{label}</figcaption><img src="{visual["image"]}" alt="{html_escape(label, quote=True)}"></figure>'
            if entry['type'] == 'fallback':
                body += '</details>'
        articles.append(f'<article id="{entry["id"]}" class="{entry["type"]}"><h2>{index:02d} · {html_escape(entry["title"])}</h2>'
                        f'<p class="references">{_source_labels(entry, links, html=True)}</p>{body}</article>')
    if not articles:
        articles.append('<section class="empty"><h2>No changes detected</h2><p>The compared reports have no detected text or rendered-page changes.</p></section>')
    labels = ' → '.join(html_escape(str(data[side].get('label', side))) for side in ('before', 'after'))
    notes = ''.join(f'<li>{html_escape(note)}</li>' for note in data['notes'])
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>ReportLens — Changes digest</title><style>
:root{{color-scheme:light;--ink:{INK};--red:{RED};--green:{GREEN}}}*{{box-sizing:border-box}}body{{margin:0;background:#f2f5f2;color:var(--ink);font:16px/1.65 system-ui,-apple-system,sans-serif}}main{{max-width:960px;margin:auto;padding:44px 28px}}header{{padding-bottom:26px;border-bottom:1px solid #cedbd4}}.brand{{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--green);font-weight:700}}h1{{font-size:40px;line-height:1.15;margin:12px 0}}h2{{font-size:19px;margin:0 0 8px}}.meta,.references,figcaption,footer{{font-size:13px;color:#52655c}}.stats{{font-size:17px;font-weight:600}}nav{{display:flex;gap:12px;flex-wrap:wrap}}a{{color:var(--green);text-underline-offset:3px}}nav a{{padding:5px 10px;background:#e5eee8;border-radius:6px}}article,.empty{{background:#fff;border:1px solid #dce6de;border-radius:12px;padding:24px;margin:22px 0;break-inside:auto}}.prose{{font-family:Georgia,serif;font-size:18px;overflow-wrap:anywhere}}del{{color:var(--red);text-decoration-thickness:1.5px}}ins{{color:var(--green);text-decoration-thickness:1.5px}}.ellipsis{{color:#78867d}}.reason{{padding:10px 14px;background:#fff4df;border-left:3px solid #c3933a;font-size:14px}}summary{{cursor:pointer;color:var(--green);font-weight:600}}details{{padding:10px 0}}figure{{margin:18px 0;break-inside:avoid}}figure img{{display:block;max-width:100%;height:auto;margin:10px auto 0;border:1px solid #e3e8e4}}figcaption{{font-weight:600}}figure.removed figcaption{{color:var(--red)}}figure.added figcaption{{color:var(--green)}}footer{{margin-top:30px}}@media(max-width:600px){{main{{padding:24px 14px}}h1{{font-size:32px}}article{{padding:18px}}}}@media print{{body{{background:white}}main{{max-width:none;padding:0}}article{{border-radius:0;margin:14px 0}}nav a{{background:none;padding:0}}figure img{{max-height:230mm;object-fit:contain}}a{{color:inherit}}}}@page{{margin:18mm}}
</style></head><body><main><header><div class="brand">ReportLens / Changes only</div><h1>Changes digest</h1><p class="meta">{labels}</p>
<p class="stats">{summary['entries']} review entries · +{summary['added_words']} / −{summary['removed_words']} words · {summary['changed_pairs']} changed page pairs</p>
<p>Actual edits with up to {data['context_words']} unchanged words on each side. <del>Removed text</del> and <ins>added text</ins> appear together.</p>
<p class="meta">{summary['fallback_entries']} full-page fallbacks, collapsed below. Source-page references point to the original reports.</p><nav>{navigation}</nav></header>
{''.join(articles)}<footer><ul>{notes}</ul></footer></main></body></html>'''


def _pdf_source_label(value):
    """Use explicit Unicode notation where the embedded PDF font has no glyph."""
    glyphs = pdfmetrics.getFont('Lens').face.charToGlyph
    result = []
    replaced = False
    for character in str(value):
        code = ord(character)
        if code < 32 or code == 127 or code not in glyphs:
            result.append((r'\u' + f'{code:04X}') if code <= 0xFFFF else (r'\U' + f'{code:08X}'))
            replaced = True
        else:
            result.append(character)
    return ''.join(result), replaced


def export_digest_pdf(data, target, links=None):
    """Write a compact reflowed PDF without embedding the complete source PDFs."""
    validate_digest(data)
    links = _links(links)
    fonts()
    target = Path(target)
    body = ParagraphStyle('DigestBody', fontName='Lens', fontSize=11, leading=16,
                          textColor=HexColor(INK), spaceAfter=10, splitLongWords=True)
    small = ParagraphStyle('DigestSmall', parent=body, fontSize=8.5, leading=12, spaceAfter=7)
    heading = ParagraphStyle('DigestHeading', parent=body, fontName='LensBold', fontSize=24, leading=29, spaceAfter=12)
    entry_heading = ParagraphStyle('DigestEntry', parent=body, fontName='LensBold', fontSize=12, leading=17, spaceBefore=10, spaceAfter=5, keepWithNext=True)
    summary = data['summary']
    story = [Paragraph('ReportLens / Changes digest', heading)]
    escaped_labels = False
    for side in ('before', 'after'):
        label, replaced = _pdf_source_label(data[side].get('label', side))
        escaped_labels |= replaced
        story.append(Paragraph(f'{side.upper()}: {xml_escape(label)}', small))
    if escaped_labels:
        story.append(Paragraph('Unsupported characters in source labels are shown as Unicode escapes. '
                               'Original labels are preserved in the HTML and JSON digest.', small))
    story.append(Paragraph(f'{summary["entries"]} review entries / +{summary["added_words"]} added words / '
                           f'-{summary["removed_words"]} removed words / {summary["changed_pairs"]} changed page pairs', body))
    story.append(Paragraph(f'<font color="{RED}"><strike>Removed text</strike></font> and '
                           f'<font color="{GREEN}"><u>added text</u></font>; up to {data["context_words"]} unchanged words per side. '
                           f'{summary["fallback_entries"]} full-page fallbacks are retained in the appendix. Source references use original PDF pages.', small))
    navigation = [f'<link href={quoteattr(links[key])} color="{GREEN}">{label}</link>'
                  for key, label in (('before', 'Before source'), ('after', 'After source'), ('full', 'Full comparison')) if key in links]
    if navigation:
        story.append(Paragraph(' / '.join(navigation), small))
    def add_visuals(entry, anchor=None):
        for index, visual in enumerate(entry['visuals']):
            color = RED if visual['side'] == 'before' else GREEN
            label = f'{visual["side"].upper()} source p. {visual["page"]} / ' + ('complete source page' if visual['complete_page'] else 'complete visual region')
            destination = f'<a name="{anchor}"/>' if anchor and index == 0 else ''
            caption = Paragraph(destination + f'<font color="{color}">{label}</font>', small)
            ratio = min((A4[0] - 88) / visual['width'], (A4[1] - 155) / visual['height'])
            image = PDFImage(BytesIO(_image_bytes(visual['image'])),
                             width=visual['width'] * ratio, height=visual['height'] * ratio)
            story.append(KeepTogether([caption, image, Spacer(1, 10)]))

    for index, entry in enumerate(data['entries'], 1):
        entry_start = [Paragraph(f'<a name="entry-{entry["id"]}"/>{index:02d}. {xml_escape(entry["title"])}', entry_heading),
                       Paragraph(_source_labels(entry, links), small)]
        if entry['type'] == 'fallback':
            story.append(KeepTogether([*entry_start, Paragraph(xml_escape(entry['reason']), small),
                                       Paragraph(f'<link href="#fallback-{entry["id"]}" color="{GREEN}">'
                                                 'View complete source pages in appendix</link>', small)]))
            continue
        story.extend(entry_start)
        if entry['type'] == 'text':
            chunks = []
            for run in entry['runs']:
                text = xml_escape(run['text'])
                if run['kind'] == 'removed':
                    text = f'<font color="{RED}"><strike>{text}</strike></font>'
                elif run['kind'] == 'added':
                    text = f'<font color="{GREEN}"><u>{text}</u></font>'
                chunks.append(text)
            paragraph = ('... ' if entry['leading_omitted'] else '') + ' '.join(chunks) + (' ...' if entry['trailing_omitted'] else '')
            story.append(Paragraph(paragraph, body))
        else:
            add_visuals(entry)
    if not data['entries']:
        story.append(Paragraph('No changes detected', entry_heading))
        story.append(Paragraph('The compared reports have no detected text or rendered-page changes.', body))
    story.append(Spacer(1, 12))
    for note in data['notes']:
        story.append(Paragraph(xml_escape(note), small))
    fallback_entries = [(index, entry) for index, entry in enumerate(data['entries'], 1) if entry['type'] == 'fallback']
    for index, entry in fallback_entries:
        for visual_index, visual in enumerate(entry['visuals']):
            # Each complete source page gets a compact explanation on the same
            # sheet. Measure it first so headings never consume an otherwise
            # empty sheet before a full-size image that cannot fit.
            destination = f'<a name="fallback-{entry["id"]}"/>' if visual_index == 0 else ''
            color = RED if visual['side'] == 'before' else GREEN
            label = f'{index:02d}. {visual["side"].upper()} source p. {visual["page"]} / complete source page'
            prefix = [Paragraph(destination + 'Full source page appendix', entry_heading),
                      Paragraph(f'<font color="{color}">{label}</font>', small),
                      Paragraph(xml_escape(entry['reason']) +
                                f'<br/><link href="#entry-{entry["id"]}" color="{GREEN}">Back to change notice</link>', small)]
            width = A4[0] - 88
            prefix_height = sum(item.wrap(width, A4[1])[1] + item.getSpaceBefore() + item.getSpaceAfter() for item in prefix)
            available_height = A4[1] - 40 - 44 - 12 - prefix_height - 10
            ratio = min(width / visual['width'], available_height / visual['height'])
            image = PDFImage(BytesIO(_image_bytes(visual['image'])),
                             width=visual['width'] * ratio, height=visual['height'] * ratio)
            story.extend([PageBreak(), KeepTogether([*prefix, image])])
    def footer(canvas, document):
        canvas.setFont('Lens', 8)
        canvas.setFillColor(HexColor('#53635e'))
        canvas.drawString(44, 24, 'ReportLens / Changes digest / source pages referenced above')
        canvas.drawRightString(A4[0] - 44, 24, str(document.page))
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + '.partial')
    try:
        SimpleDocTemplate(str(temporary), pagesize=A4, rightMargin=44, leftMargin=44,
                          topMargin=40, bottomMargin=44, title='ReportLens - changes digest',
                          author='ReportLens').build(story, onFirstPage=footer, onLaterPages=footer)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target
