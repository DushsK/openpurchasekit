"""Read workbook cells and recover their exact decimal spelling."""

import posixpath
import re
from collections.abc import Callable, Mapping
from decimal import Decimal
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree
from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_to_tuple

from openpurchasekit.core.models import SourceRow

_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PACKAGE_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
_MAX_PART_BYTES = 30 * 1024 * 1024
# A binary64 value never needs more than 17 significant digits to be stored.
_BINARY64_DIGITS = 17
_WHOLE_NUMBER = re.compile(r"[0-9]{1,15}\Z", re.ASCII)
_IDENTIFIERS = {"supplier_id": "Supplier ID", "invoice_number": "Invoice number"}


def _check_archive(archive: ZipFile) -> None:
    entries = archive.infolist()
    if (
        len(entries) > 1_000
        or sum(item.file_size for item in entries) > _MAX_ARCHIVE_BYTES
    ):
        raise ValueError("Workbook archive exceeds the supported size limits.")
    if any(item.file_size > _MAX_PART_BYTES for item in entries):
        raise ValueError("Workbook contains an oversized XML or data part.")
    if len({item.filename for item in entries}) != len(entries):
        raise ValueError("Workbook contains duplicate archive entries.")


def _sheet_path(archive: ZipFile, name: str) -> str:
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    relationships = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    ids = [
        node.get(f"{_REL}id")
        for node in workbook.findall(f".//{_MAIN}sheet")
        if node.get("name") == name
    ]
    if len(ids) != 1:
        raise ValueError("Could not resolve the selected sheet.")
    for relation in relationships.findall(f"{_PACKAGE_REL}Relationship"):
        if relation.get("Id") != ids[0]:
            continue
        target = relation.get("Target", "")
        if relation.get("TargetMode") == "External" or "\\" in target:
            break
        if not relation.get("Type", "").endswith("/worksheet"):
            break
        resolved = posixpath.normpath(
            target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        )
        if resolved.startswith("xl/") and resolved in archive.namelist():
            return resolved
    raise ValueError("Unsupported worksheet relationship.")


def _raw_numbers(archive: ZipFile, path: str) -> tuple[dict[str, str], int, int]:
    """Use XML decimal spellings rather than openpyxl's binary float values."""
    raw: dict[str, str] = {}
    max_row = max_col = 1
    with archive.open(path) as stream:
        for _, node in ElementTree.iterparse(stream, events=("end",)):
            if node.tag == f"{_MAIN}c":
                coordinate = node.get("r", "")
                row, col = coordinate_to_tuple(coordinate)
                if row > 100_001 or col > 100:
                    raise ValueError(
                        "Worksheet exceeds 100,000 data rows or 100 columns."
                    )
                max_row, max_col = max(max_row, row), max(max_col, col)
                value = node.find(f"{_MAIN}v")
                if (
                    node.get("t", "n") == "n"
                    and node.find(f"{_MAIN}f") is None
                    and value is not None
                    and value.text is not None
                ):
                    raw[coordinate] = value.text
                node.clear()
            elif node.tag == f"{_MAIN}row":
                node.clear()
    return raw, max_row, max_col


def _plain_number(token: str) -> str:
    """Return the shortest plain decimal identifying the same stored number.

    Excel saves 150.123 as 150.12299999999999 and 0.001 as 1E-3. Both spellings
    denote one binary64 value, so this recovers the entered amount without rounding.
    """
    digits = len(Decimal(token).as_tuple().digits)
    if digits > _BINARY64_DIGITS and "E" not in token.upper():
        return token
    text = format(Decimal(repr(float(token))), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _header_text(cell) -> str | None:
    return cell.value if cell.data_type == "s" else None


def _cell_text(cell, raw: dict[str, str]) -> str | None:
    """Return text to check or show; formulas are never evaluated."""
    if cell.value is None:
        return None
    if cell.data_type == "n":
        token = raw.get(cell.coordinate)
        return None if token is None else _plain_number(token)
    if isinstance(cell.value, str) or cell.data_type in {"b", "d"}:
        return str(cell.value)
    return None


def _identifier_error(
    cells: Mapping[str, object], values: dict[str, str | None]
) -> str:
    """Explain the first identifier cell that cannot be read as an exact reference."""
    for key, label in _IDENTIFIERS.items():
        cell = cells[key]
        if cell.value is None or cell.data_type == "s":
            continue
        if cell.data_type == "n" and _WHOLE_NUMBER.fullmatch(values[key] or ""):
            continue
        return (
            f"{label} must be text or a whole number of up to 15 digits, "
            "not a formula, date or other value."
        )
    return ""


def read_excel_rows(
    path: Path,
    sheet: str | None,
    columns: Mapping[str, str] | None,
    resolve: Callable[[list[str | None], Mapping[str, str] | None], dict[str, int]],
) -> list[SourceRow]:
    """Read the named or first worksheet, never evaluate formulas."""
    try:
        with ZipFile(path) as archive:
            _check_archive(archive)
            workbook = load_workbook(
                path, read_only=True, data_only=False, keep_links=False
            )
            try:
                name = sheet if sheet is not None else workbook.sheetnames[0]
                if name not in workbook.sheetnames:
                    raise ValueError("Requested worksheet does not exist.")
                raw, last_row, last_col = _raw_numbers(
                    archive, _sheet_path(archive, name)
                )
                worksheet = workbook[name]
                iterator = worksheet.iter_rows(max_row=last_row, max_col=last_col)
                header = next(iterator)
                indices = resolve([_header_text(cell) for cell in header], columns)
                rows = []
                for number, cells in enumerate(iterator, 2):
                    if all(cell.value is None for cell in cells):
                        continue
                    mapped = {key: cells[index] for key, index in indices.items()}
                    values = {
                        key: _cell_text(cell, raw) for key, cell in mapped.items()
                    }
                    error = _identifier_error(mapped, values)
                    rows.append(SourceRow(number, values, error))
                return rows
            finally:
                workbook.close()
    except (BadZipFile, KeyError, IndexError) as error:
        raise ValueError("Invalid or unsupported XLSX workbook.") from error
