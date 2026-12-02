"""Collect original PDF regions without re-typesetting their contents.

PDF-only comparisons deliberately keep separate original before/after excerpts.
Pixel coverage, rather than font colors, locates changes. Ambiguous graphics,
scans, geometry changes and unpaired pages retain complete pages explicitly.
"""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
import math

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageChops

from .compare import PDF_LOCK

FOCUS_VERSION = 1
RENDER_SCALE = 2.5  # 180 dpi; HTML previews preserve appearance, not selectable text.


def merge_intervals(intervals, gap=0):
    result = []
    for low, high in sorted(intervals):
        if result and low <= result[-1][1] + gap:
            result[-1][1] = max(result[-1][1], high)
        else:
            result.append([low, high])
    return result


def _full_region(source, page, size, reason, pair_id):
    return {'source': source, 'page': page, 'bbox': [0, 0, *size],
            'kind': 'fallback', 'reason': reason, 'pair_ids': [pair_id]}


def _runs(mask):
    """Every nonzero pixel row is covered; no minimum-size edit is discarded."""
    # BOX can round a single changed pixel away. Use the original row extrema.
    active = [mask.crop((0, y, mask.width, y + 1)).getbbox() is not None
              for y in range(mask.height)]
    intervals, start = [], None
    for y, changed in enumerate([*active, False]):
        if changed and start is None:
            start = y
        if not changed and start is not None:
            intervals.append([start, y]); start = None
    return intervals


def _page_regions(directory, manifest, pair, pages, context, display_sizes):
    sizes = {side: display_sizes[side][pair[side] - 1] for side in pages}
    reason = None
    if len(pages) != 2:
        reason = 'Inserted or deleted page: the complete original page is retained.'
    elif any(p.rotation or tuple(p.mediabox[:2]) != (0, 0) or tuple(p.cropbox) != tuple(p.mediabox) for p in pages.values()):
        reason = 'Rotated, cropped or offset source page: the complete displayed page is retained.'
    elif sizes['before'] != sizes['after']:
        reason = 'Page geometry differs; reliable shared crop coordinates are unavailable.'
    elif any(not p.chars for p in pages.values()):
        reason = 'Image-only or empty page: no OCR or reliable content boundary is available.'
    elif any(p.images or p.curves or p.rects or p.lines for p in pages.values()):
        # A table/diagram can have disconnected panels, captions and legends.
        # Do not equate a connected pixel component with a complete semantic object.
        reason = 'Graphics, table rules or formula strokes need complete page context; object boundaries are uncertain.'
    if reason:
        return [_full_region(side, pair[side], sizes[side], reason, pair['id']) for side in pages]
    images = {}
    for side in pages:
        relative = manifest['pages'][side][pair[side] - 1]['image']
        with Image.open(directory / relative) as image:
            images[side] = image.convert('RGB')
    if images['before'].size != images['after'].size:
        reason = 'Source preview sizes differ; retain the complete pages.'
        return [_full_region(side, pair[side], sizes[side], reason, pair['id']) for side in pages]
    # Actual pixels, including black text, symbols and pre-existing colors.
    difference = ImageChops.difference(images['before'], images['after'])
    channels = difference.split()
    mask = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    raw = _runs(mask)
    if not raw:
        reason = 'The comparison records a change but image coordinates do not explain it; retain complete pages.'
        return [_full_region(side, pair[side], sizes[side], reason, pair['id']) for side in pages]
    width, height = sizes['before']
    scale = height / mask.height
    intervals = [[max(0, low * scale - context - 2), min(height, high * scale + context + 2)] for low, high in raw]
    # Snap crop edges outwards around all intersecting glyphs, including math
    # subscripts/superscripts. Never let a context limit cut a line in half.
    chars = [c for p in pages.values() for c in p.chars]
    for interval in intervals:
        low, high = interval
        crossed = [c for c in chars if c['bottom'] > low and c['top'] < high]
        if crossed:
            interval[:] = [max(0, min(low, min(c['top'] for c in crossed) - 1)),
                           min(height, max(high, max(c['bottom'] for c in crossed) + 1))]
    intervals = merge_intervals(intervals, gap=6)
    result = []
    for low, high in intervals:
        marginal = high <= 40 or low >= height - 40
        for side in ('before', 'after'):
            result.append({'source': side, 'page': pair[side], 'bbox': [0, low, width, high],
                           'kind': 'excerpt', 'reason': ('Margin / page-number appearance change.' if marginal else
                           'Original before/after region; pixel differences and complete text lines are covered.'),
                           'pair_ids': [pair['id']], 'margin_only': marginal})
    return result


def _render_snippet(directory, region, documents):
    source = region['source']
    if source not in documents:
        documents[source] = pdfium.PdfDocument(str(directory / f'{source}.pdf'))
    page = documents[source][region['page'] - 1]
    try:
        width, height = page.get_size()
        bbox = [0, 0, width, height] if region['kind'] == 'fallback' else region['bbox']
        x0, top, x1, bottom = bbox
        if not all(math.isfinite(float(v)) for v in bbox) or not (0 <= x0 < x1 <= width + .1 and 0 <= top < bottom <= height + .1):
            raise ValueError('A focused excerpt has invalid source coordinates.')
        scale = min(RENDER_SCALE, (30_000_000 / (width * height)) ** .5)
        bitmap = page.render(scale=scale, crop=(x0, height - bottom, width - x1, top))
        try:
            image = bitmap.to_pil().convert('RGB')
            stream = BytesIO(); image.save(stream, format='PNG')
        finally:
            bitmap.close()
        return {'source': source, 'page': region['page'], 'bbox': list(bbox),
                'page_size': [width, height], 'image': 'data:image/png;base64,' + b64encode(stream.getvalue()).decode('ascii'),
                'preview_dpi': round(scale * 72, 2), 'marker_ids': region.get('marker_ids', [])}
    finally:
        page.close()


def build_focused(directory, manifest, context_points=24):
    """Return shareable location metadata and original-appearance previews.

    Package originals and metadata are read only. No changed pair is silently
    skipped. Native page coordinates never imply before/after page equivalence.
    """
    if isinstance(context_points, bool) or not isinstance(context_points, (int, float)) or not math.isfinite(context_points) or not 0 <= context_points <= 144:
        raise ValueError('Context points must be a number from 0 to 144.')
    directory = Path(directory)
    native = manifest.get('pdf_export', {}).get('layout') == 'latex' and (directory / 'diff.pdf').is_file()
    mode = 'native' if native else 'original-pairs'
    coverage = {}
    notes = ['A generated snapshot: generate again after the report changes.',
             'HTML previews are original-appearance images, not selectable or reflowed text.',
             'Coordinates use PDF points from the top-left of the displayed source page. Diff page numbers are not before/after page numbers.']
    grouped = []
    if native:
        from .native_excerpts import locate_native_excerpts
        located = locate_native_excerpts(directory / 'diff.pdf', manifest, context_points=context_points)
        coverage = {k: v for k, v in located.items() if k != 'regions'}
        for region in located['regions']:
            grouped.append([region])
        notes.append('Native excerpts use the compiled LaTeX diff itself, preserving its visible inline markup and report typography.')
    else:
        notes.append('PDF-only inputs retain separate original Before / After regions. This is not a native single-flow inline diff.')
        display_sizes = {}
        with PDF_LOCK:
            for side in ('before', 'after'):
                with pdfium.PdfDocument(str(directory / f'{side}.pdf')) as document:
                    display_sizes[side] = []
                    for page in document:
                        display_sizes[side].append(list(page.get_size()))
                        page.close()
        with pdfplumber.open(directory / 'before.pdf') as old, pdfplumber.open(directory / 'after.pdf') as new:
            for pair in manifest['pairs']:
                if not pair['changed']:
                    continue
                pages = {side: doc.pages[pair[side] - 1] for side, doc in [('before', old), ('after', new)] if pair[side] is not None}
                regions = _page_regions(directory, manifest, pair, pages, context_points, display_sizes)
                if regions and regions[0]['kind'] == 'fallback':
                    grouped.append(regions)
                else:
                    for i in range(0, len(regions), 2):
                        grouped.append(regions[i:i + 2])
        coverage = {'method': 'original-page-pixel-coverage', 'changed_pair_ids': [p['id'] for p in manifest['pairs'] if p['changed']]}
    pairs = {p['id']: p for p in manifest['pairs']}
    entries, documents = [], {}
    with PDF_LOCK:
        try:
            for number, regions in enumerate(grouped, 1):
                pair_ids = sorted({p for r in regions for p in r.get('pair_ids', []) if p in pairs})
                kind = 'fallback' if any(r['kind'] == 'fallback' for r in regions) else 'excerpt'
                entries.append({'id': f'focus-{number}', 'kind': kind,
                                'label': regions[0].get('label') or ('Complete page fallback' if kind == 'fallback' else 'Original appearance excerpt'),
                                'reason': regions[0].get('reason', ''), 'pair_ids': pair_ids,
                                'before_pages': sorted({pairs[p]['before'] for p in pair_ids if pairs[p]['before'] is not None}),
                                'after_pages': sorted({pairs[p]['after'] for p in pair_ids if pairs[p]['after'] is not None}),
                                'snippets': [_render_snippet(directory, r, documents) for r in regions]})
        finally:
            for document in documents.values():
                document.close()
    return {'format': 'reportlens-focus', 'version': FOCUS_VERSION, 'mode': mode,
            'before': manifest['before'], 'after': manifest['after'], 'context_points': context_points,
            'summary': {**manifest['summary'], 'entries': len(entries),
                        'excerpt_entries': sum(e['kind'] == 'excerpt' for e in entries),
                        'fallback_entries': sum(e['kind'] == 'fallback' for e in entries),
                        'source_pages': len({(s['source'], s['page']) for e in entries for s in e['snippets']}),
                        'retained_page_equivalents': round(sum((s['bbox'][3] - s['bbox'][1]) / s['page_size'][1] for e in entries for s in e['snippets']), 2)},
            'notes': notes, 'coverage': coverage, 'entries': entries}
