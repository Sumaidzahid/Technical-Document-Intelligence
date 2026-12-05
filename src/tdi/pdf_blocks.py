import pymupdf
from typing import cast

BlockCache = dict[int, list]


def get_sorted_blocks(doc: pymupdf.Document, page_num: int, cache: BlockCache | None = None) -> list:
    """Return sorted text blocks for a 1-based page number, optionally cached."""

    if cache is not None and page_num in cache:
        return cache[page_num]

    blocks = cast(list, doc[page_num - 1].get_text("blocks", sort=True))
    if cache is not None:
        cache[page_num] = blocks
    return blocks
