import argparse
import pymupdf
from typing import Any
from pathlib import Path
try:
    from .pdf_blocks import BlockCache
    from .text_retrieval import section_text
    from .metadata import metadata_retrieval
    from .docling_converter import build_converter
    from .docling_figures import inspect_figure_coordinates, save_figure_crops
    from .docling_table import table_ext
    from .section_retrieval import NoBookmarks, sec_ret
except ImportError:
    from pdf_blocks import BlockCache
    from text_retrieval import section_text
    from metadata import metadata_retrieval
    from docling_converter import build_converter
    from docling_figures import inspect_figure_coordinates, save_figure_crops
    from docling_table import table_ext
    from section_retrieval import NoBookmarks, sec_ret


def summarize(section: dict[str, Any]) -> None:
    """Print a section retrieval summary for debugging."""
    page_count = section["end_page"] - section["start_page"] + 1
    print(
        f"\n=== {section['heading']} | bookmark level {section['bookmark_level']} "
        f"| pages {section['start_page']}-{section['end_page']} ({page_count} pages) ==="
    )
    print("Warnings:", "; ".join(section["warnings"]) or "none")
    print("Subsections (from bookmarks):")
    for level, title, page in section["children"]:
        indent = "  " * (level - section["bookmark_level"])
        print(f"  {indent}{title}  (p{page})")
    print("Body band per page (y_top -> y_bottom):")
    for page in section["pages"]:
        print(f"  page: {page['page_number']:>3}  {page['y_top']:>7} -> {page['y_bottom']:>7}")


def inspect_and_save_figures(doc: pymupdf.Document,pdf_path: Path,section: dict[str, Any],figure_converter: Any,figure_output_dir: Path,figure_cache: dict[tuple[Path, int], list[pymupdf.Rect]]) -> None:
    """Inspect and save figure crops for all pages in a section."""
    page_numbers = sorted({page["page_number"] for page in section["pages"]})
    for page_number in page_numbers:
        figure_key = (pdf_path.resolve(), page_number)
        if figure_key in figure_cache:
            continue
        coordinates = inspect_figure_coordinates(
            pdf_path,
            page_number,
            converter=figure_converter,
        )
        figure_cache[figure_key] = [
            pymupdf.Rect(
                coordinate["x0"],
                coordinate["y0"],
                coordinate["x1"],
                coordinate["y1"],
            )
            for coordinate in coordinates
            if coordinate["page_number"] == page_number
        ]
        saved_paths = save_figure_crops(
            doc[page_number - 1],
            pdf_path,
            page_number,
            coordinates,
            figure_output_dir,
        )
        for saved_path in saved_paths:
            print(f"Saved figure crop: {saved_path}")


def inspect_and_save_tables(doc: pymupdf.Document,pdf_path: Path,section: dict[str, Any],table_converter: Any,table_output_dir: Path,processed_table_pages: set[int]) -> None:
    """Inspect and save Docling table crops for all pages in a section."""
    page_numbers = sorted({page["page_number"] for page in section["pages"]})
    for page_number in page_numbers:
        if page_number in processed_table_pages:
            continue
        processed_table_pages.add(page_number)
        tables = table_ext(
            pdf_path,
            table_output_dir,
            page_number,
            converter=table_converter,
            fitz_doc=doc,
        )
        print(f"Docling tables on page {page_number}: {len(tables)}")
        for table_index, table in enumerate(tables, start=1):
            print(
                f"  Table {table_index}: "
                f"bbox={table['bbox']}, dpi={table['dpi']}"
            )
            print(f"    Crop image: {table['image_path']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Debug bookmark section retrieval.")
    parser.add_argument("--full", action="store_true", help="Print extracted section text.")
    parser.add_argument(
        "--tables",
        action="store_true",
        help="Save and report Docling table crops for section pages.")
    parser.add_argument(
        "--figures",
        action="store_true",
        help="Save figure crops for retrieved section pages.")
    parser.add_argument(
        "--search-term",
        default="Specifications",
        help="Bookmark text to retrieve (default: Specifications).")
    args = parser.parse_args()
    full = args.full
    inspect_tables = args.tables
    inspect_figures = args.figures
    project_root = Path(__file__).resolve().parents[2]
    metadata_dir = project_root / "output" / "pdf_metadata"
    categories = ["microcontrollers", "operational amplifiers", "voltage regulators"]
    documents = metadata_retrieval(metadata_dir, categories)
    print(f"\nDocuments retrieved: {len(documents)}")

    target_document = next(
        (document for document in documents
        if document.get("document", "").lower() == "lm324.pdf"),
        None)

    if target_document is None:
        print("LM324 metadata not found.")
        raise SystemExit(1)

    pdf_path = project_root / target_document["source_path"]
    print(f"\nTesting document: {target_document['document']} -> {pdf_path}")

    search_term = args.search_term
    block_cache: BlockCache = {}
    table_converter = build_converter(table_structure=True) if inspect_tables else None
    figure_converter = build_converter(table_structure=False) if inspect_figures else None
    table_output_dir = metadata_dir / "table_crops" / pdf_path.stem
    figure_output_dir = metadata_dir / "figure_crops" / pdf_path.stem
    figure_cache: dict[tuple[Path, int], list[pymupdf.Rect]] = {}
    processed_table_pages: set[int] = set()
    try:
        with pymupdf.open(pdf_path) as doc:
            sections = sec_ret(doc, search_term, block_cache)
            print(f"\nTotal sections retrieved: {len(sections)}")
            for section in sections:
                summarize(section)
                if inspect_figures:
                    inspect_and_save_figures(
                        doc,
                        pdf_path,
                        section,
                        figure_converter,
                        figure_output_dir,
                        figure_cache)
                if inspect_tables:
                    inspect_and_save_tables(
                        doc,
                        pdf_path,
                        section,
                        table_converter,
                        table_output_dir,
                        processed_table_pages)
                if full:
                    print("\n" + section_text(doc, section, block_cache=block_cache, figure_cache=figure_cache))
    except NoBookmarks:
        print("No bookmarks in this PDF; a fallback detector is needed.")
        raise SystemExit(2)
