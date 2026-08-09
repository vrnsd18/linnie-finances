"""Tests for .numbers (Apple Numbers) support, mirroring the .xlsx
coverage in test_excel_parser.py. numbers-parser needs a real filesystem
path to read from, so these tests write to pytest's tmp_path fixture.
"""

import datetime as dt

import pytest
from numbers_parser import Document as NumbersDocument

from app.excel_parser import ExcelParseError, parse_numbers, parse_workbook
from scripts.generate_sample_data import (
    HEADERS,
    build_malformed_numbers_document,
    build_numbers_document,
)


def _save(doc: NumbersDocument, tmp_path, name: str = "sample.numbers"):
    path = tmp_path / name
    doc.save(path)
    return path


def test_parses_representative_sample_with_no_row_errors(tmp_path):
    doc = build_numbers_document(seed=1, weeks=6)
    path = _save(doc, tmp_path)

    result = parse_numbers(path)

    assert result.has_transactions
    assert result.errors == []
    for txn in result.transactions:
        assert isinstance(txn.date, dt.date)
        assert txn.amount > 0
        assert txn.merchant
        assert txn.card
        assert txn.category
        assert txn.subcategory


def test_flags_malformed_rows_without_crashing(tmp_path):
    doc = build_malformed_numbers_document()
    path = _save(doc, tmp_path, "malformed.numbers")

    result = parse_numbers(path)

    # same fixture data as the .xlsx malformed test: 2 valid rows, 3
    # malformed rows (bad date, bad amount, missing merchant).
    assert len(result.transactions) == 2
    assert len(result.errors) == 3

    messages = " ".join(e.message for e in result.errors)
    assert "date" in messages
    assert "amount" in messages
    assert "merchant" in messages

    merchants = {t.merchant for t in result.transactions}
    assert merchants == {"Whole Foods Market", "Target"}


def test_detects_columns_regardless_of_header_wording_and_order(tmp_path):
    doc = NumbersDocument(num_header_rows=1, num_header_cols=0, num_rows=2, num_cols=4)
    table = doc.sheets[0].tables[0]
    for col, header in enumerate(["Merchant Name", "Txn Date", "Total", "Payment Method"]):
        table.write(0, col, header)
    table.write(1, 0, "Costco")
    table.write(1, 1, dt.datetime(2024, 2, 1))
    table.write(1, 2, 120.5)
    table.write(1, 3, "Visa")
    path = _save(doc, tmp_path, "custom_headers.numbers")

    result = parse_numbers(path)

    assert len(result.transactions) == 1
    txn = result.transactions[0]
    assert txn.merchant == "Costco"
    assert txn.card == "Visa"
    assert txn.amount == 120.5
    assert txn.date == dt.date(2024, 2, 1)


def test_missing_required_column_raises_clear_error(tmp_path):
    doc = NumbersDocument(num_header_rows=1, num_header_cols=0, num_rows=1, num_cols=3)
    table = doc.sheets[0].tables[0]
    for col, header in enumerate(["Date", "Merchant", "Amount"]):  # no card column
        table.write(0, col, header)
    path = _save(doc, tmp_path, "missing_column.numbers")

    with pytest.raises(ExcelParseError, match="card"):
        parse_numbers(path)


def test_not_a_numbers_file_raises_clear_error(tmp_path):
    path = tmp_path / "not_really.numbers"
    path.write_bytes(b"this is definitely not a numbers document")

    with pytest.raises(ExcelParseError):
        parse_numbers(path)


def test_parse_workbook_dispatches_to_numbers_by_extension(tmp_path):
    doc = build_numbers_document(seed=4, weeks=2)
    path = _save(doc, tmp_path, "dispatch.numbers")

    result = parse_workbook(str(path))

    assert result.has_transactions


def test_sample_numbers_and_xlsx_builders_share_the_same_headers():
    # Guards against the two formats drifting apart in the shared fixtures.
    assert HEADERS == ["Date", "Card", "Merchant", "Amount"]
