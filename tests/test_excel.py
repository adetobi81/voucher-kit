from openpyxl import load_workbook

from voucherkit import (
    JournalNote,
    PaymentVoucher,
    write_journal_note,
    write_payment_voucher,
    write_payment_vouchers,
)


def voucher(no="PV-1", payee="Acme Ltd", **kw):
    return PaymentVoucher(
        voucher_no=no,
        date="2026-12-30",
        payee=payee,
        organisation="Example Org",
        lines=[{"description": "Services", "amount": 1000, "account": "5100"},
               {"description": "Parts", "amount": "250.50"}],
        **kw,
    )


def cells(ws):
    return {c.coordinate: c.value for row in ws.iter_rows() for c in row if c.value is not None}


def test_voucher_sheet_contents(tmp_path):
    out = write_payment_voucher(voucher(narration="Quarterly supply"), tmp_path / "v.xlsx")
    ws = load_workbook(out).active
    values = cells(ws)

    assert ws.title == "PV-1"
    assert values["A1"] == "Example Org"
    assert values["A2"] == "PAYMENT VOUCHER"
    assert "Acme Ltd" in values.values()
    assert "Quarterly supply" in values.values()
    assert "One Thousand Two Hundred and Fifty Naira and Fifty Kobo Only" in values.values()
    # total is a live formula over the whole table, including blank padding rows
    totals = [v for v in values.values() if isinstance(v, str) and v.startswith("=SUM(")]
    assert totals == ["=SUM(D11:D18)"]
    assert ws.page_setup.fitToWidth == 1 and ws.sheet_properties.pageSetUpPr.fitToPage


def test_min_rows_pads_blank_lines(tmp_path):
    out = write_payment_voucher(voucher(), tmp_path / "v.xlsx", min_rows=12)
    values = cells(load_workbook(out).active)
    assert "=SUM(D11:D22)" in values.values()


def test_user_text_is_never_a_formula(tmp_path):
    evil = '=HYPERLINK("http://example.com","click")'
    out = write_payment_voucher(voucher(payee=evil), tmp_path / "v.xlsx")
    ws = load_workbook(out).active
    cell = next(c for row in ws.iter_rows() for c in row if c.value == evil)
    assert cell.data_type == "s"


def test_multiple_vouchers_get_unique_safe_sheet_names(tmp_path):
    out = write_payment_vouchers(
        [voucher("PV/1"), voucher("PV/1"), voucher("A" * 40)], tmp_path / "many.xlsx"
    )
    names = load_workbook(out).sheetnames
    assert names == ["PV-1", "PV-1 (2)", "A" * 31]


def test_journal_sheet_contents(tmp_path):
    note = JournalNote(
        journal_no="JN-1",
        date="2026-12-31",
        organisation="Example Org",
        narration="Reclass",
        entries=[{"account": "Prepayments", "debit": 250000},
                 {"account": "Rent", "credit": "250,000.00"}],
    )
    ws = load_workbook(write_journal_note(note, tmp_path / "j.xlsx")).active
    values = cells(ws)
    assert ws["A2"].value == "JOURNAL NOTE"
    assert "=SUM(D9:D14)" in values.values()
    assert "=SUM(E9:E14)" in values.values()
    assert any(isinstance(v, str) and "OUT OF BALANCE" in v for v in values.values())
