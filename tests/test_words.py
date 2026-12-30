import pytest

from voucherkit import amount_to_words, register_currency
from voucherkit.words import int_to_words


@pytest.mark.parametrize(
    "number, expected",
    [
        (0, "Zero"),
        (7, "Seven"),
        (13, "Thirteen"),
        (21, "Twenty-One"),
        (100, "One Hundred"),
        (105, "One Hundred and Five"),
        (1005, "One Thousand and Five"),
        (1250, "One Thousand Two Hundred and Fifty"),
        (100000, "One Hundred Thousand"),
        (1000050, "One Million and Fifty"),
        (2500000, "Two Million Five Hundred Thousand"),
        (-12, "Minus Twelve"),
    ],
)
def test_int_to_words(number, expected):
    assert int_to_words(number) == expected


def test_too_large():
    with pytest.raises(ValueError):
        int_to_words(10**15)


@pytest.mark.parametrize(
    "amount, currency, expected",
    [
        ("1250.70", "NGN", "One Thousand Two Hundred and Fifty Naira and Seventy Kobo Only"),
        (475000, "NGN", "Four Hundred and Seventy-Five Thousand Naira Only"),
        ("1", "USD", "One Dollar Only"),
        ("1.01", "USD", "One Dollar and One Cent Only"),
        ("0.50", "GBP", "Fifty Pence Only"),
        (0, "NGN", "Zero Naira Only"),
        ("19.995", "USD", "Twenty Dollars Only"),  # rounds half up to 20.00
    ],
)
def test_amount_to_words(amount, currency, expected):
    assert amount_to_words(amount, currency) == expected


def test_unknown_currency_and_register():
    with pytest.raises(ValueError):
        amount_to_words(5, "XXX")
    register_currency("XOF", "Franc", "Francs", "Centime", "Centimes")
    assert amount_to_words(5, "xof") == "Five Francs Only"


def test_custom_tuple_currency():
    assert amount_to_words("2.50", ("Rupee", "Rupees", "Paisa", "Paise")) == (
        "Two Rupees and Fifty Paise Only"
    )
