"""Locate original PDF excerpts from explicit native-diff provenance.

Coordinates are PDF points, top-left origin. No colors, extracted prose or
source/diff page-number equivalence are used to identify edits. Version-1 native
PDFs carry link rectangles for every rendered DIF text invocation and paired
named destinations around each complete changed visual. An end-of-document
counter and expected-object records make missing provenance a visible fallback.

Older packages remain readable: without this provenance, complete native body
pages are retained. This module only locates regions; exporters must copy/raster
these actual PDF regions rather than reconstructing their typography.
"""
from collections import defaultdict
import math
import re

import pdfplumber
from pdfminer.pdftypes import resolve1

PROVENANCE = 'reportlens-native-excerpts-v1'
TEXT = re.compile(r'^reportlens-text-(\d+)-(add|del)(-math)?$')
MAX_TEXT_MARKERS = 300_000
OBJECT = re.compile(r'^reportlens-object-([a-f0-9]{40}-(?:before|after))-(start|end|expected)$')
COUNT = re.compile(r'^reportlens-native-count-(\d+)$')
UNLOCATED = re.compile(r'^reportlens-unlocated-(\d+)-(start|end|expected)$')


def _name(value):
    return value.decode('utf-8', 'replace') if isinstance(value, bytes) else str(value)


def _destinations(pdf):
    """Resolve the PDF name tree using pdfplumber's existing PDFMiner parser."""
    raw = {}
    seen = set()

    def walk(value, depth=0):
        if depth > 32:
            raise ValueError('Native PDF destination tree exceeds the safe depth.')
        if hasattr(value, 'objid'):
            if value.objid in seen:
                return
            seen.add(value.objid)
        node = resolve1(value)
        if not isinstance(node, dict):
            return
        pairs = resolve1(node.get('Names', []))
        for i in range(0, len(pairs) - 1, 2):
            raw[_name(pairs[i])] = pairs[i + 1]
        for child in resolve1(node.get('Kids', [])):
            walk(child, depth + 1)

    names = resolve1(pdf.doc.catalog.get('Names', {}))
    if isinstance(names, dict):
        walk(names.get('Dests', {}))
    legacy = resolve1(pdf.doc.catalog.get('Dests', {}))
    if isinstance(legacy, dict):
        for key, value in legacy.items():
            raw[_name(key)] = value
    pages = {page.page_obj.pageid: page for page in pdf.pages}
    located = {}
    for key, value in raw.items():
        destination = resolve1(value)
        if isinstance(destination, dict):
            destination = resolve1(destination.get('D'))
        if not isinstance(destination, (list, tuple)) or len(destination) < 2:
            continue
        reference = destination[0]
        page = pages.get(getattr(reference, 'objid', None))
        if page is None:
            continue
        mode = getattr(destination[1], 'name', str(destination[1]))
        if mode == 'XYZ' and len(destination) >= 4 and destination[3] is not None:
            top = float(page.height) - float(destination[3])
        elif mode in ('FitH', 'FitBH') and len(destination) >= 3 and destination[2] is not None:
            top = float(page.height) - float(destination[2])
        else:
            continue
        if math.isfinite(top):
            located[key] = (page.page_number, top)
    return located


def _body_start(pdf, destinations):
    if PROVENANCE in destinations:
        return destinations[PROVENANCE][0]
    # Only omit the positively identified ReportLens cover. Continuation cover
    # sheets may remain in legacy fallback: inclusion is safer than omission.
    if pdf.pages:
        first = pdf.pages[0]
        text = first.extract_text() or ''
        targets = [_annotation_target(a) for a in (first.annots or [])]
        if ('ReportLens comparison' in text and 'Changed places' in text and
                any(target.startswith('reportlens-change-') for target in targets)):
            return 2
    return 1


def _annotation_target(annotation):
    data = annotation.get('data', {})
    action = resolve1(data.get('A', {}))
    target = action.get('D', '') if isinstance(action, dict) else ''
    return _name(data.get('Dest', target))


def _full_pages(pdf, start, reason):
    return [{'source': 'diff', 'page': page.page_number,
             'bbox': [0.0, 0.0, float(page.width), float(page.height)],
             'kind': 'fallback', 'reason': reason, 'pair_ids': [],
             'marker_ids': [], 'label': 'Full native diff page (safe fallback)'}
            for page in pdf.pages if page.page_number >= start]


def _safe_band(page, top, bottom):
    """Keep whole glyph rows and visible objects, with safe edge whitespace."""
    height = float(page.height)
    keep_top, keep_bottom = top <= 0, bottom >= height
    # Glyph boxes differ within a line (capitals, accents, descenders). Union
    # vertically overlapping boxes first so a crop never retains half a row.
    lines = []
    for char in sorted(page.chars, key=lambda c: c['top']):
        a, b = float(char['top']), float(char['bottom'])
        if lines and a <= lines[-1][1] + 0.5:
            lines[-1][1] = max(lines[-1][1], b)
        else:
            lines.append([a, b])
    shapes = [(float(item.get('top', 0)), float(item.get('bottom', 0)))
              for item in [*page.images, *page.rects, *page.curves, *page.lines]]
    intervals = lines + shapes
    for _ in range(len(intervals) + 1):
        old = (top, bottom)
        for a, b in intervals:
            if a < top < b:
                top = a
            if a < bottom < b:
                bottom = b
        top, bottom = max(0.0, top), min(height, bottom)
        if old == (top, bottom):
            break
    # Add whitespace without stepping into the next row and recursively pulling
    # a whole paragraph into the excerpt. Short gaps use their midpoint.
    included = [(a, b) for a, b in intervals if b > top + 0.01 and a < bottom - 0.01]
    if included:
        content_top = min(a for a, b in included)
        content_bottom = max(b for a, b in included)
        previous = max([b for a, b in intervals if b <= content_top] or [0.0])
        following = min([a for a, b in intervals if a >= content_bottom] or [height])
        top = min(top, content_top) - min(3.0, max(0.0, content_top - previous) / 2)
        bottom = max(bottom, content_bottom) + min(3.0, max(0.0, following - content_bottom) / 2)
        # Do not touch an excluded neighboring glyph at the crop edge.
        top = max(top, previous + min(3.0, max(0.0, content_top - previous) / 2))
        bottom = min(bottom, following - min(3.0, max(0.0, following - content_bottom) / 2))
    return (0.0 if keep_top else max(0.0, top)), (height if keep_bottom else min(height, bottom))


def locate_native_excerpts(path, manifest, context_points=24):
    """Return ``regions``, ``provenance`` and auditable ``coverage`` metadata.

    Native diff page numbers deliberately do not claim before/after source page
    equivalence, and ``pair_ids`` are empty. All ranges of a multipage object are
    retained; objects whose geometry/rotation is uncertain fall back to pages.
    A missing text/object marker falls back to every native body page, avoiding
    silently discarding the location that could not be reconstructed.
    """
    if (isinstance(context_points, bool) or not isinstance(context_points, (int, float)) or
            not math.isfinite(context_points) or not 0 <= context_points <= 144):
        raise ValueError('context_points must be a finite number from 0 to 144.')
    changed_pairs = [p['id'] for p in manifest.get('pairs', []) if p.get('changed')]
    with pdfplumber.open(path) as pdf:
        destinations = _destinations(pdf)
        body_start = _body_start(pdf, destinations)
        base = {'provenance': 'native-annotations-v1' if PROVENANCE in destinations else 'legacy-unlocated',
                'coverage': {'native_page_count': len(pdf.pages), 'body_start_page': body_start,
                             'source_changed_pair_ids': changed_pairs,
                             'source_page_mapping': 'not_inferred', 'text_markers': 0,
                             'object_markers': 0, 'complete': True, 'fallback': False,
                             'coverage_basis': 'explicit_native_change_provenance',
                             'unlocated_blocks': 0}}

        def fallback(reason):
            base['regions'] = _full_pages(pdf, body_start, reason)
            base['coverage']['fallback'] = True
            base['coverage']['reason'] = reason
            return base

        if PROVENANCE not in destinations:
            if not changed_pairs:
                base['regions'] = []
                return base
            return fallback('This older native PDF has no exact excerpt provenance; complete native pages are retained. Regenerate the comparison to enable focused excerpts.')
        if 'reportlens-native-uncertain-preamble' in destinations:
            return fallback('The source preamble or change structure changed; typography/layout changes may affect unmarked pages, so complete native pages are retained.')
        counts = [int(match.group(1)) for key in destinations if (match := COUNT.fullmatch(key))]
        if len(counts) != 1:
            return fallback('Native change-count provenance is missing or ambiguous; complete pages are retained.')
        expected_count = counts[0]
        if expected_count > MAX_TEXT_MARKERS:
            return fallback('Native change-count provenance exceeds the safe limit; complete pages are retained.')
        text_locations = defaultdict(list)
        invalid_geometry = False
        math_pages = set()
        for page in pdf.pages:
            if page.page_number < body_start:
                continue
            for annotation in page.annots or []:
                target = _annotation_target(annotation)
                match = TEXT.fullmatch(target)
                if not match:
                    continue
                if match.group(3):
                    math_pages.add(page.page_number)
                rectangle = [annotation.get(k) for k in ('x0', 'top', 'x1', 'bottom')]
                if (any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in rectangle) or
                        rectangle[3] <= rectangle[1] or rectangle[2] <= rectangle[0]):
                    invalid_geometry = True
                    continue
                text_locations[int(match.group(1))].append((page.page_number, rectangle, target))
        expected_text = set(range(1, expected_count + 1))
        base['coverage']['text_markers'] = expected_count
        if invalid_geometry or set(text_locations) != expected_text:
            return fallback('Native text-marker coverage is incomplete or has invalid geometry; complete pages are retained.')
        object_locations = defaultdict(dict)
        for key, position in destinations.items():
            match = OBJECT.fullmatch(key)
            if match:
                object_locations[match.group(1)][match.group(2)] = position
        base['coverage']['object_markers'] = len(object_locations)
        if any(set(positions) != {'start', 'end', 'expected'} for positions in object_locations.values()):
            return fallback('A complete visual has missing boundary provenance; complete pages are retained.')
        unlocated = defaultdict(dict)
        for key, position in destinations.items():
            match = UNLOCATED.fullmatch(key)
            if match:
                unlocated[match.group(1)][match.group(2)] = position
        base['coverage']['unlocated_blocks'] = len(unlocated)
        if any(set(positions) != {'start', 'end', 'expected'} for positions in unlocated.values()):
            return fallback('An unlocated source-command change has incomplete boundary provenance; complete pages are retained.')
        uncertain_pages = set(math_pages)
        base['coverage']['math_pages'] = sorted(math_pages)
        for positions in unlocated.values():
            first, last = positions['start'][0], positions['end'][0]
            if first > last:
                return fallback('An unlocated source-command change has reversed boundaries; complete pages are retained.')
            uncertain_pages.update(range(first, last + 1))
        if not expected_count and not object_locations and not unlocated:
            if changed_pairs:
                return fallback('Source pages changed without locatable native text or object markers (for example a layout-only edit); complete pages are retained.')
            base['regions'] = []
            return base
        bands = defaultdict(list)
        for locations in text_locations.values():
            for number, rectangle, target in locations:
                bands[number].append({'top': rectangle[1], 'bottom': rectangle[3],
                                      'marker_ids': [target], 'visual': False})
        for identifier, positions in object_locations.items():
            start_page, top = positions['start']
            end_page, bottom = positions['end']
            if end_page < start_page or (start_page == end_page and bottom < top - 1):
                return fallback('A complete visual has reversed or unsupported boundary geometry; complete pages are retained.')
            for number in range(start_page, end_page + 1):
                page = pdf.pages[number - 1]
                bands[number].append({'top': top if number == start_page else 0,
                                      'bottom': bottom if number == end_page else float(page.height),
                                      'marker_ids': ['reportlens-object-' + identifier], 'visual': True})
        for number in uncertain_pages:
            bands.setdefault(number, [])
        regions = []
        for number, page_bands in sorted(bands.items()):
            page = pdf.pages[number - 1]
            if number in uncertain_pages or page.rotation or tuple(page.mediabox[:2]) != (0, 0) or (page.cropbox is not None and tuple(page.cropbox) != tuple(page.mediabox)):
                regions.append({'source': 'diff', 'page': number,
                                'bbox': [0.0, 0.0, float(page.width), float(page.height)],
                                'kind': 'fallback', 'reason': ('A changed formula is retained with its complete native page because a complete equation boundary is not certified.' if number in math_pages else 'An unlocated source-command change affects this page; the complete native page is retained.' if number in uncertain_pages else 'Rotated, cropped or offset native page: retain its complete appearance.'),
                                'pair_ids': [], 'marker_ids': sorted({m for b in page_bands for m in b['marker_ids']}),
                                'label': 'Complete native diff page'})
                base['coverage']['fallback'] = True
                continue
            expanded = []
            for band in page_bands:
                # Named visual destinations sit on baselines; 14 pt minimum
                # retains the heading/caption height even with zero context.
                padding = max(context_points, 14 if band['visual'] else 2)
                top, bottom = _safe_band(page, band['top'] - padding, band['bottom'] + padding)
                expanded.append({**band, 'top': top, 'bottom': bottom})
            merged = []
            for band in sorted(expanded, key=lambda b: b['top']):
                if merged and band['top'] <= merged[-1]['bottom'] + 4:
                    merged[-1]['bottom'] = max(merged[-1]['bottom'], band['bottom'])
                    merged[-1]['marker_ids'] += band['marker_ids']
                    merged[-1]['visual'] |= band['visual']
                else:
                    merged.append(dict(band))
            for band in merged:
                regions.append({'source': 'diff', 'page': number,
                                'bbox': [0.0, round(band['top'], 4), float(page.width), round(band['bottom'], 4)],
                                'kind': 'excerpt', 'reason': 'Explicit native change markers with original surrounding content.',
                                'pair_ids': [], 'marker_ids': sorted(set(band['marker_ids'])),
                                'contains_complete_visual': band['visual'],
                                'label': 'Native change and complete visual' if band['visual'] else 'Native inline change'})
        base['regions'] = regions
        return base
