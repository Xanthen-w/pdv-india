"""Version 2 of Stage 4: band hedging and the walk-forward choice."""
import numpy as np
import pandas as pd
import pytest

from pdv_india.stage4 import Setup, run_week
from pdv_india.stage4_v2 import difference_test, walk_forward
from test_stage4 import FREE, NO_COSTS, first_ok, make_market

WIGGLE = lambda i: 22000.0 * (1 + 0.004 * np.sin(1.7 * i))


def test_band_zero_is_the_daily_hedge():
    m = make_market(WIGGLE)
    w = first_ok(m)
    a, _ = run_week(w, m, FREE, NO_COSTS, lot=25)
    b, _ = run_week(w, m, Setup(spread_mult=0.0, band=0.0), NO_COSTS, lot=25)
    assert a["pnl"] == b["pnl"] and a["hedge_trades"] == b["hedge_trades"]


def test_huge_band_is_no_hedge():
    m = make_market(WIGGLE)
    w = first_ok(m)
    a, _ = run_week(w, m, Setup(spread_mult=0.0, band=10.0), NO_COSTS, lot=25)
    b, _ = run_week(w, m, Setup(spread_mult=0.0, hedge=False), NO_COSTS, lot=25)
    assert a["pnl"] == pytest.approx(b["pnl"]) and a["hedge_trades"] == 0


def test_band_hedges_less_often_than_daily():
    m = make_market(WIGGLE)
    w = first_ok(m)
    daily, _ = run_week(w, m, FREE, NO_COSTS, lot=25)
    band, _ = run_week(w, m, Setup(spread_mult=0.0, band=0.25), NO_COSTS, lot=25)
    assert 0 < band["hedge_trades"] < daily["hedge_trades"]


def test_walk_forward_uses_only_finished_weeks():
    rng = np.random.default_rng(3)
    pct = pd.DataFrame(rng.normal(size=(30, 3)), columns=["a", "b", "c"])
    c1 = walk_forward(pct, lookback=10)
    assert c1.iloc[:10].isna().all()
    i = 15
    assert c1.iloc[i] == pct.iloc[i - 10:i].mean().idxmax()
    changed = pct.copy()
    changed.iloc[i:] += rng.normal(scale=50, size=changed.iloc[i:].shape)   # change this week and later only
    assert walk_forward(changed, lookback=10).iloc[i] == c1.iloc[i]


def test_difference_test():
    d, t, p = difference_test(np.full(50, 1.0) + np.r_[0.1, -0.1] .repeat(25), np.zeros(50))
    assert d == pytest.approx(1.0) and p < 0.01
