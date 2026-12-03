"""Build one clean daily price table from the raw NSE and Kaggle files.

For each index and day we take the first source that has a usable row:
1. NSE downloads (official), 2. the older Kaggle set, 3. the newer Kaggle set.
NSE showed the older Kaggle set to be right in 2015 where the two disagreed.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

OHLC = ["open", "high", "low", "close"]

OLD = "kaggle_daily_2000_2024"
NEW = "kaggle_index_minute_2015_2026"
SOURCES = {
    "nifty": [
        ("nse", ["nifty_daily/nifty_2015.csv", "nifty_daily/nifty_2026.csv"]),
        ("kaggle_old", [f"{OLD}/NIFTY 50.csv"]),
        ("kaggle_new", [f"{NEW}/NIFTY 50_day.csv"]),
    ],
    "banknifty": [
        ("nse", ["banknifty_daily/banknifty_2015.csv", "banknifty_daily/banknifty_2026.csv"]),
        ("kaggle_old", [f"{OLD}/NIFTY BANK.csv"]),
        ("kaggle_new", [f"{NEW}/NIFTY BANK_day.csv"]),
    ],
    "vix": [
        ("nse", [f"indiavix_daily/vix_{y}.csv" for y in (2015, 2021, 2026)]),
        ("kaggle_old", [f"{OLD}/INDIAVIX.csv"]),
        ("kaggle_new", [f"{NEW}/INDIA VIX_day.csv"]),
    ],
}


def read_raw(path: Path) -> pd.DataFrame:
    """Read one raw file into a date-indexed open/high/low/close table."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = [c.strip().lower() for c in df.columns]
    text = df["date"].astype(str).str.strip()
    if text.str.match(r"^\d{2}-[A-Za-z]{3}-\d{4}$").all():
        dates = pd.to_datetime(text, format="%d-%b-%Y")
    else:  # year-first text, sometimes with a time of day after it
        dates = pd.to_datetime(text.str[:10], format="%Y-%m-%d")
    out = df[OHLC].apply(pd.to_numeric, errors="coerce")
    out.index = pd.DatetimeIndex(dates, name="date")
    return out.sort_index()


def clean(df: pd.DataFrame, flat_is_close_only: bool) -> pd.DataFrame:
    """Drop unusable rows and blank out open/high/low where they are not real."""
    df = df[df["close"].notna()]
    df = df[~(df[OHLC] <= 0).any(axis=1)].copy()
    if flat_is_close_only:
        flat = (df["open"] == df["high"]) & (df["high"] == df["low"]) & (df["low"] == df["close"])
        df.loc[flat, ["open", "high", "low"]] = np.nan
    return df[~df.index.duplicated(keep="first")]


def combine(parts: list[tuple[str, pd.DataFrame]]) -> pd.DataFrame:
    """Stack sources in priority order and keep the first row for each day."""
    tagged = [df.assign(source=name) for name, df in parts]
    out = pd.concat(tagged)
    return out[~out.index.duplicated(keep="first")].sort_index()


def build_index(name: str, raw: Path = config.RAW) -> pd.DataFrame:
    parts = []
    for source, files in SOURCES[name]:
        df = pd.concat([read_raw(raw / f) for f in files])
        parts.append((source, clean(df, flat_is_close_only=name != "vix")))
    return combine(parts)


def build_daily(raw: Path = config.RAW) -> pd.DataFrame:
    """One long table. Nifty's dates are the trading calendar."""
    tables = {name: build_index(name, raw) for name in SOURCES}
    calendar = tables["nifty"].index
    frames = []
    for name, df in tables.items():
        df = df[df.index.isin(calendar)]
        frames.append(df.assign(index_name=name).reset_index())
    out = pd.concat(frames, ignore_index=True)
    out["in_main_sample"] = out["date"] <= config.MAIN_SAMPLE_END
    return out[["index_name", "date", *OHLC, "source", "in_main_sample"]]
