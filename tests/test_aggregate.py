import datetime as dt

import pytest

from app.aggregate import get_dashboard, group_by_period, period_bounds, shift_period
from app.excel_parser import Transaction


def _txn(date, card, merchant, amount, category="Discretionary", subcategory="Shopping", row=2) -> Transaction:
    return Transaction(
        date=date,
        card=card,
        merchant=merchant,
        amount=amount,
        category=category,
        subcategory=subcategory,
        row=row,
    )


def test_monthly_totals_and_breakdowns():
    transactions = [
        _txn(dt.date(2024, 1, 5), "Visa", "Whole Foods", 50.0, "Living Expenses", "Groceries"),
        _txn(dt.date(2024, 1, 20), "Visa", "Whole Foods", 25.0, "Living Expenses", "Groceries"),
        _txn(dt.date(2024, 1, 22), "Amex", "Amazon", 100.0, "Discretionary", "Shopping"),
        _txn(dt.date(2024, 2, 3), "Visa", "Target", 40.0, "Discretionary", "Shopping"),
    ]

    monthly = group_by_period(transactions, "month")

    assert [p["key"] for p in monthly] == ["2024-01", "2024-02"]

    jan = monthly[0]
    assert jan["count"] == 3
    assert jan["total"] == 175.0
    assert jan["by_merchant"][0] == {"name": "Amazon", "total": 100.0}
    assert {"name": "Whole Foods", "total": 75.0} in jan["by_merchant"]
    assert {"name": "Visa", "total": 75.0} in jan["by_card"]
    assert {"name": "Amex", "total": 100.0} in jan["by_card"]
    assert {"name": "Living Expenses", "total": 75.0} in jan["by_category"]
    assert {"name": "Discretionary", "total": 100.0} in jan["by_category"]
    assert jan["uncategorized_count"] == 0

    feb = monthly[1]
    assert feb["count"] == 1
    assert feb["total"] == 40.0


def test_weekly_totals_only_include_weeks_present_in_data():
    transactions = [
        _txn(dt.date(2024, 1, 1), "Visa", "Coffee Shop", 5.0),  # Mon, ISO week 1
        _txn(dt.date(2024, 1, 2), "Visa", "Coffee Shop", 6.0),  # same week
        _txn(dt.date(2024, 1, 15), "Amex", "Gas Station", 40.0),  # a later week
    ]

    weekly = group_by_period(transactions, "week")

    # only weeks that actually appear in the data, not every week in between
    assert len(weekly) == 2
    first, second = weekly
    assert first["count"] == 2
    assert first["total"] == 11.0
    assert second["count"] == 1
    assert second["total"] == 40.0
    assert dt.date.fromisoformat(first["start"]).weekday() == 0  # Monday


def test_yearly_totals():
    transactions = [
        _txn(dt.date(2023, 12, 30), "Visa", "A", 10.0),
        _txn(dt.date(2024, 1, 2), "Visa", "B", 20.0),
        _txn(dt.date(2024, 6, 1), "Visa", "C", 5.0),
    ]

    yearly = group_by_period(transactions, "year")

    assert [p["key"] for p in yearly] == ["2023", "2024"]
    assert yearly[0]["total"] == 10.0
    assert yearly[1]["total"] == 25.0


def test_breakdown_totals_sum_to_period_total():
    transactions = [
        _txn(dt.date(2024, 3, 1), "Visa", "A", 10.0, "Dining Out", "Coffee"),
        _txn(dt.date(2024, 3, 2), "Amex", "B", 20.0, "Discretionary", "Shopping"),
        _txn(dt.date(2024, 3, 3), "Visa", "A", 5.0, "Dining Out", "Coffee"),
    ]

    month = group_by_period(transactions, "month")[0]

    assert sum(m["total"] for m in month["by_merchant"]) == month["total"]
    assert sum(c["total"] for c in month["by_card"]) == month["total"]
    assert sum(c["total"] for c in month["by_category"]) == month["total"]


def test_uncategorized_transactions_are_counted():
    transactions = [
        _txn(dt.date(2024, 3, 1), "Visa", "A", 10.0, "Uncategorized", "Uncategorized"),
        _txn(dt.date(2024, 3, 2), "Visa", "B", 20.0, "Dining Out", "Coffee"),
    ]

    month = group_by_period(transactions, "month")[0]
    assert month["uncategorized_count"] == 1


def test_partial_data_range_does_not_assume_full_period():
    # Only two days of data - the app must not assume a full week/month exists.
    transactions = [
        _txn(dt.date(2024, 6, 10), "Visa", "Cafe", 12.0),
        _txn(dt.date(2024, 6, 11), "Visa", "Cafe", 8.0),
    ]

    weekly = group_by_period(transactions, "week")
    monthly = group_by_period(transactions, "month")

    assert len(weekly) == 1
    assert len(monthly) == 1
    assert weekly[0]["count"] == 2
    assert monthly[0]["count"] == 2


def test_invalid_period_type_raises():
    with pytest.raises(ValueError):
        group_by_period([], "decade")


class TestPeriodBoundsAndShift:
    def test_week_bounds_are_monday_to_sunday(self):
        key, label, start, end = period_bounds("week", dt.date(2024, 3, 14))  # a Thursday
        assert start.weekday() == 0
        assert end.weekday() == 6
        assert start <= dt.date(2024, 3, 14) <= end

    def test_month_bounds_are_first_to_last_day(self):
        key, label, start, end = period_bounds("month", dt.date(2024, 2, 15))
        assert start == dt.date(2024, 2, 1)
        assert end == dt.date(2024, 2, 29)  # 2024 is a leap year

    def test_year_bounds(self):
        key, label, start, end = period_bounds("year", dt.date(2024, 7, 1))
        assert (start, end) == (dt.date(2024, 1, 1), dt.date(2024, 12, 31))

    def test_shift_week_by_one(self):
        assert shift_period("week", dt.date(2024, 3, 11), -1) == dt.date(2024, 3, 4)
        assert shift_period("week", dt.date(2024, 3, 11), 1) == dt.date(2024, 3, 18)

    def test_shift_month_across_year_boundary(self):
        assert shift_period("month", dt.date(2024, 1, 1), -1) == dt.date(2023, 12, 1)
        assert shift_period("month", dt.date(2023, 12, 1), 1) == dt.date(2024, 1, 1)

    def test_shift_year(self):
        assert shift_period("year", dt.date(2024, 1, 1), -1) == dt.date(2023, 1, 1)


class TestGetDashboard:
    def test_current_period_totals_and_delta_vs_prior(self):
        transactions = [
            _txn(dt.date(2024, 2, 1), "Visa", "A", 100.0),  # prior month
            _txn(dt.date(2024, 3, 5), "Visa", "B", 30.0),  # current month
            _txn(dt.date(2024, 3, 6), "Visa", "C", 20.0),  # current month
        ]

        summary = get_dashboard(transactions, "month", dt.date(2024, 3, 15))

        assert summary["total"] == 50.0
        assert summary["prior_total"] == 100.0
        assert summary["delta"] == -50.0
        assert summary["delta_pct"] == -50.0
        assert summary["count"] == 2

    def test_prior_period_with_zero_transactions_gives_null_delta_pct(self):
        transactions = [_txn(dt.date(2024, 3, 5), "Visa", "B", 30.0)]

        summary = get_dashboard(transactions, "month", dt.date(2024, 3, 15))

        assert summary["prior_total"] == 0.0
        assert summary["delta"] == 30.0
        assert summary["delta_pct"] is None

    def test_empty_period_still_returns_a_valid_zeroed_summary(self):
        summary = get_dashboard([], "week", dt.date(2024, 3, 15))

        assert summary["total"] == 0.0
        assert summary["count"] == 0
        assert summary["by_category"] == []
        assert summary["recent_transactions"] == []

    def test_recent_transactions_are_scoped_to_the_period_and_sorted_desc(self):
        transactions = [
            _txn(dt.date(2024, 3, 1), "Visa", "First", 5.0, row=2),
            _txn(dt.date(2024, 3, 10), "Visa", "Last", 15.0, row=3),
            _txn(dt.date(2024, 2, 20), "Visa", "OutOfPeriod", 999.0, row=4),
        ]

        summary = get_dashboard(transactions, "month", dt.date(2024, 3, 15))

        merchants = [t["merchant"] for t in summary["recent_transactions"]]
        assert merchants == ["Last", "First"]

    def test_prev_and_next_period_pointers_are_navigable(self):
        summary = get_dashboard([], "month", dt.date(2024, 3, 15))
        assert summary["prev_period"]["date"] == "2024-02-01"
        assert summary["next_period"]["date"] == "2024-04-01"

    def test_invalid_period_type_raises(self):
        with pytest.raises(ValueError):
            get_dashboard([], "fortnight", dt.date(2024, 3, 15))
