import datetime as dt
from decimal import Decimal

import pytest

from voucherkit import (
    JournalNote,
    PaymentVoucher,
    UnbalancedJournalError,
    VoucherError,
    VoucherLine,
)
from voucherkit.models import to_date, to_money


def test_to_money_parses_common_formats():
    assert to_money("1,250.5") == Decimal("1250.50")
    assert to_money(1250) == Decimal("1250.00")
    assert to_money(0.1 + 0.2) == Decimal("0.30")
    assert to_money("2.005") == Decimal("2.01")  # half up, not banker's rounding


@pytest.mark.parametrize("bad", ["abc", True, float("nan"), "1e999999"])
def test_to_money_rejects_bad_values(bad):
    with pytest.raises(VoucherError):
        to_money(bad)


def test_to_date():
    assert to_date("2026-12-30") == dt.date(2026, 12, 30)
    assert to_date(dt.datetime(2026, 1, 2, 3, 4)) == dt.date(2026, 1, 2)
    with pytest.raises(VoucherError):
        to_date("30/12/2026")


def make_voucher(**overrides):
    data = dict(
        voucher_no="PV-1",
        date="2026-12-30",
        payee="Acme Ltd",
        lines=[{"description": "Services", "amount": "1,000"}, VoucherLine("Parts", 250.5)],
    )
    data.update(overrides)
    return PaymentVoucher(**data)


def test_voucher_total_and_normalisation():
    v = make_voucher(currency="ngn")
    assert v.total == Decimal("1250.50")
    assert v.currency == "NGN"
    assert v.date == dt.date(2026, 12, 30)


@pytest.mark.parametrize(
    "overrides",
    [
        {"voucher_no": " "},
        {"payee": ""},
        {"lines": []},
        {"lines": [{"description": "x", "amount": 0}]},
        {"lines": [{"description": "x", "amount": -5}]},
        {"lines": [{"description": "", "amount": 5}]},
    ],
)
def test_voucher_validation(overrides):
    with pytest.raises(VoucherError):
        make_voucher(**overrides)


def test_from_dict_rejects_unknown_and_missing_fields():
    with pytest.raises(VoucherError, match="unknown"):
        PaymentVoucher.from_dict(
            {"voucher_no": "1", "date": "2026-01-01", "payee": "x", "lines": [], "payeee": "typo"}
        )
    with pytest.raises(VoucherError, match="missing"):
        PaymentVoucher.from_dict({"voucher_no": "1"})


def make_journal(entries=None, **overrides):
    entries = entries or [
        {"account": "Cash", "debit": 500},
        {"account": "Sales", "credit": "500.00"},
    ]
    data = dict(journal_no="JN-1", date="2026-12-31", entries=entries)
    data.update(overrides)
    return JournalNote(**data)


def test_balanced_journal():
    j = make_journal()
    assert j.total_debit == j.total_credit == Decimal("500.00")


def test_unbalanced_journal_is_rejected():
    with pytest.raises(UnbalancedJournalError):
        make_journal([{"account": "Cash", "debit": 500}, {"account": "Sales", "credit": 499.99}])


@pytest.mark.parametrize(
    "entry",
    [
        {"account": "A", "debit": 5, "credit": 5},
        {"account": "A"},
        {"account": "A", "debit": -5},
        {"account": ""},
    ],
)
def test_journal_entry_validation(entry):
    with pytest.raises(VoucherError):
        make_journal([entry, {"account": "B", "credit": 5}])


def test_journal_needs_two_entries():
    with pytest.raises(VoucherError):
        make_journal([{"account": "Cash", "debit": 5}])
