"""Measured bid-ask spreads against the assumed ones (rules: docs/stage4_monthly_rules.md, "Spread check").

uv run python -m pdv_india.spread_check. Needs the tick tables (2025 to 2 Jul 2026), the weekly backtest
(stage4_weeks.parquet) and the monthly backtest (stage4_monthly.parquet).

The weekly version 1 trades of 2025-2026 are rerun with the monthly engine, which gives the same numbers as the
weekly engine (tests/test_stage4_monthly.py), once with the assumed spread and once with half the measured spread.
"""
import numpy as np
import pandas as pd

from . import config, costs as fees, stage4, stage4_monthly as sm

TABLES = stage4.TABLES
START = pd.Timestamp("2025-01-01")


def assumed_full(price):
    return np.maximum(0.5, 0.01 * np.asarray(price))


def trade_quotes(trades: pd.DataFrame, quotes: pd.DataFrame, label: str) -> pd.DataFrame:
    """Measured and assumed spread at every option trade (entry and exit, call and put)."""
    rows = []
    for r in trades.itertuples():
        for day in (r.entry, r.exit):
            for call in (True, False):
                rows.append({"trade": label, "signal": r.signal, "date": day, "expiry": r.expiry,
                             "strike": r.strike, "call": call})
    d = pd.DataFrame(rows).merge(quotes, on=["date", "expiry", "strike", "call"], how="left")
    d["usable"] = (d["bid"] > 0) & (d["ask"] > d["bid"])
    d["mid"] = 0.5 * (d["bid"] + d["ask"])
    d["spread"] = (d["ask"] - d["bid"]).where(d["usable"])
    d["spread_pct_mid"] = 100 * d["spread"] / d["mid"]
    d["assumed"] = assumed_full(d["price"])
    d["assumed_pct"] = 100 * d["assumed"] / d["price"]
    return d


def summary(d: pd.DataFrame, by: list) -> pd.DataFrame:
    u = d[d["usable"]]
    g = u.groupby(by)
    out = pd.DataFrame({
        "trades": d.groupby(by).size(), "usable": g.size(),
        "median_spread": g["spread"].median(), "p90_spread": g["spread"].quantile(0.9),
        "median_assumed": g["assumed"].median(),
        "median_spread_pct": g["spread_pct_mid"].median(), "p90_spread_pct": g["spread_pct_mid"].quantile(0.9),
        "median_assumed_pct": g["assumed_pct"].median(),
        "share_wider_than_assumed": g.apply(lambda x: (x["spread"] > x["assumed"]).mean(), include_groups=False),
    })
    return out.reset_index()


def weekly_market(quotes: dict, fut_by_day: dict) -> sm.MonthlyMarket:
    m = stage4.load_market()
    opts = pd.read_parquet(config.PROCESSED / "options_daily.parquet")
    pairs = opts[["date", "expiry"]].drop_duplicates()
    fq = {(d, e): fut_by_day[d] for d, e in zip(pairs["date"], pairs["expiry"]) if d in fut_by_day}
    return sm.MonthlyMarket(opts, m.spot, m.rate, m.calendar, m.close, {}, quotes, fq)


def rerun(trades, m, cost_table, label):
    rows = []
    for w in trades.itertuples():
        lot = fees.lot_size(w.expiry_eff, w.monthly)
        a = sm.run_month(w, m, sm.MSetup(), cost_table, lot)
        b = sm.run_month(w, m, sm.MSetup(measured_spread=True), cost_table, lot)
        rows.append({"trades": label, "signal": w.signal, "entry": w.entry, "pnl_assumed": a["pnl"],
                     "pnl_measured": b["pnl"], "spread_options_assumed": a["spread_options"],
                     "spread_options_measured": b["spread_options"], "spread_hedge_assumed": a["spread_hedge"],
                     "spread_hedge_measured": b["spread_hedge"], "quotes_used": b["measured_quotes"],
                     "quotes_missing": b["measured_fallbacks"]})
    return pd.DataFrame(rows)


def main():
    p = config.PROCESSED
    q = pd.read_parquet(p / "tick_options_daily.parquet")
    tf = pd.read_parquet(p / "tick_futures_daily.parquet")
    quotes = dict(zip(zip(q["date"], q["expiry"], q["strike"], q["call"]), zip(q["bid"], q["ask"])))
    fut_by_day = {d: (b, a) for d, b, a in zip(tf["date"], tf["bid"], tf["ask"]) if b > 0 and a > b}
    cost_table = fees.read_costs()

    weeks = pd.read_parquet(p / "stage4_weeks.parquet")
    weeks = weeks[(weeks["status"] == "ok") & weeks["main"] & (weeks["entry"] >= START)]
    months = pd.read_parquet(p / "stage4_monthly.parquet")
    months = months[(months["status"] == "ok") & months["main"] & (months["entry"] >= START)]

    d = pd.concat([trade_quotes(weeks, q, "weekly"), trade_quotes(months, q, "monthly")], ignore_index=True)
    d["year"] = d["date"].dt.year
    cal = stage4.load_market().calendar
    d["days_left"] = cal.searchsorted(d["expiry"], "right") - cal.searchsorted(d["date"], "right")
    tables = {"by_trade": summary(d, ["trade"]), "by_year": summary(d, ["trade", "year"]),
              "by_days_left": summary(d.assign(days_left=d["days_left"].clip(upper=6)), ["trade", "days_left"])}
    fs = tf.dropna(subset=["bid", "ask"])
    tables["futures"] = pd.DataFrame([{"days": len(tf), "usable": len(fs),
                                       "median_spread": (fs["ask"] - fs["bid"]).median(),
                                       "p90_spread": (fs["ask"] - fs["bid"]).quantile(0.9), "assumed": 1.0}])

    # weekly version 1, 2025-2026 weeks: assumed against measured spread
    wk = stage4.week_list(stage4.load_market()).set_index("signal")
    wtr = weeks.drop(columns=["exit", "entry"]).join(wk[["entry", "exit", "expiry_eff", "monthly"]], on="signal")
    wm = weekly_market(quotes, fut_by_day)
    r_w = rerun(wtr, wm, cost_table, "weekly v1")
    check = np.abs(r_w["pnl_assumed"].to_numpy() - weeks["pnl"].to_numpy()).max()
    print("weekly rerun reproduces stage4 P&L, largest gap:", check)
    mm = sm.load_market(True)
    mt = sm.month_list(mm, sm.monthly_expiries(mm)).set_index("signal")
    mtr = months[["signal", "strike"]].join(mt, on="signal")
    r_m = rerun(mtr, mm, cost_table, "monthly")
    r = pd.concat([r_w, r_m], ignore_index=True)
    tables["rerun_trades"] = r
    tables["rerun"] = r.groupby("trades").agg(
        n=("signal", "size"), avg_pnl_assumed=("pnl_assumed", "mean"), avg_pnl_measured=("pnl_measured", "mean"),
        avg_spread_options_assumed=("spread_options_assumed", "mean"),
        avg_spread_options_measured=("spread_options_measured", "mean"),
        avg_spread_hedge_assumed=("spread_hedge_assumed", "mean"),
        avg_spread_hedge_measured=("spread_hedge_measured", "mean"),
        quotes_used=("quotes_used", "sum"), quotes_missing=("quotes_missing", "sum")).reset_index()
    for name, t in tables.items():
        t.to_csv(TABLES / f"spread_check_{name}.csv", index=False, float_format="%.6g")
        if name != "rerun_trades":
            with pd.option_context("display.width", 250, "display.max_columns", 30):
                print(f"\n== {name}\n{t.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
