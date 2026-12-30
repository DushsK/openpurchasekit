"""CLI smoke tests."""

from openpurchasekit.main import main


def test_cli(tmp_path, capsys):
    source = tmp_path / "input.csv"
    report = tmp_path / "report.csv"
    source.write_text(
        "supplier_id,invoice_number,amount,currency\nA,1,2.000,KWD\nA,1,2.000,KWD\n",
        encoding="utf-8",
    )
    assert main(["check-invoices", str(source), "--output", str(report)]) == 0
    assert report.is_file()
    assert "possible_duplicate: 2" in capsys.readouterr().out


def test_cli_missing_input(tmp_path, capsys):
    assert (
        main(
            [
                "check-invoices",
                str(tmp_path / "missing.csv"),
                "--output",
                str(tmp_path / "report.csv"),
            ]
        )
        == 2
    )
    assert "Error:" in capsys.readouterr().err
