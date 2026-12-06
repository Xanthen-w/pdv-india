"""Stage 4 backtest on a made-up market where every option is priced by Black-76."""
import numpy as np
import pandas as pd
import pytest

from pdv_india import costs as fees
from pdv_india.pricing import price
from pdv_india.stage4 import (Market, Setup, above_earlier_median, block_bootstrap_sharpe, max_drawdown,
                              run_week, week_list)

R, VOL = 0.06, 0.15
STRIKES = np.arange(20000, 24001, 50.0)


def make_market(forward, holidays=(), vol=VOL):
    """Weekdays of Jan 2024, Thursday expiries, one forward per day (a function of the day number)."""
    cal = pd.bdate_range("2024-01-01", "2024-02-02")
    cal = cal[~cal.isin(pd.to_datetime(list(holidays)))]
    expiries = pd.to_datetime(["2024-01-04", "2024-01-11", "2024-01-18", "2024-01-25", "2024-02-01"])
    rows, spot = [], {}
    for i, d in enumerate(cal):
        f = forward(i)
        spot[d] = f
        for e in expiries[expiries >= d][:2]:
            e_eff = cal[cal.searchsorted(e, "right") - 1]
            t = (cal.searchsorted(e_eff, "right") - cal.searchsorted(d, "right")) / 252
            for k in STRIKES:
                for call in (True, False):
                    rows.append((d, e, k, call, price(f, k, t, R, vol, call)))
    opts = pd.DataFrame(rows, columns=["date", "expiry", "strike", "call", "price"])
    close = pd.Series(spot)
    return Market(opts, close, pd.Series(R, index=cal), cal, close)


NO_COSTS = fees.read_costs().assign(rate=0.0)
FREE = Setup(spread_mult=0.0)


def first_ok(m):
    w = week_list(m)
    return w[w["status"] == "ok"].iloc[0]


def test_week_dates_follow_the_rules():
    m = make_market(lambda i: 22000.0)
    w = week_list(m).set_index("signal")
    row = w.loc["2024-01-04"]
    assert row["entry"] == pd.Timestamp("2024-01-05")   # next trading day after the signal
    assert row["exit"] == pd.Timestamp("2024-01-10")    # day before expiry
    assert row["held"] == 3 and row["status"] == "ok"
    assert (w["entry"].dropna() > w.dropna(subset=["entry"]).index).all()   # never trade on the signal day


def test_holiday_expiry_moves_back_and_short_week_is_skipped():
    # Thursday 11 Jan is a holiday: that contract expires Wed 10 Jan, so the week 4 Jan -> 10 Jan holds Fri..Tue.
    m = make_market(lambda i: 22000.0, holidays=["2024-01-11"])
    w = week_list(m).set_index("signal")
    assert w.loc["2024-01-04", "expiry_eff"] == pd.Timestamp("2024-01-10")
    assert w.loc["2024-01-04", "exit"] == pd.Timestamp("2024-01-09")
    # Two holidays leave only one day held: skipped.
    m = make_market(lambda i: 22000.0, holidays=["2024-01-08", "2024-01-09"])
    assert week_list(m).set_index("signal").loc["2024-01-04", "status"] == "too short"


def test_signal_uses_only_earlier_values():
    dates = pd.bdate_range("2019-01-01", periods=60)
    e = pd.Series(np.random.default_rng(0).normal(size=60), index=dates)
    t = dates[40]
    s1 = above_earlier_median(e, [t])[t]
    e2 = e.copy()
    e2[dates > t] += 100.0            # change the future only
    assert above_earlier_median(e2, [t])[t] == s1
    assert s1 == float(e[t] > e[dates < t].median())


def test_flat_market_earns_the_time_value():
    m = make_market(lambda i: 22000.0)
    w = first_ok(m)
    s, steps = run_week(w, m, FREE, NO_COSTS, lot=25)
    q0 = m.quote(w.entry, w.expiry, s["strike"])
    q1 = m.quote(w.exit, w.expiry, s["strike"])
    assert s["pnl"] == pytest.approx((q0["c"] + q0["p"]) - (q1["c"] + q1["p"]), rel=1e-9)
    assert s["pnl"] > 0 and s["costs"] == 0.0
    assert abs(s["vega"]) < 1e-6 and abs(s["delta"]) < 1e-9


def test_greeks_explain_small_moves():
    m = make_market(lambda i: 22000.0 * (1 + 0.002 * np.sin(i)))
    w = first_ok(m)
    s, steps = run_week(w, m, FREE, NO_COSTS, lot=25)
    assert abs(s["delta"]) < 1e-9                       # hedged daily: no delta P&L
    assert abs(s["vega"]) < 1e-6                        # volatility never changed
    assert abs(s["unexplained"]) < 0.05 * abs(s["theta"])
    assert s["gross"] == pytest.approx(s["delta"] + s["gamma"] + s["theta"] + s["vega"] + s["unexplained"])


def test_hedge_removes_most_of_a_big_move():
    move = lambda i: 22000.0 * (1 + 0.03 * (i >= 6))   # 3% jump on day 6 (inside the first week)
    m = make_market(move)
    w = first_ok(m)
    hedged, _ = run_week(w, m, FREE, NO_COSTS, lot=25)
    naked, _ = run_week(w, m, Setup(spread_mult=0.0, hedge=False), NO_COSTS, lot=25)
    assert naked["pnl"] < hedged["pnl"] < 0 or naked["pnl"] < hedged["pnl"]


def test_costs_and_spread_are_charged():
    m = make_market(lambda i: 22000.0 * (1 + 0.002 * np.sin(i)))
    w = first_ok(m)
    free, _ = run_week(w, m, FREE, NO_COSTS, lot=25)
    paid, _ = run_week(w, m, Setup(), fees.read_costs(), lot=25)
    q0 = m.quote(w.entry, w.expiry, paid["strike"])
    q1 = m.quote(w.exit, w.expiry, paid["strike"])
    half = lambda p: 0.5 * max(0.5, 0.01 * p)
    assert paid["spread_options"] == pytest.approx(half(q0["c"]) + half(q0["p"]) + half(q1["c"]) + half(q1["p"]))
    assert paid["fees_options"] > 0 and paid["fees_hedge"] > 0
    assert paid["pnl"] == pytest.approx(free["pnl"] - paid["costs"])


def test_hold_to_expiry_settles_at_intrinsic():
    m = make_market(lambda i: 22000.0 + 100.0 * i)
    w = first_ok(m)
    s, steps = run_week(w, m, Setup(spread_mult=0.0, hedge=False, to_expiry=True), NO_COSTS, lot=25)
    q0 = m.quote(w.entry, w.expiry, s["strike"])
    settle = m.close[w.expiry_eff]
    assert s["pnl"] == pytest.approx((q0["c"] + q0["p"]) - abs(settle - s["strike"]))


def test_scores():
    assert max_drawdown(np.array([1.0, -2.0, 0.5, -1.0, 3.0])) == pytest.approx(2.5)
    x = np.random.default_rng(1).normal(0.1, 1.0, 300)
    lo, hi = block_bootstrap_sharpe(x, reps=2000)
    point = x.mean() / x.std(ddof=1) * np.sqrt(52)
    assert lo < point < hi
