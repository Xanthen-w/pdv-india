"""Realized variance: how much an index really moved each day.

Total variance for a day = squared overnight move + variance while open.
All values here are for one day. Multiply by 252 for a yearly figure.

While open, we have two ways to measure it:
- 5-minute: add up squared 5-minute returns (best, from 2015).
- range: Garman-Klass, from the day's open, high, low and close.
"""
import numpy as np
import pandas as pd

from . import config

MINUTE_FILES = {"nifty": "NIFTY 50_minute.csv", "banknifty": "NIFTY BANK_minute.csv"}
OPEN_MINUTE = 9 * 60 + 15
LAST_MINUTE = 15 * 60 + 29
MIN_BARS = 320


def read_minute(name: str) -> pd.DataFrame:
    path = config.RAW / "kaggle_index_minute_2015_2026" / MINUTE_FILES[name]
    df = pd.read_csv(path)
    df.columns = [c.lower() for c in df.columns]
    df["ts"] = pd.to_datetime(df["date"], format="%Y-%m-%d %H:%M:%S")
    return df[["ts", "open", "close"]].sort_values("ts").drop_duplicates("ts")


def day_five_minute(minutes: np.ndarray, opens: np.ndarray, closes: np.ndarray) -> float:
    """Sum of squared 5-minute returns for one normal day.

    The first price is the 9:15 open. Then we take the last price at or before
    the end of each 5-minute block, so a missing minute uses the latest known price.
    """
    ends = np.arange(OPEN_MINUTE + 4, LAST_MINUTE + 1, 5)
    pos = np.searchsorted(minutes, ends, side="right") - 1
    path = np.concatenate([[opens[0]], closes[pos]])
    r = path[1:] / path[:-1] - 1
    return float((r**2).sum())


def five_minute_table(bars: pd.DataFrame) -> pd.DataFrame:
    """One row per normal full day: 5-minute variance, first and last price."""
    bars = bars.assign(day=bars["ts"].dt.normalize(), minute=bars["ts"].dt.hour * 60 + bars["ts"].dt.minute)
    rows = []
    for day, g in bars.groupby("day"):
        m = g["minute"].to_numpy()
        inside = (m >= OPEN_MINUTE) & (m <= LAST_MINUTE)
        if m[0] != OPEN_MINUTE or m[-1] != LAST_MINUTE or inside.sum() < MIN_BARS:
            continue
        o, c = g["open"].to_numpy(), g["close"].to_numpy()
        rows.append((day, day_five_minute(m, o, c), o[0], c[-1]))
    return pd.DataFrame(rows, columns=["date", "rv5", "first_price", "last_price"]).set_index("date")


def garman_klass(df: pd.DataFrame) -> pd.Series:
    hl, co = np.log(df["high"] / df["low"]), np.log(df["close"] / df["open"])
    return 0.5 * hl**2 - (2 * np.log(2) - 1) * co**2


def parkinson(df: pd.DataFrame) -> pd.Series:
    return np.log(df["high"] / df["low"]) ** 2 / (4 * np.log(2))


def realized_table(daily: pd.DataFrame, five: pd.DataFrame) -> pd.DataFrame:
    """Combine both measures. `daily` is one index, indexed by date, in date order."""
    out = daily[["open", "high", "low", "close"]].join(five)
    out["gk"], out["park"] = garman_klass(out), parkinson(out)
    out["r2"] = out["close"].pct_change(fill_method=None) ** 2
    # Overnight move: for 5-minute days start from the last traded minute where
    # we have it, because NSE's official close is an average of the last 30 minutes.
    prev_close = out["close"].shift(1)
    out["overnight_range"] = (out["open"] / prev_close - 1) ** 2
    prev_last = out["last_price"].shift(1).fillna(prev_close)
    out["overnight_5m"] = (out["first_price"] / prev_last - 1) ** 2
    out["var_5m"] = out["rv5"] + out["overnight_5m"]
    out["var_range"] = out["gk"] + out["overnight_range"]
    # Main series: 5-minute where it exists, otherwise range.
    out["var_total"] = out["var_5m"].fillna(out["var_range"])
    out["var_day_only"] = out["rv5"].fillna(out["gk"])
    out["rv_source"] = np.where(out["var_5m"].notna(), "5m", np.where(out["var_range"].notna(), "range", "none"))
    return out


def future_variance(var: pd.Series, h: int) -> pd.DataFrame:
    """Average daily variance over the next h days (t+1 to t+h), times 252.

    `target_end` is the day the target becomes known. Training at day T may only
    use rows with target_end <= T.
    """
    ahead = sum(var.shift(-k) for k in range(1, h + 1)) / h * 252
    end = pd.Series(var.index, index=var.index).shift(-h)
    return pd.DataFrame({"target_var": ahead, "target_end": end})


def build_realized(daily: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for name in MINUTE_FILES:
        one = daily[daily["index_name"] == name].set_index("date").sort_index()
        table = realized_table(one, five_minute_table(read_minute(name)))
        frames.append(table.reset_index().assign(index_name=name))
    out = pd.concat(frames, ignore_index=True)
    out["in_main_sample"] = out["date"] <= config.MAIN_SAMPLE_END
    return out
