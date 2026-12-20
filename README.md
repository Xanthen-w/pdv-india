# Is India VIX's Extra Fear Information or a Fee?

[![tests](https://github.com/Xanthen-w/pdv-india/actions/workflows/tests.yml/badge.svg)](https://github.com/Xanthen-w/pdv-india/actions/workflows/tests.yml)

**Shivank Arya**, Finance Club, IIT Roorkee, December 2026

**Read:** [Report (PDF, 10 pages)](pdf/Shivank_Arya_PDV_India_Report.pdf) ·
[Slides (PDF)](pdf/Shivank_Arya_PDV_India_Slides.pdf)

Does the path-dependent volatility (PDV) model of Guyon and Lekeufack (2023) work on
Nifty and Bank Nifty? And is the part of India VIX that past returns cannot explain
*information* about future movement, or a *premium* paid by option buyers?

The LaTeX sources of the report and slides are in `report/` and `slides/`. Every
result, including results later corrected, is logged with its date in
`reports/results_log.md`.

## Main findings

1. **PDV works in India.** From past Nifty returns alone it explains 81% of the
   variation in India VIX out of sample (January 2019 to July 2026). For realized
   volatility it beats HAR and GARCH on R² for all six targets, but not HAR
   significantly.
2. **Indian features help a little.** Overnight gaps plus event days pass a strict
   test in 4 of 21 cases. Budget days move about 1.7 times the forecast.
3. **The India VIX residual is mostly information.** Its weight in forecasting the
   next 21 days' volatility is 0.81 (95% range 0.45 to 1.17). A weight of 0 would
   mean a pure premium, and 1 pure information.
4. **Selling volatility did not pay after costs.** A delta-hedged weekly straddle
   earned −2.18 Nifty points a week over 337 weeks (Sharpe −0.21). Selling only when
   the residual was high made it worse. A monthly straddle earned +13.77 points a
   month (Sharpe 0.27), which could be luck. On 16 later weeks the rules never saw,
   the weekly trade lost again.

## How the work was done

- Each stage's tests were written down, with a date, before its results were seen.
  The files are `docs/stage*_rules.md` and `docs/robustness_rules.md`.
- Every forecast uses only data known on its day. Trades are entered one day after
  the signal, and models are refitted forward through time (walk-forward).
- The main sample ends on 31 July 2026. Later weeks were kept for a final test.
- Automated tests check for look-ahead: they scramble every price after a date and
  confirm that no earlier forecast changes.

## Layout

Every file, and every short name used in file names, is explained in
[`docs/file_guide.md`](docs/file_guide.md).

| Folder | Contents |
|---|---|
| `src/pdv_india/` | All analysis code: data readers, model, benchmarks, walk-forward, stages 1 to 4, robustness |
| `pdf/` | The final report and slides |
| `tests/` | 155 automated tests (data readers, realized volatility, kernels, Black-76 and Greeks, no look-ahead). Without the raw data, 147 run and 8 skip themselves |
| `scripts/make_figures.py` | Builds every figure and table in the report and slides from the processed results in `data/processed` |
| `scripts/fetch_tick_subset.py` | One-off step that pulled the needed tick files from the private data (not part of the analysis) |
| `reports/tables/` | Result tables (CSV) written by each stage |
| `reports/figures/` | Figures (PDF) and LaTeX tables used by the report and slides |
| `reports/results_log.md` | Dated log of every result |
| `docs/` | The original plan, the written rules for each stage (dated before its results), and the file guide |
| `reference/` | Event dates, cost rates and lot sizes, each with a source; checksums of the public raw files |
| `report/`, `slides/` | LaTeX sources of the report and the Beamer slides |
| `DATA.md` | Every data source, its period and how it is cleaned |

## Rebuilding

You need [uv](https://docs.astral.sh/uv/). It installs the pinned Python 3.11 and the
package versions in `uv.lock`. Random seeds are fixed (20261220). Raw data goes in
`data/raw`, which is never committed. The analysis never downloads anything.

```
uv sync --locked
uv run python -m pdv_india.build          # all processed data (Parquet, in data/processed)
uv run python -m pdv_india.us_check       # check against the paper (report Section 3)
uv run python -m pdv_india.stage1         # Stage 1 (about 9 minutes)
uv run python -m pdv_india.stage2         # Stage 2
uv run python -m pdv_india.stage3         # Stage 3
uv run python -m pdv_india.stage4         # Stage 4, weekly
uv run python -m pdv_india.stage4_v2
uv run python -m pdv_india.stage4_monthly
uv run python -m pdv_india.spread_check
uv run python -m pdv_india.stage4_after_aug
uv run python -m pdv_india.robustness
uv run python scripts/make_figures.py
uv run pytest
```

A full rebuild takes about 25 minutes. On 18 December 2026 a rebuild from an empty
`data/processed` reproduced every tracked output byte for byte.

To compile the report and slides (we used [Tectonic](https://tectonic-typesetting.github.io/)).
They read the committed figures and tables, so this works on a fresh clone without any data:

```
cd report && tectonic main.tex     # then copied to pdf/Shivank_Arya_PDV_India_Report.pdf
cd slides && tectonic slides.tex   # then copied to pdf/Shivank_Arya_PDV_India_Slides.pdf
```

**What others can rebuild.** The option data is private (see below). From public data
alone you can rebuild the US check and Stages 1 to 3: `DATA.md` lists the exact files,
where to get them and their checksums. Stage 4, the trade parts of the robustness
check and `make_figures.py` need the private option files; without them `build` skips
the option tables. The committed tables in `reports/tables/` and figures in
`reports/figures/` hold every Stage 4 result.

## Data and credits

Full details are in `DATA.md`.

- **Nifty, Bank Nifty and India VIX daily prices:** NSE website.
- **Nifty Indices Dataset** by sudalairajkumar,
  [Kaggle](https://www.kaggle.com/datasets/sudalairajkumar/nifty-indices-dataset),
  licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We
  cleaned it and combined it with NSE's files and the set below.
- **NSE - Nifty 50 Index Minute data (2015 to 2026)** by debashis74017,
  [Kaggle](https://www.kaggle.com/datasets/debashis74017/nifty-50-minute-data),
  CC0 (public domain). No credit is required, but we give it.
- **S&P 500 daily closes:** the skfolio Python package (BSD-3 licence). **Cboe VIX
  history:** Cboe website. Both are used only for the check against the paper.
- **91-day Treasury Bill auctions:** Reserve Bank of India.
- **Option prices:** commercial vendor files and broker (Dhan) files, used with
  permission.

The prices come from NSE, whose own terms may also apply.

## Privacy and redistribution

This repository contains code, rules, result tables and figures only. **No raw or
processed price data is shared**, and the option data must not be redistributed. Any
dataset built from the CC BY-SA set and shared would have to carry the same or a
compatible licence; we do not share one.

## License

The code (`src/`, `tests/`, `scripts/`) is under the [MIT License](LICENSE). The
report, slides, documentation, figures and tables are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): reuse them freely with
credit. Third-party data keeps its own licence (see above).

## Citation

GitHub's "Cite this repository" button uses `CITATION.cff`. In text:

Arya, S. (2026). *Is India VIX's Extra Fear Information or a Fee? Path-dependent
volatility on Nifty and Bank Nifty.* Finance Club, IIT Roorkee.

## Reference

Guyon, J. and Lekeufack, J. (2023). Volatility is (mostly) path-dependent.
*Quantitative Finance* 23(9), 1221–1258. doi:10.1080/14697688.2023.2221281
