"""Nifty monthly expiry dates by NSE's rule (docs/stage4_monthly_rules.md).

The last Thursday of the month until Aug 2025 and the last Tuesday from Sep 2025, moved to the previous trading
day when that day is a holiday. The date found must be one of the expiries in the data; contracts with other
labels late in a month (long-dated contracts listed under older rules) are not monthly contracts.
"""
import pandas as pd

TUESDAY_FROM = pd.Timestamp("2025-09-01")


def rule_date(month: pd.Period, calendar: pd.DatetimeIndex) -> pd.Timestamp:
    weekday = 1 if month.start_time >= TUESDAY_FROM else 3   # Tuesday or Thursday
    days = pd.date_range(month.start_time, month.end_time.normalize(), freq="D")
    last = days[days.weekday == weekday][-1]
    return calendar[calendar <= last][-1]


def monthly_expiries(counts: pd.Series, calendar) -> pd.DatetimeIndex:
    """For each month with data, the monthly expiry label.

    counts: number of rows (or files) per expiry label in the data. The rule date and the weekday it may have
    moved from (a holiday) are both candidate labels; the one with more data is the contract (for example the
    Jun 2023 contract traded as 29 Jun for its whole life and expired on 28 Jun because the 29th was a holiday).
    """
    calendar = pd.DatetimeIndex(sorted(calendar))
    counts = counts.groupby(pd.to_datetime(counts.index)).sum()
    out = []
    for month in sorted({e.to_period("M") for e in counts.index}):
        if month.start_time > calendar[-1]:
            continue
        weekday = 1 if month.start_time >= TUESDAY_FROM else 3
        days = pd.date_range(month.start_time, month.end_time.normalize(), freq="D")
        label_day = days[days.weekday == weekday][-1]
        target = rule_date(month, calendar)
        hits = counts.reindex([target, label_day]).dropna()
        if len(hits):
            out.append(hits.idxmax())
    return pd.DatetimeIndex(out)
