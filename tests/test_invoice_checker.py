"""Exercise duplicate grouping, data boundaries, and exact currency handling."""

from decimal import Decimal

import pytest

from openpurchasekit import check_invoices

HEADER = "supplier_id,invoice_number,amount,currency\n"


def source(tmp_path, records):
    path = tmp_path / "invoices.csv"
    path.write_text(HEADER + records, encoding="utf-8")
    return path


def test_duplicate_and_conflict_groups(tmp_path):
    path = source(
        tmp_path,
        "A,001,150.000,KWD\nB,001,150.000,KWD\nA,001,150,KWD\nC,9,1.00,USD\nC,9,2.00,USD\nD,9,1.00,USD\n",
    )
    before = path.read_bytes()
    report = check_invoices(path)
    assert report.counts == {
        "clear": 2,
        "possible_duplicate": 2,
        "identity_conflict": 2,
        "similar_reference": 0,
        "invalid": 0,
    }
    assert report.group_count == 2
    assert report.findings[0].amount == Decimal("150.000")
    assert report.findings[0].group == report.findings[2].group
    assert report.findings[1].status == "clear"
    assert path.read_bytes() == before


def test_currency_difference_is_conflict(tmp_path):
    report = check_invoices(source(tmp_path, "A,1,10.00,USD\nA,1,10.00,EUR\n"))
    assert report.counts["identity_conflict"] == 2


@pytest.mark.parametrize(
    "amount,currency",
    [
        ("1.0001", "KWD"),
        ("1.1", "JPY"),
        ("1.001", "USD"),
        ("-1", "USD"),
        ("NaN", "USD"),
        ("1e2", "USD"),
        ("1", "ZZZ"),
        ("1234567890123", "USD"),
        ("", "USD"),
    ],
)
def test_invalid_amount_or_currency(tmp_path, amount, currency):
    result = check_invoices(source(tmp_path, f"A,1,{amount},{currency}\n"))
    assert result.findings[0].status == "invalid"
    assert result.findings[0].amount is None


def test_extra_currency_and_zero(tmp_path):
    report = check_invoices(
        source(tmp_path, "A,1,0,XTS\nA,2,1.1234,XTS\n"), currency_precision={"XTS": 4}
    )
    assert report.counts["clear"] == 2
    assert report.findings[1].amount == Decimal("1.1234")


def test_builtin_precision_not_overridden(tmp_path):
    with pytest.raises(ValueError, match="Cannot override"):
        check_invoices(source(tmp_path, "A,1,1.1,JPY\n"), currency_precision={"JPY": 1})


def test_invalid_not_matched_and_row_number(tmp_path):
    result = check_invoices(source(tmp_path, "A,1,1.123,USD\n\nA,1,1.12,USD\nA,2,1\n"))
    assert [item.source_row for item in result.findings] == [2, 4, 5]
    assert [item.status for item in result.findings] == ["invalid", "clear", "invalid"]


def test_identifiers_are_case_sensitive(tmp_path):
    result = check_invoices(
        source(tmp_path, "A, 001 ,1,USD\nA,001,1,USD\na,001,1,USD\nA,1,1,USD\n")
    )
    assert result.counts["possible_duplicate"] == 2
    assert result.counts["clear"] == 2


def test_header_mapping(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text(
        "Vendor,Reference,Total,CCY\nA,123,5.00,USD\n", encoding="utf-8-sig"
    )
    result = check_invoices(
        path,
        columns={
            "supplier_id": "Vendor",
            "invoice_number": "Reference",
            "amount": "Total",
            "currency": "CCY",
        },
    )
    assert result.counts["clear"] == 1


@pytest.mark.parametrize(
    "header",
    [
        "supplier_id,invoice_number,currency\n",
        "supplier_id,invoice_number,amount,currency,amount\n",
    ],
)
def test_bad_headers(tmp_path, header):
    path = tmp_path / "data.csv"
    path.write_text(header, encoding="utf-8")
    with pytest.raises(ValueError):
        check_invoices(path)
