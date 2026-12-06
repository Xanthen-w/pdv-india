"""Stage 1 on India: uv run python -m pdv_india.stage1 (rules in docs/stage1_rules.md)"""
import numpy as np
import pandas as pd

from . import config, metrics
from .baselines import fit_garch, garch_average_variance, garch_next_variance, har_inputs, ols_predict
from .model import fit, return_matrix
from .realized import future_variance
from .walkforward import run

TEST_START, TEST_END = "2019-01-01", "2026-07-31"
VIX_TRAIN, RV_TRAIN, RANGE_TRAIN = "2009-03-02", "2015-01-09", "2006-01-02"
FLOOR = 0.01
COVID = ("2020-02-20", "2020-06-30")
TABLES = config.ROOT / "reports" / "tables"


class Data:
    def __init__(self):
        self.daily = pd.read_parquet(config.PROCESSED / "daily.parquet")
        self.realized = pd.read_parquet(config.PROCESSED / "realized.parquet")
        self._x, self._garch = {}, {}

    def close(self, name):
        return self.daily[self.daily["index_name"] == name].set_index("date")["close"].sort_index()

    def var(self, name, col):
        return self.realized[self.realized["index_name"] == name].set_index("date")[col].sort_index()

    def x(self, name):
        if name not in self._x:
            self._x[name] = return_matrix(self.close(name))
        return self._x[name]

    def garch(self, name, cutoff):
        """GARCH fitted on data up to cutoff, then run over all days."""
        key = (name, cutoff)
        if key not in self._garch:
            r = self.close(name).pct_change(fill_method=None).dropna().loc["2000":]
            p = fit_garch(r.loc[:cutoff])
            self._garch[key] = (garch_next_variance(r, p), p)
        return self._garch[key]


def forecasts(data: Data, name: str, kind: str, h: int, col="var_total", train_start=None, test_start=TEST_START,
              kernel="tspl", only=None):
    """Walk-forward forecasts. kind is 'vix' or 'rv'. Returns target and forecasts (volatility).

    kernel: PDV kernel ('tspl' main, 'exp2' robustness check). only: names of the models to run (default all).
    """
    x = data.x(name)
    var = data.var(name, col)
    har = har_inputs(var)
    if kind == "vix":
        y = data.close("vix") / 100
        end = pd.Series(y.index, index=y.index)
        yesterday, train_start = y.shift(1), train_start or VIX_TRAIN
    else:
        f = future_variance(var, h)
        y, end = np.sqrt(f["target_var"]), f["target_end"]
        yesterday, train_start = np.sqrt(var.rolling(h).mean() * 252), train_start or RV_TRAIN
    ok = y.notna() & y.index.isin(x.index) & har.reindex(y.index).notna().all(axis=1) & yesterday.notna()
    y_ok = y[ok]
    # Keep every trading day so that the cutoff is the true last trading day.
    end = end.where(ok)

    def pdv(train, test, cutoff):
        return fit(x.loc[train], y_ok.loc[train], kernel=kernel).predict(x.loc[test])

    def har_model(train, test, cutoff):
        return ols_predict(har.loc[train].to_numpy(), y_ok.loc[train], har.loc[test].to_numpy())

    def garch(train, test, cutoff):
        nv, p = data.garch(name, cutoff)
        vol = np.sqrt(garch_average_variance(nv, p, 21 if kind == "vix" else h))
        if kind == "rv":
            return vol.loc[test]
        return ols_predict(vol.loc[train].to_numpy(), y_ok.loc[train], vol.loc[test].to_numpy())

    models = {
        "PDV": pdv, "HAR": har_model, "GARCH": garch,
        "Same as yesterday": lambda train, test, c: yesterday.loc[test],
        "Training average": lambda train, test, c: np.full(len(test), y_ok.loc[train].mean()),
    }
    if only is not None:
        models = {k: models[k] for k in only}
    out = run(models, end, train_start, test_start, TEST_END)
    out.insert(0, "target", y_ok.loc[out.index])
    return out


def score(fc: pd.DataFrame, h: int) -> pd.DataFrame:
    y, names = fc["target"], [c for c in fc if c != "target"]
    lags = max(21, 2 * h)
    f = {m: fc[m].clip(lower=FLOOR) for m in names}
    q = {m: metrics.qlike_loss(y**2, f[m] ** 2) for m in names}
    rows = []
    for m in names:
        row = {"model": m, "days": len(y), "r2": metrics.r2(y, f[m]), "r2_vs_train_avg": metrics.r2_vs(y, f[m], f["Training average"]),
               "rmse": metrics.rmse(y, f[m]), "qlike": q[m].mean(), "floored": int((fc[m] < FLOOR).sum()), "bias": float((f[m] - y).mean())}
        if m != "PDV":
            row["dm_se"], row["p_se"] = metrics.diebold_mariano((y - f["PDV"]) ** 2, (y - f[m]) ** 2, lags, h)
            row["dm_qlike"], row["p_qlike"] = metrics.diebold_mariano(q["PDV"], q[m], lags, h)
        rows.append(row)
    return pd.DataFrame(rows)


def cases():
    yield "main", "VIX", "nifty", dict(kind="vix", h=1)
    for name in ("nifty", "banknifty"):
        for h in (1, 5, 21):
            yield "main", f"{name} {h}d", name, dict(kind="rv", h=h)
    yield "check: VIX train from Jul 2010", "VIX", "nifty", dict(kind="vix", h=1, train_start="2010-07-01")
    yield "check: VIX test from 2015", "VIX", "nifty", dict(kind="vix", h=1, test_start="2015-01-01")
    for name in ("nifty", "banknifty"):
        for h in (1, 5, 21):
            yield "check: no overnight", f"{name} {h}d", name, dict(kind="rv", h=h, col="var_day_only")
    for name in ("nifty", "banknifty"):
        for h in (1, 5, 21):
            yield "check: range, train from 2006", f"{name} {h}d", name, dict(kind="rv", h=h, col="var_range", train_start=RANGE_TRAIN)


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    data, scores, preds = Data(), [], []
    for group, label, name, kw in cases():
        fc = forecasts(data, name, **kw)
        preds.append(fc.reset_index(names="date").assign(group=group, case=label))
        scores.append(score(fc, kw["h"]).assign(group=group, case=label))
        if group == "main":
            keep = (fc.index < COVID[0]) | (fc.index > COVID[1])
            scores.append(score(fc[keep], kw["h"]).assign(group="check: without COVID", case=label))
        print("done:", group, label, len(fc), flush=True)
    s = pd.concat(scores, ignore_index=True)
    first = ["group", "case", "model"]
    s[first + [c for c in s if c not in first]].to_csv(TABLES / "stage1_scores.csv", index=False, float_format="%.6g")
    pd.concat(preds, ignore_index=True).to_parquet(config.PROCESSED / "stage1_forecasts.parquet", index=False)


if __name__ == "__main__":
    main()
