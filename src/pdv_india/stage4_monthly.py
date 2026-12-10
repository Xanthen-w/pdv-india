"""Stage 4, monthly straddle: the design approved on 3 Dec 2026 (rules in docs/stage4_monthly_rules.md).

uv run python -m pdv_india.stage4_monthly. Needs the processed GFDL option and futures tables (folder 1,
2020-2024), the tick tables (folder 3, 2025 to 2 Jul 2026) if built, spot, rates and the Stage 1 forecasts.

The position is a list of legs (strike, call or put, quantity; negative = sold): the short straddle, plus
long wings in the wings check. P&L is for one unit of the index; a positive number is a gain.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config, costs as fees, expiry, metrics, stage4
from .pricing import greeks, implied_vol, price

TABLES = stage4.TABLES
EXIT_BEFORE = 5          # exit the close 5 trading days before expiry
WING = 0.05              # wings at F x 1.05 and F x 0.95
PERIODS, BLOCK, HAC_LAGS = 12, 3, 3
MIN_HELD = stage4.MIN_HELD


@dataclass(frozen=True)
class MSetup:
    spread_mult: float = 1.0
    hedge: bool = True
    to_expiry: bool = False
    wings: bool = False
    lots_per_order: int = fees.LOTS_PER_ORDER
    measured_spread: bool = False   # half the measured bid-ask where a quote exists (2025-2026)


class MonthlyMarket(stage4.Market):
    """Like the weekly market, but F is the same-expiry futures close when there is one."""

    def __init__(self, opts, spot, rate, calendar, close, futures: dict, quotes: dict | None = None,
                 fut_quotes: dict | None = None):
        super().__init__(opts, spot, rate, calendar, close)
        self.fut = futures                 # (day, expiry) -> futures close
        self.quotes = quotes or {}         # (day, expiry, strike, call) -> (bid, ask)
        self.fut_quotes = fut_quotes or {}  # (day, expiry) -> (bid, ask)

    def forward(self, day, expiry, t, r) -> float:
        f = self.fut.get((day, expiry))
        return float(f) if f is not None else super().forward(day, expiry, t, r)


def monthly_expiries(m: stage4.Market) -> pd.DatetimeIndex:
    """Monthly expiries by NSE's rule (expiry.py), among the contracts in the data."""
    keys = pd.Series([k[1] for k in m.px])
    return expiry.monthly_expiries(keys.value_counts(), m.calendar)


def month_list(m: stage4.Market, expiries: pd.DatetimeIndex) -> pd.DataFrame:
    """One row per signal: the monthly expiry day t, the next monthly contract, entry and exit days."""
    rows, cal = [], m.calendar
    eff = [m.effective(e) for e in expiries]
    for i in range(len(expiries) - 1):
        t, label, e = eff[i], expiries[i + 1], eff[i + 1]
        entry_rule = cal[cal > t][0]
        exit_rule = cal[cal.get_loc(e) - EXIT_BEFORE]
        status = "ok"
        if e > m.days[-1]:
            status, entry, exit_, held = "no data", pd.NaT, pd.NaT, -1
        else:
            inside = m.days[(m.days >= entry_rule) & (m.days <= exit_rule)]
            entry, exit_ = (inside[0], inside[-1]) if len(inside) else (pd.NaT, pd.NaT)
            held = cal.get_loc(exit_) - cal.get_loc(entry) if len(inside) else -1
            if held < MIN_HELD:
                status = "too short"
        rows.append({"signal": t, "expiry": label, "expiry_eff": e, "entry": entry, "exit": exit_,
                     "held": held, "status": status, "monthly": True})
    return pd.DataFrame(rows)


def leg_quote(m: MonthlyMarket, day, expiry, k, call, prev_iv=None) -> dict | None:
    p = m.px.get((day, expiry, k, call))
    if p is None:
        return None
    t = m.years_left(day, m.effective(expiry))
    r = float(m.rate[day])
    f = m.forward(day, expiry, t, r)
    if not np.isfinite(f):
        return None
    iv, fallback = implied_vol(p, f, k, t, r, call), 0
    if np.isnan(iv):
        other = m.px.get((day, expiry, k, not call))
        iv = implied_vol(other, f, k, t, r, not call) if other is not None else np.nan
        if np.isnan(iv):
            if prev_iv is None:
                return None
            iv = prev_iv
        fallback = 1
    g = greeks(f, k, t, r, iv, call)
    return {"p": p, "f": f, "t": t, "r": r, "iv": iv, "k": k, "call": call, "fallback": fallback, **g}


def leg_decay(q: dict, t_new: float) -> float:
    return price(q["f"], q["k"], t_new, q["r"], q["iv"], q["call"]) - price(q["f"], q["k"], q["t"], q["r"], q["iv"], q["call"])


def nearest(m, day, expiry, target, call=None, n=3):
    """Strikes nearest `target` that have the needed prices (both, or just the given type)."""
    ks = m.strikes.get((day, expiry))
    if ks is None:
        return []
    out = []
    for k in ks[np.argsort(np.abs(ks - target), kind="stable")][:n]:
        types = (True, False) if call is None else (call,)
        if all((day, expiry, k, c) in m.px for c in types):
            out.append(k)
    return out


def run_month(w, m: MonthlyMarket, setup: MSetup, cost_table, lot: int) -> dict:
    t0 = m.years_left(w.entry, w.expiry_eff)
    r0 = float(m.rate[w.entry])
    f0 = m.forward(w.entry, w.expiry, t0, r0)
    if not np.isfinite(f0):
        return {"status": "no entry price"}
    atm = nearest(m, w.entry, w.expiry, f0)
    if not atm:
        return {"status": "no entry price"}
    k = atm[0]
    legs = [(k, True, -1.0), (k, False, -1.0)]
    if setup.wings:
        kc, kp = nearest(m, w.entry, w.expiry, f0 * (1 + WING), True), nearest(m, w.entry, w.expiry, f0 * (1 - WING), False)
        if not kc or not kp:
            return {"status": "no wing price"}
        legs += [(kc[0], True, 1.0), (kp[0], False, 1.0)]
    q = [leg_quote(m, w.entry, w.expiry, kk, c) for kk, c, _ in legs]
    if any(x is None for x in q):
        return {"status": "no entry price"}
    # Exit day: the rule day, or if a leg did not trade then, the latest earlier day where every leg has a price.
    exit_day = None
    for d in m.days[(m.days > w.entry) & (m.days <= w.exit)][::-1]:
        if all(leg_quote(m, d, w.expiry, kk, c, x["iv"]) is not None for (kk, c, _), x in zip(legs, q)):
            exit_day = d
            break
    if exit_day is None or m.calendar.get_loc(exit_day) - m.calendar.get_loc(w.entry) < MIN_HELD:
        return {"status": "no exit price"}

    c = {"fees_options": 0.0, "spread_options": 0.0, "fees_hedge": 0.0, "spread_hedge": 0.0}
    measured = {"used": 0, "fallback": 0}

    def opt_trade(day, kk, call, qty_change, p):
        side = "buy" if qty_change > 0 else "sell"
        c["fees_options"] += fees.trade_cost(cost_table, day, "option", side, p, abs(qty_change), lot, setup.lots_per_order)["total"]
        half = stage4.option_half_spread(p)
        if setup.measured_spread:
            bq = m.quotes.get((day, w.expiry, kk, call))
            if bq is not None and 0 < bq[0] < bq[1]:
                half, measured["used"] = 0.5 * (bq[1] - bq[0]), measured["used"] + 1
            else:
                measured["fallback"] += 1
        c["spread_options"] += setup.spread_mult * half * abs(qty_change)

    def fut_trade(day, dh, f):
        if dh == 0:
            return
        c["fees_hedge"] += fees.trade_cost(cost_table, day, "future", "buy" if dh > 0 else "sell", f, abs(dh), lot,
                                           setup.lots_per_order, True)["total"]
        half = stage4.FUTURE_HALF_SPREAD
        if setup.measured_spread:
            bq = m.fut_quotes.get((day, w.expiry))
            if bq is not None and 0 < bq[0] < bq[1]:
                half = 0.5 * (bq[1] - bq[0])
        c["spread_hedge"] += setup.spread_mult * half * abs(dh)

    def target(qs):
        return -sum(qty * x["delta"] for (_, _, qty), x in zip(legs, qs)) if setup.hedge else 0.0

    for (kk, call, qty), x in zip(legs, q):
        opt_trade(w.entry, kk, call, qty, x["p"])
    h = target(q)
    fut_trade(w.entry, h, q[0]["f"])
    parts = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "unexplained": 0.0}
    gross, skipped, fallbacks, fut_days = 0.0, 0, 0, 0
    last_day = w.expiry_eff if setup.to_expiry else exit_day
    days = m.days[(m.days > w.entry) & (m.days <= last_day)]
    if setup.to_expiry:
        days = days[days < w.expiry_eff]
    for day in days:
        q1 = [leg_quote(m, day, w.expiry, kk, call, x["iv"]) for (kk, call, _), x in zip(legs, q)]
        if any(x is None for x in q1):
            skipped += 1
            continue
        df = q1[0]["f"] - q[0]["f"]
        actual = sum(qty * (b["p"] - a["p"]) for (_, _, qty), a, b in zip(legs, q, q1)) + h * df
        p = {"delta": (sum(qty * a["delta"] for (_, _, qty), a in zip(legs, q)) + h) * df,
             "gamma": sum(qty * 0.5 * a["gamma"] * df**2 for (_, _, qty), a in zip(legs, q)),
             "theta": sum(qty * leg_decay(a, b["t"]) for (_, _, qty), a, b in zip(legs, q, q1)),
             "vega": sum(qty * a["vega"] * (b["iv"] - a["iv"]) for (_, _, qty), a, b in zip(legs, q, q1))}
        p["unexplained"] = actual - sum(p.values())
        for key in parts:
            parts[key] += p[key]
        gross += actual
        fallbacks += sum(b["fallback"] for b in q1)
        fut_days += (day, w.expiry) in m.fut
        q = q1
        if day != exit_day or setup.to_expiry:
            h_new = target(q)
            fut_trade(day, h_new - h, q[0]["f"])
            h = h_new
    if setup.to_expiry:
        s_e = float(m.close[w.expiry_eff])
        df = s_e - q[0]["f"]
        payoff = sum(qty * (max(s_e - kk, 0.0) if call else max(kk - s_e, 0.0)) for kk, call, qty in legs)
        actual = payoff - sum(qty * a["p"] for (_, _, qty), a in zip(legs, q)) + h * df
        p = {"delta": (sum(qty * a["delta"] for (_, _, qty), a in zip(legs, q)) + h) * df,
             "gamma": sum(qty * 0.5 * a["gamma"] * df**2 for (_, _, qty), a in zip(legs, q)),
             "theta": sum(qty * leg_decay(a, 0.0) for (_, _, qty), a in zip(legs, q)), "vega": 0.0}
        p["unexplained"] = actual - sum(p.values())
        for key in parts:
            parts[key] += p[key]
        gross += actual
    else:
        for (kk, call, qty), x in zip(legs, q):
            opt_trade(exit_day, kk, call, -qty, x["p"])
        fut_trade(exit_day, -h, q[0]["f"])
    cost = sum(c.values())
    return {"status": "ok", "strike": k, "gross": gross, **c, "costs": cost, "pnl": gross - cost, **parts,
            "days_skipped": skipped, "iv_fallbacks": fallbacks, "futures_days": fut_days,
            "measured_quotes": measured["used"], "measured_fallbacks": measured["fallback"],
            "exit_day": exit_day, "exit_moved": exit_day != w.exit}


def run_all(months: pd.DataFrame, m: MonthlyMarket, setup: MSetup, cost_table) -> pd.DataFrame:
    out = []
    for w in months[months["status"] == "ok"].itertuples():
        lot = fees.lot_size(w.expiry_eff, True)
        s = run_month(w, m, setup, cost_table, lot)
        row = {"signal": w.signal, "expiry": w.expiry, "entry": w.entry, "exit": w.exit, "held": w.held, "lot": lot, **s}
        if s["status"] == "ok":
            spot = float(m.spot[w.entry])
            qc, qp = leg_quote(m, w.entry, w.expiry, s["strike"], True), leg_quote(m, w.entry, w.expiry, s["strike"], False)
            row.update(entry_spot=spot, entry_straddle=qc["p"] + qp["p"], entry_iv=0.5 * (qc["iv"] + qp["iv"]),
                       entry_forward=qc["f"], pnl_pct=100 * s["pnl"] / spot, rupees_per_lot=s["pnl"] * lot)
        out.append(row)
    r = pd.DataFrame(out)
    r["main"] = r["exit"] <= config.MAIN_SAMPLE_END
    r["covid"] = (r["entry"] <= stage4.COVID[1]) & (r["exit"] >= stage4.COVID[0])
    return r


# ---------- data ----------

def load_market(with_futures=True) -> MonthlyMarket:
    p = config.PROCESSED
    opts = [pd.read_parquet(p / "gfdl_options_daily.parquet")]
    futs = [pd.read_parquet(p / "gfdl_futures_daily.parquet")]
    quotes, fut_quotes = {}, {}
    if (p / "tick_options_daily.parquet").exists():
        t = pd.read_parquet(p / "tick_options_daily.parquet")
        opts.append(t[opts[0].columns])
        ok = t.dropna(subset=["bid", "ask"])
        quotes = dict(zip(zip(ok["date"], ok["expiry"], ok["strike"], ok["call"]), zip(ok["bid"], ok["ask"])))
        tf = pd.read_parquet(p / "tick_futures_daily.parquet")
        futs.append(tf[futs[0].columns])
        okf = tf.dropna(subset=["bid", "ask"])
        fut_quotes = dict(zip(zip(okf["date"], okf["expiry"]), zip(okf["bid"], okf["ask"])))
    opts = pd.concat(opts, ignore_index=True)
    fut = pd.concat(futs, ignore_index=True)
    rates = pd.read_parquet(p / "rates.parquet").set_index("date")["r"]
    daily = pd.read_parquet(p / "daily.parquet")
    nifty = daily[daily["index_name"] == "nifty"].set_index("date")["close"]
    # Spot at 15:30 from the DuckDB; on its two missing days (8 Sep 2025, 30 Jan 2026) the daily close.
    spot = pd.read_parquet(p / "option_spot.parquet").set_index("date")["spot"].combine_first(nifty)
    cal = nifty.index[~nifty.index.isin(stage4.MUHURAT)]
    fdict = dict(zip(zip(fut["date"], fut["expiry"]), fut["price"])) if with_futures else {}
    return MonthlyMarket(opts, spot, rates, cal, nifty, fdict, quotes, fut_quotes)


# ---------- scores ----------

def score(d: pd.DataFrame, take: pd.Series, boot=True) -> dict:
    pts, pct = d["pnl"].where(take, 0.0), d["pnl_pct"].where(take, 0.0)
    return stage4.score(pct, pts, take, d["entry"], boot, periods=PERIODS, block=BLOCK)


CHECKS = {
    "main": (MSetup(), True),
    "hold to expiry": (MSetup(to_expiry=True), True),
    "wings": (MSetup(wings=True), True),
    "spread 0": (MSetup(spread_mult=0.0), True),
    "spread x2": (MSetup(spread_mult=2.0), True),
    "no hedge": (MSetup(hedge=False), True),
    "1 lot per order": (MSetup(lots_per_order=fees.LOTS_PER_ORDER_CHECK), True),
    "parity forward only": (MSetup(), False),
}


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    cost_table = fees.read_costs()
    m, m_parity = load_market(True), load_market(False)
    months = month_list(m, monthly_expiries(m))
    months = months[months["entry"].isna() | (months["entry"] >= "2020-01-01")]
    print(months["status"].value_counts().to_string())
    res = stage4.residuals()
    sig = pd.DataFrame({c: stage4.above_earlier_median(res[c], months["signal"]) for c in ("pdv", "har")})

    runs = {name: run_all(months, m_parity if not fut else m, s, cost_table) for name, (s, fut) in CHECKS.items()}
    main_run = runs["main"]
    main_run.to_parquet(config.PROCESSED / "stage4_monthly.parquet", index=False)
    keep = lambda r: r[(r["status"] == "ok") & r["main"]]
    ok = keep(main_run)
    print("months run:", len(ok), "| not run:", main_run["status"].value_counts().drop("ok", errors="ignore").to_dict())
    print("days with a real futures price:", int(ok["futures_days"].sum()), "of", int(ok["held"].sum()))

    tables = {}
    b = ok.merge(sig, left_on="signal", right_index=True, how="left")
    versions = {"every month": pd.Series(True, index=b.index), "PDV residual": b["pdv"] == 1.0,
                "HAR residual": b["har"] == 1.0}
    tables["summary"] = pd.DataFrame([{"version": k, **score(b, v)} for k, v in versions.items()])
    attr_cols = ["gross", "delta", "gamma", "theta", "vega", "unexplained", "fees_options", "spread_options",
                 "fees_hedge", "spread_hedge", "costs", "pnl"]
    tables["attribution"] = pd.DataFrame([{"version": k, "months": int(v.sum()), **b.loc[v, attr_cols].sum()}
                                          for k, v in versions.items()])
    rows = []
    for name, col in (("PDV residual", "pdv"), ("HAR residual", "har")):
        d = b.dropna(subset=[col])
        beta, cov = metrics.ols_hac(d["pnl_pct"], d[col], HAC_LAGS)
        rows.append({"signal": name, "months": len(d), "picked": int(d[col].sum()),
                     "avg_pct_picked": d.loc[d[col] == 1, "pnl_pct"].mean(),
                     "avg_pct_skipped": d.loc[d[col] == 0, "pnl_pct"].mean(),
                     "difference": beta[1], "hac_se": np.sqrt(cov[1, 1]), "p_value": metrics.wald_p(beta, cov, [0, 1])})
    tables["timing"] = pd.DataFrame(rows)
    rows = []
    for name, r in runs.items():
        d = keep(r)
        rows.append({"check": name, **score(d, pd.Series(True, index=d.index)),
                     "avg_costs": d["costs"].mean(), "avg_gross": d["gross"].mean()})
    d = ok[~ok["covid"]]
    rows.append({"check": "without 20 Feb - 30 Jun 2020", **score(d, pd.Series(True, index=d.index)),
                 "avg_costs": d["costs"].mean(), "avg_gross": d["gross"].mean()})
    tables["checks"] = pd.DataFrame(rows)
    daily = pd.read_parquet(config.PROCESSED / "daily.parquet")
    vix = daily[daily["index_name"] == "vix"].set_index("date")["close"] / 100
    tables["iv_vs_vix"] = pd.DataFrame([{"months": len(ok), "avg_entry_iv": ok["entry_iv"].mean(),
                                         "avg_vix": vix.reindex(ok["entry"]).mean(),
                                         "corr": np.corrcoef(ok["entry_iv"], vix.reindex(ok["entry"]))[0, 1]}])
    tables["by_year"] = ok.assign(year=ok["entry"].dt.year).groupby("year").agg(
        months=("pnl", "size"), avg_points=("pnl", "mean"), avg_pct=("pnl_pct", "mean"),
        avg_costs=("costs", "mean"), avg_entry_iv=("entry_iv", "mean")).reset_index()
    for name, t in tables.items():
        t.to_csv(TABLES / f"stage4_monthly_{name}.csv", index=False, float_format="%.6g")
        with pd.option_context("display.width", 250, "display.max_columns", 40):
            print(f"\n== {name}\n{t.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
