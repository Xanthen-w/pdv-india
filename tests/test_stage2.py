import numpy as np
import pandas as pd

from pdv_india import metrics
from pdv_india.events import count_ahead, expiry_days
from pdv_india.stage2 import wald_break

CAL = pd.bdate_range("2015-01-01", "2026-07-31")


def ev(**k):
    return pd.DataFrame([{"date": pd.Timestamp(k["d"]), "known_from": pd.Timestamp(k.get("f", "2000-01-01")), "known_until": pd.Timestamp(k["u"]) if "u" in k else pd.NaT}])


def test_count_only_looks_ahead_not_at_today():
    c = count_ahead(CAL, 1, ev(d="2020-02-05"))
    assert c["2020-02-04"] == 1 and c["2020-02-05"] == 0 and c["2020-02-03"] == 0


def test_event_is_ignored_before_it_was_announced():
    c = count_ahead(CAL, 5, ev(d="2020-02-07", f="2020-02-05"))
    assert c["2020-02-04"] == 0 and c["2020-02-05"] == 1


def test_cancelled_event_stops_counting():
    c = count_ahead(CAL, 5, ev(d="2020-04-03", u="2020-03-31"))
    assert c["2020-03-30"] == 1 and c["2020-03-31"] == 0


def test_nifty_expiry_weekdays():
    e = expiry_days(CAL, "nifty")
    m = e.loc[e["kind"] == "monthly", "date"]
    assert (m[m < "2025-09-01"].dt.dayofweek == 3).all() and (m[m >= "2025-09-01"].dt.dayofweek == 1).all()
    assert (e[(e["kind"] == "weekly")]["date"] >= "2019-02-14").all()
    assert pd.Timestamp("2025-09-02") in set(e["date"])


def test_banknifty_expiry_weekdays():
    e = expiry_days(CAL, "banknifty")
    m = set(e.loc[e["kind"] == "monthly", "date"])
    assert pd.Timestamp("2024-02-29") in m      # last Thursday
    assert pd.Timestamp("2024-03-27") in m      # last Wednesday
    assert pd.Timestamp("2025-01-30") in m      # last Thursday again
    w = e.loc[e["kind"] == "weekly", "date"]
    assert w.max() == pd.Timestamp("2024-11-13") and pd.Timestamp("2023-09-06") in set(w)
    assert (w[(w >= "2023-09-04")].dt.dayofweek == 2).all()


def test_expiry_holiday_moves_back():
    cal = CAL.drop(pd.Timestamp("2022-01-27"))
    e = expiry_days(cal, "nifty")
    assert pd.Timestamp("2022-01-26") in set(e.loc[e["kind"] == "monthly", "date"])


def test_clark_west_finds_a_real_gain_only():
    rng = np.random.default_rng(20261220)
    x, e = rng.normal(size=3000), rng.normal(size=3000)
    y = 0.3 * x + e
    assert metrics.clark_west(y, np.zeros(3000), 0.3 * x, 5)[1] < 1e-4
    noise = 0.3 * rng.normal(size=3000)
    assert metrics.clark_west(e, np.zeros(3000), noise, 5)[1] > 0.01


def test_wald_break_sees_a_change_in_the_line():
    rng = np.random.default_rng(20261220)
    n, r1, s = 1000, rng.normal(size=1000), rng.normal(size=1000)
    after = np.arange(n) >= 500
    e = rng.normal(size=n) * 0.5
    same = 1 + 2 * r1 + s + e
    assert wald_break(same, r1, s, after, 10)[1] > 0.01
    assert wald_break(same + 0.5 * after, r1, s, after, 10)[1] < 1e-6
