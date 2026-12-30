# voucherkit

Generate print-ready **payment vouchers** and **journal notes** as Excel files, from Python or a JSON file.

- A4, fit-to-width, ready to print and sign
- Totals are **live Excel formulas** (`=SUM(...)`), so edits recalculate
- Amount in words (British style, "One Thousand and Five Naira Only") for NGN, USD, GBP, EUR, GHS, KES, ZAR, plus any currency you register
- Journal notes must balance; unbalanced input is rejected, and the sheet carries a "Balanced" check cell
- Text from your data can never be turned into an Excel formula (formula-injection safe)
- One sheet per document when you write several at once

## Install

```bash
pip install voucherkit
```

## Command line

```bash
voucherkit voucher examples/payment_voucher.json -o vouchers.xlsx
voucherkit journal examples/journal_note.json -o journal.xlsx
voucherkit words 1250.50 --currency USD
```

Each input is a JSON object, or a list of objects (one sheet each). See [`examples/`](examples).

## Python

```python
from voucherkit import PaymentVoucher, JournalNote, write_payment_voucher, write_journal_note

write_payment_voucher(
    PaymentVoucher(
        organisation="Example Foundation",
        voucher_no="PV-2026-001",
        date="2026-12-30",
        payee="Bright Print Services Ltd",
        payment_method="Bank transfer",
        lines=[
            {"account": "5100", "description": "Printing of booklets", "amount": "450,000.00"},
            {"account": "5110", "description": "Delivery", "amount": 25000},
        ],
        prepared_by="A. Account Officer",
    ),
    "voucher.xlsx",
)

write_journal_note(
    JournalNote(
        journal_no="JN-1",
        date="2026-12-31",
        entries=[
            {"account": "1300 Prepayments", "debit": 250000},
            {"account": "5200 Office rent", "credit": 250000},
        ],
    ),
    "journal.xlsx",
)
```

Amounts may be numbers or strings such as `"1,250.50"`; they are stored as `Decimal` and rounded half-up to 2 places.
`min_rows` (default 8 for vouchers, 6 for journals) pads the table with blank lines so the printed form can be filled in by hand.

### Other currencies

```python
from voucherkit import register_currency, amount_to_words
register_currency("XOF", "Franc", "Francs", "Centime", "Centimes")
amount_to_words(5, "XOF")   # 'Five Francs Only'
```

## Notes

- "Amount in words" is written when the file is created and does not update if you edit amounts in Excel (the cell has a comment saying so). Totals do update.
- Dates must be `date`/`datetime` objects or ISO strings (`YYYY-MM-DD`).

## Development

```bash
pip install -e ".[dev]"
pytest
```

## Licence

MIT
