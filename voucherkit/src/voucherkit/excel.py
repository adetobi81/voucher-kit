"""Render vouchers and journal notes as print-ready Excel sheets (A4, fit to width)."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Union

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.worksheet import Worksheet

from .models import JournalNote, PaymentVoucher
from .words import amount_to_words

FONT_NAME = "Arial"
DATE_FORMAT = "DD MMM YYYY"
MONEY_FORMAT = "#,##0.00"

_THIN = Side(style="thin", color="000000")
_MEDIUM = Side(style="medium", color="000000")
_BOX = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_HEADER_FILL = PatternFill("solid", start_color="D9D9D9", end_color="D9D9D9")

PathLike = Union[str, Path]


# ------------------------------------------------------------------------------ helpers


def _font(bold: bool = False, size: int = 10, italic: bool = False) -> Font:
    return Font(name=FONT_NAME, size=size, bold=bold, italic=italic)


def _put(ws: Worksheet, ref: str, value, *, bold=False, size=10, italic=False,
         horizontal="left", vertical="center", wrap=False, fmt: Optional[str] = None,
         border: Optional[Border] = None, fill: Optional[PatternFill] = None) -> None:
    """Write a cell with consistent styling. Text starting with '=' is stored as text."""
    cell = ws[ref]
    cell.value = value
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"  # never let user-supplied text become a formula
    cell.font = _font(bold, size, italic)
    cell.alignment = Alignment(horizontal=horizontal, vertical=vertical, wrap_text=wrap,
                               indent=1 if horizontal == "right" else 0)
    if fmt:
        cell.number_format = fmt
    if border:
        cell.border = border
    if fill:
        cell.fill = fill


def _formula(ws: Worksheet, ref: str, formula: str, *, fmt: str = MONEY_FORMAT,
             bold=True, horizontal="right", border: Optional[Border] = None) -> None:
    cell = ws[ref]
    cell.value = formula
    cell.font = _font(bold)
    cell.alignment = Alignment(horizontal=horizontal, vertical="center",
                               indent=1 if horizontal == "right" else 0)
    cell.number_format = fmt
    if border:
        cell.border = border


def _merge(ws: Worksheet, rng: str, border: Optional[Border] = None) -> None:
    ws.merge_cells(rng)
    if border:
        for row in ws[rng]:
            for cell in row:
                cell.border = border


def _row_height(text: str, chars_per_line: int, line_height: float = 13.5, minimum: float = 20) -> float:
    lines = max(1, sum(math.ceil(max(len(p), 1) / chars_per_line) for p in text.split("\n")))
    return max(minimum, lines * line_height + 4)


def _page_setup(ws: Worksheet, last_col: str, last_row: int) -> None:
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.6
    ws.page_margins.top = ws.page_margins.bottom = 0.7
    ws.print_area = f"A1:{last_col}{last_row}"
    ws.sheet_view.showGridLines = False


def _signature_rows(ws: Worksheet, start_row: int, last_col: str, name_col: str,
                    people: Sequence[tuple]) -> int:
    """Rows of 'Label | Name | Signature & Date'. Returns the next free row."""
    row = start_row
    for label, name in people:
        ws.row_dimensions[row].height = 30
        _merge(ws, f"A{row}:B{row}")
        _put(ws, f"A{row}", label, bold=True, vertical="bottom")
        _put(ws, f"{name_col}{row}", name or "", vertical="bottom",
             border=Border(bottom=_THIN))
        _put(ws, f"{last_col}{row}", "Signature & date", italic=True, size=8,
             horizontal="center", vertical="bottom", border=Border(bottom=_THIN))
        row += 1
    return row


def _safe_sheet_title(raw: str, used: Iterable[str]) -> str:
    title = re.sub(r"[\[\]:*?/\\]", "-", raw).strip("' ") or "Sheet"
    title = title[:31]
    base, n = title, 2
    existing = {u.lower() for u in used}
    while title.lower() in existing:
        suffix = f" ({n})"
        title = base[: 31 - len(suffix)] + suffix
        n += 1
    return title


# ---------------------------------------------------------------------- payment voucher


def _fill_voucher_sheet(ws: Worksheet, v: PaymentVoucher, min_rows: int) -> None:
    for col, width in {"A": 7, "B": 18, "C": 46, "D": 18}.items():
        ws.column_dimensions[col].width = width

    ws.row_dimensions[1].height = 24
    _merge(ws, "A1:D1")
    _put(ws, "A1", v.organisation, bold=True, size=14, horizontal="center")
    _merge(ws, "A2:D2")
    _put(ws, "A2", "PAYMENT VOUCHER", bold=True, size=16, horizontal="center",
         border=Border(bottom=_MEDIUM))
    ws["B2"].border = ws["C2"].border = ws["D2"].border = Border(bottom=_MEDIUM)
    ws.row_dimensions[2].height = 28

    meta = [
        ("Voucher No.", v.voucher_no, None),
        ("Date", v.date, DATE_FORMAT),
        ("Payee", v.payee, None),
        ("Payment method", v.payment_method, None),
        ("Reference / Cheque No.", v.reference, None),
    ]
    row = 4
    for label, value, fmt in meta:
        _merge(ws, f"A{row}:B{row}", _BOX)
        _put(ws, f"A{row}", label, bold=True, border=_BOX)
        _merge(ws, f"C{row}:D{row}", _BOX)
        _put(ws, f"C{row}", value, fmt=fmt, border=_BOX)
        ws.row_dimensions[row].height = 20
        row += 1

    header_row = row + 1
    for col, text in zip("ABCD", ("S/N", "Account code", "Description", f"Amount ({v.currency})")):
        _put(ws, f"{col}{header_row}", text, bold=True, horizontal="center",
             border=_BOX, fill=_HEADER_FILL)

    first = header_row + 1
    n_rows = max(min_rows, len(v.lines))
    for i in range(n_rows):
        r = first + i
        line = v.lines[i] if i < len(v.lines) else None
        ws.row_dimensions[r].height = (
            _row_height(line.description, 46) if line else 20
        )
        _put(ws, f"A{r}", i + 1 if line else None, horizontal="center", border=_BOX)
        _put(ws, f"B{r}", line.account if line else None, horizontal="center", border=_BOX)
        _put(ws, f"C{r}", line.description if line else None, wrap=True, border=_BOX)
        _put(ws, f"D{r}", float(line.amount) if line else None, horizontal="right",
             fmt=MONEY_FORMAT, border=_BOX)
    last = first + n_rows - 1

    total_row = last + 1
    _merge(ws, f"A{total_row}:C{total_row}", _BOX)
    _put(ws, f"A{total_row}", "TOTAL", bold=True, horizontal="right", border=_BOX)
    _formula(ws, f"D{total_row}", f"=SUM(D{first}:D{last})", border=_BOX)
    ws.row_dimensions[total_row].height = 22

    words_row = total_row + 1
    _merge(ws, f"A{words_row}:B{words_row}", _BOX)
    _put(ws, f"A{words_row}", "Amount in words", bold=True, border=_BOX)
    _merge(ws, f"C{words_row}:D{words_row}", _BOX)
    words = amount_to_words(v.total, v.currency)
    _put(ws, f"C{words_row}", words, wrap=True, italic=True, border=_BOX)
    ws[f"C{words_row}"].comment = Comment(
        "Generated by voucherkit when the file was created. It does not update if you "
        "edit the amounts above.", "voucherkit")
    ws.row_dimensions[words_row].height = _row_height(words, 60, minimum=24)

    row = words_row + 1
    if v.narration:
        _merge(ws, f"A{row}:B{row}", _BOX)
        _put(ws, f"A{row}", "Narration", bold=True, border=_BOX, vertical="top")
        _merge(ws, f"C{row}:D{row}", _BOX)
        _put(ws, f"C{row}", v.narration, wrap=True, vertical="top", border=_BOX)
        ws.row_dimensions[row].height = _row_height(v.narration, 60, minimum=30)
        row += 1

    row = _signature_rows(ws, row + 1, "D", "C", [
        ("Prepared by", v.prepared_by),
        ("Checked by", v.checked_by),
        ("Approved by", v.approved_by),
        ("Received by (payee)", v.payee),
    ])
    _page_setup(ws, "D", row)


# ------------------------------------------------------------------------- journal note


def _fill_journal_sheet(ws: Worksheet, j: JournalNote, min_rows: int) -> None:
    for col, width in {"A": 7, "B": 34, "C": 34, "D": 17, "E": 17}.items():
        ws.column_dimensions[col].width = width

    ws.row_dimensions[1].height = 24
    _merge(ws, "A1:E1")
    _put(ws, "A1", j.organisation, bold=True, size=14, horizontal="center")
    _merge(ws, "A2:E2")
    _put(ws, "A2", "JOURNAL NOTE", bold=True, size=16, horizontal="center")
    for col in "ABCDE":
        ws[f"{col}2"].border = Border(bottom=_MEDIUM)
    ws.row_dimensions[2].height = 28

    row = 4
    for label, value, fmt in (("Journal No.", j.journal_no, None), ("Date", j.date, DATE_FORMAT)):
        _merge(ws, f"A{row}:B{row}", _BOX)
        _put(ws, f"A{row}", label, bold=True, border=_BOX)
        _merge(ws, f"C{row}:E{row}", _BOX)
        _put(ws, f"C{row}", value, fmt=fmt, border=_BOX)
        ws.row_dimensions[row].height = 20
        row += 1
    if j.narration:
        _merge(ws, f"A{row}:B{row}", _BOX)
        _put(ws, f"A{row}", "Narration", bold=True, border=_BOX, vertical="top")
        _merge(ws, f"C{row}:E{row}", _BOX)
        _put(ws, f"C{row}", j.narration, wrap=True, vertical="top", border=_BOX)
        ws.row_dimensions[row].height = _row_height(j.narration, 80, minimum=30)
        row += 1

    header_row = row + 1
    headings = ("S/N", "Account", "Description", f"Debit ({j.currency})", f"Credit ({j.currency})")
    for col, text in zip("ABCDE", headings):
        _put(ws, f"{col}{header_row}", text, bold=True, horizontal="center",
             border=_BOX, fill=_HEADER_FILL)

    first = header_row + 1
    n_rows = max(min_rows, len(j.entries))
    for i in range(n_rows):
        r = first + i
        e = j.entries[i] if i < len(j.entries) else None
        ws.row_dimensions[r].height = _row_height(e.description, 34) if e else 20
        _put(ws, f"A{r}", i + 1 if e else None, horizontal="center", border=_BOX)
        _put(ws, f"B{r}", e.account if e else None, wrap=True, border=_BOX)
        _put(ws, f"C{r}", e.description if e else None, wrap=True, border=_BOX)
        _put(ws, f"D{r}", float(e.debit) if e and e.debit else None, horizontal="right",
             fmt=MONEY_FORMAT, border=_BOX)
        _put(ws, f"E{r}", float(e.credit) if e and e.credit else None, horizontal="right",
             fmt=MONEY_FORMAT, border=_BOX)
    last = first + n_rows - 1

    total_row = last + 1
    _merge(ws, f"A{total_row}:C{total_row}", _BOX)
    _put(ws, f"A{total_row}", "TOTAL", bold=True, horizontal="right", border=_BOX)
    _formula(ws, f"D{total_row}", f"=SUM(D{first}:D{last})", border=_BOX)
    _formula(ws, f"E{total_row}", f"=SUM(E{first}:E{last})", border=_BOX)
    ws.row_dimensions[total_row].height = 22

    check_row = total_row + 1
    _merge(ws, f"A{check_row}:C{check_row}", _BOX)
    _put(ws, f"A{check_row}", "Check", italic=True, horizontal="right", border=_BOX)
    _merge(ws, f"D{check_row}:E{check_row}", _BOX)
    _formula(ws, f"D{check_row}",
             f'=IF(ROUND(D{total_row}-E{total_row},2)=0,"Balanced","OUT OF BALANCE")',
             fmt="General", bold=True, horizontal="center", border=_BOX)

    row = _signature_rows(ws, check_row + 2, "E", "C", [
        ("Prepared by", j.prepared_by),
        ("Approved by", j.approved_by),
    ])
    _page_setup(ws, "E", row)


# --------------------------------------------------------------------------- public API


def build_voucher_workbook(vouchers: Sequence[PaymentVoucher], min_rows: int = 8) -> Workbook:
    """Return a workbook with one sheet per voucher."""
    return _build(vouchers, min_rows, lambda v: v.voucher_no, _fill_voucher_sheet)


def build_journal_workbook(notes: Sequence[JournalNote], min_rows: int = 6) -> Workbook:
    """Return a workbook with one sheet per journal note."""
    return _build(notes, min_rows, lambda j: j.journal_no, _fill_journal_sheet)


def _build(items, min_rows, title_of, filler) -> Workbook:
    items = list(items)
    if not items:
        raise ValueError("nothing to write: pass at least one item")
    wb = Workbook()
    wb.remove(wb.active)
    titles: List[str] = []
    for item in items:
        title = _safe_sheet_title(title_of(item), titles)
        titles.append(title)
        filler(wb.create_sheet(title), item, min_rows)
    return wb


def write_payment_vouchers(vouchers: Sequence[PaymentVoucher], path: PathLike, min_rows: int = 8) -> Path:
    """Write one or more payment vouchers (one sheet each) to ``path``."""
    path = Path(path)
    build_voucher_workbook(vouchers, min_rows).save(path)
    return path


def write_payment_voucher(voucher: PaymentVoucher, path: PathLike, min_rows: int = 8) -> Path:
    """Write a single payment voucher to ``path``."""
    return write_payment_vouchers([voucher], path, min_rows)


def write_journal_notes(notes: Sequence[JournalNote], path: PathLike, min_rows: int = 6) -> Path:
    """Write one or more journal notes (one sheet each) to ``path``."""
    path = Path(path)
    build_journal_workbook(notes, min_rows).save(path)
    return path


def write_journal_note(note: JournalNote, path: PathLike, min_rows: int = 6) -> Path:
    """Write a single journal note to ``path``."""
    return write_journal_notes([note], path, min_rows)
