"""Original-appearance excerpt exports; no report text is typeset again.

PDF embeds clipped source-page Form XObjects where PDFium can preserve the
coordinate system. This preserves vectors/fonts/selectable text, but is visual
cropping, NOT redaction: objects outside the visible crop may remain embedded.
HTML is a standalone reading snapshot of inline PNGs, with optional source links.
"""
from contextlib import ExitStack, closing
from html import escape
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import base64
import binascii
import math
import re
import tempfile

from PIL import Image
import pypdfium2 as pdfium
import pypdfium2.raw as raw
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from .compare import PDF_LOCK
from .merged import fonts

PNG_PREFIX = 'data:image/png;base64,'
MAX_IMAGE_PIXELS = 30_000_000
INK = '#20382e'
GREEN = '#08774a'
SOURCE_NAMES = {'diff': 'Native diff', 'before': 'Before source', 'after': 'After source'}


def _image_bytes(value):
    if not isinstance(value, str) or not value.startswith(PNG_PREFIX) or len(value) > 80_000_000:
        raise ValueError('Focused snippets must contain bounded inline PNG images.')
    try:
        payload = base64.b64decode(value[len(PNG_PREFIX):], validate=True)
        with Image.open(BytesIO(payload)) as image:
            if image.format != 'PNG' or image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValueError('A focused PNG exceeds the 30 megapixel limit.')
            image.verify()
    except (binascii.Error, OSError, Image.DecompressionBombError) as error:
        raise ValueError('Invalid focused PNG image.') from error
    return payload


def _integers(values, *, positive=True):
    return (isinstance(values, list) and len(values) <= 5000 and
            all(type(value) is int and value >= (1 if positive else 0) for value in values))


def validate_focused(data):
    """Validate the portable focus contract without trusting embedded metadata."""
    try:
        if (not isinstance(data, dict) or data.get('format') != 'reportlens-focus' or
                type(data.get('version')) is not int or data['version'] != 1 or
                data.get('mode') not in ('native', 'original-pairs')):
            raise ValueError('Unsupported ReportLens focused format.')
        if any(not isinstance(data.get(key), dict) for key in ('before', 'after', 'summary')):
            raise ValueError('Invalid focused report metadata.')
        if (not isinstance(data.get('notes'), list) or len(data['notes']) > 100 or
                any(not isinstance(note, str) or len(note) > 5000 for note in data['notes'])):
            raise ValueError('Invalid focused report notes.')
        if not isinstance(data.get('entries'), list) or len(data['entries']) > 5000:
            raise ValueError('Invalid focused entries.')
        ids = set()
        for entry in data['entries']:
            identifier = entry['id']
            if not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,99}', identifier) or identifier in ids:
                raise ValueError('Focused entry IDs must be unique safe anchors.')
            ids.add(identifier)
            if entry['kind'] not in ('excerpt', 'fallback'):
                raise ValueError('Invalid focused entry kind.')
            for key, limit in (('label', 500), ('reason', 1000)):
                if not isinstance(entry[key], str) or len(entry[key]) > limit:
                    raise ValueError('Invalid focused entry label or reason.')
            if not _integers(entry['pair_ids'], positive=False) or any(not _integers(entry[key]) for key in ('before_pages', 'after_pages')):
                raise ValueError('Invalid focused source references.')
            if not isinstance(entry['snippets'], list) or not 1 <= len(entry['snippets']) <= 1000:
                raise ValueError('A focused entry must retain at least one snippet.')
            for snippet in entry['snippets']:
                if snippet['source'] not in SOURCE_NAMES or type(snippet['page']) is not int or snippet['page'] < 1:
                    raise ValueError('Invalid focused snippet source page.')
                box, size = snippet['bbox'], snippet['page_size']
                if (not isinstance(box, (list, tuple)) or len(box) != 4 or
                        not isinstance(size, (list, tuple)) or len(size) != 2 or
                        any(type(value) not in (int, float) or not math.isfinite(value) for value in (*box, *size))):
                    raise ValueError('Invalid focused snippet bounds.')
                x0, top, x1, bottom = box
                width, height = size
                if not (0 < width <= 14400 and 0 < height <= 14400 and 0 <= x0 < x1 <= width and 0 <= top < bottom <= height):
                    raise ValueError('Focused snippet bounds must lie inside the source page.')
                _image_bytes(snippet['image'])
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError('Malformed ReportLens focused excerpts.') from error


def _links(links):
    if links is not None and not isinstance(links, dict):
        raise ValueError('Focused links must be a mapping of source names to URLs.')
    result = {}
    for key, value in (links or {}).items():
        if key not in ('before', 'after', 'diff', 'full'):
            continue
        if (not isinstance(value, str) or not value or '\\' in value or
                any(ord(character) < 32 or ord(character) == 127 for character in value)):
            raise ValueError('Focused links must be ordinary relative or HTTP(S) URLs.')
        try:
            parsed = urlsplit(value)
        except ValueError as error:
            raise ValueError('Invalid focused source URL.') from error
        if parsed.scheme.lower() not in ('', 'http', 'https') or (parsed.netloc and not parsed.scheme):
            raise ValueError('Focused links must be relative or HTTP(S) URLs.')
        if parsed.username is not None or parsed.password is not None:
            raise ValueError('Focused links must not embed credentials.')
        result[key] = value
    if 'diff' not in result and 'full' in result:
        result['diff'] = result['full']
    return result


def _source_url(url, page):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, f'page={page}'))


def _caption(snippet):
    return f'{SOURCE_NAMES[snippet["source"]]} p. {snippet["page"]}'


def _navigation(links):
    return ''.join(f'<a href="{escape(links[key], quote=True)}">{name}</a>'
                   for key, name in (('diff', 'Full diff PDF'), ('before', 'Before PDF'), ('after', 'After PDF')) if key in links)


def render_focused_html(data, links=None):
    """Return an offline snapshot with inline actual-page images, not reflowed text."""
    validate_focused(data)
    links = _links(links)
    articles = []
    for index, entry in enumerate(data['entries'], 1):
        figures = []
        for snippet in entry['snippets']:
            caption = escape(_caption(snippet))
            if snippet['source'] in links:
                href = escape(_source_url(links[snippet['source']], snippet['page']), quote=True)
                caption = f'<a href="{href}">{caption} - open source page</a>'
            figures.append(f'<figure><figcaption>{caption}</figcaption><img src="{snippet["image"]}" '
                           f'alt="{escape(_caption(snippet) + ": original-appearance excerpt", quote=True)}"></figure>')
        content = ''.join(figures)
        reason = f'<p class="reason">{escape(entry["reason"])}</p>' if entry['reason'] else ''
        if entry['kind'] == 'fallback':
            content = (reason + f'<details><summary>Show retained source pages ({len(entry["snippets"])})</summary>' + content + '</details>')
        else:
            content = reason + content
        refs = ' / '.join(f'{side.title()} source p. ' + ', '.join(str(page) for page in entry[side + '_pages'])
                          for side in ('before', 'after') if entry[side + '_pages'])
        articles.append(f'<article id="{entry["id"]}" class="{entry["kind"]}"><h2>{index:02d}. {escape(entry["label"])}</h2>'
                        f'<p class="references">{refs}</p>{content}</article>')
    if not articles:
        articles.append('<article class="empty"><h2>No changes detected</h2><p>No changed regions were detected in this comparison.</p></article>')
    fallback_count = sum(entry['kind'] == 'fallback' for entry in data['entries'])
    explanation = ('Excerpts from the compiled native diff: its existing inline additions, deletions, fonts and formulas stay together.'
                   if data['mode'] == 'native' else
                   'Original Before / After excerpts. PDF-only input does not provide a native single-flow inline diff.')
    notes = ''.join(f'<li>{escape(note)}</li>' for note in data['notes'])
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>ReportLens - Original-appearance excerpts</title><style>
:root{{color-scheme:light}}*{{box-sizing:border-box}}body{{margin:0;color:{INK};background:#f1f5f2;font:15px/1.6 system-ui,-apple-system,sans-serif}}main{{max-width:1060px;padding:34px 28px;margin:auto}}header{{padding-bottom:18px}}.brand{{font-size:12px;color:{GREEN};font-weight:750;letter-spacing:.12em;text-transform:uppercase}}h1{{font-size:32px;line-height:1.2;margin:9px 0 16px}}h2{{font-size:18px;margin:0 0 6px}}header p{{max-width:850px;margin:9px 0}}.meta,.references,figcaption,footer{{color:#52655c;font-size:13px}}nav{{display:flex;gap:10px;flex-wrap:wrap;margin-top:15px}}a{{color:{GREEN};text-underline-offset:3px}}nav a{{background:#e1ece5;border-radius:6px;padding:6px 11px}}article{{background:white;border:1px solid #d6e2d9;padding:22px;margin:16px 0;border-radius:10px}}figure{{margin:14px 0 8px;break-inside:avoid}}figure img{{display:block;max-width:100%;height:auto;margin:8px auto 0;border:1px solid #e1e6e3}}figcaption{{font-weight:650}}.reason{{background:#fff6e3;border-left:3px solid #b88624;padding:9px 12px;font-size:13px}}summary{{cursor:pointer;color:{GREEN};font-weight:650;padding:8px 0}}footer{{margin-top:25px}}@media(max-width:600px){{main{{padding:22px 12px}}article{{padding:14px}}h1{{font-size:27px}}}}@media print{{body{{background:white}}main{{max-width:none;padding:0}}article{{border-radius:0}}a{{color:inherit}}figure img{{max-height:245mm;object-fit:contain}}}}
</style></head><body><main><header><div class="brand">ReportLens / Focused original appearance</div>
<h1>Only the changed regions, in their original appearance</h1><p>{explanation}</p>
<p class="meta">{len(data['entries'])} review entries / {fallback_count} full-page fallbacks. Native diff page numbers and Before / After source page numbers are distinct.</p>
<p class="meta">Offline snapshot. Images preserve appearance; report text inside these images is not selectable or searchable. Regenerate this snapshot after further edits. Share the linked PDFs beside this HTML to keep source-page links working.</p>
<nav>{_navigation(links)}</nav></header>{''.join(articles)}<footer><ul>{notes}</ul></footer></main></body></html>'''


def _pdf_text(value):
    # Only export chrome uses Lens. Source page objects retain their own fonts.
    glyphs = pdfmetrics.getFont('Lens').face.charToGlyph
    return ''.join(character if ord(character) >= 32 and ord(character) in glyphs else
                   ('\\u%04X' % ord(character) if ord(character) <= 0xFFFF else '\\U%08X' % ord(character))
                   for character in str(value))


def _paragraph(text, width, *, heading=False):
    style = ParagraphStyle('FocusChrome', fontName='LensBold' if heading else 'Lens',
                           fontSize=10 if heading else 8.2, leading=14 if heading else 11,
                           textColor=HexColor(INK))
    paragraph = Paragraph(escape(_pdf_text(text)), style)
    _, height = paragraph.wrap(width, A4[1])
    return paragraph, height



def _references(entry, links, width):
    parts = []
    for side in ('before', 'after'):
        for number in entry[side + '_pages']:
            label = f'{side.title()} source p. {number}'
            if side in links:
                href = escape(_source_url(links[side], number), quote=True)
                label = f'<link href="{href}" color="{GREEN}">{label}</link>'
            parts.append(label)
    if not parts:
        return None, 0
    style = ParagraphStyle('FocusReferences', fontName='Lens', fontSize=7.5,
                           leading=10, textColor=HexColor('#53635e'))
    paragraph = Paragraph(' / '.join(parts), style)
    _, height = paragraph.wrap(width, A4[1])
    return paragraph, height

def _vector_eligible(document, snippet):
    if document is None:
        return False
    if snippet['page'] > len(document):
        raise ValueError('Focused snippet references a missing source page.')
    with closing(document[snippet['page'] - 1]) as page:
        width, height = page.get_size()
        if any(abs(a - b) > 1 for a, b in zip((width, height), snippet['page_size'])):
            raise ValueError('Focused snippet page size does not match its source PDF.')
        # PDF-only pages with rotation/nonzero origins use verified raster crops.
        # Reconstructing those coordinate transforms here risks showing the wrong
        # region, whereas the provided preview already uses display coordinates.
        return page.get_rotation() == 0 and all(abs(a - b) < .01 for a, b in zip(page.get_bbox(), (0, 0, width, height)))


def _insert_crop(destination, page, source, snippet, x, y, width, height):
    x0, top, x1, bottom = snippet['bbox']
    page_height = snippet['page_size'][1]
    with pdfium.PdfDocument.new() as cropped:
        cropped.import_pages(source, [snippet['page'] - 1])
        with closing(cropped[0]) as crop_page:
            # Remove only whole top-level objects conclusively outside the crop.
            # Keeping every hidden text line makes ordinary extraction interleave
            # unrelated source headings with the next visible excerpt. Objects
            # crossing an edge (including nested forms) remain untouched: this
            # improves reading/copying but is deliberately not redaction.
            low, high = page_height - bottom, page_height - top
            removed = False
            for obj in list(crop_page.get_objects(max_depth=1)):
                try:
                    # pypdfium2 4.x calls this get_pos; 5.x calls it get_bounds.
                    bounds = getattr(obj, 'get_bounds', None) or obj.get_pos
                    left, base, right, roof = bounds()
                except pdfium.PdfiumError:
                    continue
                if right < x0 - 1 or left > x1 + 1 or roof < low - 1 or base > high + 1:
                    crop_page.remove_obj(obj)
                    obj.close()
                    removed = True
            if removed:
                crop_page.gen_content()
            crop_page.set_cropbox(x0, page_height - bottom, x1, page_height - top)
            crop_page.set_mediabox(x0, page_height - bottom, x1, page_height - top)
        xobject = raw.FPDF_NewXObjectFromPage(destination, cropped, 0)
        if not xobject:
            raise pdfium.PdfiumError('Failed to create the original-appearance crop.')
        try:
            form = raw.FPDF_NewFormObjectFromXObject(xobject)
            if not form:
                raise pdfium.PdfiumError('Failed to create the original-appearance form.')
            raw.FPDFPageObj_Transform(form, width / (x1 - x0), 0, 0, height / (bottom - top), x, y)
            inserted = raw.FPDFPage_InsertObject(page, form)
            # Older supported PDFium builds expose a void InsertObject return.
            if inserted is not None and not inserted:
                raw.FPDFPageObj_Destroy(form)
                raise pdfium.PdfiumError('Failed to insert the original-appearance form.')
        finally:
            raw.FPDF_CloseXObject(xobject)


def export_focused_pdf(data, directory, output, links=None):
    """Pack visual excerpts on compact sheets, preserving source PDF objects.

No PDF report text is reconstructed. Rotated/nonzero-origin or unavailable
sources use the provided image crop, explicitly marked as nonselectable.
"""
    validate_focused(data)
    links = _links(links)
    output, directory = Path(output), Path(directory)
    output.parent.mkdir(parents=True, exist_ok=True)
    with PDF_LOCK, ExitStack() as stack:
        fonts()
        sources = {}
        for side in SOURCE_NAMES:
            path = directory / (side + '.pdf')
            sources[side] = stack.enter_context(pdfium.PdfDocument(path)) if path.is_file() else None
        eligible = {id(snippet): _vector_eligible(sources[snippet['source']], snippet)
                    for entry in data['entries'] for snippet in entry['snippets']}
        chrome = BytesIO()
        pdf = canvas.Canvas(chrome, pagesize=A4, pageCompression=1, invariant=1)
        pdf.setTitle('ReportLens - Original-appearance excerpts')
        pdf.setAuthor('ReportLens')
        page_width, page_height = A4
        margin, bottom = 38, 46
        available_width = page_width - 2 * margin
        current_page, y = 0, page_height
        placements = []
        def new_page():
            nonlocal current_page, y
            if current_page:
                pdf.showPage()
            current_page += 1
            pdf.setFont('LensBold', 13)
            pdf.setFillColor(HexColor(INK))
            pdf.drawString(margin, page_height - 32, 'ReportLens / Original-appearance excerpts')
            pdf.setFont('Lens', 7.2)
            pdf.setFillColor(HexColor('#53635e'))
            pdf.drawString(margin, 28, 'Visual crops, not redaction: embedded PDF objects may retain surrounding text.')
            pdf.drawString(margin, 17, 'Source fonts/layout preserved. Explicitly labeled image excerpts have no selectable report text.')
            pdf.drawRightString(page_width - margin, 28, str(current_page))
            y = page_height - 52
        def draw_paragraph(paragraph, height):
            nonlocal y
            paragraph.drawOn(pdf, margin, y - height)
            y -= height
        new_page()
        intro = ('Compiled native inline diff excerpts.' if data['mode'] == 'native' else
                 'Before / After original excerpts; PDF-only input is not a native single-flow inline diff.')
        overview, h = _paragraph(f'{len(data["entries"])} review entries. {intro} Diff page numbers and original source page numbers are distinct.', available_width)
        draw_paragraph(overview, h)
        y -= 14
        if links:
            for side, label in (('diff', 'Full diff PDF'), ('before', 'Before PDF'), ('after', 'After PDF')):
                if side in links:
                    pdf.setFont('Lens', 8)
                    pdf.setFillColor(HexColor(GREEN))
                    pdf.drawString(margin, y, label)
                    pdf.linkURL(links[side], (margin, y - 2, margin + pdfmetrics.stringWidth(label, 'Lens', 8), y + 9), relative=0)
                    y -= 13
            y -= 7
        if not data['entries']:
            paragraph, h = _paragraph('No changes detected. No changed regions were detected in this comparison.', available_width, heading=True)
            draw_paragraph(paragraph, h)
        for entry_number, entry in enumerate(data['entries'], 1):
            for snippet_index, snippet in enumerate(entry['snippets']):
                # Keep a whole snippet together; even a full-page fallback never
                # gets split into fragments just to fill the preceding sheet.
                label = f'{entry_number:02d}. {entry["label"]}' + (' (continued)' if snippet_index else '')
                heading, heading_height = _paragraph(label, available_width, heading=True)
                references, references_height = _references(entry, links, available_width)
                reason, reason_height = _paragraph(entry['reason'], available_width) if entry['reason'] else (None, 0)
                caption = _caption(snippet) + (' / vector PDF excerpt' if eligible[id(snippet)] else ' / image excerpt; text not selectable')
                source_caption, caption_height = _paragraph(caption, available_width)
                prefix_height = heading_height + references_height + reason_height + caption_height + 8
                x0, top, x1, end = snippet['bbox']
                crop_width, crop_height = x1 - x0, end - top
                natural_height = crop_height * min(available_width / crop_width, 1)
                if (entry['kind'] == 'fallback' or prefix_height + natural_height + 15 > y - bottom) and y < page_height - 53:
                    new_page()
                ratio = min(available_width / crop_width, (y - bottom - prefix_height - 15) / crop_height, 1)
                if ratio <= 0:
                    raise ValueError('Focused entry metadata leaves no space for its source excerpt.')
                draw_paragraph(heading, heading_height)
                if references is not None:
                    draw_paragraph(references, references_height)
                if reason is not None:
                    draw_paragraph(reason, reason_height)
                draw_paragraph(source_caption, caption_height)
                if snippet['source'] in links:
                    pdf.linkURL(_source_url(links[snippet['source']], snippet['page']),
                                (margin, y, page_width - margin, y + caption_height), relative=0)
                y -= 8
                width, height = crop_width * ratio, crop_height * ratio
                x, image_y = margin + (available_width - width) / 2, y - height
                if eligible[id(snippet)]:
                    placements.append((current_page - 1, snippet, x, image_y, width, height))
                else:
                    pdf.drawImage(ImageReader(BytesIO(_image_bytes(snippet['image']))), x, image_y, width, height, mask='auto')
                pdf.setStrokeColor(HexColor('#d6e2d9'))
                pdf.setLineWidth(.4)
                pdf.rect(x - .3, image_y - .3, width + .6, height + .6)
                y = image_y - 18
        pdf.save()
        with pdfium.PdfDocument(chrome.getvalue()) as result:
            for page_index, snippet, x, image_y, width, height in placements:
                with closing(result[page_index]) as page:
                    _insert_crop(result, page, sources[snippet['source']], snippet, x, image_y, width, height)
                    page.gen_content()
            # A sibling temporary file gives atomic replacement and no stale
            # partial export if source validation or PDFium fails.
            with tempfile.NamedTemporaryFile(prefix='.focus-', suffix='.pdf', dir=output.parent, delete=False) as temporary:
                temporary_path = Path(temporary.name)
            try:
                result.save(temporary_path)
                temporary_path.replace(output)
            finally:
                temporary_path.unlink(missing_ok=True)
    return output
