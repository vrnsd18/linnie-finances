"""Parsing of the captain-configured transaction-log file.

Ported from the `fm/finances-webapp-1` prototype's upload-and-view parser,
adapted for v1's "read a configured file from disk" model instead of
"parse an uploaded stream": both `.xlsx` and `.numbers` are now read by
filesystem path (numbers-parser always required a real path; `.xlsx` now
does too, since there's no upload stream anymore).

The source file's exact column headers/order are not guaranteed, so
columns are detected by matching header text against known synonyms
rather than by fixed position, shared by both file formats (see
`_build_parse_result`). Row-level problems (bad date, non-numeric amount,
missing merchant) are collected and reported rather than raised, so a
handful of bad rows does not blow up an otherwise-usable file.

Each valid row is also resolved to a (category, subcategory) via
`app.categorize.categorize()` at parse time, so downstream code
(`app/aggregate.py`, the ledger view) always has a category to group/filter
on without having to re-run the rules itself.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import openpyxl
from numbers_parser import Document as NumbersDocument

from .categorize import categorize

SUPPORTED_EXTENSIONS = (".xlsx", ".numbers")


class ExcelParseError(Exception):
    """Raised when the file as a whole can't be parsed at all:
    unreadable/unsupported file, empty sheet, or required columns not
    found. (Named for the original .xlsx-only version of this module;
    it now covers .numbers files too.)
    """


@dataclass
class Transaction:
    date: dt.date
    card: str
    merchant: str
    amount: float
    category: str
    subcategory: str
    row: int  # 1-indexed source row number, useful for debugging/reporting

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "card": self.card,
            "merchant": self.merchant,
            "amount": self.amount,
            "category": self.category,
            "subcategory": self.subcategory,
            "row": self.row,
        }


@dataclass
class RowError:
    row: int
    message: str


@dataclass
class ParseResult:
    transactions: list
    errors: list

    @property
    def has_transactions(self) -> bool:
        return len(self.transactions) > 0


# Header synonyms used to detect columns regardless of exact wording/order.
# Checked as an exact match first, then as a substring match, so headers
# like "Merchant Name" or "Card Used" are still recognized. Cell values in
# the real .numbers file have trailing whitespace on some headers (e.g.
# "Merchant ", "Amount ") - _normalize_header strips that before matching.
_COLUMN_SYNONYMS = {
    "date": ("date", "transaction date", "txn date", "posted", "posted date"),
    "card": ("card", "card used", "account", "payment method", "card name", "source"),
    "merchant": ("merchant", "vendor", "payee", "description", "store"),
    "amount": ("amount", "amt", "cost", "price", "total", "spend"),
}


def _normalize_header(value) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def detect_columns(header_row) -> dict:
    """Map field name -> 0-indexed column index by scanning header text.

    Raises ExcelParseError listing any required field that couldn't be
    matched to a column, including the headers that were actually found
    so the user can see what went wrong.
    """
    normalized = [_normalize_header(c) for c in header_row]
    columns: dict = {}

    for field, synonyms in _COLUMN_SYNONYMS.items():
        found_idx = None
        for idx, header in enumerate(normalized):
            if header in synonyms:
                found_idx = idx
                break
        if found_idx is None:
            for idx, header in enumerate(normalized):
                if header and any(syn in header for syn in synonyms):
                    found_idx = idx
                    break
        if found_idx is not None:
            columns[field] = found_idx

    missing = [field for field in _COLUMN_SYNONYMS if field not in columns]
    if missing:
        found_headers = ", ".join(str(c) for c in header_row if c not in (None, ""))
        raise ExcelParseError(
            "Could not find required column(s): "
            + ", ".join(missing)
            + ". Found headers: "
            + (found_headers or "(none)")
        )
    return columns


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%B %d, %Y",
    "%b %d, %Y",
    "%m-%d-%Y",
)


def _parse_date(value) -> Optional[dt.date]:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


_AMOUNT_CLEAN_RE = re.compile(r"[^0-9.\-]")


def _parse_amount(value) -> Optional[float]:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    cleaned = _AMOUNT_CLEAN_RE.sub("", text)
    if cleaned in ("", "-", "."):
        return None
    try:
        amount = float(cleaned)
    except ValueError:
        return None
    return -amount if negative else amount


def _build_parse_result(header_row, indexed_rows) -> ParseResult:
    """Shared row-detection/validation logic for both file formats.

    `header_row` is the raw header cell values; `indexed_rows` is an
    iterable of (row_number, row_values) pairs for the data rows,
    where row_number is the 1-indexed source row (for error reporting).
    """
    columns = detect_columns(header_row)

    transactions: list = []
    errors: list = []

    for row_idx, row in indexed_rows:
        if row is None or all(cell is None for cell in row):
            continue  # skip fully blank rows

        def cell(field, row=row):
            idx = columns[field]
            return row[idx] if idx < len(row) else None

        raw_date = cell("date")
        raw_card = cell("card")
        raw_merchant = cell("merchant")
        raw_amount = cell("amount")

        date = _parse_date(raw_date)
        amount = _parse_amount(raw_amount)
        merchant = str(raw_merchant).strip() if raw_merchant not in (None, "") else ""
        card = str(raw_card).strip() if raw_card not in (None, "") else "Unknown"

        problems = []
        if date is None:
            problems.append(f"unrecognized/missing date ({raw_date!r})")
        if amount is None:
            problems.append(f"unrecognized/missing amount ({raw_amount!r})")
        if not merchant:
            problems.append("missing merchant")

        if problems:
            errors.append(RowError(row=row_idx, message="; ".join(problems)))
            continue

        category, subcategory = categorize(merchant)
        transactions.append(
            Transaction(
                date=date,
                card=card,
                merchant=merchant,
                amount=amount,
                category=category,
                subcategory=subcategory,
                row=row_idx,
            )
        )

    return ParseResult(transactions=transactions, errors=errors)


def parse_xlsx(path) -> ParseResult:
    """Parse an `.xlsx` file at `path` into transactions.

    Raises ExcelParseError for problems with the file/sheet as a whole
    (unreadable file, empty sheet, missing required columns).
    """
    try:
        workbook = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    except Exception as exc:  # e.g. zipfile.BadZipFile for a non-.xlsx file
        raise ExcelParseError(f"Could not read file as an .xlsx workbook: {exc}") from exc

    try:
        sheet = workbook.worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        try:
            header_row = next(rows)
        except StopIteration:
            raise ExcelParseError("The file is empty (no header row found).")

        return _build_parse_result(header_row, enumerate(rows, start=2))
    finally:
        workbook.close()


def parse_numbers(path) -> ParseResult:
    """Parse an Apple Numbers (`.numbers`) document at `path` into
    transactions.

    Raises ExcelParseError for problems with the document/table as a
    whole (unreadable/invalid file, no sheets or tables, empty table,
    missing required columns), mirroring `parse_xlsx`.
    """
    try:
        document = NumbersDocument(str(path))
    except Exception as exc:  # e.g. numbers_parser.exceptions.FileFormatError
        raise ExcelParseError(f"Could not read file as a .numbers document: {exc}") from exc

    sheets = document.sheets
    if not sheets or not sheets[0].tables:
        raise ExcelParseError("The file has no sheets/tables to read.")

    table = sheets[0].tables[0]
    rows_iter = enumerate(table.rows(values_only=True), start=1)

    header_row = None
    for _, row in rows_iter:
        if row is not None and any(cell is not None for cell in row):
            header_row = row
            break

    if header_row is None:
        raise ExcelParseError("The file is empty (no header row found).")

    return _build_parse_result(header_row, rows_iter)


def parse_workbook(path, filename: Optional[str] = None) -> ParseResult:
    """Parse a transaction-log file at `path` into transactions, picking
    the parser by file extension.

    `filename` defaults to `path` itself and only matters for the
    extension-detection message; both formats are read directly from
    `path` on disk.

    Raises ExcelParseError for an unsupported extension, in addition to
    the whole-file problems raised by the format-specific parsers.
    """
    ext = Path(str(filename or path)).suffix.lower()
    if ext == ".xlsx":
        return parse_xlsx(path)
    if ext == ".numbers":
        return parse_numbers(path)
    raise ExcelParseError(
        f"Unsupported file type '{ext or filename or path}'. "
        f"Please choose a {' or '.join(SUPPORTED_EXTENSIONS)} file."
    )
