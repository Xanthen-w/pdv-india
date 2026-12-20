# Stage 4 rules: monthly straddle and measured spreads

Written on 10 Dec 2026, before any monthly option price or bid-ask quote was processed.
Seen before writing: the file lists of the senior's Drive folders 1 and 3, and the first 5 lines of one day of
each (1 Mar 2024 and 22 Jan 2025), to learn the formats. No prices were analysed.
Approved by the user on 10 Dec 2026 (download folder 1; pull only the needed tick files from folder 3).
The weekly results (`docs/stage4_rules.md`, `docs/stage4_v2_rules.md`) are not changed.

## Why
1. **Monthly straddle.** The plan approved on 3 Dec 2026 sold a **monthly** straddle (about 30 days, the horizon
   of India VIX). We moved to weekly only because the first data held nothing else. The senior's folder 1
   (Nifty options and futures, all expiries, 1 minute, 2020-2024) and folder 3 (tick data with bid and ask,
   Jan 2025 to 2 Jul 2026) now allow the original design. Its rules come from section 4 of
   the 3 Dec project review (`docs/original_plan.md`); this file only fills in details.
2. **Measured spreads.** The weekly results assumed a bid-ask spread of max(0.5 point, 1% of price), the largest
   single cost. Folder 3 has the best bid and ask, so the assumption can be checked for 2025-2026.

## Data
- Folder 1, `1_NIFTY_Options_1min_Candles_2020-2024`: Global Datafeeds NFO contract files, 1-minute bars,
  every Nifty option expiry and the Nifty futures.
- Folder 3, `3_FnO_Tick_Data_Jan2025-Jul2026`: Global Datafeeds tick files with last price, best bid and best ask.
  Only the files needed are pulled (the held strikes, the strikes nearest spot, and the near-month future),
  by a separate one-off data script. The analysis never downloads.
- Price of the day: the last trade at or before 15:30 (folder 1: the last 1-minute bar at or before 15:30, as
  for the weekly data). Quote of the day: the last bid and ask at or before 15:30.
- **Source check before use:** on days that overlap the senior's DuckDB, the closes of the nearest weekly options
  from folders 1 and 3 are compared with the DuckDB closes. Differences are reported; if the median absolute
  difference is above 1% of the option price, we stop and report before running anything.
- Spot, rate, costs, lot sizes, calendar, muhurat handling: as in the weekly rules.

## The monthly trade (from the approved plan)
| Step | Rule |
|---|---|
| Signal | Close of each monthly expiry day t |
| Enter | Close of the next trading day, into the next monthly expiry (about 30 days) |
| Position | Sell 1 at-the-money straddle: call and put at the strike nearest the same-expiry futures price |
| Hedge | Each close, trade the same-expiry Nifty future to bring total delta to zero |
| Exit | Close 5 trading days before expiry (the approved plan avoids the riskiest last days) |
| Size | One unit of the index; 10 lots per order, as in the weekly test |

- Monthly expiry: the expiry of the Nifty futures contract in that month (the last Thursday until Aug 2025, the
  last Tuesday from Sep 2025, moved earlier for holidays). Taken from the contract names in the data.
- Pricing: Black-76 on the **real futures price** F (no parity forward needed). T = trading days to expiry / 252.
  *Amended 10 Dec 2026, from the file format only, before any price was processed:* the 2020-2022 files of
  folder 1 are named "OPTIONS" and hold no futures (checked on 16 Sep 2020). On days without a same-expiry
  futures price, F and the hedge price are the put-call parity forward at the strike nearest spot, exactly as in
  the weekly test. The number of days using each is reported, and a check reruns all months with the parity
  forward only.
  Greeks with respect to F. Theta by repricing with one day less, as in the weekly test.
- Costs: exactly as in the weekly test (dated STT, NSE charges, SEBI fee, stamp duty, GST, brokerage of Rs 20
  per order over 10 lots, the day's hedge as one order). Spread: the assumed max(0.5, 1%) for options and
  1 point for futures, half paid per trade, in the main result.

## Versions (as in the weekly test)
1. **Every month:** always sell.
2. **PDV residual:** sell only if e(t) = log(VIX / PDV forecast) at the signal close is above the median of all
   earlier e since 1 Jan 2019.
3. **HAR residual:** the same with the HAR forecast.

Timing test within "every month": picked months against skipped months, HAC errors with 3 lags.

## Sample
- Contracts whose entry is on or after 1 Jan 2020 and whose exit is on or before the last data day.
  Folder 3 ends on 2 Jul 2026, so the June 2026 contract is the last one; this is inside the main sample
  (ends 31 Jul 2026). About 77 months.
- About 77 trades is a small sample. Every headline number gets a 95% range.

## What we report
Monthly P&L in points and % of spot at entry; total, average, hit rate; Sharpe (monthly % P&L x sqrt(12));
maximum drawdown; worst month; 95% Sharpe range from a block bootstrap with 3-month blocks, 10,000 draws,
seed 20261220; Greek attribution (delta, gamma, theta, vega, unexplained); costs split into options and hedge.
Also the at-the-money monthly implied volatility against India VIX at entry (reported, as the plan said).

## Checks (fixed now)
1. Hold to expiry, settle at intrinsic value (from the approved plan). Exercise STT is paid by the holder.
2. **Protective wings** (from the approved plan): also buy a call and a put at the strikes nearest F x 1.05 and
   F x 0.95 at entry, held to the same exit. 5% is about one standard deviation of a month's move at 17%
   volatility (0.17 x sqrt(21/252) = 4.9%). The wings are included in the delta hedge and in all costs.
3. Spread 0 and twice the assumed spread.
4. No hedge.
5. Without 20 Feb to 30 Jun 2020.
6. One lot per order.
7. Measured spreads (2025-2026 contracts only): the same trades with half the measured spread at each trade.

## Spread check (weekly and monthly), 2025 to 2 Jul 2026
For every option trade in the weekly version 1 and the monthly test with a quote available:
- Spread = ask - bid at the last quote at or before 15:30; relative spread = spread / mid.
- Reported: median and 90th percentile of the measured spread in points and in % of the mid, by year and by
  days to expiry, against the assumed max(0.5, 1% of price). The same for the near-month future against the
  assumed 1 point.
- The weekly version 1 is rerun on its 2025-2026 weeks with half the measured spread in place of the assumed
  one. Reported next to the assumed-spread result for the same weeks. The main weekly results are not replaced.
- A quote is unusable if bid or ask is zero or missing, or bid >= ask. Then the assumed spread is used, and the
  number of such cases is reported.

## How to read it
- Stage 3 found the residual is mostly information, so we expect the residual versions not to beat
  "every month". If they do, we check why before believing it.
- With about 77 trades, a Sharpe range is wide. A positive average is not a finding unless the range is clearly
  above zero, and even then it is one test among several.
- If measured spreads are well below the assumption, the weekly cost result was too harsh, and we say so;
  if above, too kind.

## Amendments after the first run (10 Dec 2026)
Found by investigating the months that did not run. Each applies to every version and check, and each made the
results worse or neutral, not better. The first-run numbers are kept in `reports/results_log.md`.
1. **Strikes kept within 50% of spot** (was 15% for the 1-minute files and 10% for the weekly DuckDB table).
   The narrow filter dropped the held strike in a crash, so March 2020 (monthly) and the week of 13-18 Mar 2020
   (weekly) were silently left out, and two days of the week of 20-25 Mar 2020 were not hedged. This was a bug.
2. **Monthly expiries by the rule written above** (last Thursday / last Tuesday, moved for holidays). The code had
   used "the last expiry in the month in the data", which picked a weekly contract in Apr 2025 and a stray
   long-dated label in Mar 2026. This was a bug: the code did not follow the rule.
3. **Exit day when a leg did not trade:** the latest earlier day in the holding window on which every leg has a
   price (the weekly rules already use the nearest day with data inside the week). Needed for Oct 2020, when the
   deep in-the-money call did not trade on the exit day. The number of moved exits is reported.
