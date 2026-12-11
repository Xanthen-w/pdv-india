"""Stage 4 after the main sample, on Dhan's data: uv run python -m pdv_india.stage4_after_aug

Rules: docs/stage4_after_aug_rules.md (written before this was run). Runs version 1 and hold to expiry, exactly as
in stage4.py, on the weeks after the DuckDB data ends. Missing prices of strikes outside Dhan's window are filled
with Black-76 at the implied volatility of the nearest strike that has prices.
"""
import numpy as np
import pandas as pd

from . import config, costs as fees, stage4
from .pricing import implied_vol, price

TABLES = stage4.TABLES
DUCKDB_END = pd.Timestamp("2026-08-21")
TEST_START = pd.Timestamp("2026-08-19")      # first week entered after the DuckDB data: entered 19 Aug, exits 24 Aug
OVERLAP = (pd.Timestamp("2026-07-08"), pd.Timestamp("2026-08-12"))
RUNS = {"version 1": stage4.Setup(), "hold to expiry": stage4.Setup(to_expiry=True)}


def fill_missing(opts: pd.DataFrame, m: stage4.Market) -> pd.DataFrame:
    """Black-76 prices for every missing call or put of a strike seen in that contract, one row each."""
    rows = []
    for e, g in opts.groupby("expiry"):
        strikes = np.sort(g["strike"].unique())
        e_eff = m.effective(e)
        for day in np.sort(g["date"].unique()):
            day = pd.Timestamp(day)
            t = m.years_left(day, e_eff)
            if t <= 0:
                continue
            r = float(m.rate[day])
            f = m.forward(day, e, t, r)
            have = [k for k in m.strikes[(day, e)] if (day, e, k, True) in m.px and (day, e, k, False) in m.px]
            if not np.isfinite(f) or not have:
                continue
            have = np.array(have)
            for k in strikes:
                for call in (True, False):
                    if (day, e, k, call) in m.px:
                        continue
                    ref = have[np.argmin(np.abs(have - k))]
                    otm_call = bool(ref >= f)
                    vol = implied_vol(m.px[(day, e, ref, otm_call)], f, ref, t, r, otm_call)
                    if np.isnan(vol):
                        vol = implied_vol(m.px[(day, e, ref, not otm_call)], f, ref, t, r, not otm_call)
                    if np.isnan(vol):
                        continue
                    rows.append({"date": day, "expiry": e, "strike": k, "call": call,
                                 "price": price(f, k, t, r, vol, call), "ref_strike": ref, "fill_vol": vol,
                                 "forward": f})
    return pd.DataFrame(rows)


def load_market(fill: bool = True) -> tuple[stage4.Market, pd.DataFrame]:
    opts = pd.read_parquet(config.PROCESSED / "dhan_options_daily.parquet")
    ds = pd.read_parquet(config.PROCESSED / "dhan_spot.parquet").set_index("date")
    daily = pd.read_parquet(config.PROCESSED / "daily.parquet")
    nifty = daily[daily["index_name"] == "nifty"].set_index("date")["close"]
    close = nifty.combine_first(ds["close"])
    cal = close.index[~close.index.isin(stage4.MUHURAT)]
    rates = pd.read_parquet(config.PROCESSED / "rates.parquet").set_index("date")["r"]
    rates = rates.reindex(rates.index.union(cal)).ffill()    # 4-10 Dec: the 2 Dec auction (rule: last auction)
    m = stage4.Market(opts, ds["spot"], rates, cal, close)
    if not fill:
        return m, pd.DataFrame()
    f = fill_missing(opts, m)
    filled = pd.concat([opts.assign(filled=False), f[["date", "expiry", "strike", "call", "price"]].assign(filled=True)],
                       ignore_index=True)
    return stage4.Market(filled, ds["spot"], rates, cal, close), f


def fills_used(r: pd.DataFrame, f: pd.DataFrame, m: stage4.Market) -> pd.DataFrame:
    """Filled prices that each week actually used (held strike, days from entry to exit)."""
    out = []
    for w in r[r["status"] == "ok"].itertuples():
        days = m.days[(m.days >= w.entry) & (m.days <= w.exit)]
        u = f[(f["expiry"] == w.expiry) & (f["strike"] == w.strike) & f["date"].isin(days)]
        out.append(u.assign(signal=w.signal))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def t_stat(x: pd.Series) -> dict:
    se = x.std(ddof=1) / np.sqrt(len(x))
    return {"avg_pct": x.mean(), "se_pct": se, "t": x.mean() / se if se > 0 else np.nan}


def summary(r: pd.DataFrame, label: str) -> dict:
    b = r[r["status"] == "ok"]
    s = stage4.score(b["pnl_pct"], b["pnl"], pd.Series(True, index=b.index), b["entry"])
    parts = {c: b[c].sum() for c in ("gross", "delta", "gamma", "theta", "vega", "unexplained", "costs", "pnl")}
    return {"sample": label, **s, **t_stat(b["pnl_pct"]), **parts}


def main():
    cost_table = fees.read_costs()
    m, f = load_market()
    weeks = stage4.week_list(m)
    print(weeks[["signal", "entry", "exit", "held", "status"]].to_string(index=False))
    tables, week_rows = {}, []
    for name, setup in RUNS.items():
        r = stage4.run_all(weeks, m, setup, cost_table)
        print(f"\n{name}: status", r["status"].value_counts().to_dict())
        used = fills_used(r, f, m)
        filled_weeks = set(used["signal"]) if len(used) else set()
        r["uses_fill"] = r["signal"].isin(filled_weeks)
        test = r[r["entry"] >= TEST_START]
        after = r[r["exit"] > config.MAIN_SAMPLE_END]
        rows = [summary(test, "test: entered from 19 Aug 2026"),
                summary(after, "all weeks after the main sample"),
                summary(test[~test["uses_fill"]], "check: test weeks without filled prices")]
        tables[name] = pd.DataFrame(rows).assign(version=name)
        week_rows.append(r.assign(version=name))
        if name == "version 1":
            tables["fills"] = used
    allw = pd.concat(week_rows, ignore_index=True)
    weeks_out = allw[allw["status"] == "ok"][["version", "signal", "entry", "exit", "strike", "entry_spot",
                                               "entry_straddle", "entry_iv", "gross", "theta", "gamma", "vega",
                                               "unexplained", "costs", "pnl", "pnl_pct", "uses_fill"]]

    # data check: the six weeks in both sources, version 1
    duck = pd.read_parquet(config.PROCESSED / "stage4_weeks.parquet")
    duck = duck[(duck["status"] == "ok") & duck["entry"].between(*OVERLAP)]
    dh = allw[(allw["version"] == "version 1") & (allw["status"] == "ok") & allw["entry"].between(*OVERLAP)]
    ov = duck[["signal", "entry", "strike", "entry_straddle", "pnl"]].merge(
        dh[["signal", "strike", "entry_straddle", "pnl"]], on="signal", suffixes=("_duckdb", "_dhan"))
    ov["pnl_diff"] = ov["pnl_dhan"] - ov["pnl_duckdb"]

    summ = pd.concat([tables["version 1"], tables["hold to expiry"]], ignore_index=True)
    out = {"summary": summ, "weeks": weeks_out, "overlap": ov, "fills": tables["fills"]}
    for name, t in out.items():
        t.to_csv(TABLES / f"stage4_after_aug_{name}.csv", index=False)
        print(f"\n== {name}\n{t.round(4).to_string(index=False)}")
    print("\nfilled prices in the whole table:", len(f))


if __name__ == "__main__":
    main()
