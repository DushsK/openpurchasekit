"""Check workbook input, row provenance and safe report output."""

import csv
from decimal import Decimal

import pytest
from openpyxl import Workbook, load_workbook

from openpurchasekit import check_invoices, write_report


def test_xlsx_exact_amount_and_formula_rejection(tmp_path):
    path = tmp_path / "invoices.xlsx"
    workbook = Workbook()
    workbook.active.title = "Other"
    sheet = workbook.create_sheet("Invoices")
    sheet.append(["supplier_id", "invoice_number", "amount", "currency"])
    sheet.append(["A", "001", 150.123, "KWD"])
    sheet.append(["A", "001", "150.123", "KWD"])
    sheet.append(["B", "2", "=1+1", "USD"])
    sheet.append(["C", 123, 1, "USD"])
    workbook.save(path)
    before = path.read_bytes()
    checked = check_invoices(path, sheet="Invoices")
    assert checked.counts["possible_duplicate"] == 2
    assert checked.counts["invalid"] == 1
    assert checked.findings[3].invoice_number == "123"
    assert checked.findings[3].status == "clear"
    assert checked.findings[0].amount == Decimal("150.123")
    assert path.read_bytes() == before


def test_injection_safe_reports_and_no_overwrite(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text(
        "supplier_id,invoice_number,amount,currency\n=HYPERLINK,001,1.00,USD\n",
        encoding="utf-8",
    )
    report = check_invoices(source)
    csv_path = write_report(report, tmp_path / "review.csv")
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["supplier_id"] == "'=HYPERLINK"
    xlsx_path = write_report(report, tmp_path / "review.xlsx")
    workbook = load_workbook(xlsx_path)
    try:
        assert workbook.active["B2"].data_type == "s"
        assert workbook.active["B2"].value == "=HYPERLINK"
        assert workbook.active["D2"].value == "1.00"
    finally:
        workbook.close()
    before = csv_path.read_bytes()
    with pytest.raises(FileExistsError):
        write_report(report, csv_path)
    assert csv_path.read_bytes() == before
    with pytest.raises(FileExistsError):
        write_report(report, source)
    before_xlsx = xlsx_path.read_bytes()
    with pytest.raises(FileExistsError):
        write_report(report, xlsx_path)
    assert xlsx_path.read_bytes() == before_xlsx


def test_xlsx_does_not_round_excess_precision(tmp_path):
    path = tmp_path / "excess.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["supplier_id", "invoice_number", "amount", "currency"])
    sheet.append(["A", "1", 1.2345, "KWD"])
    sheet.append(["B", "2", 123456789012.123, "KWD"])
    workbook.save(path)
    checked = check_invoices(path)
    assert checked.findings[0].status == "invalid"
    assert checked.findings[1].status == "clear"
    assert checked.findings[1].amount == Decimal("123456789012.123")


def test_bad_xlsx(tmp_path):
    path = tmp_path / "broken.xlsx"
    path.write_bytes(b"not a workbook")
    with pytest.raises(ValueError, match="Invalid or unsupported"):
        check_invoices(path)
