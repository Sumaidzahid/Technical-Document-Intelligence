import re
import pymupdf
from pathlib import Path
from typing import Any
try:
    from .docling_converter import build_converter
    from .docling_figures import inspect_figure_coordinates
    from .pdf_blocks import BlockCache, get_sorted_blocks
except ImportError:
    from docling_converter import build_converter
    from docling_figures import inspect_figure_coordinates
    from pdf_blocks import BlockCache, get_sorted_blocks

_WHITESPACE_RE = re.compile(r"[ \t]+")
_NEWLINE_SPACE_RE = re.compile(r" *\n *")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

def _clean_text(text: str) -> str:
    """Normalize extracted text for embedding and model consumption."""
    text = text.replace("\x00", " ")
    text = text.replace("\u00ad", "")
    text = _WHITESPACE_RE.sub(" ", text)
    text = _NEWLINE_SPACE_RE.sub("\n", text)
    text = _MULTI_NEWLINE_RE.sub("\n\n", text)
    return text.strip()

def section_text(doc: pymupdf.Document, section: dict[str, Any], block_cache: BlockCache | None = None, figure_cache: dict[tuple[Path, int], list[pymupdf.Rect]] | None = None) -> str:
    """Return clean plain text for one retrieved section."""
    # A page may have multiple bands; deduplicate identical ranges before extracting text.
    unique_bands = dict.fromkeys(
        (b["page_number"], b["y_top"], b["y_bottom"]) for b in section["pages"]
    )  # remove duplicates

    page_parts = []
    if block_cache is None:
        block_cache = {}
    if figure_cache is None:
        figure_cache = {}
    pdf_path = Path(doc.name).resolve() if doc.name is not None else None
    # Reuse one converter for uncached pages during this call.
    converter = None

    for page_num, y_top, y_bottom in unique_bands:
        figure_rects = []
        if pdf_path is not None:
            figure_key = (pdf_path, page_num)
            if figure_key not in figure_cache:
                if converter is None:
                    converter = build_converter(table_structure=False)
                coordinates = inspect_figure_coordinates(pdf_path, page_num, converter=converter)
                # Coordinates are normalized to the same top-left page space as PyMuPDF.
                figure_cache[figure_key] = [
                    pymupdf.Rect(coordinate["x0"], coordinate["y0"], coordinate["x1"], coordinate["y1"])
                    for coordinate in coordinates
                    if coordinate["page_number"] == page_num]
            figure_rects = figure_cache[figure_key]

        blocks = get_sorted_blocks(doc, page_num, block_cache)
        # Keep text in this section band, but drop any whole block overlapping a detected figure.
        text_items = (_clean_text(b[4]) for b in blocks
            if b[6] == 0
            and y_top <= (b[1] + b[3]) / 2 < y_bottom
            and not any(pymupdf.Rect(b[:4]).intersects(figure_rect) for figure_rect in figure_rects))
        if page_text := _clean_text("\n".join(text_items)):
            page_parts.append(page_text)

    return _clean_text("\n\n".join(page_parts))