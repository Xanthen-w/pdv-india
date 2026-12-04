"""Stage 2: uv run python -m pdv_india.stage2 (rules in docs/stage2_rules.md)"""
import numpy as np
import pandas as pd
from scipy import stats

from . import metrics
from .baselines import har_inputs, ols_predict
from .events import event_features, expiry_days, read_events
from .model import features, fit
from .realized import future_variance
from .stage1 import COVID, FLOOR, TABLES, TEST_END, TEST_START, Data
from .walkforward import run

TRAIN_START, GAP_START = "2015-01-09", "2011-01-03"
BREAK = pd.Timestamp("2024-11-20")
BONFERRONI = 0.05 / 21
CASES = [("VIX", "nifty", "vix", 1)] + [(f"{n} {h}d", n, "rv", h) for n in ("nifty", "banknifty") for h in (1, 5, 21)]


def overnight_matrix(daily: pd.DataFrame, name: str, x: pd.DataFrame) -> pd.DataFrame:
    """Same shape as x, holding overnight returns only. Days before 2011 count as zero."""
    d = daily[daily["index_name"] == name].set_index("date").sort_index()
    gap = (d["open"] / d["close"].shift(1) - 1).where(d.index >= GAP_START, 0.0).fillna(0.0)
    values = gap.to_numpy()[1:]
    windows = np.lib.stride_tricks.sliding_window_view(values, x.shape[1])[:, ::-1]
    return pd.DataFrame(windows, index=d.index[x.shape[1]:]).loc[x.index]


def target(data: Data, name, kind, h):
    var = data.var(name, "var_total")
    if kind == "vix":
        y = data.close("vix") / 100
        end, yesterday = pd.Series(y.index, index=y.index), y.shift(1)
    else:
        f = future_variance(var, h)
        y, end = np.sqrt(f["target_var"]), f["target_end"]
        yesterday = np.sqrt(var.rolling(h).mean() * 252)
    return y, end, yesterday, har_inputs(var)


def forecasts(data: Data, name, kind, h) -> pd.DataFrame:
    x = data.x(name)
    gapx = overnight_matrix(data.daily, name, x)
    y, end, yesterday, har = target(data, name, kind, h)
    ok = y.notna() & y.index.isin(x.index) & har.reindex(y.index).notna().all(axis=1) & yesterday.notna()
    ok &= y.index >= TRAIN_START
    y_ok, end = y[ok], end.where(ok)
    ev = event_features(x.index, name, kind, h)
    cache = {}

    def blocks(train, test, cutoff):
        """Base, gap and event inputs; kernels fitted once per month."""
        if cutoff not in cache:
            cache.clear()
            theta = fit(x.loc[train], y_ok.loc[train]).theta
            both = train.append(test)
            xv, gv = x.loc[both].to_numpy(), gapx.loc[both].to_numpy()
            r1, s = features(xv, xv**2, theta)
            g1, gs = features(gv, gv**2, theta)
            b = {"base": np.column_stack([r1, s]), "gap": np.column_stack([g1, gs]), "events": ev.loc[both].to_numpy()}
            cache[cutoff] = {k: (v[: len(train)], v[len(train):]) for k, v in b.items()}
        return cache[cutoff]

    def linear(*names):
        def go(train, test, cutoff):
            b = blocks(train, test, cutoff)
            return ols_predict(np.hstack([b[n][0] for n in names]), y_ok.loc[train], np.hstack([b[n][1] for n in names]))
        return go

    models = {
        "PDV": linear("base"), "PDV + gap": linear("base", "gap"), "PDV + events": linear("base", "events"),
        "PDV + both": linear("base", "gap", "events"),
        "HAR": lambda tr, te, c: ols_predict(har.loc[tr].to_numpy(), y_ok.loc[tr], har.loc[te].to_numpy()),
        "Same as yesterday": lambda tr, te, c: yesterday.loc[te],
        "Training average": lambda tr, te, c: np.full(len(te), y_ok.loc[tr].mean()),
    }
    out = run(models, end, TRAIN_START, TEST_START, TEST_END)
    out.insert(0, "target", y_ok.loc[out.index])
    return out


def score(fc: pd.DataFrame, h: int) -> pd.DataFrame:
    y, lags = fc["target"], max(21, 2 * h)
    f = {m: fc[m].clip(lower=FLOOR) for m in fc if m != "target"}
    q = {m: metrics.qlike_loss(y**2, v**2) for m, v in f.items()}
    rows = []
    for m, v in f.items():
        row = {"model": m, "days": len(y), "r2": metrics.r2(y, v), "r2_vs_train_avg": metrics.r2_vs(y, v, f["Training average"]), "rmse": metrics.rmse(y, v),
               "qlike": q[m].mean(), "floored": int((fc[m] < FLOOR).sum()), "bias": float((v - y).mean())}
        if m != "PDV":
            row["dm_se"], row["p_se"] = metrics.diebold_mariano((y - v) ** 2, (y - f["PDV"]) ** 2, lags, h)
            row["dm_qlike"], row["p_qlike"] = metrics.diebold_mariano(q[m], q["PDV"], lags, h)
        if m.startswith("PDV +"):
            row["cw"], row["p_cw"] = metrics.clark_west(y, f["PDV"], v, lags)
        rows.append(row)
    return pd.DataFrame(rows)


def event_effects(preds: dict) -> pd.DataFrame:
    """Average log(actual / plain PDV forecast) on event days, 1-day volatility."""
    rows = []
    for name in ("nifty", "banknifty"):
        fc = preds[f"{name} 1d"]
        full = pd.DatetimeIndex(Data_calendar[name])
        day = pd.Series(full[full.get_indexer(fc.index) + 1], index=fc.index)  # the day being predicted
        err = np.log(fc["target"] / fc["PDV"].clip(lower=FLOOR))
        ev, ex = read_events(), expiry_days(full, name)
        done = ev[~((ev["event"] == "rbi") & ev["known_until"].notna())]
        groups = {e: set(done.loc[done["event"] == e, "date"]) for e in ("rbi", "rbi_surprise", "budget", "election")}
        groups |= {f"{k} expiry": set(ex.loc[ex["kind"] == k, "date"]) for k in ("monthly", "weekly")}
        any_event = set().union(*groups.values())
        groups["no event"] = set(day) - any_event
        for g, dates in groups.items():
            e = err[day.isin(dates)]
            se = e.std(ddof=1) / np.sqrt(len(e)) if len(e) > 1 else np.nan
            rows.append({"index": name, "event": g, "days": len(e), "avg_log_error": e.mean(), "se": se})
    return pd.DataFrame(rows)


Data_calendar = {}


def wald_break(y, r1, s, after, lags):
    """Wald test that all three coefficients are unchanged, with HAC errors."""
    d = after.astype(float)
    base = np.column_stack([np.ones(len(y)), r1, s])
    z = np.hstack([base, base * d[:, None]])
    beta, *_ = np.linalg.lstsq(z, y, rcond=None)
    u = z * (y - z @ beta)[:, None]
    meat = u.T @ u
    for k in range(1, min(lags, len(y) - 1) + 1):
        g = u[k:].T @ u[:-k]
        meat += (1 - k / (lags + 1)) * (g + g.T)
    bread = np.linalg.inv(z.T @ z)
    cov = bread @ meat @ bread
    c, v = beta[3:], cov[3:, 3:]
    w = float(c @ np.linalg.solve(v, c))
    return w, float(stats.chi2.sf(w, 3)), beta


def break_test(data: Data, name, kind, h) -> list[dict]:
    x = data.x(name)
    y, end, _, _ = target(data, name, kind, h)
    ok = y.notna() & y.index.isin(x.index) & (y.index >= TRAIN_START) & (end <= pd.Timestamp(TEST_END))
    y, end = y[ok], end[ok]
    pre = y.index[end < BREAK]
    m = fit(x.loc[pre], y.loc[pre])
    r1, s = features(x.loc[y.index].to_numpy(), x.loc[y.index].to_numpy() ** 2, m.theta)
    frame = pd.DataFrame({"y": y, "end": end, "r1": r1, "s": s}, index=y.index)
    lags = max(21, 2 * h)
    cal = y.index

    def one(d):
        lo, hi = d - pd.DateOffset(months=20), d + pd.DateOffset(months=20)
        w = frame[(frame.index >= lo) & (frame.index < hi)]
        w = w[~((w.index < d) & (w["end"] >= d))]
        after = (w.index >= d)
        stat, p, beta = wald_break(w["y"].to_numpy(), w["r1"].to_numpy(), w["s"].to_numpy(), after, lags)
        fitted = m.beta[0] + m.beta[1] * w["r1"] + m.beta[2] * w["s"]
        err = np.log(w["y"] / fitted.clip(lower=FLOOR))
        covid = bool((w.index >= COVID[0]).any() and ((w.index >= COVID[0]) & (w.index <= COVID[1])).any())
        return {"date": d, "wald": stat, "p": p, "shift_log": err[after].mean() - err[~after].mean(), "covid": covid, "days": len(w),
                **{f"b{i}_before": beta[i] for i in range(3)}, **{f"b{i}_after": beta[i] + beta[i + 3] for i in range(3)}}

    real = {**one(BREAK), "fake": False}
    firsts = cal.to_series().groupby(cal.to_period("M")).first()
    fakes = [d for d in firsts if d - pd.DateOffset(months=20) >= pd.Timestamp(TRAIN_START) and d + pd.DateOffset(months=20) <= BREAK]
    return [real] + [{**one(d), "fake": True} for d in fakes]


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    data, scores, preds = Data(), [], {}
    for name in ("nifty", "banknifty"):
        Data_calendar[name] = data.close(name).index
    for label, name, kind, h in CASES:
        fc = forecasts(data, name, kind, h)
        preds[label] = fc
        keep = (fc.index < COVID[0]) | (fc.index > COVID[1])
        scores += [score(fc, h).assign(group="main", case=label), score(fc[keep], h).assign(group="without COVID", case=label)]
        print("done:", label, len(fc), flush=True)
    s = pd.concat(scores, ignore_index=True)
    first = ["group", "case", "model"]
    s[first + [c for c in s if c not in first]].to_csv(TABLES / "stage2_scores.csv", index=False, float_format="%.6g")
    event_effects(preds).to_csv(TABLES / "stage2_event_days.csv", index=False, float_format="%.6g")
    rows = []
    for label, name, kind, h in [c for c in CASES if c[3] < 21]:
        rows += [{"case": label, **r} for r in break_test(data, name, kind, h)]
    b = pd.DataFrame(rows)
    b.to_csv(TABLES / "stage2_break.csv", index=False, float_format="%.6g")
    for case, g in b.groupby("case", sort=False):
        r, f = g[~g["fake"]].iloc[0], g[g["fake"]]
        nc = f[~f["covid"]]
        print(case, "wald %.1f p %.3g" % (r["wald"], r["p"]), "fakes", len(f), "share larger %.2f" % (f["wald"] > r["wald"]).mean(),
              "no covid", len(nc), "share larger %.2f" % ((nc["wald"] > r["wald"]).mean() if len(nc) else np.nan), "shift %.3f" % r["shift_log"])


if __name__ == "__main__":
    main()
