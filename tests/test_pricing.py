import numpy as np
import pytest

from pdv_india.pricing import bounds, greeks, implied_vol, parity_forward, price

F, K, T, R, VOL = 20000.0, 20100.0, 5 / 252, 0.065, 0.14


def test_known_value():
    # Hull, Options Futures and Other Derivatives, Example 18.x: Black's model,
    # F = 20, K = 20, T = 4/12, r = 9%, vol = 25%: put = 1.12.
    assert price(20, 20, 4 / 12, 0.09, 0.25, call=False) == pytest.approx(1.1166, abs=1e-3)


@pytest.mark.parametrize("k", [19000.0, 20000.0, 21000.0])
def test_put_call_parity(k):
    c, p = price(F, k, T, R, VOL, True), price(F, k, T, R, VOL, False)
    assert c - p == pytest.approx(np.exp(-R * T) * (F - k), abs=1e-8)
    assert parity_forward(c, p, k, T, R) == pytest.approx(F, abs=1e-8)


@pytest.mark.parametrize("call", [True, False])
@pytest.mark.parametrize("k", [19500.0, 20000.0, 20600.0])
def test_greeks_match_small_bumps(call, k):
    g = greeks(F, k, T, R, VOL, call)
    h, hv, ht = 0.5, 1e-5, 1e-7
    up, dn = price(F + h, k, T, R, VOL, call), price(F - h, k, T, R, VOL, call)
    assert g["delta"] == pytest.approx((up - dn) / (2 * h), rel=1e-6, abs=1e-9)
    assert g["gamma"] == pytest.approx((up - 2 * g["price"] + dn) / h**2, rel=1e-4, abs=1e-9)
    vega = (price(F, k, T, R, VOL + hv, call) - price(F, k, T, R, VOL - hv, call)) / (2 * hv)
    assert g["vega"] == pytest.approx(vega, rel=1e-5)
    theta = -(price(F, k, T + ht, R, VOL, call) - price(F, k, T - ht, R, VOL, call)) / (2 * ht)
    assert g["theta"] == pytest.approx(theta, rel=1e-4)


def test_call_and_put_share_gamma_and_vega():
    c, p = greeks(F, K, T, R, VOL, True), greeks(F, K, T, R, VOL, False)
    assert c["gamma"] == pytest.approx(p["gamma"]) and c["vega"] == pytest.approx(p["vega"])
    assert c["delta"] - p["delta"] == pytest.approx(np.exp(-R * T))


@pytest.mark.parametrize("call", [True, False])
@pytest.mark.parametrize("vol", [0.05, 0.14, 0.6, 2.0])
@pytest.mark.parametrize("k", [18000.0, 20000.0, 22000.0])
def test_implied_vol_round_trip(call, vol, k):
    p = price(F, k, T, R, vol, call)
    if p - bounds(F, k, T, R, call)[0] < 1e-6:  # almost no time value: price says nothing about vol
        return
    assert implied_vol(p, F, k, T, R, call) == pytest.approx(vol, rel=1e-6)


def test_implied_vol_rejects_impossible_prices():
    lo, hi = bounds(F, K, T, R, call=True)
    assert np.isnan(implied_vol(hi + 1, F, K, T, R, True))
    assert np.isnan(implied_vol(lo, F, K, T, R, True))  # at intrinsic value: no time value
    assert np.isnan(implied_vol(50.0, F, K, 0.0, R, True))


def test_expired_option_is_intrinsic():
    assert price(F, K, 0.0, R, VOL, False) == pytest.approx(100.0)
    assert price(F, K, 0.0, R, VOL, True) == 0.0
