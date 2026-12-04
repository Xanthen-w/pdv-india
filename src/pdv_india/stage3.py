"""Stage 3: is the unexplained part of India VIX information or premium?

uv run python -m pdv_india.stage3 (rules in docs/stage3_rules.md). Needs the
Stage 1 forecasts, so run pdv_india.stage1 first.
"""
import numpy as np
import pandas as pd

from . import config, metrics
from .model import fit, return_matrix
from .stage1 import COVID, FLOOR, TABLES, TEST_END, Data
from .us_check import load_us
from .walkforward import run

OOS_TRAIN, OOS_TEST = "2019-01-01", "2021-01-01"


def stage1_forecasts() -> pd.DataFrame:
    path = config.PROCESSED / "stage1_forecasts.parquet"
    if not path.exists():
        raise FileNotFoundError("run `uv run python -m pdv_india.stage1` first")
    p = pd.read_parquet(path)
    return p[p["group"] == "main"]


def residual(p: pd.DataFrame) -> pd.DataFrame:
    v = p[p["case"] == "VIX"].set_index("date")
    return pd.DataFrame({"vix": v["target"], "pred": v["PDV"], "e": np.log(v["target"] / v["PDV"])})


def half_life(e: pd.Series) -> tuple[float, float]:
    """AR(1) slope and the days it takes for half of a shock to fade."""
    slope = np.polyfit(e.shift(1).dropna(), e.iloc[1:], 1)[0]
    return float(slope), float(np.log(0.5) / np.log(slope)) if 0 < slope < 1 else np.nan


def describe(r: pd.DataFrame) -> pd.DataFrame:
    e = r["e"]
    slope, hl = half_life(e)
    rows = [{"what": "all", "days": len(e), "mean": e.mean(), "sd": e.std(), "share_above_0": (e > 0).mean(),
             "ac1": e.autocorr(1), "ac5": e.autocorr(5), "ac21": e.autocorr(21), "ar1": slope, "half_life_days": hl}]
    for y, g in e.groupby(e.index.year):
        rows.append({"what": str(y), "days": len(g), "mean": g.mean(), "sd": g.std(), "share_above_0": (g > 0).mean()})
    return pd.DataFrame(rows)


def daily_link(vix: pd.Series, pred: pd.Series, close: pd.Series) -> dict:
    """Paper, Figure 5.1: change in VIX / forecast against return / yesterday's VIX."""
    ratio = (vix / pred).dropna()
    ret = close.pct_change(fill_method=None)
    x = (ret / vix.shift(1)).reindex(ratio.index)
    d = pd.DataFrame({"da": ratio.diff(), "x": x, "r": ret.reindex(ratio.index)}).dropna()
    return {"days": len(d), "corr": d["da"].corr(d["x"]), "corr_plain_return": d["da"].corr(d["r"])}


def links(data: Data, r: pd.DataFrame) -> pd.DataFrame:
    rows = []
    close, vix = data.close("nifty"), data.close("vix") / 100
    x = return_matrix(close)
    train = x.index[(x.index >= "2009-03-02") & (x.index <= "2018-12-31") & x.index.isin(vix.index)]
    m = fit(x.loc[train], vix.loc[train])
    rows.append({"sample": "India training 2009-2018", **daily_link(vix.loc[train], m.predict(x.loc[train]), close)})
    rows.append({"sample": "India test 2019-Jul 2026 (walk-forward)", **daily_link(r["vix"], r["pred"], close)})
    spx, uvix = load_us()
    ux = return_matrix(spx)
    uy = uvix.reindex(ux.index).dropna()
    ut = uy.loc["2000":"2018"].index
    um = fit(ux.loc[ut], uy.loc[ut])
    rows.append({"sample": "US training 2000-2018 (paper: 0.005)", **daily_link(uy.loc[ut], um.predict(ux.loc[ut]), spx)})
    return pd.DataFrame(rows)


def frame(p: pd.DataFrame, r: pd.DataFrame, h: int) -> pd.DataFrame:
    v = p[p["case"] == f"nifty {h}d"].set_index("date")
    f = pd.DataFrame({"y": v["target"], "rv_pred": v["PDV"].clip(lower=FLOOR)}).join(r, how="inner")
    return f.assign(ly=np.log(f["y"]), lp=np.log(f["pred"]), lrv=np.log(f["rv_pred"]))


def fair(f: pd.DataFrame, h: int, lags=None, control=False) -> dict:
    lags = lags if lags is not None else max(21, 2 * h)
    cols = ["lp", "e"] + (["lrv"] if control else [])
    beta, cov = metrics.ols_hac(f["ly"], f[cols], lags)
    se = np.sqrt(np.diag(cov))
    k = len(beta)
    unit = lambda i: np.eye(k)[i]
    out = {"days": len(f), "a": beta[0], "b": beta[1], "c": beta[2], "se_b": se[1], "se_c": se[2],
           "c_low": beta[2] - 1.96 * se[2], "c_high": beta[2] + 1.96 * se[2],
           "p_c0": metrics.wald_p(beta, cov, unit(2)), "p_c_eq_b": metrics.wald_p(beta, cov, unit(2) - unit(1)),
           "p_c1": float(2 * __import__("scipy").stats.norm.sf(abs((beta[2] - 1) / se[2])))}
    if control:
        out |= {"d": beta[3], "se_d": se[3]}
    return out


def naive(f: pd.DataFrame, h: int) -> dict:
    """The circular version: log(VIX / future volatility) on e. Shown only for size."""
    beta, cov = metrics.ols_hac(np.log(f["vix"] / f["y"]), f[["e"]], max(21, 2 * h))
    return {"days": len(f), "c": beta[1], "se_c": np.sqrt(cov[1, 1])}


def fair_tests(p, r) -> pd.DataFrame:
    rows = []
    for h in (21, 5, 1):
        f = frame(p, r, h)
        no_covid = f[(f.index < COVID[0]) | (f.index > COVID[1])]
        monthly = f.groupby(f.index.to_period("M")).head(1)
        rows += [
            {"h": h, "version": "main", **fair(f, h)},
            {"h": h, "version": "with control", **fair(f, h, control=True)},
            {"h": h, "version": "without COVID", **fair(no_covid, h)},
            {"h": h, "version": "without COVID, with control", **fair(no_covid, h, control=True)},
            {"h": h, "version": "one row a month", **fair(monthly, h, lags=2)},
            {"h": h, "version": "one row a month, with control", **fair(monthly, h, lags=2, control=True)},
            {"h": h, "version": "circular: log(VIX / future vol) on e", **naive(f, h)},
        ]
    return pd.DataFrame(rows)


def out_of_sample(data: Data, p, r, h: int) -> pd.DataFrame:
    f = frame(p, r, h)
    cal = data.close("nifty").index
    pos = cal.get_indexer(f.index)
    end = pd.Series(cal[np.minimum(pos + h, len(cal) - 1)], index=f.index)
    end = end.where(pos + h < len(cal))

    def model(cols):
        def go(train, test, cutoff):
            beta, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(train)), f.loc[train, cols]]), f.loc[train, "ly"], rcond=None)
            return np.exp(np.column_stack([np.ones(len(test)), f.loc[test, cols]]) @ beta)
        return go

    models = {"A: PDV volatility forecast": model(["lrv"]), "B: A + residual": model(["lrv", "e"]), "C: VIX only": model(["lvix"])}
    f["lvix"] = np.log(f["vix"])
    out = run(models, end, OOS_TRAIN, OOS_TEST, TEST_END)
    out.insert(0, "target", f.loc[out.index, "y"])
    return out


def score_oos(fc: pd.DataFrame, h: int) -> pd.DataFrame:
    y, lags, base = fc["target"], max(21, 2 * h), "A: PDV volatility forecast"
    q = {m: metrics.qlike_loss(y**2, fc[m] ** 2) for m in fc if m != "target"}
    rows = []
    for m in q:
        row = {"h": h, "model": m, "days": len(y), "r2": metrics.r2(y, fc[m]), "rmse": metrics.rmse(y, fc[m]), "qlike": q[m].mean()}
        if m != base:
            row["dm_se"], row["p_se"] = metrics.diebold_mariano((y - fc[m]) ** 2, (y - fc[base]) ** 2, lags, h)
            row["dm_qlike"], row["p_qlike"] = metrics.diebold_mariano(q[m], q[base], lags, h)
        if m.startswith("B"):
            row["cw"], row["p_cw"] = metrics.clark_west(y, fc[base], fc[m], lags)
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    data, p = Data(), stage1_forecasts()
    r = residual(p)
    r.to_parquet(config.PROCESSED / "stage3_residual.parquet")
    tables = {
        "stage3_residual.csv": describe(r),
        "stage3_daily_link.csv": links(data, r),
        "stage3_fair_test.csv": fair_tests(p, r),
        "stage3_out_of_sample.csv": pd.concat([score_oos(out_of_sample(data, p, r, h), h) for h in (21, 5, 1)], ignore_index=True),
    }
    for name, t in tables.items():
        t.to_csv(TABLES / name, index=False, float_format="%.6g")
        print(name), print(t.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
