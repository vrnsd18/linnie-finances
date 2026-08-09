import datetime as dt

import openpyxl
import pytest

from app.excel_parser import ExcelParseError, parse_workbook, parse_xlsx
from scripts.generate_sample_data import build_malformed_workbook, build_workbook


def _save(wb, tmp_path, name="sample.xlsx"):
    path = tmp_path / name
    wb.save(path)
    return path


def test_parses_representative_sample_with_no_row_errors(tmp_path):
    wb = build_workbook(seed=1, weeks=6)
    path = _save(wb, tmp_path)

    result = parse_xlsx(path)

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
    wb = build_malformed_workbook()
    path = _save(wb, tmp_path, "malformed.xlsx")

    result = parse_xlsx(path)

    # fixture has 2 valid rows and 3 malformed rows (bad date, bad
    # amount, missing merchant) - parsing should surface all of them as
    # row errors instead of raising or silently dropping data.
    assert len(result.transactions) == 2
    assert len(result.errors) == 3

    messages = " ".join(e.message for e in result.errors)
    assert "date" in messages
    assert "amount" in messages
    assert "merchant" in messages

    merchants = {t.merchant for t in result.transactions}
    assert merchants == {"Whole Foods Market", "Target"}


def test_detects_columns_regardless_of_header_wording_and_order(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Merchant Name", "Txn Date", "Total", "Payment Method"])
    ws.append(["Costco", dt.date(2024, 2, 1), 120.5, "Visa"])
    path = _save(wb, tmp_path, "custom_headers.xlsx")

    result = parse_xlsx(path)

    assert len(result.transactions) == 1
    txn = result.transactions[0]
    assert txn.merchant == "Costco"
    assert txn.card == "Visa"
    assert txn.amount == 120.5
    assert txn.date == dt.date(2024, 2, 1)


def test_parses_string_dates_and_currency_formatted_amounts(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Date", "Card", "Merchant", "Amount"])
    ws.append(["03/14/2024", "Visa", "Corner Store", "$1,234.56"])
    ws.append(["03/15/2024", "Visa", "Refund Shop", "(20.00)"])  # parenthesized = negative
    path = _save(wb, tmp_path, "formatted.xlsx")

    result = parse_xlsx(path)

    assert len(result.transactions) == 2
    assert result.transactions[0].amount == 1234.56
    assert result.transactions[1].amount == -20.0


def test_missing_required_column_raises_clear_error(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Date", "Merchant", "Amount"])  # no card column
    path = _save(wb, tmp_path, "missing_column.xlsx")

    with pytest.raises(ExcelParseError, match="card"):
        parse_xlsx(path)


def test_empty_file_raises_clear_error(tmp_path):
    wb = openpyxl.Workbook()  # no rows at all
    path = _save(wb, tmp_path, "empty.xlsx")
    with pytest.raises(ExcelParseError):
        parse_xlsx(path)


def test_not_an_xlsx_file_raises_clear_error(tmp_path):
    path = tmp_path / "not_really.xlsx"
    path.write_bytes(b"this is definitely not an excel file")
    with pytest.raises(ExcelParseError):
        parse_xlsx(path)


def test_blank_rows_are_skipped_without_error(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Date", "Card", "Merchant", "Amount"])
    ws.append([dt.date(2024, 1, 1), "Visa", "Coffee Shop", 5.5])
    ws.append([None, None, None, None])
    ws.append([dt.date(2024, 1, 2), "Visa", "Coffee Shop", 6.0])
    path = _save(wb, tmp_path, "blanks.xlsx")

    result = parse_xlsx(path)

    assert len(result.transactions) == 2
    assert result.errors == []


def test_each_transaction_carries_a_resolved_category(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Date", "Card", "Merchant", "Amount"])
    ws.append([dt.date(2024, 1, 1), "Visa", "Starbucks", 5.5])
    ws.append([dt.date(2024, 1, 2), "Visa", "Some Totally Unknown Shop", 6.0])
    path = _save(wb, tmp_path, "categorized.xlsx")

    result = parse_xlsx(path)

    starbucks, unknown = result.transactions
    assert starbucks.category == "Dining Out"
    assert starbucks.subcategory == "Coffee"
    assert unknown.category == "Uncategorized"
    assert unknown.subcategory == "Uncategorized"


class TestParseWorkbookDispatch:
    """Tests for the `parse_workbook` extension-based dispatcher, which
    picks between the .xlsx and .numbers parsers.
    """

    def test_dispatches_xlsx_by_extension(self, tmp_path):
        wb = build_workbook(seed=2, weeks=2)
        path = _save(wb, tmp_path, "transactions.xlsx")
        result = parse_workbook(path)
        assert result.has_transactions

    def test_dispatch_is_case_insensitive_on_extension(self, tmp_path):
        wb = build_workbook(seed=3, weeks=2)
        path = _save(wb, tmp_path, "Transactions.XLSX")
        result = parse_workbook(path)
        assert result.has_transactions

    def test_unsupported_extension_raises_clear_error(self, tmp_path):
        path = tmp_path / "transactions.csv"
        path.write_bytes(b"whatever")
        with pytest.raises(ExcelParseError, match="Unsupported file type"):
            parse_workbook(path)
