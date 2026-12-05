import json
from pathlib import Path
from typing import Any
import pymupdf
try:
    from .docling_converter import build_converter
except ImportError:
    from docling_converter import build_converter

def table_ext(pdf_path: Path, output_dir: Path, page_number: int, converter: Any | None = None, fitz_doc: pymupdf.Document | None = None, dpi: int = 200, pad_top: float = 20.0, pad_bottom: float = 10.0, pad_x: float = 6.0) -> list[dict[str, Any]]:
    """
    Detect tables on one page with Docling and return their metadata
    and padded bounding boxes in top-left PDF coordinates.
    """

    if page_number < 1:
        raise ValueError("Page numbers start at 1")
    output_dir.mkdir(parents=True, exist_ok=True)
    active_converter = converter if converter is not None else build_converter(table_structure=True)
    result = active_converter.convert(pdf_path, page_range=(page_number, page_number))
    doc = result.document
    owns_doc = fitz_doc is None
    pdf = pymupdf.open(pdf_path) if owns_doc else fitz_doc

    try:
        page = pdf[page_number - 1]
        page_rect = page.rect
        page_height = page_rect.height
        tables: list[dict[str, Any]] = []

        for idx, table in enumerate(doc.tables):
            if not table.prov:
                continue

            bbox = table.prov[0].bbox.to_top_left_origin(page_height)

            clip_rect = pymupdf.Rect(
                max(page_rect.x0, bbox.l - pad_x),
                max(page_rect.y0, bbox.t - pad_top),
                min(page_rect.x1, bbox.r + pad_x),
                min(page_rect.y1, bbox.b + pad_bottom))

            image_filename = f"{pdf_path.stem}_p{page_number}_t{idx}.png"
            image_path = output_dir / image_filename

            pix = page.get_pixmap(clip=clip_rect, dpi=dpi)
            pix.save(str(image_path))

            table_meta ={
                "table_index": idx,
                "page_number": page_number,
                "bbox": [
                    round(clip_rect.x0, 1),
                    round(clip_rect.y0, 1),
                    round(clip_rect.x1, 1),
                    round(clip_rect.y1, 1),
                ],
                "dpi": dpi,
                "image_path": str(image_path)}
            tables.append(table_meta)

            #save the table metadata to a JSON file
            metadata_filename = f"{pdf_path.stem}_p{page_number}_t{idx}.json"
            metadata_path = output_dir / metadata_filename
            metadata_path.write_text(
                json.dumps(table_meta, indent=2, ensure_ascii=False),
                encoding="utf-8")
        return tables
    finally:
        if owns_doc:
            pdf.close()
