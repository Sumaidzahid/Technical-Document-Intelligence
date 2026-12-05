from types import SimpleNamespace
from unittest.mock import Mock

from src.tdi.section_retrieval import _excluding_tables


def test_excluding_tables_reuses_spans_but_recomputes_section_bands() -> None:
    page = Mock()
    page.find_tables.return_value = [SimpleNamespace(bbox=(0, 20, 10, 40))]
    cache: dict[int, list[tuple[float, float]]] = {}
    blocks = [
        (0, 5, 0, 15, "", 0, 0),
        (0, 45, 0, 55, "", 0, 0),
        (0, 75, 0, 85, "", 0, 0),
    ]

    first_bands = _excluding_tables(page, 1, 0, 100, blocks, cache)
    second_bands = _excluding_tables(page, 1, 45, 60, blocks, cache)

    assert first_bands == [
        {"page_number": 1, "y_top": 0, "y_bottom": 20},
        {"page_number": 1, "y_top": 40, "y_bottom": 100},
    ]
    assert second_bands == [{"page_number": 1, "y_top": 45, "y_bottom": 60}]
    page.find_tables.assert_called_once_with()


def test_excluding_tables_caches_pages_with_no_tables() -> None:
    page = Mock()
    page.find_tables.return_value = None
    cache: dict[int, list[tuple[float, float]]] = {}
    blocks = [(0, 5, 0, 15, "", 0, 0)]

    _excluding_tables(page, 1, 0, 20, blocks, cache)
    _excluding_tables(page, 1, 0, 20, blocks, cache)

    page.find_tables.assert_called_once_with()
