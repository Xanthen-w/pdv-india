# Stage 4 after the main sample: rules for the Dhan data test

Written on 11 Dec 2026, before any trade on the new data was run. The user's two decisions were made the same day
(how to price missing strikes, which close to use).
Nothing in `docs/stage4_rules.md` or `docs/stage4_v2_rules.md` changes. This is the planned out-of-sample check:
the same trades, on weeks that were not available when the strategy and its checks were designed.

## Data
`data/raw/nifty_weekly_options_1min.zip`, pulled from Dhan by the senior and shared as a file on 11 Dec 2026.
It is private like the senior's other data and is never committed.
- Nifty options, nearest weekly expiry, 1-minute bars, 1 Jul to 10 Dec 2026. Dhan's "rolling" format: one file for each
  position relative to the at-the-money strike (ATM-10 to ATM+10, calls and puts). Each bar carries its real strike.
- Nifty spot, 1-minute and daily.

Checks made before writing these rules (descriptive only, no trades):
- Bars are stamped at the start of the minute, like the DuckDB. Minute closes identical to the DuckDB in 60% of
  bars; most others differ by a few paise.
- Dhan has no 15:30 bar. At the 15:29 bar, 57% of option closes are identical to the DuckDB, 90th percentile gap
  0.45 points (1%). Dhan's daily Nifty close equals the NSE close on all 108 common days.
- On expiry days the DuckDB's "nearest weekly" had already moved to the next contract (seen on 18 Aug 2026).
  Dhan keeps the contract expiring that day. Expiry days are not used to price held options, so this does not matter.

## Rules for reading the data
1. **Close.** As before, the day's price is the last 1-minute close at or before 15:30. For Dhan this is the 15:29 bar.
   This is one minute earlier than the DuckDB close (user decision, 11 Dec 2026).
2. **Stale prices.** A strike leaves Dhan's window when Nifty moves away from it. A price counts only if its last bar
   is at or after 15:25. Otherwise that day's price for that strike is missing.
3. **Expiry.** Dhan's files have no expiry date. Each weekly contract expires on Tuesday, moved to the trading day
   before if that is a holiday (Thursday before Sep 2025, so not needed here). A day's contract is the first expiry on
   or after that day.
4. **Muhurat.** The Sunday session of 8 Nov 2026 is a muhurat session. It is skipped, like the earlier ones.
5. **Rate.** The T-bill rule is unchanged (the last auction published before the day). The rate table ends on 3 Dec;
   4 to 8 Dec use the 2 Dec auction, which is what the rule gives.

## Missing prices of a held strike (user decision, 11 Dec 2026)
When Nifty moves more than about 500 points from the held strike, Dhan has no price for it. This happens in the
biggest-move weeks, which are the ones that matter most for a straddle seller. Leaving them out would repeat the
March 2020 strike-filter bug. So a missing price is filled with Black-76:
- F, t and r on that day are computed exactly as the backtest computes them (parity forward at the strike nearest
  spot, trading days to expiry over 252, T-bill rate).
- Volatility: take the strike nearest the missing one that has both a call and a put price that day. Use the
  implied volatility of its out-of-the-money option (the put if that strike is below F, the call otherwise). If that
  cannot be computed, use the other option's.
- Price the missing call or put at that volatility. Prices that exist are never replaced.
- Every filled price is listed in a table, with the strike used for the volatility.

This is an assumption: it treats the volatility smile as flat beyond Dhan's window. In this data the window is about
2% of spot wide on each side.

## What is run (nothing else)
Exactly as written in `docs/stage4_rules.md`, with 10 lots per order and all costs:
- **Version 1**: every week, hedged every close, exit the day before expiry (the main result).
- **Hold to expiry**: the same with the options held to expiry (the strongest check from the main sample).

The test sample is every week entered after the DuckDB data ends: from the week entered on 19 Aug 2026 to the last
week that ends by 10 Dec 2026. These weeks were never seen. Also reported:
1. All weeks after the main sample (exit after 31 Jul 2026), priced from Dhan. The first three were already seen
   in the DuckDB data.
2. A data check: the six weeks inside both sources (entered 8 Jul to 12 Aug), run on each source. This measures how
   much the change of source and the one-minute earlier close change the result.
3. The test sample without the weeks that use any filled price. Labelled as a check, not a result.

## Scores
For each version: number of weeks, average points and % of Nifty, total points, share of weeks with a profit,
Sharpe (times the square root of 52) with the 4-week block bootstrap range, maximum drawdown, worst week, the Greek
split and costs. Also the average weekly % with its plain standard error and t-statistic (weeks do not overlap).
With about 16 weeks, nothing is expected to be significant. The question is whether the new weeks look like the
main sample (version 1: -2.18 points a week; hold to expiry: +10.31).
