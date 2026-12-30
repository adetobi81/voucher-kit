import json
from pathlib import Path

from openpyxl import load_workbook

from voucherkit.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_voucher_command_creates_one_sheet_per_voucher(tmp_path, capsys):
    out = tmp_path / "out.xlsx"
    assert main(["voucher", str(EXAMPLES / "payment_voucher.json"), "-o", str(out)]) == 0
    assert load_workbook(out).sheetnames == ["PV-2026-001", "PV-2026-002"]
    assert "wrote 2 voucher(s)" in capsys.readouterr().out


def test_journal_command_default_output_name(tmp_path):
    src = tmp_path / "note.json"
    src.write_text((EXAMPLES / "journal_note.json").read_text())
    assert main(["journal", str(src)]) == 0
    assert (tmp_path / "note.xlsx").exists()


def test_words_command(capsys):
    assert main(["words", "1,250.50", "-c", "usd"]) == 0
    assert capsys.readouterr().out.strip() == (
        "One Thousand Two Hundred and Fifty Dollars and Fifty Cents Only"
    )


def test_errors_are_reported_without_traceback(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"voucher_no": "1", "date": "2026-01-01", "payee": "x", "lines": []}))
    assert main(["voucher", str(bad)]) == 1
    assert "error:" in capsys.readouterr().err

    assert main(["voucher", str(tmp_path / "missing.json")]) == 1
    assert "not found" in capsys.readouterr().err

    unbalanced = tmp_path / "j.json"
    unbalanced.write_text(json.dumps({
        "journal_no": "1", "date": "2026-01-01",
        "entries": [{"account": "A", "debit": 5}, {"account": "B", "credit": 4}],
    }))
    assert main(["journal", str(unbalanced)]) == 1
    assert "do not equal" in capsys.readouterr().err
