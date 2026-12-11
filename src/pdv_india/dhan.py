"""Daily option closes from Dhan's rolling 1-minute files (the senior's pull, 1 Jul to 10 Dec 2026).

Input: data/raw/nifty_weekly_options_1min.zip. One CSV for each position relative to the at-the-money strike
(WEEK_ATM-10_CALL.csv ... WEEK_ATM+10_PUT.csv), nearest weekly expiry. Each bar carries its real strike. Bars are
stamped at the start of the minute; the last bar of the day is 15:29.

Rules (docs/stage4_after_aug_rules.md):
- price of the day = last close at or before 15:30, and only if that bar is at or after 15:25 (a strike that left
  the window earlier in the day has no price that day);
- expiry = first weekly expiry on or after the day (Tuesday, or the trading day before if that is a holiday);
- muhurat sessions are dropped.
"""
import io
import re
import zipfile

import pandas as pd

from . import config, expiry
from .stage4 import MUHURAT

FILE = config.RAW / "nifty_weekly_options_1min.zip"
NAME = re.compile(r"(?:^|/)WEEK_ATM([+-]\d+)?_(CALL|PUT)\.csv$")
CUTOFF, FRESH = "15:30", "15:25"


def option_bars(z: zipfile.ZipFile) -> pd.DataFrame:
    frames = []
    for name in z.namelist():
        if m := NAME.search(name):
            d = pd.read_csv(io.BytesIO(z.read(name)), usecols=["datetime_ist", "close", "volume", "oi", "strike"])
            d["call"] = m.group(2) == "CALL"
            frames.append(d)
    b = pd.concat(frames, ignore_index=True)
    b["datetime"] = pd.to_datetime(b.pop("datetime_ist"))
    return b.drop_duplicates(["datetime", "strike", "call"])


def day_closes(bars: pd.DataFrame) -> pd.DataFrame:
    """One row per day, strike and type: the last close at or before 15:30 if that bar is at or after 15:25."""
    b = bars[bars["datetime"].dt.strftime("%H:%M") <= CUTOFF].sort_values("datetime")
    b = b.assign(date=b["datetime"].dt.normalize())
    b = b[~b["date"].isin(MUHURAT)]
    g = b.groupby(["date", "strike", "call"])
    d = g.agg(price=("close", "last"), last=("datetime", "last"), volume=("volume", "sum"),
              open_interest=("oi", "last")).reset_index()
    d["last_time"] = d.pop("last").dt.strftime("%H:%M")
    return d[d["last_time"] >= FRESH].reset_index(drop=True)


def weekly_expiries(calendar: pd.DatetimeIndex, start, end) -> pd.DatetimeIndex:
    """NSE weekly expiry: Tuesday (Thursday before Sep 2025), moved to the trading day before if a holiday."""
    calendar = pd.DatetimeIndex(sorted(calendar))
    out = []
    for day in pd.date_range(start, end, freq="D"):
        weekday = 1 if day >= expiry.TUESDAY_FROM else 3
        if day.weekday() != weekday:
            continue
        if day > calendar[-1]:      # beyond the calendar: holidays unknown, keep the rule day
            out.append(day)
            continue
        before = calendar[calendar <= day]
        if len(before) and before[-1] > day - pd.Timedelta(days=7):
            out.append(before[-1])
    return pd.DatetimeIndex(sorted(set(out)))


def spot_closes(z: zipfile.ZipFile, folder: str) -> pd.DataFrame:
    m = pd.read_csv(io.BytesIO(z.read(folder + "SPOT_NIFTY_1min.csv")), usecols=["datetime_ist", "close"])
    m["datetime"] = pd.to_datetime(m.pop("datetime_ist"))
    m = m[m["datetime"].dt.strftime("%H:%M") <= CUTOFF].sort_values("datetime")
    m["date"] = m["datetime"].dt.normalize()
    s = m.groupby("date").agg(spot=("close", "last"), spot_time=("datetime", "last")).reset_index()
    s["spot_time"] = s["spot_time"].dt.strftime("%H:%M")
    d = pd.read_csv(io.BytesIO(z.read(folder + "SPOT_NIFTY_daily.csv")), usecols=["datetime_ist", "close"])
    d = d.rename(columns={"datetime_ist": "date"}).assign(date=lambda x: pd.to_datetime(x["date"]))
    return s.merge(d, on="date", how="left")


def build(path=FILE) -> tuple[pd.DataFrame, pd.DataFrame]:
    with zipfile.ZipFile(path) as z:
        folder = next(n for n in z.namelist() if n.endswith("SPOT_NIFTY_daily.csv")).rsplit("/", 1)[0] + "/"
        opts = day_closes(option_bars(z))
        spot = spot_closes(z, folder)
    spot = spot[spot["date"].isin(opts["date"].unique())].reset_index(drop=True)
    cal = pd.DatetimeIndex(spot["date"])
    exp = weekly_expiries(cal, cal.min(), cal.max() + pd.Timedelta(days=7))
    opts["expiry"] = exp[exp.searchsorted(opts["date"])]
    cols = ["date", "expiry", "strike", "call", "price", "last_time", "volume", "open_interest"]
    return opts[cols].sort_values(cols[:4], ignore_index=True), spot
