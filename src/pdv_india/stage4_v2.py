"""Stage 4, version 2: the fixes from the diagnosis, and a walk-forward choice among them.

uv run python -m pdv_india.stage4_v2 (rules in docs/stage4_v2_rules.md, written before any result).
Needs the processed option tables and rates. Version 1 results are not changed.
"""
import numpy as np
import pandas as pd
from scipy import stats

from . import config, costs as fees, metrics, stage4
from .stage4 import TABLES, Setup

LOOKBACK = 104   # finished weeks used by the walk-forward choice (2 years)
HAC_LAGS = stage4.HAC_LAGS

MENU = {
    "v1: daily hedge, exit early": Setup(),
    "daily hedge, to expiry": Setup(to_expiry=True),
    "band 0.25, exit early": Setup(band=0.25),
    "band 0.25, to expiry": Setup(band=0.25, to_expiry=True),
    "band 0.5, exit early": Setup(band=0.5),
    "band 0.5, to expiry": Setup(band=0.5, to_expiry=True),
    "no hedge, exit early": Setup(hedge=False),
    "no hedge, to expiry": Setup(hedge=False, to_expiry=True),
}
V1 = "v1: daily hedge, exit early"


def walk_forward(pct: pd.DataFrame, lookback=LOOKBACK) -> pd.Series:
    """For each week (rows in date order), the version with the best average over the previous `lookback` weeks.

    Each week ends at or before the next signal close, so every earlier week is finished when the choice is made.
    Ties go to the earlier version in the menu. Weeks without enough history get NaN.
    """
    choice = pd.Series(np.nan, index=pct.index, dtype=object)
    for i in range(lookback, len(pct)):
        past = pct.iloc[i - lookback:i].mean()
        choice.iloc[i] = past.idxmax()
    return choice


def difference_test(a: np.ndarray, b: np.ndarray, lags=HAC_LAGS) -> tuple[float, float, float]:
    """Average of a - b, its HAC t-statistic and two-sided p-value."""
    d = np.asarray(a, float) - np.asarray(b, float)
    t = d.mean() / np.sqrt(metrics.newey_west_variance(d, lags))
    return float(d.mean()), float(t), float(2 * stats.norm.sf(abs(t)))


def full_sample(runs: dict) -> pd.DataFrame:
    rows = []
    for name, r in runs.items():
        for label, d in (("all", r), ("without 20 Feb - 30 Jun 2020", r[~r["covid"]])):
            s = stage4.score(d["pnl_pct"], d["pnl"], pd.Series(True, index=d.index), d["entry"])
            rows.append({"version": name, "sample": label, **s,
                         "avg_gross": d["gross"].mean(), "avg_costs": d["costs"].mean(),
                         "avg_cost_options": (d["fees_options"] + d["spread_options"]).mean(),
                         "avg_cost_hedge": (d["fees_hedge"] + d["spread_hedge"]).mean(),
                         "hedge_trades_per_week": d["hedge_trades"].mean(),
                         **{c: d[c].sum() for c in ("theta", "gamma", "vega", "delta", "unexplained")}})
    return pd.DataFrame(rows)


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    m = stage4.load_market()
    cost_table = fees.read_costs()
    weeks = stage4.week_list(m)
    runs = {}
    for name, s in MENU.items():
        r = stage4.run_all(weeks, m, s, cost_table)
        runs[name] = r[(r["status"] == "ok") & r["main"]].set_index("signal").sort_index()
        print("done:", name, len(runs[name]), flush=True)

    common = sorted(set.intersection(*(set(r.index) for r in runs.values())))
    runs = {k: r.loc[common].reset_index() for k, r in runs.items()}
    print("weeks in every version:", len(common))

    tables = {"full_sample": full_sample(runs)}

    pct = pd.DataFrame({k: r["pnl_pct"].to_numpy() for k, r in runs.items()}, index=pd.DatetimeIndex(common))
    pts = pd.DataFrame({k: r["pnl"].to_numpy() for k, r in runs.items()}, index=pct.index)
    entry = pd.Series(runs[V1]["entry"].to_numpy(), index=pct.index)
    choice = walk_forward(pct)
    live = choice.notna()
    idx = np.arange(len(pct))[live.to_numpy()]
    cols = [pct.columns.get_loc(c) for c in choice[live]]
    wf_pct = pd.Series(pct.to_numpy()[idx, cols], index=pct.index[live])
    wf_pts = pd.Series(pts.to_numpy()[idx, cols], index=pct.index[live])
    v1_pct, v1_pts = pct.loc[live, V1], pts.loc[live, V1]
    every = pd.Series(True, index=wf_pct.index)
    rows = []
    for label, a, b in (("walk-forward choice", wf_pct, wf_pts), ("v1 on the same weeks", v1_pct, v1_pts)):
        rows.append({"series": label, "first_week": wf_pct.index[0].date(), **stage4.score(a, b, every, entry[live])})
    mean_d, t, p = difference_test(wf_pct, v1_pct)
    wf = pd.DataFrame(rows)
    wf["diff_pct_vs_v1"] = [mean_d, np.nan]
    wf["t_hac"] = [t, np.nan]
    wf["p_value"] = [p, np.nan]
    tables["walk_forward"] = wf
    tables["walk_forward_choices"] = (choice[live].value_counts().rename_axis("version").reset_index(name="weeks"))
    tables["walk_forward_weeks"] = pd.DataFrame({"signal": wf_pct.index, "chosen": choice[live].to_numpy(),
                                                 "pnl_pct": wf_pct.to_numpy(), "pnl": wf_pts.to_numpy(),
                                                 "v1_pnl_pct": v1_pct.to_numpy()})

    for name, t in tables.items():
        t.to_csv(TABLES / f"stage4_v2_{name}.csv", index=False, float_format="%.6g")
        with pd.option_context("display.width", 250, "display.max_columns", 40):
            print(f"\n== {name}\n{t.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
