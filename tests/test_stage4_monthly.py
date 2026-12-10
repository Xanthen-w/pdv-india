"""Monthly straddle engine on made-up Black-76 markets."""
import numpy as np
import pandas as pd
import pytest

from pdv_india import costs as fees
from pdv_india.pricing import price
from pdv_india.stage4 import Setup, run_week, week_list
from pdv_india.stage4_monthly import MonthlyMarket, MSetup, month_list, monthly_expiries, run_month
from test_stage4 import NO_COSTS, R, STRIKES, VOL, make_market

WIGGLE = lambda i: 22000.0 * (1 + 0.004 * np.sin(1.7 * i))


def as_monthly(m, futures=None):
    opts = pd.DataFrame([(d, e, k, c, p) for (d, e, k, c), p in m.px.items()],
                        columns=["date", "expiry", "strike", "call", "price"])
    return MonthlyMarket(opts, m.spot, m.rate, m.calendar, m.close, futures or {})


def long_market(forward, expiries=("2024-01-25", "2024-02-29", "2024-03-28")):
    cal = pd.bdate_range("2024-01-02", "2024-03-29")
    expiries = pd.to_datetime(list(expiries))
    rows, spot = [], {}
    for i, d in enumerate(cal):
        f = forward(i)
        spot[d] = f
        for e in expiries[expiries >= d][:2]:
            t = (cal.searchsorted(e, "right") - cal.searchsorted(d, "right")) / 252
            for k in STRIKES:
                for call in (True, False):
                    rows.append((d, e, k, call, price(f, k, t, R, VOL, call)))
    opts = pd.DataFrame(rows, columns=["date", "expiry", "strike", "call", "price"])
    close = pd.Series(spot)
    return MonthlyMarket(opts, close, pd.Series(R, index=cal), cal, close, {})


def test_same_as_the_weekly_engine_without_wings():
    m = make_market(WIGGLE)
    w = week_list(m)
    w = w[w["status"] == "ok"].iloc[0]
    mm = as_monthly(m)
    costs = fees.read_costs()
    a, _ = run_week(w, m, Setup(), costs, lot=25)
    b = run_month(w, mm, MSetup(), costs, lot=25)
    for key in ("gross", "fees_options", "spread_options", "fees_hedge", "spread_hedge", "pnl", "gamma", "theta"):
        assert b[key] == pytest.approx(a[key], rel=1e-9, abs=1e-9), key


def test_futures_price_is_used_when_present():
    m = make_market(lambda i: 22000.0)
    day, exp = m.days[3], m.expiries[1]
    mm = as_monthly(m, {(day, exp): 22100.0})
    assert mm.forward(day, exp, 0.01, R) == 22100.0
    assert mm.forward(m.days[4], exp, 0.01, R) == pytest.approx(22000.0, rel=1e-6)   # no future: parity


def test_month_dates_follow_the_rules():
    m = long_market(lambda i: 22000.0)
    assert list(monthly_expiries(m)) == list(pd.to_datetime(["2024-01-25", "2024-02-29", "2024-03-28"]))
    w = month_list(m, monthly_expiries(m)).set_index("signal")
    row = w.loc["2024-01-25"]
    assert row["entry"] == pd.Timestamp("2024-01-26")
    assert row["exit"] == pd.Timestamp("2024-02-22")      # 5 trading days before 29 Feb
    assert row["status"] == "ok"


def test_wings_cut_the_loss_in_a_crash():
    crash = lambda i: 22000.0 * (1 - 0.10 * (i >= 25))   # 10% fall in mid-February
    m = long_market(crash)
    w = month_list(m, monthly_expiries(m)).iloc[0]
    plain = run_month(w, m, MSetup(spread_mult=0.0, hedge=False), NO_COSTS, lot=25)
    wings = run_month(w, m, MSetup(spread_mult=0.0, hedge=False, wings=True), NO_COSTS, lot=25)
    assert plain["pnl"] < 0 and wings["pnl"] > plain["pnl"]


def test_flat_market_earns_time_value_and_parts_add_up():
    m = long_market(lambda i: 22000.0)
    w = month_list(m, monthly_expiries(m)).iloc[0]
    s = run_month(w, m, MSetup(spread_mult=0.0), NO_COSTS, lot=25)
    assert s["pnl"] > 0 and abs(s["delta"]) < 1e-6
    assert s["gross"] == pytest.approx(sum(s[k] for k in ("delta", "gamma", "theta", "vega", "unexplained")))
