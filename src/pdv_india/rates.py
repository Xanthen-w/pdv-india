"""Risk-free rate for option pricing: RBI 91-day Treasury Bill auctions.

The yield of an auction is used only from the next trading day, because the
result is published in the afternoon of the auction day.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

TBILL = config.RAW / "Auctions of 91-Day Government of India Treasury Bills.xlsx"
DAYS = 91  # life of the bill in days; RBI quotes the yield on actual/365


def read_tbill(path: Path = TBILL) -> pd.DataFrame:
    """One row per auction that issued bills: auction_date, issue_date, cutoff_price, implicit_yield (percent)."""
    raw = pd.read_excel(path, header=None)
    is_row = raw[1].map(lambda v: isinstance(v, (pd.Timestamp, np.datetime64)) or hasattr(v, "year"))
    raw = raw[is_row]
    out = pd.DataFrame({
        "auction_date": pd.to_datetime(raw[1]).dt.normalize(),
        "issue_date": pd.to_datetime(raw[2]).dt.normalize(),
        "cutoff_price": pd.to_numeric(raw[12], errors="coerce"),
        "implicit_yield": pd.to_numeric(raw[13], errors="coerce"),
    })
    # Auctions where nothing was issued show "-" or 0.
    out = out[out["implicit_yield"] > 0]
    if out["auction_date"].duplicated().any():
        raise ValueError("two auctions on the same day")
    return out.sort_values("auction_date").reset_index(drop=True)


def to_continuous(yield_pct, days: int = DAYS):
    """Simple yield (actual/365, percent) to a continuously compounded rate (decimal)."""
    y = np.asarray(yield_pct, dtype=float) / 100
    return 365 / days * np.log1p(y * days / 365)


def rate_series(dates, auctions: pd.DataFrame) -> pd.DataFrame:
    """For each date, the latest auction strictly before it."""
    left = pd.DataFrame({"date": pd.to_datetime(pd.Series(dates)).sort_values().values})
    out = pd.merge_asof(
        left, auctions[["auction_date", "implicit_yield"]],
        left_on="date", right_on="auction_date", allow_exact_matches=False,
    )
    out = out.rename(columns={"implicit_yield": "tbill_yield"})
    out["r"] = to_continuous(out["tbill_yield"])
    out["days_since_auction"] = (out["date"] - out["auction_date"]).dt.days
    return out


def build_rates(calendar) -> pd.DataFrame:
    return rate_series(calendar, read_tbill())
