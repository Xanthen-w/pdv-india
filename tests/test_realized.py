import numpy as np
import pandas as pd
import pytest

from pdv_india.realized import (LAST_MINUTE, OPEN_MINUTE, day_five_minute, five_minute_table, future_variance,
                                garman_klass, parkinson, realized_table)

MINUTES = np.arange(OPEN_MINUTE, LAST_MINUTE + 1)


def bars(day, closes, first_open, minutes=MINUTES):
    ts = pd.Timestamp(day) + pd.to_timedelta(minutes, unit="min")
    return pd.DataFrame({"ts": ts, "open": np.r_[first_open, closes[:-1]], "close": closes})


def test_five_minute_matches_hand_calculation():
    # Price steps up 1% at the end of the first block, then stays still.
    closes = np.where(MINUTES < OPEN_MINUTE + 4, 100.0, 101.0)
    assert day_five_minute(MINUTES, np.r_[100.0, closes[:-1]], closes) == pytest.approx(0.01**2)


def test_there_are_75_blocks_and_moves_inside_a_block_cancel():
    path = 100 * 1.001 ** np.arange(1, 76)
    closes = np.repeat(path, 5)
    assert day_five_minute(MINUTES, np.r_[100.0, closes[:-1]], closes) == pytest.approx(75 * 0.001**2)
    wiggle = np.full(375, 100.0)
    wiggle[7] = 150.0  # not the last minute of its block
    assert day_five_minute(MINUTES, np.r_[100.0, wiggle[:-1]], wiggle) == 0


def test_missing_minute_uses_latest_known_price():
    closes = np.full(375, 100.0)
    keep = np.ones(375, bool)
    keep[4] = False
    assert day_five_minute(MINUTES[keep], np.full(374, 100.0), closes[keep]) == 0


def test_odd_days_are_left_out():
    full = bars("2020-01-01", np.full(375, 100.0), 100.0)
    late = bars("2020-01-02", np.full(355, 100.0), 100.0, MINUTES[20:])
    cut = bars("2020-01-03", np.full(54, 100.0), 100.0, MINUTES[:54])
    got = five_minute_table(pd.concat([full, late, cut]))
    assert list(got.index) == [pd.Timestamp("2020-01-01")]


def test_range_measures_match_formulas():
    d = pd.DataFrame({"open": [100.0], "high": [110.0], "low": [95.0], "close": [105.0]})
    hl, co = np.log(110 / 95), np.log(105 / 100)
    assert garman_klass(d)[0] == pytest.approx(0.5 * hl**2 - (2 * np.log(2) - 1) * co**2)
    assert parkinson(d)[0] == pytest.approx(hl**2 / (4 * np.log(2)))


def test_range_measures_are_right_on_average():
    rng = np.random.default_rng(3)
    paths = np.exp(np.cumsum(rng.normal(0, 0.01 / np.sqrt(4000), (1500, 4000)), axis=1))
    paths = np.column_stack([np.ones(1500), paths])
    d = pd.DataFrame({"open": paths[:, 0], "high": paths.max(1), "low": paths.min(1), "close": paths[:, -1]})
    assert garman_klass(d).mean() == pytest.approx(1e-4, rel=0.06)
    assert parkinson(d).mean() == pytest.approx(1e-4, rel=0.06)


def daily(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=pd.bdate_range("2020-01-01", periods=len(rows)), dtype=float)


def test_overnight_move_is_included():
    d = daily([[100, 100, 100, 100], [102, 102, 102, 102]])
    five = pd.DataFrame({"rv5": [0.0, 0.0], "first_price": [100.0, 102.0], "last_price": [101.0, 102.0]}, index=d.index)
    t = realized_table(d, five)
    assert t["var_5m"].iloc[1] == pytest.approx((102 / 101 - 1) ** 2)  # from the last traded minute
    assert t["var_range"].iloc[1] == pytest.approx(0.02**2)            # from the official close


def test_range_fills_in_when_there_is_no_five_minute_day():
    d = daily([[100, 100, 100, 100], [100, 110, 95, 105]])
    t = realized_table(d, pd.DataFrame(columns=["rv5", "first_price", "last_price"], dtype=float))
    assert t["rv_source"].iloc[1] == "range"
    assert t["var_total"].iloc[1] == pytest.approx(t["gk"].iloc[1])


def test_future_target_uses_only_later_days():
    v = pd.Series(np.arange(1.0, 11.0), index=pd.bdate_range("2020-01-01", periods=10))
    f = future_variance(v, 3)
    assert f["target_var"].iloc[0] == pytest.approx((2 + 3 + 4) / 3 * 252)
    assert f["target_end"].iloc[0] == v.index[3]
    assert f["target_var"].iloc[-3:].isna().all()
    changed = v.copy()
    changed.iloc[0] = 999  # today's value must not matter for today's target
    assert future_variance(changed, 3)["target_var"].iloc[0] == f["target_var"].iloc[0]
