"""Known event dates and option expiry days."""
import numpy as np
import pandas as pd

from . import config

EVENTS = config.ROOT / "reference" / "events.csv"


def read_events() -> pd.DataFrame:
    return pd.read_csv(EVENTS, parse_dates=["date", "known_from", "known_until"])


def count_ahead(calendar: pd.DatetimeIndex, h: int, events: pd.DataFrame) -> pd.Series:
    """Number of event days in the next h trading days, using only dates known at t."""
    out = np.zeros(len(calendar))
    for e in events.itertuples():
        pos = calendar.searchsorted(e.date)
        if pos == len(calendar) or calendar[pos] != e.date:
            continue
        for i in range(max(0, pos - h), pos):
            t = calendar[i]
            if t >= e.known_from and (pd.isna(e.known_until) or t < e.known_until):
                out[i] += 1
    return pd.Series(out, index=calendar)


def _back_to_trading_day(day, calendar):
    return calendar[calendar.searchsorted(day, side="right") - 1]


def _weekday_for(name: str, kind: str, d: pd.Timestamp) -> int:
    """Expiry weekday (Mon = 0) in force in the week of date d."""
    if d >= pd.Timestamp("2025-09-01"):
        return 1
    if name == "banknifty":
        if kind == "monthly" and pd.Timestamp("2024-03-01") <= d < pd.Timestamp("2025-01-01"):
            return 2
        if kind == "weekly" and d >= pd.Timestamp("2023-09-04"):
            return 2
    return 3


WEEKLY = {"nifty": ("2019-02-14", "2099-12-31"), "banknifty": ("2016-06-02", "2024-11-13")}


def expiry_days(calendar: pd.DatetimeIndex, name: str) -> pd.DataFrame:
    """Expiry dates by NSE rule. kind is 'monthly' or 'weekly' (a monthly day is not also weekly)."""
    last = calendar[-1]
    rows = []
    for m in pd.period_range(calendar[0], last, freq="M"):
        wd = _weekday_for(name, "monthly", m.end_time.normalize())
        day = m.end_time.normalize()
        day -= pd.Timedelta(days=(day.dayofweek - wd) % 7)
        if day <= last:
            rows.append((_back_to_trading_day(day, calendar), "monthly"))
    monthly = {r[0] for r in rows}
    monthly_weeks = {d.to_period("W") for d in monthly}
    first, end = map(pd.Timestamp, WEEKLY[name])
    for monday in pd.date_range(first - pd.Timedelta(days=7), min(end, last), freq="W-MON"):
        wd = _weekday_for(name, "weekly", monday)
        day = monday + pd.Timedelta(days=wd)
        if not first <= day <= min(end, last):
            continue
        day = _back_to_trading_day(day, calendar)
        if day not in monthly and day.to_period("W") not in monthly_weeks:
            rows.append((day, "weekly"))
    return pd.DataFrame(rows, columns=["date", "kind"]).sort_values("date", ignore_index=True)


def event_features(calendar: pd.DatetimeIndex, name: str, kind: str, h: int) -> pd.DataFrame:
    """Share of the window made up of each type of event day."""
    n = 21 if kind == "vix" else h
    ev = read_events()
    out = {e: count_ahead(calendar, n, ev[ev["event"] == e]) / n for e in ("rbi", "budget")}
    if kind == "rv" and h <= 5:
        ex = expiry_days(calendar, name)
        # The yearly holiday list is public, so expiry days are known in advance.
        ex = ex.assign(known_from=pd.Timestamp("1900-01-01"), known_until=pd.NaT)
        out["monthly"] = count_ahead(calendar, n, ex[ex["kind"] == "monthly"]) / n
        if h == 1:
            out["weekly"] = count_ahead(calendar, n, ex[ex["kind"] == "weekly"]) / n
    return pd.DataFrame(out)
