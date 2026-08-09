"""Generate representative sample transaction-log files (.xlsx and .numbers).

Ported from the `fm/finances-webapp-1` prototype's fixture builder, with a
wider merchant list so the generated data actually exercises every
category/subcategory in `app/categorize.py`'s default rule set (including
at least one merchant that intentionally falls into "Uncategorized").

The row-generation and builder functions here are used both by the
automated test suite (imported directly) and by this script's CLI entry
point, which writes real demo files to disk you can point the app at
(via the setup screen, or `LINNIE_FINANCES_CONFIG_DIR` + a config.json
for local testing) to see the dashboard populated with realistic data.

Usage:
    python scripts/generate_sample_data.py [output_dir]

With no argument, writes to sample_data/sample_transactions.{xlsx,numbers}.
"""

from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

import openpyxl
from numbers_parser import Document as NumbersDocument

# Deliberately spans every category/subcategory in app/categorize.py's
# default rule set, plus "Gadget Shack" - a made-up merchant that matches
# no rule, so generated fixtures always include a real "Uncategorized"
# row for testing/demoing that fallback.
MERCHANTS = [
    "Whole Foods Market",
    "Trader Joe's",
    "Blue Bottle Coffee",
    "Starbucks",
    "Chipotle",
    "DoorDash",
    "Shell",
    "Uber",
    "Amazon",
    "Target",
    "Netflix",
    "Spotify",
    "AMC Theatres",
    "Equinox",
    "CVS Pharmacy",
    "Kaiser Permanente",
    "PG&E",
    "Comcast Xfinity",
    "Delta Air Lines",
    "Gadget Shack",
]

CARDS = ["Chase Sapphire", "Amex Gold", "Debit Card"]

HEADERS = ["Date", "Card", "Merchant", "Amount"]

# Fixture rows mixing valid data with common malformed cases (bad date,
# non-numeric amount, missing merchant), shared by both file formats and
# used to test that parsing degrades gracefully instead of crashing.
MALFORMED_ROWS = [
    (dt.date(2024, 1, 5), "Chase Sapphire", "Whole Foods Market", 54.12),  # valid
    ("not-a-date", "Amex Gold", "Amazon", 32.5),  # bad date
    (dt.date(2024, 1, 7), "Debit Card", "Starbucks", "N/A"),  # bad amount
    (dt.date(2024, 1, 8), "Chase Sapphire", "", 12.0),  # missing merchant
    (dt.date(2024, 1, 9), "Debit Card", "Target", 45.67),  # valid
]


def random_transaction_rows(seed: int = 42, weeks: int = 9) -> list:
    """Plausible, randomized (date, card, merchant, amount) rows spanning
    `weeks` weeks up to today.
    """
    rng = random.Random(seed)
    rows = []
    today = dt.date.today()
    start = today - dt.timedelta(days=7 * weeks)
    day = start
    while day <= today:
        for _ in range(rng.randint(0, 3)):
            merchant = rng.choice(MERCHANTS)
            card = rng.choice(CARDS)
            amount = round(rng.uniform(4, 180), 2)
            rows.append((day, card, merchant, amount))
        day += dt.timedelta(days=1)
    return rows


def build_workbook(seed: int = 42, weeks: int = 9) -> openpyxl.Workbook:
    """Build an .xlsx workbook of randomized transactions, using
    realistic (but not fixed-position) column headers.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.append(HEADERS)
    for row in random_transaction_rows(seed, weeks):
        ws.append(list(row))
    return wb


def build_malformed_workbook() -> openpyxl.Workbook:
    """Build a small .xlsx workbook mixing valid and malformed rows."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.append(HEADERS)
    for row in MALFORMED_ROWS:
        ws.append(list(row))
    return wb


def _numbers_datetime(value):
    """numbers-parser only accepts datetime (not plain date) values."""
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return dt.datetime.combine(value, dt.time())
    return value


def _build_numbers_document(rows: list) -> NumbersDocument:
    doc = NumbersDocument(
        num_header_rows=1,
        num_header_cols=0,
        num_rows=len(rows) + 1,
        num_cols=len(HEADERS),
    )
    table = doc.sheets[0].tables[0]
    table.name = "Transactions"
    for col, header in enumerate(HEADERS):
        table.write(0, col, header)
    for row_idx, row in enumerate(rows, start=1):
        for col, value in enumerate(row):
            table.write(row_idx, col, _numbers_datetime(value))
    return doc


def build_numbers_document(seed: int = 42, weeks: int = 9) -> NumbersDocument:
    """Build a .numbers document of randomized transactions - same data
    shape and column headers as `build_workbook`.
    """
    return _build_numbers_document(random_transaction_rows(seed, weeks))


def build_malformed_numbers_document() -> NumbersDocument:
    """Build a small .numbers document mixing valid and malformed rows -
    same data as `build_malformed_workbook`.
    """
    return _build_numbers_document(MALFORMED_ROWS)


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample_data")
    out_dir.mkdir(parents=True, exist_ok=True)

    xlsx_path = out_dir / "sample_transactions.xlsx"
    build_workbook().save(xlsx_path)
    print(f"Wrote sample transaction log to {xlsx_path}")

    numbers_path = out_dir / "sample_transactions.numbers"
    build_numbers_document().save(numbers_path)
    print(f"Wrote sample transaction log to {numbers_path}")


if __name__ == "__main__":
    main()
