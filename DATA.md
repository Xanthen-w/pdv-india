# Data

Raw files live in `data/raw` and are never committed. Rebuild with `uv run python -m pdv_india.build`.

| Data | Folder in `data/raw` | From | Notes |
|---|---|---|---|
| Nifty, Bank Nifty daily | `nifty_daily`, `banknifty_daily` | NSE website, 3 Dec 2026 | 2015 and 2026 |
| India VIX daily | `indiavix_daily` | NSE website, 3 Dec 2026 | 2015, 2021 and 2026 |
| Older daily set | `kaggle_daily_2000_2024` | Kaggle, sudalairajkumar/nifty-indices-dataset | Nifty to 2 Jan 2024; Bank Nifty and VIX to 7 Jul 2021. License: CC BY-SA 4.0 |
| Daily and minute set | `kaggle_index_minute_2015_2026` | Kaggle, debashis74017/nifty-50-minute-data | Daily to 19 May 2026; minute 9 Jan 2015 to 15 May 2026. License: CC0 (public domain) |
| S&P 500 daily close | `us/sp500_index.csv.gz` | skfolio 1.15.10 Python package | 2 Jan 1990 to 28 Dec 2022. Package license BSD-3 (copy in `us`). Used only for the US check |
| US VIX daily | `us/vix_history.pdf`, `us/vix_history.csv` | Cboe website, 4 Dec 2026 | Cboe's `VIX_History.csv` page was saved as a PDF (142 pages); the CSV is all 9,329 rows read from it, 2 Jan 1990 to 2 Dec 2026, in Cboe's own format. Used only for the US check |
| Nifty weekly options and spot, 1 minute | `5_DuckDB_NIFTY_NearestWeeklyOptions_and_Spot_1min_2020-Aug2026` | Private, shared with permission, 4 Dec 2026 | One DuckDB file. Nearest weekly expiry only (0 to 7 days), calls and puts, all strikes, 1 Jan 2020 to 21 Aug 2026. No futures. Commercial data: never shared. For Stage 4 |
| Nifty options and futures, 1 minute, all expiries | `1_NIFTY_Options_1min_Candles_2020-2024` | Private, shared with permission (folder 1), downloaded 10 Dec 2026 | Global Datafeeds NFO files: yearly zips of daily CSVs (some inside monthly zips; Dec 2024 one level deeper), 1 Jan 2020 to 31 Dec 2024. Every Nifty option expiry; futures only from 2 Jan 2023 (2020-2022 files hold options only). Closes identical to the DuckDB for all 147,053 overlapping rows. Never shared. For the monthly test |
| Nifty tick data, selected contracts | `3_FnO_Tick_subset` | Private, shared with permission (folder 3, about 22 GB), pulled 10 Dec 2026 by `scripts/fetch_tick_subset.py` | Global Datafeeds tick files with last price, best bid and best ask, 1 Jan 2025 to 2 Jul 2026. Only the files needed: NIFTY-I every day, weekly held strikes on entry and exit days, monthly held, wing and near-spot strikes. `listing.json` lists every file in the folder; `manifest.csv` what was pulled. Never shared. For the monthly test and the spread check |
| Nifty weekly options, 1 minute, Dhan | `nifty_weekly_options_1min.zip` (top of `data/raw`) | Private, pulled from the Dhan broker API and shared as a file with permission, 11 Dec 2026 | Dhan rolling format: nearest weekly expiry, ATM-10 to ATM+10 strikes, calls and puts, 1 Jul to 10 Dec 2026, plus Nifty spot 1-minute and daily. No expiry column (expiry from the NSE rule) and no 15:30 bar (close = 15:29 bar). 15:29 closes identical to the DuckDB in 57% of rows, 90th percentile gap 0.45 points. Never shared. For the test after the main sample |
| Nifty 50 index, 1 minute | `2_NIFTY50_Index_1min_Candles_2020-2024` | Private, shared with permission, 4 Dec 2026 | Yearly zips of Global Datafeeds files. Not used; overlaps the Kaggle minute set |
| Nifty indices and VIX, daily | `6_NIFTY_Indices_and_VIX_Daily_2000-Dec2026` | Private, shared with permission, 4 Dec 2026 | To 3 Dec 2026. Not used; may serve as a cross-check |
| 91-day Treasury Bill auctions | `Auctions of 91-Day Government of India Treasury Bills.xlsx` (top of `data/raw`) | Reserve Bank of India, downloaded 5 Dec 2026 | Every auction, Jan 1993 to 2 Dec 2026. Implicit yield at cut-off, actual/365. Rate for Stage 4 option pricing |

## Rebuilding from public data
The US check and Stages 1 to 3 need only public files. Place them in `data/raw` with exactly these names
(`reference/public_data_sha256.txt` lists all 18 with their SHA-256):

| Path in `data/raw` | Where to get it |
|---|---|
| `nifty_daily/nifty_2015.csv`, `nifty_daily/nifty_2026.csv` | NSE website, Historical Index Data, NIFTY 50, CSV download for calendar 2015 and for 1 Jan to 3 Dec 2026 |
| `banknifty_daily/banknifty_2015.csv`, `banknifty_daily/banknifty_2026.csv` | The same for NIFTY BANK |
| `indiavix_daily/vix_2015.csv`, `vix_2021.csv`, `vix_2026.csv` | NSE website, India VIX historical data, CSV download for calendar 2015, calendar 2021 and 1 Jan to 3 Dec 2026 |
| `nifty_daily/nifty_2025dec_2026dec.csv` | NSE, NIFTY 50, Dec 2025 to Dec 2026. Used only by one test |
| `kaggle_daily_2000_2024/` with `NIFTY 50.csv`, `NIFTY BANK.csv`, `INDIAVIX.csv` | Kaggle, sudalairajkumar/nifty-indices-dataset (unzipped) |
| `kaggle_index_minute_2015_2026/` with `NIFTY 50_day.csv`, `NIFTY BANK_day.csv`, `INDIA VIX_day.csv`, `NIFTY 50_minute.csv`, `NIFTY BANK_minute.csv` | Kaggle, debashis74017/nifty-50-minute-data (unzipped) |
| `us/sp500_index.csv.gz` | The file of that name inside the skfolio 1.15.10 package (`skfolio/datasets/data/`) |
| `us/vix_history.csv` | Cboe, VIX historical data, `VIX_History.csv` |

Then run the commands in the README. Check the files with
`cd data/raw && shasum -a 256 -c ../../reference/public_data_sha256.txt`. The Kaggle sets and Cboe's file are
updated by their owners, so a newer download can differ from ours and move the results slightly (for example,
more minute data changes which days use 5-minute realized volatility). Byte-identical outputs need our versions.

Stage 4 and the trade parts of the robustness check also need the private option files and the RBI Treasury Bill
file. Without them, `build` skips the option tables.

## Rules for the daily table
1. For each day use NSE, then the older Kaggle set, then the newer one. NSE agreed with the older set in 2015, where the two sets differed.
2. Drop rows with a zero price. NSE and the older set have zeros for India VIX on 12 Feb and 30 Mar 2021 and repeat the previous close. We use the newer set there; its closes (22.04, 20.49) agree with the next day's opening values.
3. For Nifty and Bank Nifty, a row with open = high = low = close is treated as close only. This covers Bank Nifty before mid-2005 and early Nifty.
4. Nifty's dates are the trading calendar.
5. `nifty_2025dec_2026dec.csv` is used only as a test.

## Rules for realized volatility
1. A 5-minute day must start at 9:15, end at 15:29 and have at least 320 one-minute rows. Otherwise we use the daily range.
2. The overnight move on a 5-minute day runs from the last traded minute of the day before to the 9:15 open. NSE's official close is an average of the last 30 minutes, so it is used only where there are no minutes.
3. Range and 5-minute levels are close but not the same, so each row says which one it uses. We do not rescale them.

## Licenses
Read from the Kaggle pages on 3 Dec 2026.
- **Nifty Indices Dataset** by sudalairajkumar, [Kaggle](https://www.kaggle.com/datasets/sudalairajkumar/nifty-indices-dataset), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We cleaned it and combined it with other sources. Credit it in the README and report. Any shared dataset built from it must use the same or a compatible license.
- **NSE - Nifty 50 Index Minute data (2015 to 2026)** by debashis74017, [Kaggle](https://www.kaggle.com/datasets/debashis74017/nifty-50-minute-data), CC0. No credit is required, but we give it.
- The prices originate from NSE, whose own terms may also apply. We do not share raw or processed data.

## Known limits
- India VIX starts on 2 Mar 2009. NSE's website had nothing for Mar 2008 to Mar 2010, so the earliest part is unchecked. We repeat the VIX test from July 2010.
- India VIX on 22 Aug 2013 has a low above its close. Only the close is used.
- A closing auction sets the Nifty close from 3 Aug 2026, after the main sample ends on 31 Jul 2026.
