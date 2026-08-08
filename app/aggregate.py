"""Aggregation of parsed transactions into weekly/monthly/yearly spending
summaries.

Ported from the `fm/finances-webapp-1` prototype's `_Period`/`group_by_period`
core (kept close to as-is per the migration guidance in
`data/finances-tech-research/report.md` section 8) and extended for v1:

- a `by_category` breakdown alongside the existing `by_merchant`/`by_card`
  (section 5 of that report), plus an `uncategorized_count` so gaps in
  `app/categorize.py`'s rule table are visible rather than silently
  absorbed;
- a `year` period type, alongside the existing `week`/`month`;
- `get_dashboard()`, a new calendar-anchored summary for a single period
  (current spend, delta vs. the immediately-prior period, recent
  transactions, category breakdown) used by the Dashboard screen -
  distinct from `group_by_period()`, which lists *every* period actually
  present in the data (used for potential future trend views) and never
  needs to reason about "the period before this one" for a period with no
  transactions in it at all.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Optional

PERIOD_TYPES = ("week", "month", "year")


@dataclass
class _Period:
    key: str
    label: str
    start: dt.date
    end: dt.date
    total: float = 0.0
    count: int = 0
    by_merchant: dict = field(default_factory=dict)
    by_card: dict = field(default_factory=dict)
    by_category: dict = field(default_factory=dict)
    uncategorized_count: int = 0

    def add(self, txn) -> None:
        self.total += txn.amount
        self.count += 1
        self.by_merchant[txn.merchant] = self.by_merchant.get(txn.merchant, 0.0) + txn.amount
        self.by_card[txn.card] = self.by_card.get(txn.card, 0.0) + txn.amount
        self.by_category[txn.category] = self.by_category.get(txn.category, 0.0) + txn.amount
        if txn.category == "Uncategorized":
            self.uncategorized_count += 1

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "total": round(self.total, 2),
            "count": self.count,
            "by_merchant": _sorted_breakdown(self.by_merchant),
            "by_card": _sorted_breakdown(self.by_card),
            "by_category": _sorted_breakdown(self.by_category),
            "uncategorized_count": self.uncategorized_count,
        }


def _sorted_breakdown(totals: dict) -> list:
    return [
        {"name": name, "total": round(amount, 2)}
        for name, amount in sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    ]


def _week_key(d: dt.date) -> str:
    iso_year, iso_week, _ = d.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def _week_bounds(d: dt.date):
    start = d - dt.timedelta(days=d.weekday())  # Monday
    end = start + dt.timedelta(days=6)  # Sunday
    return start, end


def _month_key(d: dt.date) -> str:
    return f"{d.year}-{d.month:02d}"


def _month_bounds(d: dt.date):
    start = d.replace(day=1)
    if d.month == 12:
        next_month = d.replace(year=d.year + 1, month=1, day=1)
    else:
        next_month = d.replace(month=d.month + 1, day=1)
    end = next_month - dt.timedelta(days=1)
    return start, end


def _year_key(d: dt.date) -> str:
    return f"{d.year}"


def _year_bounds(d: dt.date):
    return dt.date(d.year, 1, 1), dt.date(d.year, 12, 31)


def period_bounds(period_type: str, on_date: dt.date):
    """Return (key, label, start, end) for the period of `period_type`
    that contains `on_date` - independent of whether any transaction
    actually falls in it, so callers can reason about empty periods
    (e.g. "this week so far, $0 spent").
    """
    if period_type == "week":
        start, end = _week_bounds(on_date)
        return _week_key(on_date), f"Week of {start.strftime('%b %d, %Y')}", start, end
    if period_type == "month":
        start, end = _month_bounds(on_date)
        return _month_key(on_date), start.strftime("%B %Y"), start, end
    if period_type == "year":
        start, end = _year_bounds(on_date)
        return _year_key(on_date), start.strftime("%Y"), start, end
    raise ValueError(f"Unknown period_type: {period_type!r}")


def shift_period(period_type: str, start: dt.date, delta: int) -> dt.date:
    """Return a date guaranteed to fall inside the period `delta` periods
    away from the one starting at `start` (negative = earlier, positive =
    later). Only needs to land *inside* the target period -
    `period_bounds()` recomputes the exact boundaries from there.
    """
    if period_type == "week":
        return start + dt.timedelta(days=7 * delta)
    if period_type == "month":
        month_index = (start.year * 12 + (start.month - 1)) + delta
        year, month = divmod(month_index, 12)
        return dt.date(year, month + 1, 1)
    if period_type == "year":
        return dt.date(start.year + delta, 1, 1)
    raise ValueError(f"Unknown period_type: {period_type!r}")


def group_by_period(transactions, period_type: str) -> list:
    """Group transactions into period summaries, sorted chronologically,
    containing only periods actually present in the data (a possibly
    partial date range - never assumes a full week/month/year of data
    exists).
    """
    if period_type not in PERIOD_TYPES:
        raise ValueError(f"Unknown period_type: {period_type!r}")

    periods: dict = {}
    for txn in transactions:
        key, label, start, end = period_bounds(period_type, txn.date)
        if key not in periods:
            periods[key] = _Period(key=key, label=label, start=start, end=end)
        periods[key].add(txn)

    return [p.to_dict() for p in sorted(periods.values(), key=lambda p: p.start)]


def get_dashboard(transactions, period_type: str, reference_date: Optional[dt.date] = None) -> dict:
    """Build the Dashboard screen's summary for the single calendar period
    of `period_type` that contains `reference_date` (defaults to today):
    total/count/by_merchant/by_card/by_category for that period, the
    delta vs. the immediately-prior period (even if that prior period has
    zero transactions), pointers to navigate to the adjacent periods, and
    a short recent-transactions list scoped to the period.
    """
    if period_type not in PERIOD_TYPES:
        raise ValueError(f"Unknown period_type: {period_type!r}")
    if reference_date is None:
        reference_date = dt.date.today()

    key, label, start, end = period_bounds(period_type, reference_date)
    current = _Period(key=key, label=label, start=start, end=end)
    in_period = []
    for txn in transactions:
        if start <= txn.date <= end:
            current.add(txn)
            in_period.append(txn)

    prior_ref = shift_period(period_type, start, -1)
    prior_key, prior_label, prior_start, prior_end = period_bounds(period_type, prior_ref)
    prior_total = sum(t.amount for t in transactions if prior_start <= t.date <= prior_end)

    delta = round(current.total - prior_total, 2)
    delta_pct = round((delta / prior_total) * 100, 1) if prior_total else None

    next_ref = shift_period(period_type, start, 1)
    next_key, next_label, next_start, next_end = period_bounds(period_type, next_ref)

    recent = sorted(in_period, key=lambda t: (t.date, t.row), reverse=True)[:8]

    result = current.to_dict()
    result.update(
        {
            "period_type": period_type,
            "prior_total": round(prior_total, 2),
            "delta": delta,
            "delta_pct": delta_pct,
            "prev_period": {"key": prior_key, "label": prior_label, "date": prior_start.isoformat()},
            "next_period": {"key": next_key, "label": next_label, "date": next_start.isoformat()},
            "recent_transactions": [t.to_dict() for t in recent],
        }
    )
    return result
