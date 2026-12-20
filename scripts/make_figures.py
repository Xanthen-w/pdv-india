"""Draw the report and slide figures from the frozen result tables.

Reads only reports/tables/*.csv and data/processed/*.parquet. Never refits or reruns
anything, so drawing a figure cannot change a result. Writes PDFs to reports/figures/:
fig_<name>.pdf for the report and fig_<name>_slide.pdf, the same chart without its title
and with larger sans-serif text, to match the slides and stay readable on a projector.

Run: uv run python scripts/make_figures.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.text
import matplotlib.ticker
import numpy as np
import pandas as pd

from pdv_india import config
from pdv_india.model import DT, kernel_weights

TABLES = config.ROOT / "reports" / "tables"
OUT = config.ROOT / "reports" / "figures"

GREY = "#9a9a94"
LIGHT = "#c9c9c2"
INK = "#222222"
QUIET = "#666666"
ACCENT = "#1f6fd1"
GOOD = "#3a8f5c"
BAD = "#c0504d"

WIDE = (6.3, 3.0)  # full text width of the report
NO_DATE = {"CreationDate": None}  # no timestamp, so an unchanged figure stays byte-identical
SLIDE_TEXT = 1.15  # a slide shows the chart at about 80% of its size, next to 11 pt text

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "axes.edgecolor": QUIET,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": QUIET,
    "ytick.color": QUIET,
    "legend.frameon": False,
    "pdf.fonttype": 42,
    "savefig.bbox": "tight",
})


def save(fig, name: str, slide_fix=None) -> None:
    """Write the report version (with its finding as a title) and a slide version
    without the title, because on a slide the frame title already states the finding.
    The slide version also uses larger sans-serif text. Both come from the same drawing,
    so the data and marks are the same; only the lettering differs. `slide_fix`, if given,
    moves lettering that the larger text would make collide (slide copy only)."""
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", metadata=NO_DATE)
    ticks = set()
    for ax in fig.axes:
        for loc in ("left", "center", "right"):
            ax.set_title("", loc=loc)
        for axis, which in ((ax.xaxis, "x"), (ax.yaxis, "y")):
            labels = axis.get_ticklabels(which="both")
            ticks.update(labels)
            if labels:  # tick labels are redrawn from the axis settings, so set them there
                ax.tick_params(axis=which, which="both", labelfontfamily="sans-serif",
                               labelsize=labels[0].get_fontsize() * SLIDE_TEXT)
    for text in fig.findobj(matplotlib.text.Text):
        if text.get_text() and text not in ticks:
            text.set_fontfamily("sans-serif")
            text.set_fontsize(text.get_fontsize() * SLIDE_TEXT)
    if slide_fix:
        slide_fix(fig.axes[0])
    fig.savefig(OUT / f"{name}_slide.pdf", metadata=NO_DATE)
    plt.close(fig)
    print("wrote", OUT / f"{name}.pdf", "and", OUT / f"{name}_slide.pdf")


def kernel() -> None:
    """Exhibit 2: how much each past day counts, relative to today (our fit of the paper's US model)."""
    us = pd.read_csv(TABLES / "robustness_us.csv").set_index("kernel").loc["tspl"]
    lags = np.arange(1000)
    fig, ax = plt.subplots(figsize=WIDE)
    for alpha, delta, name, colour in [
        (us.alpha1, us.delta1, "R1, the trend (past returns)", ACCENT),
        (us.alpha2, us.delta2, "R2, the storminess (past squared returns)", GREY),
    ]:
        w = kernel_weights(alpha, delta)
        ax.plot(lags[1:], w[1:] / w[0], color=colour, lw=1.6, label=name)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("days ago (log scale)")
    ax.set_ylabel("weight relative to today")
    for d, label in [(5, "1 week"), (21, "1 month"), (252, "1 year")]:
        ax.axvline(d, color=LIGHT, lw=0.8, zorder=0)
        ax.text(d * 1.06, 0.6, label, color=QUIET, fontsize=8, va="top")
    ax.legend(loc="lower left")
    ax.set_title("Recent days count most, but last year still leaves an echo", loc="left")
    save(fig, "fig_kernel")


def vix_vs_realized() -> None:
    """Exhibit 3: India VIX against Nifty's realized volatility over the next 21 trading days."""
    f = pd.read_parquet(config.PROCESSED / "stage1_forecasts.parquet")
    f = f[f.group == "main"]
    vix = f[f.case == "VIX"].set_index("date").target
    rv = f[f.case == "nifty 21d"].set_index("date").target
    both = pd.concat({"vix": vix, "rv": rv}, axis=1).dropna()
    above = (both.vix > both.rv).mean()
    fig, ax = plt.subplots(figsize=WIDE)
    ax.plot(both.index, 100 * both.rv, color=GREY, lw=0.9, label="Nifty realized volatility, next 21 days")
    ax.plot(both.index, 100 * both.vix, color=ACCENT, lw=0.9, label="India VIX that day")
    ax.set_ylabel("% a year")
    ax.legend(loc="upper right")
    ax.set_title(f"India VIX was above the volatility that followed on {above:.0%} of days, 2019 to Jul 2026",
                 loc="left")
    save(fig, "fig_vix_vs_realized")


def event_days() -> None:
    """Exhibit 6: actual over forecast volatility on event days (Nifty), with 95% ranges."""
    e = pd.read_csv(TABLES / "stage2_event_days.csv")
    e = e[e["index"] == "nifty"]
    e = e.sort_values("avg_log_error")
    ratio = np.exp(e.avg_log_error)
    lo, hi = np.exp(e.avg_log_error - 1.96 * e.se), np.exp(e.avg_log_error + 1.96 * e.se)
    names = {"rbi": "RBI policy", "rbi_surprise": "RBI surprise", "budget": "Budget",
             "election": "Election result", "monthly expiry": "Monthly expiry",
             "weekly expiry": "Weekly expiry", "no event": "No event"}
    labels = [f"{names.get(k, k)} ({n})" for k, n in zip(e.event, e.days)]
    fig, ax = plt.subplots(figsize=(6.3, 2.8))
    y = np.arange(len(e))
    colours = [ACCENT if k in ("budget", "election") else GREY for k in e.event]
    ax.hlines(y, lo, hi, color=colours, lw=1.4)
    ax.scatter(ratio, y, color=colours, zorder=3, s=22)
    ax.axvline(1, color=QUIET, lw=0.8, ls="--")
    ax.set_yticks(y, labels)
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 4], ["0.5", "1", "2", "4"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("actual / forecast volatility (log scale; 1 = forecast was right; bars = 95% range)")
    ax.set_title("Budget and election days move more than forecast;\nexpiry and RBI days do not", loc="left")
    save(fig, "fig_event_days")


def residual_weight() -> None:
    """Exhibit 7: weight c on the VIX residual, by horizon, with 95% ranges. 0 = pure premium, 1 = pure information."""
    t = pd.read_csv(TABLES / "stage3_fair_test.csv")
    versions = [("main", "Main test", ACCENT), ("without COVID", "Without Feb-Jun 2020", GREY),
                ("one row a month", "One row a month", LIGHT)]
    fig, ax = plt.subplots(figsize=(6.3, 2.6))
    horizons = [1, 5, 21]
    for k, (v, label, colour) in enumerate(versions):
        s = t[t.version == v].set_index("h").loc[horizons]
        x = np.arange(len(horizons)) + (k - 1) * 0.18
        ax.vlines(x, s.c_low, s.c_high, color=colour, lw=1.6)
        ax.scatter(x, s.c, color=colour, s=24, zorder=3, label=label)
    for level, text in [(0, "0 = pure premium"), (1, "1 = pure information")]:
        ax.axhline(level, color=QUIET, lw=0.8, ls="--")
        ax.text(2.42, level + 0.04, text, color=QUIET, fontsize=8, va="bottom")
    ax.set_xticks(range(len(horizons)), [f"{h} day{'s' if h > 1 else ''} ahead" for h in horizons])
    ax.set_xlim(-0.5, 3.2)
    ax.set_ylim(-0.25, 2.1)
    ax.set_ylabel("weight on the residual")
    ax.legend(loc="upper left", ncol=3)
    ax.set_title("The unexplained part of India VIX is mostly information", loc="left")
    save(fig, "fig_residual_weight")


def greek_split() -> None:
    """Exhibit 8: where the weekly straddle's P&L went, 337 weeks, points of Nifty."""
    a = pd.read_csv(TABLES / "stage4_attribution.csv").set_index("version").loc["every week"]
    steps = [("Theta", a.theta), ("Gamma", a.gamma), ("Vega", a.vega), ("Unexplained", a.unexplained)]
    gross = sum(v for _, v in steps)
    assert abs(gross - a.gross) < 1e-6 * max(1, abs(a.gross)), "Greek parts do not add up to gross"
    bars = steps + [("Before\ncosts", None), ("Costs", -a.costs), ("After\ncosts", None)]
    fig, ax = plt.subplots(figsize=WIDE)
    level = 0.0
    for i, (name, v) in enumerate(bars):
        if v is None:  # a total
            total = level
            ax.bar(i, total, color=GREY, width=0.6)
            ax.text(i, total + (600 if total >= 0 else -600), f"{total:+,.0f}", ha="center",
                    va="bottom" if total >= 0 else "top", color=INK)
            continue
        ax.bar(i, v, bottom=level, color=GOOD if v > 0 else BAD, alpha=0.75, width=0.6)
        top = level + max(v, 0)
        ax.text(i, top + 600, f"{v:+,.0f}", ha="center", va="bottom", color=INK)
        level += v
    ax.axhline(0, color=QUIET, lw=0.8)
    ax.set_xticks(range(len(bars)), [b[0] for b in bars])
    ax.set_ylabel("points of Nifty, 337 weeks")
    ax.set_ylim(min(-2000, level - 3000), a.theta + 5000)
    ax.text(len(bars) - 0.5, a.theta + 3500, "green adds, red takes away, grey = totals",
            ha="right", color=QUIET, fontsize=8)
    ax.set_title("Time decay paid; Nifty's moves and rising volatility took most of it back;\ncosts turned the small gain into a loss",
                 loc="left")
    save(fig, "fig_greek_split", slide_fix=lambda a: a.tick_params(axis="x", labelsize=plt.rcParams["font.size"] * 1.1))


def cumulative() -> None:
    """Exhibit 9: cumulative P&L of the weekly and monthly straddles, main sample, points of Nifty."""
    w = pd.read_parquet(config.PROCESSED / "stage4_weeks.parquet")
    w = w[w.main & (w.status == "ok")].sort_values("exit")
    m = pd.read_parquet(config.PROCESSED / "stage4_monthly.parquet")
    m = m[m.main & (m.status == "ok")].sort_values("exit")
    fig, ax = plt.subplots(figsize=WIDE)
    ax.step(w.exit, w.pnl.cumsum(), where="post", color=GREY, lw=1.3,
            label=f"Weekly, {len(w)} weeks: {w.pnl.sum():+,.0f}")
    ax.step(m.exit, m.pnl.cumsum(), where="post", color=ACCENT, lw=1.3,
            label=f"Monthly, {len(m)} months: {m.pnl.sum():+,.0f}")
    ax.axhline(0, color=QUIET, lw=0.8)
    ax.axvspan(pd.Timestamp("2020-02-20"), pd.Timestamp("2020-06-30"), color=LIGHT, alpha=0.35, lw=0)
    ax.text(pd.Timestamp("2020-07-10"), ax.get_ylim()[0] * 0.9, "COVID crash", color=QUIET, fontsize=8)
    ax.set_ylabel("cumulative points of Nifty, after costs")
    ax.legend(loc="upper left")
    ax.set_title("Neither straddle builds a reliable profit; both ranges include zero", loc="left")
    save(fig, "fig_cumulative")


def after_aug() -> None:
    """Exhibit 11: version 1 on the 16 weeks entered 19 Aug to 2 Dec 2026, filled weeks marked."""
    t = pd.read_csv(TABLES / "stage4_after_aug_weeks.csv", parse_dates=["entry"])
    t = t[(t.version == "version 1") & (t.entry >= "2026-08-19")].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=WIDE)
    colours = [ACCENT if f else GREY for f in t.uses_fill]
    ax.bar(range(len(t)), t.pnl, color=colours, width=0.65)
    avg = t.pnl.mean()
    ax.axhline(0, color=QUIET, lw=0.8)
    ax.axhline(avg, color=QUIET, lw=0.8, ls="--")
    ax.text(len(t) - 0.4, avg, f" average {avg:+.0f}", color=QUIET, fontsize=8, va="center")
    for i, v in enumerate(t.pnl):
        if abs(v) >= 190:
            ax.text(i, v + (8 if v > 0 else -8), f"{v:+.0f}", ha="center", va="bottom" if v > 0 else "top",
                    fontsize=8, color=INK)
    ax.set_xticks(range(len(t)), [d.strftime("%-d %b") for d in t.entry], rotation=60, fontsize=8)
    ax.set_xlim(-0.6, len(t) + 1.2)
    ax.set_ylabel("points of Nifty, after costs")
    filled = t.pnl[t.uses_fill].sum()
    ax.bar(0, 0, color=ACCENT, label=f"held strike priced with Black-76 ({t.uses_fill.sum()} weeks: {filled:+.0f})")
    ax.bar(0, 0, color=GREY, label=f"all prices from Dhan ({(~t.uses_fill).sum()} weeks: {t.pnl[~t.uses_fill].sum():+.0f})")
    ax.legend(loc="lower left", fontsize=8)
    ax.set_ylim(bottom=t.pnl.min() * 1.5)  # room for the legend under the lowest bar
    ax.set_title(f"On 16 weeks the rules never saw, the weekly trade lost {t.pnl.sum():+,.0f} points",
                 loc="left")
    def slide_fix(a):  # shorter legend labels, so the larger lettering clears the -369 bar
        texts = a.get_legend().get_texts()
        texts[0].set_text(f"Black-76 price ({t.uses_fill.sum()} weeks: {filled:+.0f})")
        texts[1].set_text(f"Dhan prices ({(~t.uses_fill).sum()} weeks: {t.pnl[~t.uses_fill].sum():+.0f})")
    save(fig, "fig_after_aug", slide_fix=slide_fix)


# ---------- LaTeX tables, written from the same frozen tables ----------

def write_tex(name: str, body: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.tex").write_text(body)
    print("wrote", OUT / f"{name}.tex")


def tab_stage1() -> None:
    """Exhibit 5: out-of-sample R2 by target and model, best in bold, and the DM p-value of PDV against HAR."""
    s = pd.read_csv(TABLES / "stage1_scores.csv")
    s = s[s.group == "main"]
    models = ["PDV", "HAR", "GARCH", "Same as yesterday"]
    names = {"VIX": "India VIX (same day)", "nifty 1d": "Nifty, 1 day", "nifty 5d": "Nifty, 5 days",
             "nifty 21d": "Nifty, 21 days", "banknifty 1d": "Bank Nifty, 1 day",
             "banknifty 5d": "Bank Nifty, 5 days", "banknifty 21d": "Bank Nifty, 21 days"}
    rows = []
    for case, label in names.items():
        c = s[s.case == case].set_index("model")
        best = c.loc[models, "r2"].idxmax()
        cells = [f"\\textbf{{{c.at[m, 'r2']:.3f}}}" if m == best else f"{c.at[m, 'r2']:.3f}" for m in models]
        rows.append(f"{label} & " + " & ".join(cells) + f" & {c.at['HAR', 'p_se']:.2f} \\\\")
    body = ("\\begin{tabular}{lrrrrr}\n\\toprule\n"
            "Target & PDV & HAR & GARCH & Same as & $p$, PDV \\\\\n"
            " & & & & yesterday & vs HAR \\\\\n\\midrule\n"
            + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    write_tex("tab_stage1", body)


# The paper's US values (Guyon and Lekeufack, as quoted in reports/results_log.md, 4 Dec 2026).
PAPER_US = {"test_r2": 0.855, "beta0": 0.057, "beta1": -0.095, "beta2": 0.82,
            "alpha1": 1.06, "delta1": 0.020, "alpha2": 1.60, "delta2": 0.052}


def tab_us() -> None:
    """Exhibit 4: our US fit against the paper's."""
    us = pd.read_csv(TABLES / "robustness_us.csv").set_index("kernel").loc["tspl"]
    labels = {"test_r2": "Test $R^2$", "beta0": "$\\beta_0$", "beta1": "$\\beta_1$", "beta2": "$\\beta_2$",
              "alpha1": "$\\alpha_1$", "delta1": "$\\delta_1$", "alpha2": "$\\alpha_2$", "delta2": "$\\delta_2$"}
    rows = [f"{lab} & {us[k]:.4f} & {PAPER_US[k]:.3f} \\\\" for k, lab in labels.items()]
    body = ("\\begin{tabular}{lrr}\n\\toprule\n & Ours & Paper \\\\\n\\midrule\n"
            + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    write_tex("tab_us", body)


def tab_spreads() -> None:
    """Exhibit 10: measured bid-ask spreads (2025 to Jul 2026) against the spreads assumed."""
    t = pd.read_csv(TABLES / "spread_check_by_trade.csv").set_index("trade")
    rows = []
    for k, label in [("weekly", "Weekly straddle"), ("monthly", "Monthly straddle")]:
        r = t.loc[k]
        rows.append(f"{label} & {int(r.usable)} & {r.median_spread:.2f} & {r.p90_spread:.2f} & "
                    f"{r.median_assumed:.2f} & {100 * r.share_wider_than_assumed:.0f}\\% \\\\")
    body = ("\\begin{tabular}{lrrrrr}\n\\toprule\n"
            "Trade & Trades & Median & 90th pct & Assumed & Wider than \\\\\n"
            " & & spread & spread & (median) & assumed \\\\\n\\midrule\n"
            + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    write_tex("tab_spreads", body)


def tab_stage4() -> None:
    """The Stage 4 results in one table: main sample, version 2, and the weeks after the main sample."""
    w = pd.read_csv(TABLES / "stage4_summary.csv").set_index("version").loc["every week"]
    m = pd.read_csv(TABLES / "stage4_monthly_summary.csv").set_index("version").loc["every month"]
    v2 = pd.read_csv(TABLES / "stage4_v2_walk_forward.csv").set_index("series")
    a = pd.read_csv(TABLES / "stage4_after_aug_summary.csv")
    a = a[a["sample"].str.startswith("test")].set_index("version")

    def row(label, n, unit, avg, sharpe, lo, hi):
        return f"{label} & {n} {unit} & {avg:+.2f} & {sharpe:+.2f} & ({lo:+.2f}, {hi:+.2f}) \\\\"

    rows = [
        "\\multicolumn{5}{l}{\\emph{Main sample, Jan 2020 to Jul 2026, rules written first}} \\\\",
        row("Weekly, version 1", int(w.traded), "weeks", w.avg_points_traded, w.sharpe, w.sharpe_lo, w.sharpe_hi),
        row("Monthly", int(m.traded), "months", m.avg_points_traded, m.sharpe, m.sharpe_lo, m.sharpe_hi),
        "\\multicolumn{5}{l}{\\emph{Version 2, walk-forward choice, 2022 to Jul 2026}} \\\\",
    ]
    for k, label in [("walk-forward choice", "Walk-forward choice"), ("v1 on the same weeks", "Version 1, same weeks")]:
        r = v2.loc[k]
        rows.append(row(label, int(r.traded), "weeks", r.avg_points_traded, r.sharpe, r.sharpe_lo, r.sharpe_hi))
    rows.append("\\multicolumn{5}{l}{\\emph{Weeks the rules never saw, entered 19 Aug to 2 Dec 2026}} \\\\")
    for k, label in [("version 1", "Weekly, version 1"), ("hold to expiry", "Weekly, hold to expiry")]:
        r = a.loc[k]
        rows.append(row(label, int(r.traded), "weeks", r.avg_points_traded, r.sharpe, r.sharpe_lo, r.sharpe_hi))
    body = ("\\begin{tabular}{llrrr}\n\\toprule\n"
            "Trade & Sample & Points per & Sharpe & 95\\% range \\\\\n"
            " & & period & & \\\\\n\\midrule\n"
            + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    write_tex("tab_stage4", body)


def main() -> None:
    kernel()
    vix_vs_realized()
    event_days()
    residual_weight()
    greek_split()
    cumulative()
    after_aug()
    tab_stage1()
    tab_us()
    tab_spreads()
    tab_stage4()


if __name__ == "__main__":
    main()
