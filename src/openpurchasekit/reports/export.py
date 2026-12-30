"""Write CSV or XLSX review reports with spreadsheet injection protection."""

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from openpurchasekit.tools.invoice_checker.checker import CheckReport, Finding

HEADERS = (
    "source_row",
    "supplier_id",
    "invoice_number",
    "amount",
    "currency",
    "status",
    "group",
    "reason",
)


def _values(finding: Finding) -> tuple[str, ...]:
    amount = finding.amount
    return (
        str(finding.source_row),
        finding.supplier_id,
        finding.invoice_number,
        format(amount, "f") if amount is not None else finding.source_amount,
        finding.currency,
        finding.status,
        finding.group,
        finding.reason,
    )


def _csv_safe(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + value
    return value


def _write_csv(report: CheckReport, path: Path) -> None:
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        writer.writerow(HEADERS)
        writer.writerows(
            tuple(_csv_safe(value) for value in _values(item))
            for item in report.findings
        )


def _write_xlsx(report: CheckReport, path: Path) -> None:
    # Reserve a new file before generating any workbook content.
    with path.open("xb") as stream:
        workbook = Workbook(write_only=True)
        try:
            sheet = workbook.create_sheet("Invoice Review")
            sheet.append(HEADERS)
            for item in report.findings:
                cells = []
                for value in _values(item):
                    # Force text, including identifiers beginning with '='.
                    cell = WriteOnlyCell(sheet, value=value)
                    cell.data_type = "s"
                    cells.append(cell)
                sheet.append(cells)
            workbook.save(stream)
        finally:
            workbook.close()


def write_report(report: CheckReport, output: str | Path) -> Path:
    """Write a new report; existing files are never overwritten."""
    path = Path(output)
    match path.suffix.lower():
        case ".csv":
            _write_csv(report, path)
        case ".xlsx":
            _write_xlsx(report, path)
        case _:
            raise ValueError("Report format must be CSV or XLSX.")
    return path
