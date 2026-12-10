"""Reader for the tick files (folder 3)."""
import numpy as np
import pandas as pd

from pdv_india import tick

HEADER = "Ticker,Date,Time,LTP,BuyPrice,BuyQty,SellPrice,SellQty,LTQ,OpenInterest\n"


def rows(*r):
    return (HEADER + "".join(f"X,22/01/2025,{t},{ltp},{b},75,{a},75,{q},{oi}\n" for t, ltp, b, a, q, oi in r)).encode()


def test_close_and_quote_at_1530():
    v = tick.day_values(rows(("15:29:58", 100, 99, 101, 75, 10),
                             ("15:30:00", 102, 101, 103, 0, 11),      # quote update, no trade
                             ("15:30:30", 103, 0, 104, 0, 11),        # bid of zero: unusable quote
                             ("15:31:10", 150, 149, 151, 75, 12)))    # after the close: ignored
    assert v["price"] == 103 and v["last_time"] == "15:29:58" and v["volume"] == 75
    assert (v["bid"], v["ask"], v["quote_time"]) == (101, 103, "15:30:00")


def test_crossed_quote_is_unusable():
    v = tick.day_values(rows(("10:00:00", 50, 52, 51, 75, 1)))
    assert np.isnan(v["bid"]) and np.isnan(v["ask"])


def test_monthly_expiries_from_names():
    listing = {"22012025": {"files": [["NIFTY23JAN2523000CE.NFO.csv"], ["NIFTY30JAN2523000PE.NFO.csv"],
                                      ["NIFTY06FEB2523000CE.NFO.csv"], ["NIFTY27FEB2523000CE.NFO.csv"],
                                      ["NIFTY-I.NFO.csv"]]}}
    assert list(tick.monthly_expiries(listing, pd.bdate_range("2025-01-01", "2025-03-31"))) == list(pd.to_datetime(["2025-01-30", "2025-02-27"]))
