import re
import pymupdf
from collections import Counter
from typing import Any
try:
    from .pdf_blocks import BlockCache, get_sorted_blocks
except ImportError:
    from pdf_blocks import BlockCache, get_sorted_blocks

class NoBookmarks(Exception):
    """Raised when a PDF has no usable bookmark outline."""


TableSpanCache = dict[int, list[tuple[float, float]]]

#-------------------------retrieval section------------------------

# Header/footer detection thresholds.
MARGIN = 0.081     # top/bottom fraction of the page treated as header/footer zone
REPEAT = 0.40      # fraction of pages a repeating margin line must appear on

def _norm(s: str) -> str:
    """Collapse whitespace, strip leading section number, lowercase."""
    s = " ".join(s.split())
    return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", s).casefold()

def _block_lines(b) -> set[str]:
    """Non-empty lines in a text block, with digits masked for matching."""
    return {
        re.sub(r"\d+", "#", " ".join(line.split()))
        for line in b[4].splitlines()
        if line.strip()
    }

def _in_margin(b, page_height: float) -> bool:
    """Return whether a text block intersects the header or footer margin."""
    return b[3] < MARGIN * page_height or b[1] > (1 - MARGIN) * page_height

def _find_running_blocks(doc: pymupdf.Document, block_cache: BlockCache | None = None) -> set[str]:
    """Return masked header/footer lines that occur on enough document pages."""
    if block_cache is None:
        block_cache = {}
    counts: Counter = Counter()
    for page_index in range(len(doc)):
        page_num = page_index + 1
        page = doc[page_index]
        h = page.rect.height
        keys = {
            key for b in get_sorted_blocks(doc, page_num, block_cache)
            if b[6] == 0 and _in_margin(b, h)
            for key in _block_lines(b)
        }
        counts.update(keys)
    need = max(3, int(REPEAT * len(doc)))
    return {k for k, c in counts.items() if c >= need}

def _locate(blocks: list, title: str) -> int | None:
    """Index of the block whose text is exactly the heading, else None."""
    t = _norm(title)
    for i, b in enumerate(blocks):
        if _norm(b[4]) == t:
            return i
    return None

def _drop_nested(hits: list[int], toc: list) -> list[int]:
    """Remove nested heading hits beneath an already-kept ancestor (avoids duplicates)."""
    kept: list[int] = []
    for i in hits:
        inside = any(
            h < i and all(toc[m][0] > toc[h][0] for m in range(h + 1, i + 1))
            for h in kept
        )
        if not inside:
            kept.append(i)
    return kept

def _excluding_tables(page: pymupdf.Page, page_number: int, y_top: float, y_bottom: float, blocks: list, table_span_cache: TableSpanCache | None = None) -> list[dict[str, int | float]]:
    """Return non-table text bands within the section's vertical page range."""
    if table_span_cache is not None and page_number in table_span_cache:
        table_spans = table_span_cache[page_number]
    else:
        table_spans = sorted((table.bbox[1], table.bbox[3]) for table in (page.find_tables() or []))
        if table_span_cache is not None:
            table_span_cache[page_number] = table_spans

    clean_bands: list[tuple[float, float]] = []
    cursor = y_top
    for table_top, table_bottom in table_spans:
        if table_bottom <= cursor:
            continue
        if table_top >= y_bottom:
            break
        if table_top > cursor:
            clean_bands.append((cursor, table_top))
        cursor = max(cursor, table_bottom)
    if cursor < y_bottom:
        clean_bands.append((cursor, y_bottom))

    return [
        {
            "page_number": page_number,
            "y_top": round(band_top, 1),
            "y_bottom": round(band_bottom, 1),
        }
        for band_top, band_bottom in clean_bands
        if any(band_top <= (block[1] + block[3]) / 2 < band_bottom for block in blocks)]

def _section_from_bookmarks(doc: pymupdf.Document, toc: list,idx: int,running: set[str], block_cache: BlockCache | None = None, table_span_cache: TableSpanCache | None = None) -> dict[str, Any]:
    """Extract the text and bookmark metadata for a searched heading."""
    level, title, start_page, *_ = toc[idx]
    # section ends at the next bookmark of the same or higher level.
    end_idx = next((j for j in range(idx + 1, len(toc)) if toc[j][0] <= level), len(toc))
    end = toc[end_idx] if end_idx < len(toc) else None
    # child headings that belong to the parent heading
    children = [(t[0], t[1], t[2]) for t in toc[idx + 1:end_idx]]
    # bookmarks are 1-based
    first = start_page - 1
    # last page
    last = max(first, (end[2] - 1) if end else len(doc) - 1)

    pages, warnings = [], []
    # start and end cordinates intialized
    start_y = end_y = None

    if block_cache is None:
        block_cache = {}

    for pn in range(first, last + 1):
        h = doc[pn].rect.height
        blocks = []
        removed = []
        # exclude repeated header/footer text while preserving ordinary page text.
        for b in get_sorted_blocks(doc, pn + 1, block_cache):
            if b[6] != 0:
                continue
            (removed if _in_margin(b, h) and _block_lines(b) & running else blocks).append(b)
        # body area: below the running header, above the running footer.
        body_top = max((b[3] for b in removed if b[3] < h / 2), default=0.0)
        body_bottom = min((b[1] for b in removed if b[1] >= h / 2), default=h)
        y_b_t, y_b_b = body_top, body_bottom
        if pn == first:
            i = _locate(blocks, title)
            if i is None:
                warnings.append(f"start anchor not found on page {pn + 1}")
            else:
                start_y = blocks[i][1]
                y_b_t = max(y_b_t, start_y) # insure not above in the header and not below bounding box start
        if pn == last:
            # if there is no next heading, set the end boundary to the bottom of the page body (above the footer)
            if end is None:
                end_y = body_bottom
            else:
                j = _locate(blocks, end[1])
                if j is None:
                    warnings.append(f"end anchor not found on page {pn + 1}")
                else:
                    end_y = blocks[j][1] 
                    y_b_b = min(y_b_b, end_y) # insure that not below into the footer but above it and not set below the bounding box bottom

        # edge case: section starts and ends on the same page but in wrong order in that case use the whole page cordinates
        if pn == first == last and start_y is not None and end is not None and end_y is not None and end_y <= start_y:
            warnings.append(f"anchors out of order on page {pn + 1}")
            y_b_t, y_b_b = body_top, body_bottom
            start_y = end_y = None

        pages.extend(_excluding_tables(doc[pn], pn + 1, y_b_t, y_b_b, blocks, table_span_cache))

    return {
        "heading": title,
        "bookmark_level": level,
        "start_page": start_page,
        "end_page": last + 1,
        "start_y": None if start_y is None else round(start_y, 1),
        "end_y": None if end_y is None else round(end_y, 1),
        "pages": pages,
        "children": children,
        "warnings": warnings}

#---------------------------------------------------------------------------------

def sec_ret(doc: pymupdf.Document, search_term: str, block_cache: BlockCache | None = None) -> list[dict[str, Any]]:
    """Return bookmark-based sections from an open document for a matching heading."""
    if block_cache is None:
        block_cache = {}
    table_span_cache: TableSpanCache = {}
    q = _norm(search_term)
    toc = [t for t in doc.get_toc() if t[2] > 0]
    if not toc:
        raise NoBookmarks(str(doc.name))
    hits = [i for i, t in enumerate(toc) if q in _norm(t[1])]
    hits = _drop_nested(hits, toc)
    running = _find_running_blocks(doc, block_cache)
    return [_section_from_bookmarks(doc, toc, i, running, block_cache, table_span_cache) for i in hits]
