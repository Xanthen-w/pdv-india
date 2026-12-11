"""Reader for Dhan's rolling 1-minute option files, and the Black-76 fill for strikes outside the window."""
import io
import zipfile

import numpy as np
import pandas as pd

from pdv_india import dhan, stage4_after_aug
from pdv_india.pricing import price
from pdv_india.stage4 import Market

HEADER = "datetime_ist,open,high,low,close,volume,oi,iv,strike,spot\n"


def bars(*r):
    return HEADER + "".join(f"{t},0,0,0,{c},{v},5,0,{k},0\n" for t, c, v, k in r)


def make_zip(files: dict) -> zipfile.ZipFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr("folder/" + name, text)
    return zipfile.ZipFile(buf)


def test_file_names_and_rolling_strikes():
    z = make_zip({"WEEK_ATM_CALL.csv": bars(("2026-09-01 15:29", 100, 1, 24000)),
                  "WEEK_ATM+3_PUT.csv": bars(("2026-09-01 15:29", 50, 1, 24150)),
                  "WEEK_ATM-10_CALL.csv": bars(("2026-09-01 15:29", 600, 1, 23500)),
                  "SPOT_NIFTY_1min.csv": "datetime_ist,open,high,low,close,volume\n"})
    b = dhan.option_bars(z)
    assert sorted(zip(b["strike"], b["call"])) == [(23500, True), (24000, True), (24150, False)]


def test_close_is_last_bar_by_1530_and_stale_strikes_are_missing():
    b = dhan.option_bars(make_zip({
        "WEEK_ATM_CALL.csv": bars(("2026-09-01 15:28", 101, 2, 24000), ("2026-09-01 15:29", 102, 3, 24000),
                                  ("2026-09-01 15:31", 999, 1, 24000)),          # after the close: ignored
        "WEEK_ATM+1_CALL.csv": bars(("2026-09-01 11:00", 40, 1, 24600)),        # left the window at 11:00
        "WEEK_ATM+2_CALL.csv": bars(("2026-09-01 15:29", 30, 1, 24100))}))
    d = dhan.day_closes(b).set_index("strike")
    assert d.loc[24000, "price"] == 102 and d.loc[24000, "last_time"] == "15:29" and d.loc[24000, "volume"] == 5
    assert 24600 not in d.index and 24100 in d.index


def test_weekly_expiries_tuesday_and_holiday():
    cal = pd.bdate_range("2026-10-12", "2026-10-30")
    cal = cal[cal != pd.Timestamp("2026-10-20")]          # Tuesday holiday
    e = dhan.weekly_expiries(cal, "2026-10-12", "2026-11-05")
    assert list(e) == list(pd.to_datetime(["2026-10-13", "2026-10-19", "2026-10-27", "2026-11-03"]))
    # before Sep 2025 the weekly expiry was Thursday
    cal = pd.bdate_range("2025-01-01", "2025-01-31")
    assert pd.Timestamp("2025-01-09") in dhan.weekly_expiries(cal, "2025-01-01", "2025-01-31")


def test_fill_recovers_black76_price_on_a_flat_smile():
    cal = pd.bdate_range("2026-09-01", "2026-09-08")
    e, r, vol, f = pd.Timestamp("2026-09-08"), 0.06, 0.15, 24000.0
    rows = []
    for d in cal[:-1]:
        t = (cal.searchsorted(e, "right") - cal.searchsorted(d, "right")) / 252
        for k in np.arange(23500, 24501, 50.0):
            for call in (True, False):
                rows.append((d, e, k, call, price(f, k, t, r, vol, call)))
    full = pd.DataFrame(rows, columns=["date", "expiry", "strike", "call", "price"])
    drop = (full["date"] == cal[2]) & (full["strike"] == 23500)      # the held strike leaves the window one day
    spot = pd.Series(f, index=cal)
    m = Market(full[~drop], spot, pd.Series(r, index=cal), cal, spot)
    filled = stage4_after_aug.fill_missing(full[~drop], m)
    assert len(filled) == 2 and set(filled["date"]) == {cal[2]}
    want = full[drop].set_index("call")["price"]
    got = filled.set_index("call")["price"]
    assert np.allclose(got.sort_index(), want.sort_index(), rtol=1e-6)
    assert (filled["ref_strike"] == 23550).all()
