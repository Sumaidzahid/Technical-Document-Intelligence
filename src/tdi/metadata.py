import json
from pathlib import Path
from typing import Any


def metadata_retrieval(metadata_dir: Path, categories: list) -> list:
    """Retrieve PDF metadata records from the output directory."""

    documents = []
    for category in categories:
        category_dir = metadata_dir / category
        jsonl_files = sorted(
            file for file in category_dir.rglob("*")
            if file.is_file() and file.suffix.lower() == ".jsonl")
        for jsonl_file in jsonl_files:
            documents.extend(_read_jsonl(jsonl_file))
    return documents


def _read_jsonl(jsonl_file: Path) -> list[dict[str, Any]]:
    """Read JSON objects from a JSONL file."""

    records: list[dict[str, Any]] = []
    with jsonl_file.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            record = json.loads(line)
            if isinstance(record, dict):
                records.append(record)
    return records
