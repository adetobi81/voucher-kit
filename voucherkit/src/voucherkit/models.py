"""Plain data models with validation for vouchers and journal notes."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Iterable, List, Mapping, Optional, Sequence, Union

_TWO_PLACES = Decimal("0.01")
_ZERO = Decimal("0.00")

Money = Union[Decimal, int, float, str]
DateLike = Union[_dt.date, _dt.datetime, str]


class VoucherError(ValueError):
    """Raised when voucher or journal data is invalid."""


class UnbalancedJournalError(VoucherError):
    """Raised when a journal note's debits and credits do not match."""


def to_money(value: Money, name: str = "amount") -> Decimal:
    """Parse a value (``1250``, ``"1,250.50"``, ``12.5``) into a 2-place ``Decimal``."""
    if isinstance(value, bool):
        raise VoucherError(f"{name}: {value!r} is not a valid amount")
    if isinstance(value, str):
        value = value.replace(",", "").strip()
        if value == "":
            return _ZERO
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise VoucherError(f"{name}: {value!r} is not a valid amount") from None
    if not number.is_finite():
        raise VoucherError(f"{name}: {value!r} is not a valid amount")
    try:
        return number.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
    except InvalidOperation:  # absurdly large exponents
        raise VoucherError(f"{name}: {value!r} is not a valid amount") from None


def to_date(value: DateLike, name: str = "date") -> _dt.date:
    """Accept a ``date``, ``datetime`` or ISO string (``2026-12-30``)."""
    if isinstance(value, _dt.datetime):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    if isinstance(value, str):
        try:
            return _dt.date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise VoucherError(f"{name}: {value!r} is not a valid date (use YYYY-MM-DD)")


def _require_text(value: Any, name: str) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        raise VoucherError(f"{name} is required")
    return text


def _check_keys(data: Mapping[str, Any], allowed: Iterable[str], what: str) -> None:
    unknown = sorted(set(data) - set(allowed))
    if unknown:
        raise VoucherError(f"{what}: unknown field(s) {', '.join(unknown)}")


# --------------------------------------------------------------------------- vouchers


@dataclass
class VoucherLine:
    """One line of a payment voucher: what is being paid for, and how much."""

    description: str
    amount: Money
    account: str = ""

    def __post_init__(self) -> None:
        self.description = _require_text(self.description, "line description")
        self.account = (self.account or "").strip()
        self.amount = to_money(self.amount, "line amount")
        if self.amount <= 0:
            raise VoucherError(f"line {self.description!r}: amount must be greater than zero")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "VoucherLine":
        _check_keys(data, ("description", "amount", "account"), "voucher line")
        return cls(
            description=data.get("description", ""),
            amount=data.get("amount", ""),
            account=data.get("account", ""),
        )


@dataclass
class PaymentVoucher:
    """A payment voucher: who is paid, how much, and who authorised it."""

    voucher_no: str
    date: DateLike
    payee: str
    lines: Sequence[Union[VoucherLine, Mapping[str, Any]]]
    organisation: str = ""
    currency: str = "NGN"
    payment_method: str = ""
    reference: str = ""
    narration: str = ""
    prepared_by: str = ""
    checked_by: str = ""
    approved_by: str = ""

    def __post_init__(self) -> None:
        self.voucher_no = _require_text(self.voucher_no, "voucher_no")
        self.payee = _require_text(self.payee, "payee")
        self.date = to_date(self.date)
        self.currency = (self.currency or "NGN").strip().upper()
        self.lines = [
            line if isinstance(line, VoucherLine) else VoucherLine.from_dict(line)
            for line in self.lines
        ]
        if not self.lines:
            raise VoucherError(f"voucher {self.voucher_no}: at least one line is required")

    @property
    def total(self) -> Decimal:
        return sum((line.amount for line in self.lines), _ZERO)  # type: ignore[misc]

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PaymentVoucher":
        allowed = (
            "voucher_no", "date", "payee", "lines", "organisation", "currency",
            "payment_method", "reference", "narration", "prepared_by", "checked_by",
            "approved_by",
        )
        _check_keys(data, allowed, "payment voucher")
        missing = [k for k in ("voucher_no", "date", "payee", "lines") if k not in data]
        if missing:
            raise VoucherError(f"payment voucher: missing field(s) {', '.join(missing)}")
        return cls(**{k: data[k] for k in data})


# ------------------------------------------------------------------------- journal notes


@dataclass
class JournalEntry:
    """One debit or credit line of a journal note."""

    account: str
    debit: Money = 0
    credit: Money = 0
    description: str = ""

    def __post_init__(self) -> None:
        self.account = _require_text(self.account, "journal entry account")
        self.description = (self.description or "").strip()
        self.debit = to_money(self.debit, "debit")
        self.credit = to_money(self.credit, "credit")
        if self.debit < 0 or self.credit < 0:
            raise VoucherError(f"entry {self.account!r}: debit and credit cannot be negative")
        if self.debit > 0 and self.credit > 0:
            raise VoucherError(f"entry {self.account!r}: use either debit or credit, not both")
        if self.debit == 0 and self.credit == 0:
            raise VoucherError(f"entry {self.account!r}: needs a debit or a credit amount")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "JournalEntry":
        _check_keys(data, ("account", "debit", "credit", "description"), "journal entry")
        return cls(
            account=data.get("account", ""),
            debit=data.get("debit", 0),
            credit=data.get("credit", 0),
            description=data.get("description", ""),
        )


@dataclass
class JournalNote:
    """A balanced journal note (total debits must equal total credits)."""

    journal_no: str
    date: DateLike
    entries: Sequence[Union[JournalEntry, Mapping[str, Any]]]
    organisation: str = ""
    currency: str = "NGN"
    narration: str = ""
    prepared_by: str = ""
    approved_by: str = ""

    def __post_init__(self) -> None:
        self.journal_no = _require_text(self.journal_no, "journal_no")
        self.date = to_date(self.date)
        self.currency = (self.currency or "NGN").strip().upper()
        self.entries = [
            e if isinstance(e, JournalEntry) else JournalEntry.from_dict(e) for e in self.entries
        ]
        if len(self.entries) < 2:
            raise VoucherError(f"journal {self.journal_no}: at least two entries are required")
        if self.total_debit != self.total_credit:
            raise UnbalancedJournalError(
                f"journal {self.journal_no}: debits {self.total_debit} "
                f"do not equal credits {self.total_credit}"
            )

    @property
    def total_debit(self) -> Decimal:
        return sum((e.debit for e in self.entries), _ZERO)  # type: ignore[union-attr,misc]

    @property
    def total_credit(self) -> Decimal:
        return sum((e.credit for e in self.entries), _ZERO)  # type: ignore[union-attr,misc]

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "JournalNote":
        allowed = (
            "journal_no", "date", "entries", "organisation", "currency", "narration",
            "prepared_by", "approved_by",
        )
        _check_keys(data, allowed, "journal note")
        missing = [k for k in ("journal_no", "date", "entries") if k not in data]
        if missing:
            raise VoucherError(f"journal note: missing field(s) {', '.join(missing)}")
        return cls(**{k: data[k] for k in data})


def as_list(items: Optional[Any]) -> List[Any]:
    """Wrap a single object in a list; pass lists through."""
    if items is None:
        return []
    return list(items) if isinstance(items, (list, tuple)) else [items]
