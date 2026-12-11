# Data

Raw files live in `data/raw` and are never committed. Rebuild with `uv run python -m pdv_india.build`.

| Data | Folder in `data/raw` | From | Notes |
|---|---|---|---|
| Nifty, Bank Nifty daily | `nifty_daily`, `banknifty_daily` | NSE website, 3 Dec 2026 | 2015 and 2026 |
| India VIX daily | `indiavix_daily` | NSE website, 3 Dec 2026 | 2015, 2021 and 2026 |
| Older daily set | `kaggle_daily_2000_2024` | Kaggle, sudalairajkumar/nifty-indices-dataset | Nifty to 2 Jan 2024; Bank Nifty and VIX to 7 Jul 2021. License: CC BY-SA 4.0 |
| Daily and minute set | `kaggle_index_minute_2015_2026` | Kaggle, debashis74017/nifty-50-minute-data | Daily to 19 May 2026; minute 9 Jan 2015 to 15 May 2026. License: CC0 (public domain) |
| S&P 500 daily close | `us/sp500_index.csv.gz` | skfolio 1.15.10 Python package | 2 Jan 1990 to 28 Dec 2022. Package license BSD-3 (copy in `us`). Used only for the US check |
| US VIX daily | `us/vix_history.pdf`, `us/vix_history.csv` | Cboe website, 4 Dec 2026 | The user saved Cboe's `VIX_History.csv` page as a PDF (142 pages). The CSV is all 9,329 rows read from it, 2 Jan 1990 to 2 Dec 2026. Used only for the US check |
| Stock minute prices | `minute_2026_nifty500` | User's senior | Not used in the main plan. Origin and permission to be recorded |
| Nifty weekly options and spot, 1 minute | `5_DuckDB_NIFTY_NearestWeeklyOptions_and_Spot_1min_2020-Aug2026` | User's senior, 4 Dec 2026 | One DuckDB file. Nearest weekly expiry only (0 to 7 days), calls and puts, all strikes, 1 Jan 2020 to 21 Aug 2026. No futures. Probably from Global Datafeeds (paid). The senior allowed its use in this project (user, 5 Dec 2026); the original vendor is not confirmed, so the data is never shared. For Stage 4 |
| Nifty options and futures, 1 minute, all expiries | `1_NIFTY_Options_1min_Candles_2020-2024` | User's senior (Drive folder 1), downloaded 10 Dec 2026 with the user's approval | Global Datafeeds NFO files: yearly zips of daily CSVs (some inside monthly zips; Dec 2024 one level deeper), 1 Jan 2020 to 31 Dec 2024. Every Nifty option expiry; futures only from 2 Jan 2023 (2020-2022 files hold options only). Closes identical to the DuckDB for all 147,053 overlapping rows. Never shared. For the monthly test |
| Nifty tick data, selected contracts | `3_FnO_Tick_subset` | User's senior (Drive folder 3, about 22 GB), pulled 10 Dec 2026 by `scripts/fetch_tick_subset.py` with the user's approval | Global Datafeeds tick files with last price, best bid and best ask, 1 Jan 2025 to 2 Jul 2026. Only the files needed: NIFTY-I every day, weekly held strikes on entry and exit days, monthly held, wing and near-spot strikes. `listing.json` lists every file in the folder; `manifest.csv` what was pulled. Never shared. For the monthly test and the spread check |
| Nifty weekly options, 1 minute, Dhan | `nifty_weekly_options_1min.zip` (top of `data/raw`) | User's senior, pulled from Dhan and shared as a file on 11 Dec 2026 | Dhan rolling format: nearest weekly expiry, ATM-10 to ATM+10 strikes, calls and puts, 1 Jul to 10 Dec 2026, plus Nifty spot 1-minute and daily. No expiry column (expiry from the NSE rule) and no 15:30 bar (close = 15:29 bar). 15:29 closes identical to the DuckDB in 57% of rows, 90th percentile gap 0.45 points. Never shared. For the test after the main sample |
| Nifty 50 index, 1 minute | `2_NIFTY50_Index_1min_Candles_2020-2024` | User's senior, 4 Dec 2026 | Yearly zips of Global Datafeeds files. Not used; overlaps the Kaggle minute set |
| Nifty indices and VIX, daily | `6_NIFTY_Indices_and_VIX_Daily_2000-Dec2026` | User's senior, 4 Dec 2026 | To 3 Dec 2026. Not used; may serve as a cross-check |
| 91-day Treasury Bill auctions | `Auctions of 91-Day Government of India Treasury Bills.xlsx` (top of `data/raw`) | Reserve Bank of India, supplied by the user on 5 Dec 2026 | Every auction, Jan 1993 to 2 Dec 2026. Implicit yield at cut-off, actual/365. Rate for Stage 4 option pricing |
| India VIX, 1 minute | `4_India_VIX_1min_Candles_2020-2026` | User's senior | Folder is empty |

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
Read from the Kaggle pages by the user on 3 Dec 2026.
- **Nifty Indices Dataset** by sudalairajkumar, [Kaggle](https://www.kaggle.com/datasets/sudalairajkumar/nifty-indices-dataset), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We cleaned it and combined it with other sources. Credit it in the README and report. Any shared dataset built from it must use the same or a compatible license.
- **NSE - Nifty 50 Index Minute data (2015 to 2026)** by debashis74017, [Kaggle](https://www.kaggle.com/datasets/debashis74017/nifty-50-minute-data), CC0. No credit is required, but we give it.
- The prices originate from NSE, whose own terms may also apply. We do not share raw or processed data.

## Known limits
- India VIX starts on 2 Mar 2009. NSE's website had nothing for Mar 2008 to Mar 2010, so the earliest part is unchecked. We repeat the VIX test from July 2010.
- India VIX on 22 Aug 2013 has a low above its close. Only the close is used.
- A closing auction sets the Nifty close from 3 Aug 2026, after the main sample ends on 31 Jul 2026.
