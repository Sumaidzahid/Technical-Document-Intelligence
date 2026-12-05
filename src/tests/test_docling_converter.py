from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import TableFormerMode

from src.tdi.docling_converter import build_converter


def test_converter_configures_table_structure_only_when_requested() -> None:
    figure_options = build_converter(table_structure=False).format_to_options[
        InputFormat.PDF
    ].pipeline_options
    table_options = build_converter(table_structure=True).format_to_options[
        InputFormat.PDF
    ].pipeline_options

    assert figure_options.do_table_structure is False
    assert table_options.do_table_structure is True
    assert table_options.table_structure_options.mode == TableFormerMode.ACCURATE
    assert table_options.table_structure_options.do_cell_matching is True
