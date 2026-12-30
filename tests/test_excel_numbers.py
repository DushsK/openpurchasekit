"""Check numbers in the form Microsoft Excel stores them inside a workbook."""

from datetime import date
from decimal import Decimal
from zipfile import ZipFile

import pytest
from openpyxl import Workbook

from openpurchasekit import check_invoices

HEADER = ["supplier_id", "invoice_number", "amount", "currency"]
PLACEHOLDER = 987654


def workbook_file(tmp_path, rows, name="invoices.xlsx"):
    path = tmp_path / name
    workbook = Workbook()
    for row in [HEADER, *rows]:
        workbook.active.append(row)
    workbook.save(path)
    return path


def check_stored_amount(tmp_path, token, currency):
    """Store an exact XML token, because openpyxl writes shorter spellings."""
    source = workbook_file(tmp_path, [["A", "1", PLACEHOLDER, currency]], "base.xlsx")
    target = tmp_path / "stored.xlsx"
    with ZipFile(source) as original, ZipFile(target, "w") as changed:
        for name in original.namelist():
            content = original.read(name)
            if name == "xl/worksheets/sheet1.xml":
                old = f"<v>{PLACEHOLDER}</v>".encode()
                assert content.count(old) == 1
                content = content.replace(old, f"<v>{token}</v>".encode())
            changed.writestr(name, content)
    return check_invoices(target).findings[0]


@pytest.mark.parametrize(
    "token,currency,expected",
    [
        ("150.12299999999999", "KWD", "150.123"),
        ("1.1000000000000001", "USD", "1.1"),
        ("1E-3", "KWD", "0.001"),
        ("999999999999.99902", "KWD", "999999999999.999"),
        ("1000", "JPY", "1000"),
        ("120.0", "JPY", "120"),
        ("0", "KWD", "0"),
    ],
)
def test_stored_amount_is_recovered_exactly(tmp_path, token, currency, expected):
    finding = check_stored_amount(tmp_path, token, currency)
    assert finding.status == "clear"
    assert finding.amount == Decimal(expected)


@pytest.mark.parametrize(
    "token,shown",
    [
        ("0.30000000000000004", "0.30000000000000004"),
        ("1.2344999999999999", "1.2345"),
        ("-50", "-50"),
        ("1E+12", "1000000000000"),
        ("1.0000000000000000001", "1.0000000000000000001"),
    ],
)
def test_stored_amount_is_never_rounded(tmp_path, token, shown):
    finding = check_stored_amount(tmp_path, token, "KWD")
    assert finding.status == "invalid"
    assert finding.amount is None
    assert finding.source_amount == shown


def test_numeric_references_match_text(tmp_path):
    path = workbook_file(
        tmp_path,
        [
            ["A", 1001, 10, "KWD"],
            ["A", "1001", 10, "KWD"],
            [55, "X", 5, "KWD"],
            ["55", "X", 6, "KWD"],
            ["B", 123456789012345, 1, "KWD"],
        ],
    )
    findings = check_invoices(path).findings
    assert [item.status for item in findings] == [
        "possible_duplicate",
        "possible_duplicate",
        "identity_conflict",
        "identity_conflict",
        "clear",
    ]
    assert findings[4].invoice_number == "123456789012345"


def test_display_format_does_not_restore_leading_zeroes(tmp_path):
    path = tmp_path / "format.xlsx"
    workbook = Workbook()
    workbook.active.append(HEADER)
    workbook.active.append(["A", 123, 1, "USD"])
    workbook.active["B2"].number_format = "00000"
    workbook.save(path)
    assert check_invoices(path).findings[0].invoice_number == "123"


@pytest.mark.parametrize(
    "value,shown",
    [
        (1.5, "1.5"),
        (-7, "-7"),
        (1234567890123456, "1234567890123456"),
        (True, "True"),
        (date(2026, 1, 2), "2026-01-02 00:00:00"),
        ("=1000+1", "=1000+1"),
        ("#N/A", "#N/A"),
    ],
)
@pytest.mark.parametrize("column", [0, 1])
def test_unsupported_reference_cells_are_explained(tmp_path, value, shown, column):
    row = ["A", "1", 1, "USD"]
    row[column] = value
    finding = check_invoices(workbook_file(tmp_path, [row])).findings[0]
    label = ("Supplier ID", "Invoice number")[column]
    assert finding.status == "invalid"
    assert finding.reason.startswith(f"{label} must be text or a whole number")
    assert (finding.supplier_id, finding.invoice_number)[column] == shown
