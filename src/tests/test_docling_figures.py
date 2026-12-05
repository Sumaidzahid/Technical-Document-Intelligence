from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pymupdf
from docling_core.types.doc.labels import DocItemLabel

from src.tdi import docling_figures


def test_inspect_figure_coordinates_does_not_save_crops(tmp_path: Path) -> None:
    pdf_path = tmp_path / "source.pdf"
    bbox = Mock()
    bbox.to_top_left_origin.return_value = SimpleNamespace(l=1, t=2, r=3, b=4)
    item = SimpleNamespace(
        label=DocItemLabel.PICTURE,
        prov=[SimpleNamespace(page_no=1, bbox=bbox)],
    )
    document = Mock()
    document.pages = [None, SimpleNamespace(size=SimpleNamespace(height=100))]
    document.iterate_items.return_value = [(item, 0)]
    converter = Mock()
    converter.convert.return_value = SimpleNamespace(document=document)

    coordinates = docling_figures.inspect_figure_coordinates(pdf_path, 1, converter)

    assert coordinates == [
        {"page_number": 1, "x0": 1, "y0": 2, "x1": 3, "y1": 4}
    ]
    assert not (tmp_path / "figure_crops" / pdf_path.stem).exists()


def test_save_figure_crops_writes_valid_pngs_to_caller_directory(tmp_path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=100, height=100)
    page.draw_rect(pymupdf.Rect(10, 10, 50, 50), color=(1, 0, 0), fill=(1, 0, 0))
    pdf_path = tmp_path / "source.pdf"
    output_dir = tmp_path / "crops"
    coordinates = [
        {"page_number": 2, "x0": 5, "y0": 6, "x1": 7, "y1": 8},
        {"page_number": 1, "x0": 10, "y0": 10, "x1": 50, "y1": 50},
    ]

    try:
        saved_paths = docling_figures.save_figure_crops(
            page, pdf_path, 1, coordinates, output_dir
        )
    finally:
        document.close()

    expected_path = output_dir / "source_page1_figure1_crop.png"
    assert saved_paths == [expected_path]
    assert expected_path.is_file()
    pixmap = pymupdf.Pixmap(str(expected_path))
    assert pixmap.width > 0
    assert pixmap.height > 0
