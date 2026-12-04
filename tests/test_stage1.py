import numpy as np
import pandas as pd
import pytest
from arch import arch_model

from pdv_india.baselines import fit_garch, garch_average_variance, garch_next_variance, har_inputs, ols_predict
from pdv_india.metrics import diebold_mariano, newey_west_variance, qlike_loss, r2_vs
from pdv_india.realized import future_variance
from pdv_india.walkforward import run, splits

DAYS = pd.bdate_range("2018-01-01", "2019-06-28")


def test_training_never_uses_targets_not_yet_known():
    var = pd.Series(1.0, index=DAYS)
    end = future_variance(var, 21)["target_end"]
    for train, test, cutoff in splits(end, "2018-01-01", "2019-01-01", "2019-05-31"):
        assert end.loc[train].max() <= cutoff < test[0]
        assert DAYS[DAYS < test[0]][-1] == cutoff
        # the next row after training would have peeked past the cutoff
        assert end.iloc[DAYS.get_loc(train[-1]) + 1] > cutoff


def test_targets_must_end_inside_the_sample():
    end = future_variance(pd.Series(1.0, index=DAYS), 21)["target_end"]
    last = list(splits(end, "2018-01-01", "2019-01-01", "2019-05-31"))[-1][1][-1]
    assert end.loc[last] <= pd.Timestamp("2019-05-31")


def test_changing_the_future_does_not_change_earlier_forecasts():
    rng = np.random.default_rng(0)
    var = pd.Series(rng.lognormal(0, 1, len(DAYS)), index=DAYS)

    def forecast(v):
        f = future_variance(v, 5)
        x, y = har_inputs(v), np.sqrt(f["target_var"])
        end = f["target_end"].where(x.notna().all(axis=1))
        model = lambda tr, te, c: ols_predict(x.loc[tr].to_numpy(), y.loc[tr], x.loc[te].to_numpy())
        return run({"m": model}, end, "2018-01-01", "2019-01-01", "2019-05-31")["m"]

    changed = var.copy()
    changed.loc["2019-03-15":] *= 50
    a, b = forecast(var), forecast(changed)
    pd.testing.assert_series_equal(a.loc[:"2019-03-14"], b.loc[:"2019-03-14"])
    assert not np.allclose(a.loc["2019-04-01":], b.loc["2019-04-01":])


def test_har_inputs_by_hand():
    v = pd.Series(np.arange(1.0, 31.0), index=pd.bdate_range("2020-01-01", periods=30))
    h = har_inputs(v)
    assert h["v1"].iloc[-1] == pytest.approx(np.sqrt(30 * 252))
    assert h["v5"].iloc[-1] == pytest.approx(np.sqrt(28 * 252))
    assert h["v22"].isna().sum() == 21


def test_garch_matches_the_arch_package():
    rng = np.random.default_rng(1)
    r, s2 = np.empty(3000), 1.0
    for i in range(3000):
        r[i] = np.sqrt(s2) * rng.normal() / 100
        s2 = 0.05 + 0.1 * (r[i] * 100) ** 2 + 0.85 * s2
    r = pd.Series(r, index=pd.bdate_range("2005-01-03", periods=3000))
    p = fit_garch(r)
    res = arch_model(r * 100, mean="Constant", vol="GARCH", p=1, q=1).fit(disp="off")
    want = res.forecast(horizon=21, reindex=False).variance.iloc[-1].to_numpy()
    nv = garch_next_variance(r, p)
    assert nv.iloc[-1] * 1e4 == pytest.approx(want[0], rel=1e-4)
    for h in (1, 5, 21):
        got = garch_average_variance(nv, p, h).iloc[-1] / 252 * 1e4
        assert got == pytest.approx(want[:h].mean(), rel=1e-3)


def test_qlike_and_r2():
    assert qlike_loss([4.0], [4.0])[0] == 0
    assert qlike_loss([4.0], [2.0])[0] > qlike_loss([4.0], [8.0])[0]  # too low is punished more
    assert r2_vs([1, 2], [1, 2], [0, 0]) == 1


def test_newey_west_without_lags_is_the_usual_variance():
    d = np.random.default_rng(2).normal(size=500)
    assert newey_west_variance(d, 0) == pytest.approx(d.var() / 500)


def test_diebold_mariano_direction_and_false_alarms():
    rng = np.random.default_rng(4)
    assert diebold_mariano(np.full(300, 1.0) + rng.normal(0, 0.1, 300), np.full(300, 2.0), 5)[0] < -10
    hits = sum(diebold_mariano(rng.normal(size=400), rng.normal(size=400), 5)[1] < 0.05 for _ in range(400))
    assert 0.02 < hits / 400 < 0.10
