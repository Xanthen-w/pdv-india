# Stage 4 rules

Drafted on 4 Dec 2026, before any option price was used in a backtest.
The weekly design (option A) was approved by the user on 4 Dec 2026. No trade result had been computed.
The cost and lot-size files are filled before the backtest is run.

## Why the plan changed
The approved plan sold a monthly straddle (about 30 days) and hedged with futures.
The option data we now have holds only the **nearest weekly expiry** (0 to 7 days), and no futures.
So the trade becomes weekly. This also gives about 340 trades instead of about 75, and it includes the COVID crash.

## Data
- Options and spot: senior's database, Nifty nearest weekly options, 1-minute bars, 1 Jan 2020 to 21 Aug 2026.
  The senior allowed its use in this project (5 Dec 2026). Raw data is never shared or committed.
- Price of the day: last 1-minute close at or before 15:30. On 24 Feb 2021 (NSE outage, trading ran late): last bar at or before 17:00. Muhurat sessions are skipped.
- Bars stamped after the close on 26 Feb, 2 Mar and 4 Mar 2026 are ignored.
- Main sample: trades that end by 31 Jul 2026. Trades in August 2026 are reported separately.

## Pricing
- Forward F from put-call parity at the strike nearest to spot: F = K + (C - P) * exp(rT).
- Black-76 on the forward. Implied volatility for each option from its own price.
- T in years = trading days to expiry / 252, the same convention as the rest of the project. Expiry is the market close.
- Rate r: RBI 91-day Treasury Bill, implicit yield at cut-off of the latest auction before day t, converted to continuous compounding (file supplied 5 Dec 2026). Effect checked by moving r by 1 point.

## The trade
| Step | Rule |
|---|---|
| Signal | Close of each weekly expiry day t |
| Enter | Close of the next trading day (t+1), into the new nearest expiry |
| Position | Sell 1 at-the-money straddle: a call and a put at the strike nearest to F |
| Hedge | Each close, trade the synthetic future to bring total delta to zero |
| Exit | Close of the trading day before expiry. Skip the week if that leaves fewer than 2 trading days held |
| Size | One unit of the index; results also shown per lot |

The hedge is a Nifty future. Its price is taken as F from put-call parity, because the data has no futures.

## Three versions, compared on the same weeks
1. **Every week:** always sell.
2. **PDV residual:** sell only if e(t) = log(VIX / PDV forecast) at signal close is above the median of all earlier e since 1 Jan 2019.
3. **HAR residual:** the same, with the Stage 1 HAR forecast of VIX in place of PDV.

Weeks not traded earn zero.

## Costs (every trade, buy and sell)
- STT, NSE transaction charges, SEBI fee, stamp duty, GST, and brokerage of Rs 20 per order. Each has its own dated rate in `reference/costs.csv`, with sources. This file is filled before the backtest is run.
- Lot sizes by date in `reference/lot_sizes.csv`, needed for the per-order brokerage.
- Orders of 10 lots each (approved by the user on 5 Dec 2026, before any trade result). Brokerage per unit = Rs 20 x 1.18 / (lot size x 10). Options and the hedge future alike.
- Bid-ask spread: the data has no quotes. Assumed spread = max(0.5 index point, 1% of the option price). Pay half of it on every option trade. Futures: 1 index point.

## What we report
- Weekly P&L in index points and as % of spot at entry. Total, average, hit rate.
- Sharpe ratio (weekly P&L as % of spot, times sqrt(52)), maximum drawdown and worst week.
- Daily P&L split into delta, gamma (0.5 x gamma x move squared), theta, vega and the unexplained rest.
- 95% range for Sharpe from a block bootstrap (4-week blocks, seed 20261220).
- Timing test: within "every week", compare the average P&L of weeks the signal picks with weeks it skips. HAC errors.

## Checks
1. Spread of 0 and of twice the main assumption.
2. Hold to expiry and settle at intrinsic value (with STT on exercise).
3. No delta hedge.
4. Without 20 Feb to 30 Jun 2020.
5. Rate moved by 1 point.
6. One lot per order (a small retail trader).

## How to read the results
- Stage 3 found the residual is mostly information. So we expect the PDV-residual version **not** to beat "every week" by much. If it does, we check why before believing it.
- About 340 weeks is still a short history for a strategy that can lose heavily in a crash. Ranges are shown for every headline number.

## Implementation notes (5 Dec 2026, decided before the first real run)
- Theta P&L is the change in the straddle's value when only time passes (reprice with one day less, F and volatility fixed), not theta x one day. A weekly option loses value like sqrt(T), so the start-of-day rate misses up to about 17% of a day's decay near expiry. Found with a made-up Black-76 market in the tests. Gamma stays 0.5 x gamma x move squared, as written above.
- Futures spread: 1 index point, half paid on each hedge trade, like the options.
- Each day's hedge is one order, whatever its size, so it pays one order's brokerage (spread over 10 lots).
- Hold to expiry (check 2): STT on exercise is paid by the option holder, so the seller pays none. The hedge settles at the same closing price with no trade.
- If the entry or exit day has no option data (8 Sep 2025, 30 Jan 2026), the nearest day with data inside the week is used. Days to expiry are counted on the trading calendar without muhurat sessions.
- An expiry labelled on a holiday (29 Jun 2023) is treated as expiring the trading day before, as NSE does.
- The residuals end on 31 Jul 2026 with Stage 1, so August 2026 trades are shown only for "every week".
