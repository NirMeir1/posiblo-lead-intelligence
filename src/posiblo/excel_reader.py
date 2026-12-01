import csv
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook

from .config import Settings
from .url_utils import normalize


@dataclass(frozen=True)
class Entry:
    row_number: int
    name: str
    original_url: str
    url: str = ""
    error: str = ""


def read_rows(rows: Iterable, settings: Settings) -> list[Entry]:
    rows = iter(rows)
    headers = [str(value or "").strip().casefold() for value in next(rows, [])]
    required = settings.website_column.strip().casefold()
    if headers.count(required) != 1:
        raise ValueError(f"Expected exactly one {settings.website_column!r} column")
    website = headers.index(required)
    optional = settings.name_column.strip().casefold()
    if optional == "business name" and optional not in headers and headers.count("business") == 1:
        optional = "business"
    name_index = headers.index(optional) if optional in headers else None
    entries = []
    for index, row in enumerate(rows, 2):
        if all(value is None or value == "" for value in row):
            continue
        raw = str(row[website]) if website < len(row) and row[website] is not None else ""
        name = str(row[name_index] or "") if name_index is not None and name_index < len(row) else ""
        try:
            entries.append(Entry(index, name, raw, normalize(raw)))
        except ValueError:
            entries.append(Entry(index, name, raw, error="Missing, malformed or non-public website URL"))
    return entries


def read_input(path: Path, settings: Settings) -> list[Entry]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return read_rows(csv.reader(stream), settings)
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Input must be an .xlsx or UTF-8 .csv file")
    workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        if settings.sheet and settings.sheet not in workbook.sheetnames:
            raise ValueError("Configured input sheet does not exist")
        sheet = workbook[settings.sheet] if settings.sheet else workbook.active
        return read_rows(sheet.values, settings)
    finally:
        workbook.close()
