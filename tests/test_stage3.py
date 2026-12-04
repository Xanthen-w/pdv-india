import numpy as np
import pandas as pd

from pdv_india import metrics
from pdv_india.stage3 import daily_link, fair, half_life

RNG = np.random.default_rng(20261220)
DAYS = pd.bdate_range("2010-01-01", periods=4000)


def test_half_life_of_known_ar1():
    e = np.zeros(len(DAYS))
    for i in range(1, len(e)):
        e[i] = 0.9 * e[i - 1] + RNG.normal()
    slope, hl = half_life(pd.Series(e, index=DAYS))
    assert abs(slope - 0.9) < 0.02 and abs(hl - np.log(0.5) / np.log(0.9)) < 1.5


def test_ols_hac_recovers_coefficients():
    x = RNG.normal(size=(4000, 2))
    y = 1 + 2 * x[:, 0] - 0.5 * x[:, 1] + RNG.normal(size=4000)
    beta, cov = metrics.ols_hac(y, x, 5)
    assert np.allclose(beta, [1, 2, -0.5], atol=0.06) and (np.diag(cov) > 0).all()
    assert metrics.wald_p(beta, cov, [0, 1, 0]) < 1e-6


def test_fair_test_reads_information_and_premium():
    lp, e = RNG.normal(-1.8, 0.3, 4000), RNG.normal(0, 0.1, 4000)
    for c in (0.0, 1.0):
        ly = -0.2 + lp + c * e + RNG.normal(0, 0.05, 4000)
        f = pd.DataFrame({"ly": ly, "lp": lp, "e": e}, index=DAYS)
        out = fair(f, 1, lags=2)
        assert abs(out["c"] - c) < 0.05
        # Each case must clearly reject the other answer.
        assert (out["p_c1"] if c == 0.0 else out["p_c0"]) < 1e-6


def test_daily_link_is_zero_for_unrelated_series():
    close = pd.Series(100 * np.cumprod(1 + RNG.normal(0, 0.01, 4000)), index=DAYS)
    vix = pd.Series(0.15 + 0.01 * RNG.random(4000), index=DAYS)
    pred = pd.Series(0.15 + 0.01 * RNG.random(4000), index=DAYS)
    assert abs(daily_link(vix, pred, close)["corr"]) < 0.05
