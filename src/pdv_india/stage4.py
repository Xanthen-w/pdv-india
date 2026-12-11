"""Stage 4: sell a weekly at-the-money Nifty straddle, delta-hedged every close.

uv run python -m pdv_india.stage4 (rules in docs/stage4_rules.md). Needs the
processed option tables, rates and the Stage 1 forecasts.

All P&L is for one unit of the index (one index point = Rs 1), short one call
and one put. Signs: a positive number is a gain for the seller.
"""
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from . import config, costs as fees, metrics
from .pricing import greeks, implied_vol, parity_forward, price

TABLES = config.ROOT / "reports" / "tables"
YEAR = 252
COVID = (pd.Timestamp("2020-02-20"), pd.Timestamp("2020-06-30"))
# Diwali muhurat sessions: evening trading, skipped by the rules and left out of day counts.
MUHURAT = pd.to_datetime(["2020-11-14", "2021-11-04", "2022-10-24", "2023-11-12", "2024-11-01", "2025-10-21", "2026-11-08"])
SIGNAL_START = pd.Timestamp("2019-01-01")
MIN_HELD = 2
BLOCK, REPS = 4, 10_000
HAC_LAGS = 4


@dataclass(frozen=True)
class Setup:
    spread_mult: float = 1.0   # 0, 1 or 2 times the assumed spread
    hedge: bool = True
    band: float = 0.0          # hedge only when |net delta| is above this (0 = every close); version 2
    to_expiry: bool = False    # hold to expiry and settle at intrinsic value
    r_shift: float = 0.0       # added to the T-bill rate
    lots_per_order: int = fees.LOTS_PER_ORDER


def option_half_spread(price: float) -> float:
    return 0.5 * max(0.5, 0.01 * price)


FUTURE_HALF_SPREAD = 0.5  # spread of 1 index point, half paid per trade


class Market:
    """Closing prices, forwards and Greeks, looked up by date, expiry and strike."""

    def __init__(self, opts: pd.DataFrame, spot: pd.Series, rate: pd.Series, calendar, close: pd.Series):
        self.px = dict(zip(zip(opts["date"], opts["expiry"], opts["strike"], opts["call"]), opts["price"]))
        self.strikes = {k: np.sort(v.unique()) for k, v in opts.groupby(["date", "expiry"])["strike"]}
        self.spot, self.rate, self.close = spot, rate, close
        self.calendar = pd.DatetimeIndex(sorted(calendar))
        self.days = pd.DatetimeIndex(sorted(opts["date"].unique()))   # days with option prices
        self.expiries = pd.DatetimeIndex(sorted(opts["expiry"].unique()))

    def years_left(self, day, expiry_eff) -> float:
        """Trading days after `day` up to and including expiry, over 252."""
        n = self.calendar.searchsorted(expiry_eff, "right") - self.calendar.searchsorted(day, "right")
        return n / YEAR

    def effective(self, expiry):
        """Expiry on a holiday moves to the previous trading day (NSE rule)."""
        return self.calendar[self.calendar.searchsorted(expiry, "right") - 1]

    def forward(self, day, expiry, t, r) -> float:
        """Put-call parity at the strike nearest spot that has both prices."""
        ks = self.strikes.get((day, expiry))
        if ks is None:
            return np.nan
        for k in ks[np.argsort(np.abs(ks - self.spot[day]), kind="stable")]:
            c, p = self.px.get((day, expiry, k, True)), self.px.get((day, expiry, k, False))
            if c is not None and p is not None:
                return parity_forward(c, p, k, t, r)
        return np.nan

    def quote(self, day, expiry, k, r_shift=0.0, prev=None) -> dict | None:
        """Straddle at strike k on `day`: prices, forward, IVs and Greeks. None if a price is missing."""
        c, p = self.px.get((day, expiry, k, True)), self.px.get((day, expiry, k, False))
        if c is None or p is None:
            return None
        t = self.years_left(day, self.effective(expiry))
        r = float(self.rate[day]) + r_shift
        f = self.forward(day, expiry, t, r)
        if not np.isfinite(f):
            return None
        iv_c, iv_p = implied_vol(c, f, k, t, r, True), implied_vol(p, f, k, t, r, False)
        fallback = 0
        if np.isnan(iv_c) or np.isnan(iv_p):
            fallback = 1
            if np.isnan(iv_c) and np.isnan(iv_p):
                if prev is None:
                    return None
                iv_c, iv_p = prev["iv_c"], prev["iv_p"]
            else:
                iv_c = iv_p if np.isnan(iv_c) else iv_c
                iv_p = iv_c if np.isnan(iv_p) else iv_p
        gc, gp = greeks(f, k, t, r, iv_c, True), greeks(f, k, t, r, iv_p, False)
        return {"day": day, "k": k, "c": c, "p": p, "f": f, "t": t, "r": r, "iv_c": iv_c, "iv_p": iv_p,
                "delta": gc["delta"] + gp["delta"], "gamma": gc["gamma"] + gp["gamma"],
                "theta": gc["theta"] + gp["theta"], "vega_c": gc["vega"], "vega_p": gp["vega"],
                "fallback": fallback}


def time_decay(q: dict, t_new: float) -> float:
    """Change in the straddle's model value when only time passes (F, vol and r fixed).

    Repricing is used instead of theta x dt: a weekly option decays like sqrt(T), so the
    start-of-day rate understates a full day's decay by up to about 17% near expiry.
    """
    v = lambda t: (price(q["f"], q["k"], t, q["r"], q["iv_c"], True)
                   + price(q["f"], q["k"], t, q["r"], q["iv_p"], False))
    return v(t_new) - v(q["t"])


def week_list(m: Market) -> pd.DataFrame:
    """One row per signal: the expiry day t, the next contract, entry and exit days."""
    rows = []
    eff = [m.effective(e) for e in m.expiries]
    cal = m.calendar
    for i in range(len(m.expiries) - 1):
        t, label, e = eff[i], m.expiries[i + 1], eff[i + 1]
        # Rule days from the trading calendar; if the option data lacks that day, the nearest day inside the week.
        entry_rule, exit_rule = cal[cal > t][0], cal[cal < e][-1]
        status = "ok"
        if exit_rule > m.days[-1]:
            status = "no data"
            entry = exit_ = pd.NaT
            held = -1
        else:
            inside = m.days[(m.days >= entry_rule) & (m.days <= exit_rule)]
            entry, exit_ = (inside[0], inside[-1]) if len(inside) else (pd.NaT, pd.NaT)
            held = cal.get_loc(exit_) - cal.get_loc(entry) if len(inside) else -1
            if held < MIN_HELD:
                status = "too short"
        rows.append({"signal": t, "expiry": label, "expiry_eff": e, "entry": entry, "exit": exit_,
                     "held": held, "status": status})
    w = pd.DataFrame(rows)
    monthly = w.groupby(w["expiry_eff"].dt.to_period("M"))["expiry_eff"].transform("max") == w["expiry_eff"]
    w["monthly"] = monthly
    return w


def _trade_costs(c, day, side, price, lot, setup, instrument="option", units=1.0, one_order=False):
    tc = fees.trade_cost(c, day, instrument, side, price, units, lot, setup.lots_per_order, one_order)["total"]
    half = option_half_spread(price) if instrument == "option" else FUTURE_HALF_SPREAD * abs(units)
    return tc, setup.spread_mult * half


def run_week(w, m: Market, setup: Setup, cost_table, lot: int) -> tuple[dict, list]:
    """Simulate one week. Returns the week summary and one row per day step."""
    entry_spot = float(m.spot[w.entry])
    t0 = m.years_left(w.entry, w.expiry_eff)
    r0 = float(m.rate[w.entry]) + setup.r_shift
    f0 = m.forward(w.entry, w.expiry, t0, r0)
    ks = m.strikes.get((w.entry, w.expiry))
    if ks is None or not np.isfinite(f0):
        return {"status": "no entry price"}, []
    order = np.argsort(np.abs(ks - f0), kind="stable")
    q = None
    for k in ks[order][:3]:  # nearest strike with both prices
        q = m.quote(w.entry, w.expiry, k, setup.r_shift)
        if q is not None:
            break
    if q is None:
        return {"status": "no entry price"}, []
    days = m.days[(m.days >= w.entry) & (m.days <= w.exit)]
    if m.quote(w.exit, w.expiry, k, setup.r_shift, q) is None:
        return {"status": "no exit price"}, []

    fee_opt = spr_opt = fee_hed = spr_hed = 0.0
    hedge_trades = 0
    for side_price in (q["c"], q["p"]):
        a, b = _trade_costs(cost_table, w.entry, "sell", side_price, lot, setup)
        fee_opt += a; spr_opt += b

    def rehedge(h_old, h_new, day, f):
        nonlocal fee_hed, spr_hed, hedge_trades
        dh = h_new - h_old
        if dh != 0:
            hedge_trades += 1
            a, b = _trade_costs(cost_table, day, "buy" if dh > 0 else "sell", f, lot, setup, "future", abs(dh), True)
            fee_hed += a; spr_hed += b

    def target(h_now, delta):
        """Futures to hold: the straddle's delta if the net delta is outside the band, else unchanged."""
        if not setup.hedge:
            return 0.0
        return delta if abs(delta - h_now) > setup.band else h_now

    h = target(0.0, q["delta"])   # long futures = minus the short straddle's delta
    rehedge(0.0, h, w.entry, q["f"])
    steps, skipped = [], 0
    for day in days[1:]:
        q1 = m.quote(day, w.expiry, k, setup.r_shift, q)
        if q1 is None:
            skipped += 1
            continue
        df = q1["f"] - q["f"]
        dt = q["t"] - q1["t"]
        actual = -((q1["c"] + q1["p"]) - (q["c"] + q["p"])) + h * df
        part = {
            "delta": (-q["delta"] + h) * df,
            "gamma": -0.5 * q["gamma"] * df**2,
            "theta": -time_decay(q, q1["t"]),
            "vega": -(q["vega_c"] * (q1["iv_c"] - q["iv_c"]) + q["vega_p"] * (q1["iv_p"] - q["iv_p"])),
        }
        part["unexplained"] = actual - sum(part.values())
        steps.append({"day": day, "actual": actual, **part, "f": q1["f"], "iv": 0.5 * (q1["iv_c"] + q1["iv_p"]),
                      "fallback": q1["fallback"]})
        q = q1
        last = day == w.exit
        if not last or setup.to_expiry:
            h_new = target(h, q["delta"])
            rehedge(h, h_new, day, q["f"])
            h = h_new

    if setup.to_expiry:
        s_e = float(m.close[w.expiry_eff])
        payoff = max(s_e - k, 0.0) + max(k - s_e, 0.0)
        df = s_e - q["f"]
        actual = -(payoff - (q["c"] + q["p"])) + h * df
        part = {"delta": (-q["delta"] + h) * df, "gamma": -0.5 * q["gamma"] * df**2,
                "theta": -time_decay(q, 0.0), "vega": 0.0}
        part["unexplained"] = actual - sum(part.values())
        steps.append({"day": w.expiry_eff, "actual": actual, **part, "f": s_e, "iv": np.nan, "fallback": 0})
        # The short options expire; exercise STT is paid by the holder, not the seller.
        # The futures hedge settles at the same closing price: no trade, no cost.
    else:
        for side_price in (q["c"], q["p"]):
            a, b = _trade_costs(cost_table, w.exit, "buy", side_price, lot, setup)
            fee_opt += a; spr_opt += b
        rehedge(h, 0.0, w.exit, q["f"])

    s = pd.DataFrame(steps)
    gross = float(s["actual"].sum()) if len(s) else 0.0
    cost = fee_opt + spr_opt + fee_hed + spr_hed
    summary = {
        "status": "ok", "strike": k, "entry_spot": entry_spot, "entry_forward": f0,
        "entry_straddle": None, "entry_iv": None, "gross": gross,
        "fees_options": fee_opt, "spread_options": spr_opt, "fees_hedge": fee_hed, "spread_hedge": spr_hed,
        "costs": cost, "pnl": gross - cost, "days_skipped": skipped, "hedge_trades": hedge_trades,
        "iv_fallbacks": int(s["fallback"].sum()) if len(s) else 0,
    }
    for col in ("delta", "gamma", "theta", "vega", "unexplained"):
        summary[col] = float(s[col].sum()) if len(s) else 0.0
    return summary, steps


def run_all(weeks: pd.DataFrame, m: Market, setup: Setup, cost_table) -> pd.DataFrame:
    out = []
    for w in weeks[weeks["status"] == "ok"].itertuples():
        lot = fees.lot_size(w.expiry_eff, w.monthly)
        entry_q = None
        summary, _ = run_week(w, m, setup, cost_table, lot)
        row = {"signal": w.signal, "expiry": w.expiry, "entry": w.entry, "exit": w.exit, "held": w.held,
               "lot": lot, **summary}
        if summary["status"] == "ok":
            entry_q = m.quote(w.entry, w.expiry, summary["strike"], setup.r_shift)
            row["entry_straddle"] = entry_q["c"] + entry_q["p"]
            row["entry_iv"] = 0.5 * (entry_q["iv_c"] + entry_q["iv_p"])
            row["pnl_pct"] = 100 * summary["pnl"] / summary["entry_spot"]
            row["rupees_per_lot"] = summary["pnl"] * lot
        out.append(row)
    r = pd.DataFrame(out)
    r["main"] = r["exit"] <= config.MAIN_SAMPLE_END
    r["covid"] = (r["entry"] <= COVID[1]) & (r["exit"] >= COVID[0])
    return r


# ---------- signals ----------

def above_earlier_median(e: pd.Series, dates) -> pd.Series:
    """True if e(t) is above the median of all e strictly before t (from 1 Jan 2019). NaN if e(t) is missing."""
    e = e.dropna().sort_index()
    e = e[e.index >= SIGNAL_START]
    out = {}
    for t in dates:
        if t not in e.index:
            out[t] = np.nan
            continue
        past = e[e.index < t]
        out[t] = float(e[t] > past.median()) if len(past) else np.nan
    return pd.Series(out)


def residuals() -> pd.DataFrame:
    p = pd.read_parquet(config.PROCESSED / "stage1_forecasts.parquet")
    v = p[(p["group"] == "main") & (p["case"] == "VIX")].set_index("date")
    return pd.DataFrame({"pdv": np.log(v["target"] / v["PDV"]), "har": np.log(v["target"] / v["HAR"])})


# ---------- scores ----------

def max_drawdown(x: np.ndarray) -> float:
    cum = np.concatenate([[0.0], np.cumsum(x)])
    return float(np.max(np.maximum.accumulate(cum) - cum))


def sharpe(x: np.ndarray, periods: int = 52) -> float:
    s = np.std(x, ddof=1)
    return float(np.mean(x) / s * np.sqrt(periods)) if s > 0 else np.nan


def block_bootstrap_sharpe(x: np.ndarray, block=BLOCK, reps=REPS, seed=config.SEED,
                           periods: int = 52) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(x)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=(reps, nb))
    idx = (starts[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]
    sample = x[idx]
    s = sample.std(axis=1, ddof=1)
    sh = np.where(s > 0, sample.mean(axis=1) / s * np.sqrt(periods), np.nan)
    lo, hi = np.nanpercentile(sh, [2.5, 97.5])
    return float(lo), float(hi)


def score(pnl_pct: pd.Series, pnl_pts: pd.Series, traded: pd.Series, dates: pd.Series, boot=True,
          periods: int = 52, block: int = BLOCK) -> dict:
    x = pnl_pct.to_numpy(float)
    out = {
        "weeks": len(x), "traded": int(traded.sum()),
        "total_points": float(pnl_pts.sum()), "avg_points_traded": float(pnl_pts[traded].mean()),
        "avg_pct_traded": float(pnl_pct[traded].mean()),
        "hit_rate": float((pnl_pts[traded] > 0).mean()),
        "sharpe": sharpe(x, periods), "max_drawdown_pct": max_drawdown(x),
        "worst_week_pct": float(x.min()), "worst_week": dates.iloc[int(np.argmin(x))].date(),
    }
    if boot:
        out["sharpe_lo"], out["sharpe_hi"] = block_bootstrap_sharpe(x, block=block, periods=periods)
    return out


def versions(r: pd.DataFrame, sig: pd.DataFrame) -> dict:
    """Weekly P&L series of the three versions on the same weeks; untraded weeks earn zero."""
    base = r[r["status"] == "ok"].copy()
    base = base.merge(sig, left_on="signal", right_index=True, how="left")
    out = {"every week": base.assign(take=True)}
    for name, col in (("PDV residual", "pdv"), ("HAR residual", "har")):
        out[name] = base.assign(take=base[col] == 1.0)
    return out


def summarise(v: dict, boot=True) -> pd.DataFrame:
    rows = []
    for name, b in v.items():
        take = b["take"]
        pts = b["pnl"].where(take, 0.0)
        pct = b["pnl_pct"].where(take, 0.0)
        rows.append({"version": name, **score(pct, pts, take, b["entry"], boot)})
    return pd.DataFrame(rows)


def attribution(v: dict) -> pd.DataFrame:
    rows = []
    for name, b in v.items():
        t = b[b["take"]]
        rows.append({"version": name, "weeks": len(t),
                     **{c: t[c].sum() for c in ("gross", "delta", "gamma", "theta", "vega", "unexplained",
                                                "fees_options", "spread_options", "fees_hedge", "spread_hedge",
                                                "costs", "pnl")}})
    return pd.DataFrame(rows)


def timing(every: pd.DataFrame, sig: pd.DataFrame) -> pd.DataFrame:
    b = every.merge(sig, left_on="signal", right_index=True, how="left")
    rows = []
    for name, col in (("PDV residual", "pdv"), ("HAR residual", "har")):
        d = b.dropna(subset=[col])
        beta, cov = metrics.ols_hac(d["pnl_pct"], d[col], HAC_LAGS)
        rows.append({"signal": name, "weeks": len(d), "picked": int(d[col].sum()),
                     "avg_pct_picked": d.loc[d[col] == 1, "pnl_pct"].mean(),
                     "avg_pct_skipped": d.loc[d[col] == 0, "pnl_pct"].mean(),
                     "difference": beta[1], "hac_se": np.sqrt(cov[1, 1]),
                     "p_value": metrics.wald_p(beta, cov, [0, 1])})
    return pd.DataFrame(rows)


def load_market() -> Market:
    opts = pd.read_parquet(config.PROCESSED / "options_daily.parquet")
    spot = pd.read_parquet(config.PROCESSED / "option_spot.parquet").set_index("date")["spot"]
    rates = pd.read_parquet(config.PROCESSED / "rates.parquet").set_index("date")["r"]
    daily = pd.read_parquet(config.PROCESSED / "daily.parquet")
    nifty = daily[daily["index_name"] == "nifty"].set_index("date")["close"]
    cal = nifty.index[~nifty.index.isin(MUHURAT)]
    return Market(opts, spot, rates, cal, nifty)


CHECKS = {
    "main": Setup(),
    "spread 0": Setup(spread_mult=0.0),
    "spread x2": Setup(spread_mult=2.0),
    "hold to expiry": Setup(to_expiry=True),
    "no hedge": Setup(hedge=False),
    "rate +1 point": Setup(r_shift=0.01),
    "rate -1 point": Setup(r_shift=-0.01),
    "1 lot per order": Setup(lots_per_order=fees.LOTS_PER_ORDER_CHECK),
}


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    m = load_market()
    cost_table = fees.read_costs()
    weeks = week_list(m)
    print(weeks["status"].value_counts().to_string())
    res = residuals()
    sig = pd.DataFrame({c: above_earlier_median(res[c], weeks["signal"]) for c in ("pdv", "har")})

    runs = {name: run_all(weeks, m, s, cost_table) for name, s in CHECKS.items()}
    main_run = runs["main"]
    main_run.to_parquet(config.PROCESSED / "stage4_weeks.parquet", index=False)
    ok = main_run[main_run["status"] == "ok"]
    print("weeks run:", len(ok), "| not run:", main_run["status"].value_counts().drop("ok", errors="ignore").to_dict())
    print("days without prices skipped:", int(ok["days_skipped"].sum()), "| IV fallbacks:", int(ok["iv_fallbacks"].sum()))

    tables = {}
    keep = lambda r: r[(r["status"] == "ok") & r["main"]]
    v = versions(keep(main_run), sig)
    tables["summary"] = summarise(v)
    tables["attribution"] = attribution(v)
    tables["timing"] = timing(keep(main_run), sig)
    by_year = keep(main_run).assign(year=lambda d: d["entry"].dt.year)
    tables["by_year"] = by_year.groupby("year").apply(
        lambda d: pd.Series({"weeks": len(d), "avg_points": d["pnl"].mean(), "avg_pct": d["pnl_pct"].mean(),
                             "hit_rate": (d["pnl"] > 0).mean(), "sharpe": sharpe(d["pnl_pct"].to_numpy()),
                             "avg_entry_iv": d["entry_iv"].mean(), "avg_costs": d["costs"].mean(),
                             "rupees_per_lot": d["rupees_per_lot"].sum()}), include_groups=False).reset_index()

    rows = []
    for name, r in runs.items():
        s = summarise(versions(keep(r), sig)).assign(check=name)
        rows.append(s)
    s = summarise({k: b[~b["covid"]] for k, b in v.items()}).assign(check="without 20 Feb - 30 Jun 2020")
    rows.append(s)
    tables["checks"] = pd.concat(rows, ignore_index=True)

    aug = main_run[(main_run["status"] == "ok") & ~main_run["main"]]
    tables["after_main"] = aug[["signal", "entry", "exit", "strike", "entry_straddle", "entry_iv", "gross", "costs",
                                "pnl", "pnl_pct"]]

    for name, t in tables.items():
        t.to_csv(TABLES / f"stage4_{name}.csv", index=False)
        print(f"\n== {name}\n{t.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
