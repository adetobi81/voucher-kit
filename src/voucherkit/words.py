"""Convert money amounts to words, e.g. for the "amount in words" line on a voucher."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Tuple, Union

_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
_SCALES = ["", "Thousand", "Million", "Billion", "Trillion"]

# (major singular, major plural, minor singular, minor plural)
CurrencyNames = Tuple[str, str, str, str]

CURRENCIES: Dict[str, CurrencyNames] = {
    "NGN": ("Naira", "Naira", "Kobo", "Kobo"),
    "USD": ("Dollar", "Dollars", "Cent", "Cents"),
    "GBP": ("Pound", "Pounds", "Penny", "Pence"),
    "EUR": ("Euro", "Euros", "Cent", "Cents"),
    "GHS": ("Cedi", "Cedis", "Pesewa", "Pesewas"),
    "KES": ("Shilling", "Shillings", "Cent", "Cents"),
    "ZAR": ("Rand", "Rand", "Cent", "Cents"),
}


def register_currency(
    code: str, major_singular: str, major_plural: str, minor_singular: str, minor_plural: str
) -> None:
    """Add (or replace) a currency so it can be used in :func:`amount_to_words`."""
    CURRENCIES[code.upper()] = (major_singular, major_plural, minor_singular, minor_plural)


def _below_thousand(n: int) -> str:
    """Words for 1..999, using British 'and' after hundreds."""
    parts = []
    hundreds, rest = divmod(n, 100)
    if hundreds:
        parts.append(f"{_ONES[hundreds]} Hundred")
    if rest:
        if hundreds:
            parts.append("and")
        if rest < 20:
            parts.append(_ONES[rest])
        else:
            tens, ones = divmod(rest, 10)
            parts.append(_TENS[tens] + (f"-{_ONES[ones]}" if ones else ""))
    return " ".join(parts)


def int_to_words(n: int) -> str:
    """Words for a whole number, e.g. ``1005`` -> ``One Thousand and Five``."""
    if n == 0:
        return "Zero"
    if n < 0:
        return "Minus " + int_to_words(-n)
    if n >= 10**15:
        raise ValueError("number too large (maximum is below one quadrillion)")

    groups = []
    while n:
        n, group = divmod(n, 1000)
        groups.append(group)

    parts = []
    for idx in range(len(groups) - 1, -1, -1):
        group = groups[idx]
        if not group:
            continue
        text = _below_thousand(group)
        if idx:
            text += " " + _SCALES[idx]
        parts.append(text)

    # British style: "One Thousand and Five", "One Million and Fifty"
    if len(groups) > 1 and 0 < groups[0] < 100:
        parts.insert(len(parts) - 1, "and")
    return " ".join(parts)


def amount_to_words(
    amount: Union[Decimal, int, float, str], currency: Union[str, CurrencyNames] = "NGN"
) -> str:
    """Spell out a money amount.

    >>> amount_to_words("1250.70", "NGN")
    'One Thousand Two Hundred and Fifty Naira and Seventy Kobo Only'

    ``currency`` is a code registered in :data:`CURRENCIES` or a tuple of
    ``(major_singular, major_plural, minor_singular, minor_plural)``.
    """
    if isinstance(currency, str):
        try:
            names = CURRENCIES[currency.upper()]
        except KeyError:
            raise ValueError(
                f"unknown currency {currency!r}; use register_currency() or pass a tuple of names"
            ) from None
    else:
        names = currency
    major_s, major_p, minor_s, minor_p = names

    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    negative = value < 0
    value = abs(value)
    whole = int(value)
    minor = int((value - whole) * 100)

    pieces = []
    if whole or not minor:
        pieces.append(f"{int_to_words(whole)} {major_s if whole == 1 else major_p}")
    if minor:
        pieces.append(f"{int_to_words(minor)} {minor_s if minor == 1 else minor_p}")
    text = " and ".join(pieces) + " Only"
    return "Minus " + text if negative else text
