"""Check that invalid rows stay traceable and safe in review reports."""

import csv

from openpyxl import load_workbook

from openpurchasekit import check_invoices, write_report

HEADER = "supplier_id,invoice_number,amount,currency\n"


def check_text(tmp_path, records):
    path = tmp_path / "invoices.csv"
    path.write_text(HEADER + records, encoding="utf-8")
    return check_invoices(path)


def csv_rows(report, path):
    write_report(report, path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_invalid_row_shows_source_values(tmp_path):
    report = check_text(tmp_path, 'SUP-A,INV-1,"1,250.500",kwd\nSUP-B,,5,USD\n')
    first, second = report.findings
    assert (first.supplier_id, first.invoice_number) == ("SUP-A", "INV-1")
    assert (first.currency, first.source_amount) == ("kwd", "1,250.500")
    assert first.amount is None
    assert (second.supplier_id, second.source_amount) == ("SUP-B", "5")
    rows = csv_rows(report, tmp_path / "review.csv")
    assert rows[0]["amount"] == "1,250.500"
    assert rows[0]["status"] == "invalid"
    assert rows[0]["reason"].startswith("Amount contains commas")


def test_invalid_rows_are_not_grouped(tmp_path):
    report = check_text(tmp_path, "A,1,-5,USD\nA,1,-5,USD\nA,1,5,USD\n")
    assert report.group_count == 0
    assert [item.status for item in report.findings] == ["invalid", "invalid", "clear"]


def test_wrong_cell_count_shows_no_values(tmp_path):
    finding = check_text(tmp_path, "A,1,5\n").findings[0]
    assert finding.reason == "Incorrect number of cells."
    assert (finding.supplier_id, finding.invoice_number) == ("", "")
    assert (finding.source_amount, finding.currency) == ("", "")


def test_invalid_values_are_safe_in_reports(tmp_path):
    report = check_text(tmp_path, f"=1+1,A\x01B,-5,USD\n{'x' * 300},2,5,USD\n")
    assert report.findings[0].invoice_number == "AB"
    assert len(report.findings[1].supplier_id) == 200
    row = csv_rows(report, tmp_path / "review.csv")[0]
    assert (row["supplier_id"], row["amount"]) == ("'=1+1", "'-5")
    path = write_report(report, tmp_path / "review.xlsx")
    workbook = load_workbook(path)
    try:
        assert workbook.active["B2"].data_type == "s"
        assert workbook.active["B2"].value == "=1+1"
        assert workbook.active["C2"].value == "AB"
        assert workbook.active["D2"].value == "-5"
    finally:
        workbook.close()
