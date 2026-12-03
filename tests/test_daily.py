import numpy as np
import pandas as pd
import pytest

from pdv_india import config
from pdv_india.daily import OHLC, build_daily, clean, combine, read_raw


def frame(rows, dates):
    return pd.DataFrame(rows, columns=OHLC, index=pd.to_datetime(dates))


def test_reads_both_date_styles(tmp_path):
    nse = tmp_path / "nse.csv"
    nse.write_text("﻿Date ,Open ,High ,Low ,Close \n03-FEB-2026,1,3,1,2\n02-FEB-2026,1,2,1,1.5\n", encoding="utf-8")
    kaggle = tmp_path / "k.csv"
    kaggle.write_text("date,open,high,low,close\n2026-02-03 09:15:00,1,3,1,2\n")
    # 3 February, not 2 March: day and month must not be swapped.
    assert list(read_raw(nse).index) == [pd.Timestamp("2026-02-02"), pd.Timestamp("2026-02-03")]
    assert read_raw(kaggle).index[0] == pd.Timestamp("2026-02-03")


def test_clean_drops_zero_prices_and_blanks_flat_rows():
    df = frame([[0, 0, 0, 23.0], [5, 5, 5, 5], [1, 3, 1, 2]], ["2021-02-12", "2021-02-15", "2021-02-16"])
    out = clean(df, flat_is_close_only=True)
    assert list(out.index) == list(pd.to_datetime(["2021-02-15", "2021-02-16"]))
    assert np.isnan(out["high"].iloc[0]) and out["close"].iloc[0] == 5
    assert out["high"].iloc[1] == 3


def test_first_source_wins_and_gaps_are_filled():
    a = frame([[1, 1, 1, 1.0]], ["2020-01-01"])
    b = frame([[9, 9, 9, 9.0], [2, 2, 2, 2.0]], ["2020-01-01", "2020-01-02"])
    out = combine([("a", a), ("b", b)])
    assert list(out["close"]) == [1.0, 2.0]
    assert list(out["source"]) == ["a", "b"]


needs_raw = pytest.mark.skipif(not (config.RAW / "nifty_daily" / "nifty_2026.csv").exists(), reason="raw data not here")


@pytest.fixture(scope="module")
def daily():
    return build_daily()


@needs_raw
def test_no_repeated_days_and_prices_positive(daily):
    assert not daily.duplicated(["index_name", "date"]).any()
    assert (daily["close"] > 0).all()


@needs_raw
def test_every_index_has_every_trading_day(daily):
    by = {k: set(g["date"]) for k, g in daily.groupby("index_name")}
    start = {"banknifty": pd.Timestamp("2000-01-03"), "vix": config.VIX_START}
    for name, first in start.items():
        assert {d for d in by["nifty"] if d >= first} == by[name]


@needs_raw
def test_known_fixes(daily):
    close = daily.set_index(["index_name", "date"])["close"]
    assert close["vix", pd.Timestamp("2021-02-12")] == pytest.approx(22.04)
    assert close["vix", pd.Timestamp("2021-03-30")] == pytest.approx(20.49)


@needs_raw
def test_extra_nse_file_agrees(daily):
    extra = read_raw(config.RAW / "nifty_daily" / "nifty_2025dec_2026dec.csv")
    ours = daily[daily["index_name"] == "nifty"].set_index("date").loc[extra.index, OHLC]
    assert (ours / extra - 1).abs().to_numpy().max() < 1e-4


@needs_raw
def test_high_is_highest_and_low_is_lowest(daily):
    d = daily.dropna(subset=OHLC)
    bad = (d["high"] < d[OHLC].max(axis=1) - 1e-6) | (d["low"] > d[OHLC].min(axis=1) + 1e-6)
    known = (d["index_name"] == "vix") & (d["date"] == pd.Timestamp("2013-08-22"))
    assert not (bad & ~known).any()
