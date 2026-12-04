"""Black-76 option prices, Greeks and implied volatility.

Options are priced on the forward F of their own expiry:
    call = exp(-rT) * (F N(d1) - K N(d2))
    put  = exp(-rT) * (K N(-d2) - F N(-d1))
    d1 = (ln(F/K) + vol^2 T / 2) / (vol sqrt(T)),  d2 = d1 - vol sqrt(T)
T is in years (trading days / 252). Rates are continuously compounded.
Greeks are per one unit of the index:
    delta, gamma: with respect to F (we hedge with futures, whose value moves one for one with F)
    vega: per 1.00 of volatility (so 0.01 vol = vega / 100)
    theta: change in value per year as time passes, F and vol held fixed
"""
import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

MIN_VOL, MAX_VOL = 1e-4, 5.0


def _d1_d2(f, k, t, vol):
    s = vol * np.sqrt(t)
    d1 = (np.log(f / k) + 0.5 * s**2) / s
    return d1, d1 - s


def price(f, k, t, r, vol, call: bool) -> float:
    df = np.exp(-r * t)
    if t <= 0 or vol <= 0:
        return df * max(f - k, 0.0) if call else df * max(k - f, 0.0)
    d1, d2 = _d1_d2(f, k, t, vol)
    if call:
        return df * (f * norm.cdf(d1) - k * norm.cdf(d2))
    return df * (k * norm.cdf(-d2) - f * norm.cdf(-d1))


def greeks(f, k, t, r, vol, call: bool) -> dict:
    df = np.exp(-r * t)
    d1, _ = _d1_d2(f, k, t, vol)
    pdf = norm.pdf(d1)
    v = price(f, k, t, r, vol, call)
    delta = df * norm.cdf(d1) if call else -df * norm.cdf(-d1)
    gamma = df * pdf / (f * vol * np.sqrt(t))
    vega = df * f * pdf * np.sqrt(t)
    # Time passing shortens T: theta = -dV/dT.
    theta = r * v - df * f * pdf * vol / (2 * np.sqrt(t))
    return {"price": v, "delta": delta, "gamma": gamma, "vega": vega, "theta": theta}


def bounds(f, k, t, r, call: bool) -> tuple[float, float]:
    """No-arbitrage range of the price."""
    df = np.exp(-r * t)
    return (df * max(f - k, 0.0), df * f) if call else (df * max(k - f, 0.0), df * k)


def implied_vol(p, f, k, t, r, call: bool) -> float:
    """Volatility that gives price p. NaN if p is outside what any volatility can give."""
    if not (t > 0 and np.isfinite(p)):
        return np.nan
    lo, hi = price(f, k, t, r, MIN_VOL, call), price(f, k, t, r, MAX_VOL, call)
    if not lo < p < hi:
        return np.nan
    return brentq(lambda v: price(f, k, t, r, v, call) - p, MIN_VOL, MAX_VOL, xtol=1e-10)


def parity_forward(call_price, put_price, k, t, r) -> float:
    """Forward implied by put-call parity: C - P = exp(-rT) (F - K)."""
    return k + np.exp(r * t) * (call_price - put_price)
