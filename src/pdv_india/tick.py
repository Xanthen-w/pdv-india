"""Daily closes and closing quotes from the tick files pulled from the senior's folder 3 (2025 to 2 Jul 2026).

Input: data/raw/3_FnO_Tick_subset (made once by scripts/fetch_tick_subset.py). Each contract file has one row per
tick: last traded price (LTP), best bid (BuyPrice) and best ask (SellPrice), traded quantity (LTQ), open interest.

To match the 1-minute data (whose 15:30 bar was identical to the DuckDB close), the day's values are taken from
the last tick at or before 15:30:59:
- price: the LTP; last_time: the time of the last tick with a trade; volume: traded quantity up to then;
- bid, ask: the last tick with both above zero and bid below ask; quote_time: its time.
NIFTY-I is the near-month future: its expiry is the first monthly expiry on or after the day.
"""
import io
import json
import re
import zipfile

import numpy as np
import pandas as pd

from . import config, expiry

FOLDER = config.RAW / "3_FnO_Tick_subset"
CUTOFF = "15:30:59"
OPT = re.compile(r"^NIFTY(\d{2}[A-Z]{3}\d{2})(\d+)(CE|PE)\.NFO\.csv$")


def day_values(raw: bytes) -> dict:
    df = pd.read_csv(io.BytesIO(raw), usecols=["Time", "LTP", "BuyPrice", "SellPrice", "LTQ", "OpenInterest"],
                     dtype={"Time": str})
    df = df[df["Time"] <= CUTOFF]
    if df.empty:
        return {}
    trades = df[df["LTQ"] > 0]
    q = df[(df["BuyPrice"] > 0) & (df["SellPrice"] > df["BuyPrice"])]
    return {"price": float(df["LTP"].iloc[-1]),
            "last_time": trades["Time"].iloc[-1] if len(trades) else None,
            "volume": float(df["LTQ"].sum()), "open_interest": float(df["OpenInterest"].iloc[-1]),
            "bid": float(q["BuyPrice"].iloc[-1]) if len(q) else np.nan,
            "ask": float(q["SellPrice"].iloc[-1]) if len(q) else np.nan,
            "quote_time": q["Time"].iloc[-1] if len(q) else None}


def monthly_expiries(listing: dict, calendar) -> pd.DatetimeIndex:
    """Monthly expiries by NSE's rule (expiry.py), from every file name in the tick folder."""
    exp = pd.Series([m.group(1) for v in listing.values() for x in v["files"] if (m := OPT.match(x[0]))])
    counts = exp.value_counts()
    counts.index = pd.to_datetime(counts.index, format="%d%b%y")
    return expiry.monthly_expiries(counts, calendar)


def build(folder=FOLDER) -> tuple[pd.DataFrame, pd.DataFrame]:
    daily = pd.read_parquet(config.PROCESSED / "daily.parquet")
    cal = daily.loc[daily["index_name"] == "nifty", "date"]
    monthly = monthly_expiries(json.loads((folder / "listing.json").read_text()), cal)
    opts, futs = [], []
    for path in sorted(folder.glob("GFDLNFO_TICK_*.zip")):
        date = pd.to_datetime(re.search(r"(\d{8})\.zip$", path.name).group(1), format="%d%m%Y")
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                v = day_values(z.read(name))
                if not v:
                    continue
                if name == "NIFTY-I.NFO.csv":
                    futs.append({"date": date, "expiry": monthly[monthly.searchsorted(date)], **v})
                elif m := OPT.match(name):
                    opts.append({"date": date, "expiry": pd.to_datetime(m.group(1), format="%d%b%y"),
                                 "strike": float(m.group(2)), "call": m.group(3) == "CE", **v})
    o = pd.DataFrame(opts).sort_values(["date", "expiry", "strike", "call"], ignore_index=True)
    f = pd.DataFrame(futs).sort_values("date", ignore_index=True)
    return o, f
