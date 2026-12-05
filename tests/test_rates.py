import numpy as np
import pandas as pd
import pytest

from pdv_india.rates import read_tbill, rate_series, to_continuous


def fake_rbi_file(path):
    """Same layout as RBI's sheet: blank first column, header rows, year labels, '-' for no issue."""
    blank = [np.nan] * 17

    def row(auction, issue, price, yld):
        r = list(blank)
        r[1], r[2], r[12], r[13] = pd.Timestamp(auction), pd.Timestamp(issue), price, yld
        return r

    title = list(blank); title[1] = "Auctions of 91-Day Government of India Treasury Bills"
    head = list(blank); head[1], head[12], head[13] = "Date of Auction", "Cut-off Price (₹)", "Implicit Yield"
    numbers = list(blank); numbers[1:17] = list(range(1, 17))
    year = list(blank); year[1] = "2026-27"
    none = list(blank); none[1], none[2], none[12], none[13] = pd.Timestamp("2026-10-21"), pd.Timestamp("2026-10-22"), "-", "-"
    zero = row("2026-03-25", "2026-03-27", 0.0, 0.0)
    note = list(blank); note[1] = "Note : actual/365. Source : Reserve Bank of India."
    rows = [blank, title, head, numbers, year,
            row("2026-12-02", "2026-12-03", 98.5, 6.1081), none,
            row("2026-10-14", "2026-10-15", 98.592, 5.7281), zero,
            row("2026-03-18", "2026-03-20", 98.6891, 5.3278), blank, note]
    pd.DataFrame(rows).to_excel(path, header=False, index=False)


def test_reads_rbi_layout(tmp_path):
    f = tmp_path / "tbill.xlsx"
    fake_rbi_file(f)
    t = read_tbill(f)
    assert list(t["auction_date"]) == [pd.Timestamp(d) for d in ["2026-03-18", "2026-10-14", "2026-12-02"]]
    assert t["implicit_yield"].tolist() == [5.3278, 5.7281, 6.1081]


def test_yield_used_only_from_next_day():
    auctions = pd.DataFrame({"auction_date": pd.to_datetime(["2026-01-07", "2026-01-14"]),
                             "implicit_yield": [5.0, 6.0]})
    s = rate_series(pd.to_datetime(["2026-01-07", "2026-01-08", "2026-01-14", "2026-01-15"]), auctions)
    assert np.isnan(s["tbill_yield"].iloc[0])          # nothing known before the first auction
    assert s["tbill_yield"].tolist()[1:] == [5.0, 5.0, 6.0]  # auction day itself still uses the old yield


def test_continuous_rate():
    # A bill bought at 98.5 pays 100 after 91 days.
    price = 98.5
    simple = (100 / price - 1) * 365 / 91 * 100
    r = to_continuous(simple)
    assert np.exp(r * 91 / 365) == pytest.approx(100 / price, rel=1e-12)
    assert r < simple / 100  # continuous compounding needs a slightly lower rate
