"""Read supported tabular inputs without modifying the source."""

import csv
from collections.abc import Mapping
from pathlib import Path

from openpurchasekit.core.models import SourceRow
from openpurchasekit.core.xlsx import read_excel_rows

REQUIRED_FIELDS = ("supplier_id", "invoice_number", "amount", "currency")
MAX_FILE_BYTES = 30 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 100


def column_indices(
    header: list[str | None], columns: Mapping[str, str] | None
) -> dict[str, int]:
    """Resolve canonical fields to unique source columns."""
    if not header or len(header) > MAX_COLUMNS:
        raise ValueError("Expected a header with 1–100 columns.")
    names = [value.strip() for value in header if value and value.strip()]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate column names are not supported.")
    mapping = dict(zip(REQUIRED_FIELDS, REQUIRED_FIELDS, strict=True))
    if columns:
        if set(columns) - set(REQUIRED_FIELDS):
            raise ValueError("Unknown canonical column in mapping.")
        mapping.update(columns)
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Each required field must use a different source column.")
    cleaned = [value.strip() if value else "" for value in header]
    missing = [key for key, name in mapping.items() if name not in cleaned]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}.")
    return {key: cleaned.index(name) for key, name in mapping.items()}


def _csv_rows(path: Path, columns: Mapping[str, str] | None) -> list[SourceRow]:
    rows: list[SourceRow] = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if header is None:
            raise ValueError("The CSV file is empty.")
        indices = column_indices(header, columns)
        number = reader.line_num + 1
        for count, values in enumerate(reader, 1):
            if count > MAX_ROWS:
                raise ValueError("Input exceeds the 100,000-row limit.")
            if any(value.strip() for value in values):
                if len(values) != len(header):
                    rows.append(SourceRow(number, {}, "Incorrect number of cells."))
                else:
                    rows.append(
                        SourceRow(
                            number, {key: values[i] for key, i in indices.items()}
                        )
                    )
            number = reader.line_num + 1
    return rows


def read_rows(
    path: Path, *, sheet: str | None = None, columns: Mapping[str, str] | None = None
) -> list[SourceRow]:
    """Load UTF-8 CSV or XLSX records; the original file is read-only."""
    if not path.is_file():
        raise ValueError("Input must be an existing file.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Input exceeds the 30 MiB file limit.")
    match path.suffix.lower():
        case ".csv":
            if sheet is not None:
                raise ValueError("Sheet selection applies only to XLSX input.")
            return _csv_rows(path, columns)
        case ".xlsx":
            return read_excel_rows(path, sheet, columns, column_indices)
        case _:
            raise ValueError("Supported input formats are CSV and XLSX.")
