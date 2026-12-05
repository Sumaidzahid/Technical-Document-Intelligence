from pathlib import Path
import pymupdf
from typing import Any
from docling_core.types.doc.labels import DocItemLabel
try:
    from .docling_converter import build_converter
except ImportError:
    from docling_converter import build_converter

def _figure_coordinates(item: Any, document: Any) -> list[dict[str, int | float]]:
    coordinates = []
    for provenance in getattr(item, "prov", []) or []:
        page_number = getattr(provenance, "page_no", None)
        bbox = getattr(provenance, "bbox", None)
        if page_number is None or bbox is None:
            continue

        page_height = document.pages[page_number].size.height
        top_left_bbox = bbox.to_top_left_origin(page_height)
        coordinates.append(
            {
                "page_number": page_number,
                "x0": top_left_bbox.l,
                "y0": top_left_bbox.t,
                "x1": top_left_bbox.r,
                "y1": top_left_bbox.b,
            })
    return coordinates

def inspect_figure_coordinates(pdf_path: Path, page_number: int, converter: Any | None = None) -> list[dict[str, int | float]]:
    """
    Return Docling figure boxes on one page in top-left PDF coordinates.
    Reuse a converter when inspecting multiple pages to avoid rebuilding it.
    """
    if page_number < 1:
        raise ValueError("Page numbers start at 1")
    coordinates = []
    active_converter = converter if converter is not None else build_converter(table_structure=False)
    result = active_converter.convert(pdf_path, page_range=(page_number, page_number),)
    target_labels = {DocItemLabel.PICTURE, DocItemLabel.CHART}
    for item, _level in result.document.iterate_items(traverse_pictures=True):
        if getattr(item, "label", None) in target_labels:
            coordinates.extend(_figure_coordinates(item, result.document))
    return coordinates

def save_figure_crops(page: pymupdf.Page,pdf_path: Path,page_number: int,coordinates: list[dict[str, int | float]],output_dir: Path) -> list[Path]:
    """Render figure boxes for one page and save them in the requested directory."""
    page_coordinates = [figure for figure in coordinates if figure["page_number"] == page_number]
    if not page_coordinates:
        return []

    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths = []
    for figure_index, figure in enumerate(page_coordinates, start=1):
        output_path = (output_dir / f"{pdf_path.stem}_page{page_number}_figure{figure_index}_crop.png")
        bbox = pymupdf.Rect(figure["x0"], figure["y0"], figure["x1"], figure["y1"])
        page.get_pixmap(clip=bbox).save(str(output_path))
        saved_paths.append(output_path)
    return saved_paths
