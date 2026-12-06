"""Robustness: rerun the key tests with the two-exponential kernel.

uv run python -m pdv_india.robustness (rules in docs/robustness_rules.md).
Needs the Stage 1 forecasts and the Stage 4 weeks. Main results are not changed.
"""
import numpy as np
import pandas as pd

from . import config, metrics, stage3, stage4
from .metrics import r2, rmse
from .model import fit, return_matrix
from .stage1 import TABLES, Data, cases, forecasts, score
from .us_check import load_us

KERNEL = "exp2"
OUT = config.PROCESSED / "robustness_exp2_forecasts.parquet"


def us_check() -> pd.DataFrame:
    spx, vix = load_us()
    x = return_matrix(spx)
    y = vix.reindex(x.index)
    x, y = x[y.notna()], y.dropna()
    tr, te = slice("2000-01-01", "2018-12-31"), slice("2019-01-01", "2022-05-15")
    rows = []
    for kernel in ("tspl", KERNEL):
        f = fit(x.loc[tr], y.loc[tr], kernel=kernel)
        rows.append({"kernel": kernel, "train_r2": r2(y.loc[tr], f.predict(x.loc[tr])),
                     "test_r2": r2(y.loc[te], f.predict(x.loc[te])), "test_rmse": rmse(y.loc[te], f.predict(x.loc[te])),
                     **{k: float(v) for k, v in f.params().items()}})
    return pd.DataFrame(rows)


def exp2_forecasts(data: Data) -> pd.DataFrame:
    """Walk-forward two-exponential PDV forecasts for the Stage 1 main cases."""
    parts = []
    for group, label, name, kw in cases():
        if group != "main":
            continue
        fc = forecasts(data, name, **kw, kernel=KERNEL, only=["PDV"])
        parts.append(fc.reset_index(names="date").assign(case=label))
        print("done:", label, len(fc), flush=True)
    return pd.concat(parts, ignore_index=True).rename(columns={"PDV": "PDV exp2"})


def stage1_compare(p: pd.DataFrame, alt: pd.DataFrame) -> pd.DataFrame:
    """Scores with the two-exponential PDV in place of TSPL, plus a direct test of one against the other."""
    rows = []
    for label, g in p.groupby("case", sort=False):
        h = 1 if label == "VIX" else int(label.split()[1][:-1])
        a = alt[alt["case"] == label].set_index("date")
        fc = g.set_index("date").drop(columns=["group", "case"])
        if not fc.index.equals(a.index) or not np.allclose(fc["target"], a["target"]):
            raise ValueError(f"dates or targets differ for {label}")
        swapped = fc.assign(PDV=a["PDV exp2"])
        s_main, s_alt = score(fc, h).set_index("model"), score(swapped, h).set_index("model")
        y, lags = fc["target"], max(21, 2 * h)
        f_t, f_e = fc["PDV"].clip(lower=0.01), a["PDV exp2"].clip(lower=0.01)
        dm_se, p_se = metrics.diebold_mariano((y - f_e) ** 2, (y - f_t) ** 2, lags, h)
        dm_q, p_q = metrics.diebold_mariano(metrics.qlike_loss(y**2, f_e**2), metrics.qlike_loss(y**2, f_t**2), lags, h)
        rank = lambda s: " > ".join(s.drop(index="Training average").sort_values("r2", ascending=False).index)
        rows.append({"case": label, "r2_tspl": s_main.loc["PDV", "r2"], "r2_exp2": s_alt.loc["PDV", "r2"],
                     "qlike_tspl": s_main.loc["PDV", "qlike"], "qlike_exp2": s_alt.loc["PDV", "qlike"],
                     "dm_se_exp2_vs_tspl": dm_se, "p_se": p_se, "dm_qlike_exp2_vs_tspl": dm_q, "p_qlike": p_q,
                     "ranking_tspl": rank(s_main), "ranking_exp2": rank(s_alt),
                     "same_ranking": rank(s_main) == rank(s_alt)})
    return pd.DataFrame(rows)


def swapped_forecasts(p: pd.DataFrame, alt: pd.DataFrame) -> pd.DataFrame:
    m = p.merge(alt[["date", "case", "PDV exp2"]], on=["date", "case"], how="left", validate="one_to_one")
    if m["PDV exp2"].isna().any():
        raise ValueError("missing two-exponential forecasts")
    return m.assign(PDV=m["PDV exp2"]).drop(columns="PDV exp2")


def stage3_rerun(data: Data, p_alt: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    r = stage3.residual(p_alt)
    fair = stage3.fair_tests(p_alt, r)
    oos = pd.concat([stage3.score_oos(stage3.out_of_sample(data, p_alt, r, h), h) for h in (21, 5, 1)], ignore_index=True)
    return r, fair, oos


def stage4_timing(r_alt: pd.DataFrame) -> pd.DataFrame:
    weeks = pd.read_parquet(config.PROCESSED / "stage4_weeks.parquet")
    every = weeks[(weeks["status"] == "ok") & weeks["main"]]
    res = stage4.residuals()
    sig = pd.DataFrame({
        "pdv": stage4.above_earlier_median(np.log(r_alt["vix"] / r_alt["pred"]), every["signal"]),
        "har": stage4.above_earlier_median(res["har"], every["signal"]),
    })
    t = stage4.timing(every, sig)
    t["signal"] = t["signal"].replace({"PDV residual": "PDV exp2 residual"})
    v = stage4.versions(every, sig)
    s = stage4.summarise({"every week": v["every week"], "PDV exp2 residual": v["PDV residual"]})
    agree = stage4.above_earlier_median(res["pdv"], every["signal"]).eq(sig["pdv"]).mean()
    s["signal_agrees_with_tspl"] = [np.nan, agree]
    return pd.concat([t.assign(table="timing"), s.assign(table="summary")], ignore_index=True)


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    data = Data()
    tables = {"robustness_us.csv": us_check()}
    alt = exp2_forecasts(data)
    alt.to_parquet(OUT, index=False)
    p = stage3.stage1_forecasts()
    tables["robustness_stage1.csv"] = stage1_compare(p, alt)
    p_alt = swapped_forecasts(p, alt)
    r_alt, tables["robustness_stage3_fair.csv"], tables["robustness_stage3_oos.csv"] = stage3_rerun(data, p_alt)
    r_main = stage3.residual(p)
    tables["robustness_residual.csv"] = pd.DataFrame([{
        "corr_e_tspl_e_exp2": r_main["e"].corr(r_alt["e"]),
        "mean_e_tspl": r_main["e"].mean(), "mean_e_exp2": r_alt["e"].mean(),
        "sd_e_tspl": r_main["e"].std(), "sd_e_exp2": r_alt["e"].std(),
        "half_life_tspl": stage3.half_life(r_main["e"])[1], "half_life_exp2": stage3.half_life(r_alt["e"])[1],
    }])
    tables["robustness_stage4.csv"] = stage4_timing(r_alt)
    for name, t in tables.items():
        t.to_csv(TABLES / name, index=False, float_format="%.6g")
        print(f"\n== {name}\n{t.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
