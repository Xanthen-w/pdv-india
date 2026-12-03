import numpy as np
import pandas as pd
import pytest

from pdv_india.metrics import r2, rmse
from pdv_india.model import DT, LAGS, features, fit, kernel_weights, return_matrix


def prices(n, seed=1):
    rng = np.random.default_rng(seed)
    vol = 0.01 * np.exp(0.5 * np.sin(np.arange(n) / 60) + 0.3 * np.cumsum(rng.normal(0, 0.05, n)).clip(-2, 2))
    return pd.Series(100 * np.cumprod(1 + vol * rng.standard_t(5, n) / 1.3), index=pd.bdate_range("2000-01-03", periods=n))


@pytest.mark.parametrize("alpha,delta", [(0.8, 0.01), (1.06, 0.02), (1.6, 0.05), (6.0, 0.16), (12.0, 1.0)])
def test_weights_add_up_and_fade(alpha, delta):
    w = kernel_weights(alpha, delta)
    assert len(w) == LAGS
    assert w.sum() * DT == pytest.approx(1)
    assert (np.diff(w) < 0).all() and (w > 0).all()


def test_weights_match_hand_calculation():
    raw = np.array([(0 / 252 + 0.02) ** -2, (1 / 252 + 0.02) ** -2, (2 / 252 + 0.02) ** -2])
    assert kernel_weights(2, 0.02, 3) == pytest.approx(raw / (raw.sum() / 252))


def test_constant_moves_give_their_own_volatility():
    x = np.full((1, LAGS), 0.01)
    r1, sigma = features(x, x**2, (1.5, 0.03, 1.5, 0.03))
    assert sigma[0] == pytest.approx(0.01 * np.sqrt(252))
    assert r1[0] == pytest.approx(0.01 * 252)


def test_matrix_starts_with_today_and_needs_full_history():
    p = prices(LAGS + 5)
    m = return_matrix(p)
    assert len(m) == 5 and m.shape[1] == LAGS
    r = p.pct_change()
    assert m.iloc[-1, 0] == pytest.approx(r.iloc[-1])
    assert m.iloc[-1, 7] == pytest.approx(r.iloc[-8])
    assert m.iloc[0, -1] == pytest.approx(r.iloc[1])


def test_no_look_ahead():
    p = prices(LAGS + 50)
    changed = p.copy()
    changed.iloc[-20:] *= np.linspace(1, 3, 20)
    a, b = return_matrix(p), return_matrix(changed)
    pd.testing.assert_frame_equal(a.iloc[:-20], b.iloc[:-20])
    assert not np.allclose(a.iloc[-20:], b.iloc[-20:])


def test_fit_finds_known_answer():
    x = return_matrix(prices(LAGS + 1500))
    theta = (1.8, 0.04, 1.6, 0.05)
    r1, s = features(x.to_numpy(), x.to_numpy() ** 2, theta)
    y = pd.Series(0.05 - 0.09 * r1 + 0.8 * s, index=x.index)
    got = fit(x, y)
    assert rmse(y, got.predict(x)) < 1e-5
    assert got.beta == pytest.approx([0.05, -0.09, 0.8], rel=0.02)
    assert got.theta == pytest.approx(theta, rel=0.05)


def test_fit_refuses_mismatched_dates_and_missing_values():
    x = return_matrix(prices(LAGS + 30))
    y = pd.Series(0.2, index=x.index)
    with pytest.raises(ValueError):
        fit(x.iloc[:-1], y)
    with pytest.raises(ValueError):
        fit(x, y.where(y.index != y.index[3]))


def test_scores():
    assert r2([1, 2, 3], [1, 2, 3]) == 1
    assert r2([1, 2, 3], [2, 2, 2]) == 0
    assert rmse([0, 0], [3, 4]) == pytest.approx(np.sqrt(12.5))
