"""Command-line interface: ``voucherkit voucher|journal|words``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .excel import write_journal_notes, write_payment_vouchers
from .models import JournalNote, PaymentVoucher, VoucherError, as_list, to_money
from .words import amount_to_words


def _load(path: str) -> list:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise VoucherError(f"input file not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise VoucherError(f"{path} is not valid JSON: {exc}") from None
    items = as_list(data)
    if not items or not all(isinstance(i, dict) for i in items):
        raise VoucherError(f"{path}: expected a JSON object or a list of objects")
    return items


def _output(args: argparse.Namespace) -> Path:
    return Path(args.output) if args.output else Path(args.input).with_suffix(".xlsx")


def _cmd_voucher(args: argparse.Namespace) -> int:
    vouchers = [PaymentVoucher.from_dict(d) for d in _load(args.input)]
    out = write_payment_vouchers(vouchers, _output(args), min_rows=args.min_rows)
    print(f"wrote {len(vouchers)} voucher(s) to {out}")
    return 0


def _cmd_journal(args: argparse.Namespace) -> int:
    notes = [JournalNote.from_dict(d) for d in _load(args.input)]
    out = write_journal_notes(notes, _output(args), min_rows=args.min_rows)
    print(f"wrote {len(notes)} journal note(s) to {out}")
    return 0


def _cmd_words(args: argparse.Namespace) -> int:
    print(amount_to_words(to_money(args.amount), args.currency))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voucherkit",
        description="Generate print-ready payment vouchers and journal notes as Excel files.",
    )
    parser.add_argument("--version", action="version", version=f"voucherkit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    for name, func, default_rows, help_text in (
        ("voucher", _cmd_voucher, 8, "create payment vouchers from a JSON file"),
        ("journal", _cmd_journal, 6, "create journal notes from a JSON file"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("input", help="JSON file: one object, or a list (one sheet each)")
        p.add_argument("-o", "--output", help="output .xlsx (default: input name with .xlsx)")
        p.add_argument("--min-rows", type=int, default=default_rows,
                       help=f"minimum table rows, so the form has blank lines (default {default_rows})")
        p.set_defaults(func=func)

    p = sub.add_parser("words", help="spell out an amount, e.g. voucherkit words 1250.50")
    p.add_argument("amount")
    p.add_argument("-c", "--currency", default="NGN", help="currency code (default NGN)")
    p.set_defaults(func=_cmd_words)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (VoucherError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
