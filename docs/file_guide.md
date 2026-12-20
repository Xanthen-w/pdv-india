# File guide

What every file in this project is, in plain words. To read the work, open the two PDFs in `pdf/`; everything
else supports them.

## Words used in file names

| In a name | Means |
|---|---|
| `pdv` | Path-dependent volatility, the model tested (Guyon and Lekeufack, 2023) |
| `stage1` to `stage4` | The four questions of the project: does the model forecast Indian volatility; do Indian features help; is the India VIX residual information or premium; can a trader collect the premium |
| `us_check` | The check that our code reproduces the paper's US results |
| `monthly` | The monthly straddle trade (the main trade is weekly) |
| `v2` | Version 2 of the weekly trade: fixes chosen after seeing version 1 |
| `after_aug`, `after_main` | The weeks after the main sample, which ends on 31 July 2026 |
| `spread_check` | Measured bid-ask spreads compared with the assumed ones |
| `robustness` | The main tests rerun with the paper's other kernel shape (two exponentials) |
| `tspl`, `exp2` (in columns) | The two kernel shapes: time-shifted power law (main) and two exponentials (check) |
| `gfdl`, `tick`, `dhan` | The three kinds of option files: vendor 1-minute files (Global Datafeeds format), vendor tick files with bid and ask, and Dhan broker files |
| `fig_` / `tab_` | A chart / a LaTeX table used in the report |
| `_slide` | The same chart redrawn for the slides (larger text, no title) |

## Folders

| Folder | Contents |
|---|---|
| `pdf/` | The final report and slides |
| `report/` | LaTeX source of the report (`main.tex`, one file per section in `sections/`, `references.bib`) |
| `slides/` | LaTeX source of the slides |
| `reports/` | Everything the analysis produced: result tables, charts and the dated results log. Not to be confused with `report/` |
| `src/pdv_india/` | All analysis code |
| `tests/` | 155 automated tests, one file per part of the code |
| `docs/` | The original plan and the rules of each stage, written and dated before the results |
| `reference/` | Hand-made inputs, each with its source: event dates, cost rates, lot sizes; checksums of the public data |
| `scripts/` | Two helper scripts (see below) |

## Analysis code (`src/pdv_india/`)

| File | What it does |
|---|---|
| **Data** | |
| `daily.py` | Builds one clean daily price table for Nifty, Bank Nifty and India VIX from NSE and Kaggle files |
| `realized.py` | Realized volatility: how much an index really moved each day, from 5-minute returns plus the overnight move |
| `options.py` | Daily closing prices of Nifty weekly options from the vendor's 1-minute database |
| `gfdl.py` | Daily closes of Nifty options (all expiries) and futures from the vendor's 1-minute files |
| `tick.py` | Daily closes and closing bid and ask from the vendor's tick files |
| `dhan.py` | Daily option closes from the Dhan broker files (July to December 2026) |
| `rates.py` | The risk-free rate: RBI 91-day Treasury Bill auctions |
| `events.py` | Budget, RBI policy, election and expiry dates |
| `expiry.py` | Nifty expiry dates by NSE's rules |
| `costs.py` | Taxes, fees, brokerage and lot sizes on each date |
| `build.py` | Runs all the data steps; one command rebuilds every processed file |
| `config.py` | Folder paths and fixed dates used everywhere |
| **Models and testing** | |
| `model.py` | The PDV model: kernels, features and fitting |
| `baselines.py` | The rival models: HAR and GARCH(1,1) |
| `walkforward.py` | Monthly walk-forward testing: fit on the past only, forecast the next month |
| `metrics.py` | Scores (R², RMSE, QLIKE) and the Diebold-Mariano test |
| `pricing.py` | Black-76 option prices, Greeks and implied volatility |
| **The stages** | |
| `us_check.py` | Reproduces the paper's US result |
| `stage1.py` | Stage 1: PDV against HAR, GARCH and "same as yesterday" on seven targets |
| `stage2.py` | Stage 2: overnight gaps, event days and the SEBI break test |
| `stage3.py` | Stage 3: the India VIX residual and the information-or-premium test |
| `stage4.py` | Stage 4: the weekly delta-hedged straddle (version 1) |
| `stage4_v2.py` | Version 2 of the weekly trade and its walk-forward choice |
| `stage4_monthly.py` | The monthly straddle |
| `spread_check.py` | Measured bid-ask spreads, and the trades rerun with them |
| `stage4_after_aug.py` | The 16 weeks the rules never saw |
| `robustness.py` | The main tests rerun with the two-exponential kernel |

## Scripts (`scripts/`)

| File | What it does |
|---|---|
| `make_figures.py` | Draws every chart and LaTeX table in the report and slides from the results |
| `fetch_tick_subset.py` | One-off step that copied only the needed tick files from the private data folder (not part of the analysis) |

## Result tables (`reports/tables/`, CSV, open in Excel)

| File | Contents |
|---|---|
| **Stage 1** | |
| `stage1_scores.csv` | Every model's out-of-sample scores for all seven targets, in the main test and every check |
| **Stage 2** | |
| `stage2_scores.csv` | Scores of the models with overnight gaps and event days added |
| `stage2_event_days.csv` | Actual against forecast volatility on Budget, RBI, election and expiry days |
| `stage2_break.csv` | The SEBI break test on the real date and on the 78 fake dates |
| **Stage 3** | |
| `stage3_residual.csv` | The residual's average, spread and persistence |
| `stage3_daily_link.csv` | Whether the residual's daily changes follow the day's return |
| `stage3_fair_test.csv` | The fair test (weights b and c) at each horizon and in each check |
| `stage3_out_of_sample.csv` | Whether adding the residual improves forecasts out of sample |
| **Stage 4, weekly** | |
| `stage4_summary.csv` | Headline results of the three versions (every week, PDV signal, HAR signal) |
| `stage4_checks.csv` | The same under each check (spreads, lot size, no COVID, hold to expiry, no hedge and others) |
| `stage4_attribution.csv` | Where the P&L came from: delta, gamma, theta, vega, unexplained, fees and spreads |
| `stage4_by_year.csv` | Results by year |
| `stage4_timing.csv` | Whether the signal picks better or worse weeks |
| `stage4_after_main.csv` | The 3 weeks after 31 July 2026 in the first option data |
| **Stage 4, version 2** | |
| `stage4_v2_full_sample.csv` | The eight variants over the whole sample (in-sample) |
| `stage4_v2_walk_forward.csv` | The walk-forward choice against version 1, from 2022 |
| `stage4_v2_walk_forward_choices.csv` | How often each variant was chosen |
| `stage4_v2_walk_forward_weeks.csv` | Each of the 233 weeks: the variant chosen and its P&L |
| **Stage 4, monthly** | |
| `stage4_monthly_summary.csv` | Headline results of the monthly straddle |
| `stage4_monthly_checks.csv` | The same under each check |
| `stage4_monthly_attribution.csv` | Where the monthly P&L came from |
| `stage4_monthly_by_year.csv` | Monthly results by year |
| `stage4_monthly_timing.csv` | Whether the signal picks better or worse months |
| `stage4_monthly_iv_vs_vix.csv` | The monthly straddle's implied volatility against India VIX |
| **Measured spreads** | |
| `spread_check_by_trade.csv` | Measured against assumed spreads, weekly and monthly options |
| `spread_check_by_year.csv` | The same by year |
| `spread_check_by_days_left.csv` | The same by days left to expiry |
| `spread_check_futures.csv` | The near-month future's measured spread |
| `spread_check_rerun.csv` | The 2025-26 trades rerun with measured spreads: summary |
| `spread_check_rerun_trades.csv` | The same, trade by trade |
| **The 16 weeks after the main sample** | |
| `stage4_after_aug_summary.csv` | Headline results |
| `stage4_after_aug_weeks.csv` | Each week, with its P&L split |
| `stage4_after_aug_fills.csv` | The prices filled with Black-76 where the broker files had none |
| `stage4_after_aug_overlap.csv` | The six weeks in both the vendor and the Dhan files, compared |
| **Other kernel shape** | |
| `robustness_us.csv` | The US check with both kernels |
| `robustness_stage1.csv` | Stage 1 scores and rankings with both kernels |
| `robustness_residual.csv` | The residual from both kernels compared |
| `robustness_stage3_fair.csv` | The fair test with the two-exponential kernel |
| `robustness_stage3_oos.csv` | The out-of-sample test with the two-exponential kernel |
| `robustness_stage4.csv` | The trade and the timing test with the two-exponential signal |

The results log (`reports/results_log.md`) records every result with its date, including those later corrected.

## Charts (`reports/figures/`)

| File | Chart |
|---|---|
| `fig_vix_vs_realized` | India VIX against the volatility that followed |
| `fig_kernel` | How much a past day's return counts in the model |
| `fig_event_days` | Actual over forecast volatility on event days |
| `fig_residual_weight` | The weight on the India VIX residual (the Stage 3 answer) |
| `fig_greek_split` | Where the weekly straddle's P&L went |
| `fig_cumulative` | Cumulative P&L of the weekly and monthly straddles |
| `fig_after_aug` | The 16 weeks the rules never saw, week by week |
| `tab_stage1`, `tab_stage4`, `tab_spreads`, `tab_us` | LaTeX tables used in the report |

## Rules, written before the results (`docs/`)

| File | Written | Covers |
|---|---|---|
| `original_plan.md` | 3 Dec 2026 | The plan: forecast horizons, the Stage 3 test and the monthly straddle |
| `stage1_rules.md` | 4 Dec 2026 | Stage 1 |
| `stage2_rules.md` | 4 Dec 2026 | Stage 2 |
| `stage3_rules.md` | 4 Dec 2026 | Stage 3 |
| `stage4_rules.md` | 4 Dec 2026 | The weekly straddle |
| `robustness_rules.md` | 6 Dec 2026 | The two-exponential kernel check |
| `stage4_v2_rules.md` | 7 Dec 2026 | Version 2 of the weekly trade |
| `stage4_monthly_rules.md` | 10 Dec 2026 | The monthly straddle and the spread check |
| `stage4_after_aug_rules.md` | 11 Dec 2026 | The 16 weeks after the main sample |

## Other files

| File | What it is |
|---|---|
| `README.md` | Findings, how the work was done, how to rebuild it |
| `DATA.md` | Every data source, its period, its cleaning, and which files are public |
| `LICENSE` | MIT licence for the code; the README gives CC BY 4.0 for the text and figures |
| `CITATION.cff` | How to cite the project |
| `pyproject.toml`, `uv.lock`, `.python-version` | The pinned Python version and package versions, so the results rebuild exactly |
| `.github/workflows/tests.yml` | Runs the tests on GitHub at every change |
| `.gitignore`, `report/.gitignore`, `slides/.gitignore` | Tell git which files never to store (the data and LaTeX build files) |
| `reference/costs.csv`, `lot_sizes.csv`, `events.csv` | Dated cost rates, lot sizes and event dates, each with its source |
| `reference/public_data_sha256.txt` | Fingerprints of the public data files, to check a download matches ours |
