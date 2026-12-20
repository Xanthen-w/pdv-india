# Results log

## 3 Dec 2026: daily data
- Built `daily.parquet`: Nifty 8,856 days (3 Jul 1990 to 3 Dec 2026), Bank Nifty 6,694 (from 3 Jan 2000), India VIX 4,402 (from 2 Mar 2009).
- Every Nifty trading day since those start dates has a Bank Nifty and a VIX row.
- NSE against Kaggle, 2015: the older set has no differences above 0.05%. The newer set has wrong closes on 1 Nifty, 4 Bank Nifty and 4 VIX days.
- NSE against the newer set, 1 Jan to 19 May 2026: no close differs by more than 0.05%.
- Tests: 8 passed.

## 4 Dec 2026: model code check on made-up data (not a research result)
- Data: real S&P 500 returns, with a made-up volatility built from the paper's VIX settings plus 8% random noise (seed 20261220). Train 2000 to 2018, test 2019 to 15 May 2022.
- Our code and the authors' code (commit cf3a3fd, scikit-learn 1.5.2) gave the same train R2 (0.95866) and test R2 (0.96312).
- Largest difference between their test predictions: 1.6e-8, on an average level of 0.204.
- Fitted / true: beta0 0.0587 / 0.057, beta1 -0.1018 / -0.095, beta2 0.8164 / 0.82, alpha1 1.014 / 1.06, delta1 0.0190 / 0.020, alpha2 1.638 / 1.60, delta2 0.0581 / 0.052.
- All four starting points reached the same answer.
- The comparison script was run outside the project and is not committed.
- Not done yet: the check on the real US VIX. Waiting for the Cboe file.
- Tests: 20 passed.

## 4 Dec 2026: US check on the real VIX
- Train 2000 to 2018 (4,779 days), test 2019 to 15 May 2022 (849 days). Run with `uv run python -m pdv_india.us_check`.
- Ours / paper: train R2 0.9472 / 0.946, test R2 0.8625 / 0.855, train RMSE 0.0198 / 0.020, test RMSE 0.0343 / 0.035.
- Ours / paper: beta0 0.0520 / 0.057, beta1 -0.0902 / -0.095, beta2 0.8682 / 0.82, alpha1 1.131 / 1.06, delta1 0.0224 / 0.020, alpha2 1.578 / 1.60, delta2 0.0504 / 0.052.
- The authors' code on the same data gives the same scores and parameters to four decimals. Their two-exponential version gives 0.9484 / 0.8694 (their saved notebook output: 0.948 / 0.869).
- The paper's rounded parameters on our data score 0.9435 in training and 0.8545 in testing. So the small gap comes from slightly different fitted parameters. The reason for that is not known; possibly different data.
- All four starting points reached the same answer.
- Negative result: "same as yesterday" scores 0.9281 on the test dates, better than the model's 0.8625. The model never sees past VIX.
- Extra run, not used: training from 2004 instead of 2000 gives test R2 0.8752. We keep 2000, as the paper states.
- Tests: 23 passed. This replaces the "not done yet" line above.

## 4 Dec 2026: realized volatility
- Built `realized.parquet` for Nifty and Bank Nifty. Total variance = squared overnight move + variance while open.
- 5-minute days: 2,792 each, 9 Jan 2015 to 14 May 2026. 17 odd days in that span and every day from 15 May 2026 use daily ranges (Garman-Klass).
- Average yearly volatility on 5-minute days. Nifty: 5-minute 16.09%, range 16.31%, close-to-close 16.30%. Bank Nifty: 21.58%, 22.04%, 21.74%.
- Range variance / 5-minute variance: Nifty 1.028, Bank Nifty 1.043. By year, 0.98 to 1.11 and 0.98 to 1.17. Correlation of volatilities 0.968 and 0.958.
- Overnight share of variance: Nifty 0.404, Bank Nifty 0.349. In 2026 it is 0.611 for Nifty.
- Highest Nifty days: 13 Mar 2020 (179% yearly), 23 Mar 2020 (163%), 19 Mar 2020 (125%).
- India VIX was above the volatility of the next 21 days on 85.4% of days from 2015 (average 16.62 against 14.07). Descriptive only.
- A separate recalculation of 5-minute variance on 4 days matched exactly.
- Tests: 32 passed.

## 4 Dec 2026: Stage 1 on India
Rules: `docs/stage1_rules.md`, written before scoring. All scores: `reports/tables/stage1_scores.csv`. Run: `uv run python -m pdv_india.stage1` (about 9 minutes).
Test 1 Jan 2019 to 31 Jul 2026, monthly refits. R2 is against the test average.

| Target | PDV | HAR | GARCH | Same as yesterday |
|---|---|---|---|---|
| India VIX, same day | 0.813 | 0.754 | 0.736 | 0.971 |
| Nifty 1 day | 0.495 | 0.448 | 0.368 | 0.295 |
| Nifty 5 days | 0.485 | 0.450 | 0.401 | 0.471 |
| Nifty 21 days | 0.270 | 0.235 | 0.120 | 0.004 |
| Bank Nifty 1 day | 0.556 | 0.539 | 0.434 | 0.420 |
| Bank Nifty 5 days | 0.562 | 0.561 | 0.476 | 0.603 |
| Bank Nifty 21 days | 0.367 | 0.361 | 0.228 | 0.190 |

- PDV against HAR, main test: no p-value is below 0.05 (VIX 0.093 on squared error).
- Negative: on QLIKE, HAR is better than PDV for Nifty 5d and Bank Nifty 1d, 5d and 21d, and GARCH is better at Nifty 5d and 21d and Bank Nifty 5d and 21d. None of these is significant.
- Negative: without 20 Feb to 30 Jun 2020, R2 falls (VIX 0.603, Nifty 1d 0.280, 21d 0.112). HAR is ahead of PDV for Nifty 21d and Bank Nifty 21d.
- Negative: without the overnight move, HAR is ahead of PDV on R2 for Nifty 5d and 21d and all three Bank Nifty horizons. GARCH is not a fair rival in that check, because it forecasts whole-day moves.
- VIX, training from Jul 2010: PDV 0.820 (main 0.813). VIX tested from 2015: PDV 0.806, and it beats HAR and GARCH (p below 0.005 on both losses).
- Range-based, training from 2006: PDV is ahead of HAR on R2 in all six cases; p below 0.05 for Nifty 5d and 21d on squared error.
- PDV predicts VIX 0.56 points too high on average. No forecast hit the 1% floor.
- Fitted numbers: beta1 is negative and beta2 is between 0 and 1 in every fit checked. For realized volatility alpha1 sits at our search limit of 12 in most fits, so the trend memory is close to a plain exponential. Moving the limit from 10 to 60 changes the training error by less than 0.06% in the three fits tried. For VIX alpha1 is 0.33 to 0.47, lower than in the US (1.13).
- Look-ahead: scrambling all prices after 15 Mar 2019 changed no earlier forecast, for all five models.
- Many tests were run, so a single p-value near 0.05 is weak evidence.
- Tests: 40 passed.

## 4 Dec 2026: Stage 2 on India
Rules: `docs/stage2_rules.md`, written before scoring. Scores: `reports/tables/stage2_scores.csv`, `stage2_event_days.csv`, `stage2_break.csv`. Run: `uv run python -m pdv_india.stage2` (about 2.5 minutes). Event dates: `reference/events.csv`.
Test 1 Jan 2019 to 31 Jul 2026. All models trained from 9 Jan 2015. R2 against the test average.

| Target | PDV | + gap | + events | + both | HAR | Same as yesterday |
|---|---|---|---|---|---|---|
| India VIX | 0.798 | 0.806 | 0.796 | 0.805 | 0.752 | 0.971 |
| Nifty 1 day | 0.495 | 0.502 | 0.496 | 0.504 | 0.448 | 0.295 |
| Nifty 5 days | 0.485 | 0.493 | 0.485 | 0.496 | 0.450 | 0.471 |
| Nifty 21 days | 0.270 | 0.237 | 0.269 | 0.239 | 0.235 | 0.004 |
| Bank Nifty 1 day | 0.556 | 0.564 | 0.559 | 0.568 | 0.539 | 0.420 |
| Bank Nifty 5 days | 0.562 | 0.565 | 0.563 | 0.570 | 0.561 | 0.603 |
| Bank Nifty 21 days | 0.367 | 0.331 | 0.364 | 0.331 | 0.361 | 0.190 |

- Our bar (Clark-West p below 0.00238, and R2 rises) is met by PDV + both in 4 of 21 comparisons: Nifty 1d (0.0006) and 5d (0.0017), Bank Nifty 1d (0.0001) and 5d (0.0003). Neither addition meets it alone in the main test. Without COVID the same four pass, and so do PDV + events for Nifty 1d (0.0016) and Bank Nifty 1d (0.0010).
- Negative: no Diebold-Mariano p-value on squared error is below 0.05 in the main test. On QLIKE, PDV + gap (0.035) and PDV + both (0.018) are better than PDV for Bank Nifty 1d. These are not corrected for the number of tests.
- Negative: at 21 days the gap inputs lower R2 (Nifty 0.270 to 0.237, Bank Nifty 0.367 to 0.331). For VIX no addition meets the bar, events lower R2, and all three are worse on QLIKE.
- Check made after seeing the results: leaving out windows that contain a Budget day, PDV + both still has higher R2 than PDV for the four, but none meets the bar (smallest p 0.0036). PDV + events is then worse than PDV in all four.
- Event days, average log(actual / PDV forecast), 1-day: Budget +0.55 Nifty and +0.58 Bank Nifty (10 days), ordinary days -0.06 and -0.05. Scheduled RBI -0.08 and +0.04 (43 days), monthly expiry -0.07 and -0.08, weekly expiry -0.07 and -0.03: no clear effect. Election result days +1.02 and +0.87 (2 days only, description). Surprise RBI +0.12 and +0.30 (3 days).
- SEBI break, 20 Nov 2024, 20 months each side. Wald p below 0.05 for all five targets: VIX 1e-8, Nifty 1d 0.0008, 5d 8e-7, Bank Nifty 1d 0.021, 5d 0.0002. Share of the 78 fake dates with a larger statistic: 0.05, 0.01, 0.06, 0.12, 0.09. Among the 34 that avoid COVID: 0.12, 0.00, 0.15, 0.06, 0.09. Average log level change -0.014 to +0.014, so the level did not move. The weight on past variance rose (VIX 0.34 to 0.88).
- Check made after seeing the results: without 15 May to 20 Jun 2024 the weight on past variance for VIX goes 0.57 to 0.88, and the Wald statistic falls from 39.8 to 15.0. Bank Nifty 1d then has p 0.139. So part of the change comes from the 2024 election weeks.
- So: some change is visible and it is clearest for Nifty 1 day. It is not shown to be caused by SEBI. The fake dates overlap.
- Look-ahead: scrambling all prices after 14 Jun 2019 changed no earlier forecast (Nifty 5d).
- Plain PDV matches Stage 1 exactly for the six volatility targets. VIX differs (0.798 against 0.813) because training starts in 2015 here.
- Event dates. RBI dates come from RBI press releases and schedules, with rate-history tables and news for some. Budget dates come from ICICI Direct, PIB and Wikipedia; the official Budget site refused. Bank Nifty's Wednesday expiry (Mar to Dec 2024) and Thursday (from Jan 2025) come from broker notices. The first Nifty (14 Feb 2019) and Bank Nifty (2 Jun 2016) weekly expiry dates are not confirmed, nor are the two July Budget announcement dates. To be checked against the option files.
- Assumption: each scheduled RBI date is treated as known from the previous scheduled statement, unless a schedule or a change notice gives another day.
- Many tests were run, so single p-values near 0.05 are weak evidence.
- Tests: 48 passed.

## 4 Dec 2026: Stage 3, India VIX residual
Rules: `docs/stage3_rules.md`, written before any Stage 3 number was seen. Tables: `reports/tables/stage3_*.csv`. Run: `uv run python -m pdv_india.stage3` (seconds; needs Stage 1 forecasts).
Residual e = log(VIX / Stage 1 walk-forward PDV forecast), 1 Jan 2019 to 31 Jul 2026, 1,880 days.

- Behaviour: average -0.042, spread 0.149, above zero on 31% of days. Average by year from -0.124 (2023) to +0.004 (2024). One-day memory 0.946, half-life 12.6 trading days, memory after 21 days 0.16. So it fades within about a month.
- Daily link with returns (paper Figure 5.1, US 0.005): India training 2009-2018 -0.041, India test +0.032, our US training fit +0.019. All close to zero: the residual moves for its own reasons.
- Fair test, Nifty 21 days: log(future vol) = a + b log(forecast) + c e. b 0.86, c 0.81 (95% range 0.45 to 1.17). c = 0: p below 0.0001. c = 1: p 0.31. c = b: p 0.82.
- With the PDV volatility forecast as a control: c 0.78 (0.43 to 1.13), p below 0.0001.
- Without COVID: c 0.73 (p 0.0001), with control 0.72. One row a month (91 rows): c 0.89 (p 0.002), with control 0.80 (p 0.002).
- 5 days: c 0.85, with control 0.81, both p below 0.0001; c = 1 not rejected (p 0.33). 1 day: c 0.71; c = 1 rejected (p 0.011), with control p 0.0006. One row a month at 1 day: p 0.06, not significant.
- Circular version, log(VIX / future vol) on e: slope 0.18 (s.e. 0.18) at 21 days. Equal to 1 - c, as expected.
- Out of sample from Jan 2021 (fitted on rows from Jan 2019). R2, A (PDV forecast) / B (A + residual) / C (VIX only): 21 days 0.060 / 0.196 / 0.359; 5 days 0.288 / 0.385 / 0.364; 1 day 0.291 / 0.327 / 0.237. Clark-West, B against A: p 0.032, 0.011, 0.0035. Diebold-Mariano on squared error: p 0.11, 0.050, 0.020; on QLIKE none below 0.05.
- Weakness found after the run: refitting on only 2019-2020 (which includes COVID) makes A worse than the plain Stage 1 forecast at 21 days (0.060 against 0.179 from 2021). So the 21-day gain of B is partly from a weak A. At 5 and 1 day B (0.385, 0.327) is still above the plain Stage 1 forecast (0.285, 0.287).
- Negative for our model: from 2021, VIX alone (rescaled) forecasts 21-day volatility better than anything built from past returns (0.359). Raw VIX without rescaling scores only 0.080, because it sits above later movement.
- Answer under the rules: information. c is above 0 in every version except one row a month at 1 day. B beats A out of sample. But c is below 1 in every estimate (0.61 to 0.89), and at 1 day significantly so, so a small part may be premium. The steady premium (VIX above later movement on most days) sits in the constant a, not in the residual.
- For Stage 4: the planned rule "sell when the residual is above its past median" is fixed and will be tested as written. These results suggest it may add little over selling every month: each 0.1 of residual adds only about 0.02 to the gap between VIX and later movement.
- Tests: 52 passed.

## 4 Dec 2026: senior's option data, first look (no trade results)
- One DuckDB file: Nifty nearest weekly options and spot, 1-minute, 1 Jan 2020 to 21 Aug 2026. 59.9 million option rows, 1,647 days, 349 expiries, 0 to 7 days to expiry. No futures, no monthly contracts beyond the nearest expiry.
- Spot at the last bar by 15:30 against our daily close: median gap 0.04%, above 0.2% on 4.1% of days. Our close is NSE's 30-minute average, so small gaps are expected. Largest: 24 Feb 2021 (1.6%), the NSE outage day when trading ran late.
- Missing against our calendar: 5 muhurat sessions and 2 normal days (8 Sep 2025, 30 Jan 2026).
- At-the-money call and put have a trade in the last 5 minutes on 98.7% and 98.8% of days. Strikes are 50 points apart.
- Expiry dates against the Stage 2 rule: they agree except two weeks with a muhurat session, 4 Nov 2021 and 21 Oct 2025. There the expiry was the day before. Our rule treats a muhurat session as a normal day. This affects 2 of about 340 Nifty weekly expiries in Stage 2. Stage 2 is not rerun.
- Bars stamped after 15:30 on 26 Feb, 2 Mar and 4 Mar 2026 look like errors and will be ignored.
- The trade has to be weekly, not monthly. Draft rules: `docs/stage4_rules.md`, waiting for approval.

## 4 Dec 2026: option pricing code and daily option table (no trade results)
- User chose the weekly design (option A) on 4 Dec 2026. `docs/stage4_rules.md` is marked approved; costs and lot sizes are still to be filled.
- `pricing.py`: Black-76 price, delta, gamma, vega, theta, implied volatility and the parity forward. Tests: a textbook value (Hull, Black's model put 1.1166), put-call parity, every Greek against small bumps, implied volatility round trips, impossible prices rejected.
- `options.py` and the build: 206,996 rows (strikes within 10% of spot), 1,642 days, 349 expiries. Rebuild takes about 5 seconds.
- Data check with a placeholder rate of 6.5%, nearest expiry, strike nearest spot, 1,308 days (expiry days left out): implied volatility against India VIX, correlation 0.928. Average 15.4% against 17.3%. By year the weekly level is 1.3 to 3.1 points below VIX in 2020-2025 and equal in 2026.
- Parity forward against spot: median +0.05%, 5% to 95% range -0.11% to +0.22%.
- March 2020: weekly implied volatility reached 126% (24 Mar) while VIX was 84%.
- The call and put implied volatilities are equal at the strike used for the forward. That follows from the method and is not a check.
- Tests: 91 passed.

## 4 Dec 2026: costs and lot sizes (no trade results)
- `reference/costs.csv`: STT, NSE charges, SEBI fee, stamp duty, GST and brokerage, each with dates and a source. `reference/lot_sizes.csv`: Nifty lot by first expiry, weekly and monthly separately. `costs.py` reads both.
- Confirmed from NSE circulars or broker notices quoting them: all STT rates, NSE charges from 1 Apr 2023, every lot-size change.
- Assumed, not confirmed: NSE charges from Jan 2020 to Mar 2023 (0.053% options, 0.002% futures, the rate shown before Apr 2023); SEBI fee Rs 10 per crore throughout; the 1 Jul 2020 uniform stamp duty also used for Jan to Jun 2020; Rs 20 brokerage per order with one lot per order. Each is far smaller than STT or the spread.
- Example, one unit, sell a straddle at 2 x 100 points and buy it back at 2 x 60, four orders, no spread or hedge: 1.56 points in Jun 2020 (lot 75), 4.09 in Jun 2024 (lot 25), 1.60 in Jun 2025 (lot 75), 1.89 in Jun 2026 (lot 65). That is 0.8% to 2.0% of the 200 points collected. Brokerage is most of it: Rs 80 spread over the lot, 3.2 points when the lot was 25.
- Tests: 109 passed.

## 5 Dec 2026: interest rate for option pricing (no trade results)
- The senior allowed use of the option data in this project (told by the user, 5 Dec 2026).
- Rate: RBI's table of 91-day Treasury Bill auctions (Excel supplied by the user, 1993 to 2 Dec 2026). The user also pasted the same table; all 408 auctions since 2019 agree.
- Each trading day uses the implicit yield at cut-off of the latest auction strictly before that day, converted to continuous compounding. 4 auctions since 2019 issued nothing and are skipped. Longest wait since an auction: 22 days (Sep 2024).
- Check: the published yield against the one implied by the cut-off price over 91 days differs by at most 0.02 points.
- Yield by year (average): 2019 5.85%, 2020 3.75%, 2021 3.38%, 2022 5.06%, 2023 6.79%, 2024 6.75%, 2025 5.78%, 2026 5.41%. The 6.5% placeholder used in the 4 Dec pricing check was too high in 2020-2022 by about 3 points. For a weekly option this moves the price by about 0.1 point.
- Tests: 112 passed.
- Lots per order (user, 5 Dec 2026, before any trade result): the main result uses orders of 10 lots; one lot per order is a check. This replaces the one-lot assumption in the 4 Dec cost example. With 10 lots, brokerage falls to a tenth (e.g. 0.32 instead of 3.2 points per four orders when the lot was 25). Tests: 113 passed.

## 5 Dec 2026: Stage 4 backtest, weekly straddle (main results)
*Stage 4 numbers in this entry are superseded on 10 Dec 2026: a strike filter dropped the week of 13-18 Mar 2020 (see the 10 Dec entry). Kept as first reported.*
Rules: `docs/stage4_rules.md`, fixed before this run. One unit of the index, short one ATM call and put, hedged each close with the synthetic future, all costs, 10 lots per order. Tables: `reports/tables/stage4_*.csv`.
- Weeks: 348 signals; 341 with at least 2 days held (6 too short, 1 beyond the data); 339 run (1 without an entry price, 1 without an exit price); 336 end by 31 Jul 2026 (main), 3 in August.
- Every week: average +0.57 points per week (+0.0095% of spot), hit rate 60%, Sharpe 0.10 (95% range -0.55 to 0.79), maximum drawdown 7.4% of spot, worst week -4.3% (3 Apr 2020). Total +192 points over 336 weeks. The edge is about zero.
- Where the money goes (sum over 336 weeks, points): theta +35,928, gamma -30,581, vega -6,588, unexplained +3,533, delta 0 (hedged). Gross +2,291. Costs -2,099 (options: fees 222, spread 909; hedge: fees 793, spread 175). Costs take 92% of the gross. Median cost 2.3% of the premium collected.
- PDV-residual version: 148 weeks traded, average -4.24 points, Sharpe -0.02 (-0.74 to 0.69). HAR-residual: 101 weeks, -7.58 points, Sharpe 0.02 (-0.74 to 0.76).
- Timing test within "every week" (HAC, 4 lags): weeks the PDV signal picks earn 0.023% of spot less than weeks it skips, p = 0.77. HAR: -0.006%, p = 0.95. The signal does not help. This agrees with Stage 3: the residual is mostly information, not premium.
- By year (every week, average points): 2020 +8.4, 2021 +0.7, 2022 -6.9, 2023 -0.5, 2024 +2.4, 2025 +8.1, 2026 (to July) -15.6. Costs per week rose from about 5 to 10.5 points in 2026 (STT 0.15% on options and 0.05% on futures from April 2026).
- Checks (every week; average points, Sharpe, range): spread 0: +3.80, 0.29 (-0.35 to 1.00). Spread x2: -2.66, -0.09. Rate +/-1 point: no visible change (0.57 both). One lot per order: -2.58, -0.08. Without 20 Feb - 30 Jun 2020: -1.42, -0.14 (-0.78 to 0.61).
- Hold to expiry: +13.08, Sharpe 0.69 (0.02 to 1.39). The extra comes from the last day's time decay, which is the largest of the week, and from not paying to close. Only just above zero at 95%, and one of several checks, so weak evidence.
- No hedge: +17.18, Sharpe 0.82 (0.10 to 1.58). Investigated, because hedging should not cost 14 points a week by itself. The hedge sign is right: it gains 63 points in the quarter of weeks with the largest net move and loses 63 in the quarter with the smallest. Over our holding windows, the squared net move was 0.83 of the sum of squared daily moves: Nifty tended to reverse within the week in 2020-2026, so a daily hedger paid for moves that undid themselves. By year the ratio ranges from 0.46 (2024) to 1.26 (2023), and in 2010-2019 daily closes in 3-day blocks give 1.09. So this is a feature of this sample, not a stable rule. The unhedged seller also carries crash risk the Sharpe ratio does not show.
- Data: 99.8% of held option-days have a last trade at or after 15:25. 2 holding days had no price for the held strike and were skipped; 10 days used the other option's implied volatility because one price was outside its bounds.
- The six weeks with the largest unexplained P&L are all large-move weeks (Apr 2025, Mar 2026, May 2025, Dec 2020, the 2024 election week, Dec 2023). There 0.5 x gamma x move squared is a poor guide for options a few days from expiry; vega and unexplained partly cancel (together -9 points per week).
- August 2026 (outside the main sample, every week only): 3 weeks, -4.4, +104.5, +104.4 points.
- Tests: 123 passed.

## 6 Dec 2026: robustness, two-exponential kernel
*Stage 4 numbers in this entry are superseded on 10 Dec 2026: a strike filter dropped the week of 13-18 Mar 2020 (see the 10 Dec entry). Kept as first reported.*
Rules: `docs/robustness_rules.md`, written before any result. Run: `uv run python -m pdv_india.robustness` (about 5 minutes; needs Stage 1 forecasts and Stage 4 weeks). Tables: `reports/tables/robustness_*.csv`. Main results are unchanged; TSPL reruns give the logged numbers to four decimals.
- US check: two-exponential train R2 0.9484, test R2 0.8693, test RMSE 0.0334 (TSPL 0.9472 / 0.8625 / 0.0343). The authors' two-exponential code on the same data: 0.9484 / 0.8694. Kernels: R1 fast rate 50.7 per year (half-life 3.4 trading days) and slow 3.8 (46 days), 80% on the slow one; R2 17.0 and 1.2 per year, 42% on the slow one.
- Stage 1 (walk-forward, test 2019 to Jul 2026): the ranking of PDV, HAR, GARCH and "same as yesterday" is the same for all 7 targets. R2 TSPL / two-exponential: VIX 0.813 / 0.820, Nifty 1d 0.495 / 0.482, 5d 0.485 / 0.479, 21d 0.270 / 0.271, Bank Nifty 1d 0.556 / 0.543, 5d 0.562 / 0.562, 21d 0.367 / 0.369. Diebold-Mariano: the two-exponential model is worse for Nifty 1d (squared error p = 0.026, QLIKE p = 0.005); no other difference at 5%.
- Residual: correlation with the TSPL residual 0.952; half-life 14.7 days (TSPL 12.6).
- Stage 3 fair test: c between 0.62 and 0.94 in all 18 versions (TSPL 0.60 to 0.89). c = 0 rejected at 21 and 5 days in every version, as before. Of 54 tests (c = 0, c = 1, c = b in 18 versions), 3 change side of 5%: 1 day with control, c = b (p 0.042 to 0.132); 1 day one row a month, c = 0 (p 0.064 to 0.034, and 0.059 to 0.033 with control).
- Stage 3 out of sample, Clark-West B against A: 21 days p = 0.057 (TSPL 0.032), 5 days 0.015 (0.011), 1 day 0.005 (0.004). At 21 days the gain is no longer below 5%. Diebold-Mariano squared error B against A at 5 days: 0.075 (0.0495).
- Verdict unchanged: the residual is mostly information (c well above 0, mostly not different from 1). The out-of-sample support at 21 days is borderline and should be described that way.
- Stage 4 timing with the two-exponential residual: the signal agrees with the TSPL signal in 89% of weeks. Picked weeks earn 0.097% of spot less than skipped weeks, p = 0.11 (TSPL: -0.023%, p = 0.77). Version Sharpe -0.24 (-0.86 to 0.37). Still no gain from the signal.
- Tests: 130 passed.

## 7 Dec 2026: Stage 4 diagnosis (why version 1 earned about zero; no new trades)
From `stage4_weeks.parquet`, 336 main weeks. Descriptive only.
- Weekly implied volatility at entry averaged 15.4%; Nifty's volatility over the days held, 13.4%. Implied was above it in 71% of weeks (median ratio 1.30). India VIX on the entry days averaged 17.0%, so weekly options carry less premium than VIX.
- Gross gain 6.8 points a week on an average premium of 266 points (2.6%).
- The worst 16 weeks (5%) lost 5,506 points; the other 320 made 5,698.
- At exit (the day before expiry) the straddle still held 48 points of time value on average, 18% of the premium.
- Implied volatility across days to expiry (approximate, from the at-the-money straddle): about 15.4% to 15.7% for 1 to 4 days left. No clear slope, so the vega loss is not from the term structure.

## 7 Dec 2026: Stage 4 version 2, fixes from the diagnosis (asked for by the user)
*Stage 4 numbers in this entry are superseded on 10 Dec 2026: a strike filter dropped the week of 13-18 Mar 2020 (see the 10 Dec entry). Kept as first reported.*
Rules: `docs/stage4_v2_rules.md`, written before this run. Run: `uv run python -m pdv_india.stage4_v2`. Tables: `reports/tables/stage4_v2_*.csv`. Version 1 is unchanged and reproduces (+0.57 points, 191.6 in total).
Two of the eight versions (hold to expiry, no hedge with early exit) had been seen as version 1 checks before the rules were written, so full-sample numbers are in-sample.
- Full sample, 336 weeks, average points / Sharpe (95% range) / max drawdown % / hedge trades per week:
  - daily hedge, exit early (v1): +0.57 / 0.10 (-0.55 to 0.79) / 7.4 / 3.75
  - daily hedge, to expiry: +13.08 / 0.69 (0.02 to 1.39) / 5.8 / 3.75
  - band 0.25, exit early: -0.39 / 0.05 (-0.61 to 0.73) / 10.1 / 1.79
  - band 0.25, to expiry: +10.82 / 0.56 (-0.08 to 1.23) / 7.3 / 1.53
  - band 0.5, exit early: -1.18 / -0.02 (-0.74 to 0.65) / 12.4 / 1.02
  - band 0.5, to expiry: +9.67 / 0.46 (-0.25 to 1.14) / 10.8 / 0.82
  - no hedge, exit early: +17.18 / 0.82 (0.10 to 1.58) / 9.2 / 0
  - no hedge, to expiry: +10.40 / 0.26 (-0.36 to 0.90) / 17.9 / 0; worst week -9.8% (6 Mar 2020)
- Negative: band hedging lowered hedge costs (2.88 to 2.42 and 1.68 points a week) but lowered the gain before costs more (6.82 to 5.40 and 3.87). Its delta P&L is -478 and -992 points: the band trades only after a big move, and a hedge placed then loses when the move reverses.
- Holding to expiry adds 10 to 13 points a week under every hedge rule (option costs 3.37 to 1.76 points a week, plus the last day's decay). Without 20 Feb to 30 Jun 2020, daily hedge to expiry: +10.73, Sharpe 0.55 (-0.19 to 1.36).
- Walk-forward choice (best average over the previous 104 weeks; 232 weeks from 13 Jan 2022): +7.28 points a week, Sharpe 0.33 (-0.59 to 1.41), max drawdown 9.5%, worst week -3.6% (17 Mar 2026). Version 1 on the same weeks: -1.11, Sharpe -0.10 (-0.86 to 0.84), drawdown 6.7%. Difference +0.040% of spot a week, HAC t 1.01, p = 0.31. Not significant.
- The walk-forward rule chose "no hedge, exit early" in 164 weeks, "no hedge, to expiry" 35, "daily hedge, to expiry" 28, "band 0.5, to expiry" 5. So most of its gain comes from not hedging, which carries crash risk and relies on within-week reversals seen in 2020-2026 but not in 2010-2019.
- Answer: the fixes raise P&L in sample, but the honest walk-forward test cannot tell the gain from luck (p = 0.31). Not shown: the extra margin on expiry day and the capital needed for unhedged positions.
- Tests: 135 passed.

## 10 Dec 2026: strike filter bug; weekly Stage 4 corrected
Found while checking why monthly trades did not run. The weekly option table kept strikes within 10% of spot. In March 2020 the held strike moved further than that, so the week of 13-18 Mar 2020 had "no exit price" and was dropped, and two days of the week of 20-25 Mar 2020 had no price, so the hedge was not adjusted during the rebound. Now strikes within 50% of spot are kept (`options.py`). No rule changed. Only these two weeks changed: -373.8 points (was left out) and -283.5 (was +269.2). Total -926.5 points.
- Every week: +0.57 -> **-2.18** points a week, Sharpe 0.10 -> **-0.21** (-0.81 to 0.55), max drawdown 7.4% -> 10.6%. 337 weeks (was 336). 2020 average +8.4 -> -9.9; other years unchanged.
- PDV residual -4.24 -> -10.43; HAR -7.58 -> -16.59. Timing p 0.77 -> 0.17 (PDV), 0.95 -> 0.26 (HAR): picked weeks earn 0.091% and 0.105% of spot less than skipped weeks.
- Checks: hold to expiry +13.08 -> +10.31, Sharpe 0.69 -> 0.44 (-0.26 to 1.23), now not above zero at 95%. No hedge +17.18 -> +14.45, Sharpe 0.82 -> 0.52 (-0.13 to 1.38). Spread 0 +3.80 -> +1.07. Without Feb-Jun 2020 unchanged (-1.42).
- Version 2 walk-forward: +7.48 against v1 -1.16 on the same 233 weeks, difference p = 0.30 (was 0.31). Chose no hedge in 203 of 233 weeks.
- Robustness, timing with the two-exponential residual: picked weeks earn 0.159% of spot less, p = 0.027 (was -0.097%, p = 0.11). Still no gain; now the signal picks significantly worse weeks, as "information" predicts. Other robustness tables unchanged.
- Tests: 151 passed.

## 10 Dec 2026: Stage 4 monthly straddle (the design approved on 3 Dec)
Rules: `docs/stage4_monthly_rules.md` (written before any monthly price was processed; three amendments after the first run, listed there). Run: `uv run python -m pdv_india.stage4_monthly`. Tables: `reports/tables/stage4_monthly_*.csv`.
- Data: folder 1 (1-minute, 2020-2024) and folder 3 (tick, 2025 to 2 Jul 2026). Source check: all 147,053 overlapping 2020-2024 closes identical to the DuckDB; 2025-2026 tick closes equal on 98.7% of 1,582 rows (median difference 0; the larger gaps are on expiry days, which the backtest does not use). Real futures price on 608 of 1,122 held days (2023 on); parity forward otherwise.
- First run (before the amendments; 74 months; Mar 2020, Oct 2020 and Mar 2026 not run, Apr 2025 used a weekly contract): +27.69 points a month, Sharpe 0.81 (-0.00 to 1.50). **Superseded.**
- Corrected, 77 months, Feb 2020 to Jun 2026: every month **+13.77** points a month (+0.10% of spot), hit rate 64%, Sharpe **0.27** (-0.17 to 1.35), max drawdown 8.2%, worst month -8.0% (entered 28 Feb 2020).
- Where the money went (77 months, points): theta +18,462, gamma -16,275, vega -539, unexplained +561; gross +2,208; costs -1,148 (52% of gross; options 614, hedge 535).
- PDV residual: 38 months, +4.72, Sharpe 0.05. HAR: 31 months, +12.43, Sharpe 0.12. Timing p = 0.55 and 0.99. No gain from the signal.
- Checks (points a month, Sharpe, range): hold to expiry +25.70, 0.53 (-0.09 to 1.47); wings -1.87, -0.09; spread 0 +21.56, 0.39; spread x2 +5.98, 0.15; no hedge -25.67, -0.19, drawdown 25.7%; 1 lot per order +5.63, 0.15; parity forward only +13.32, 0.26; without Feb-Jun 2020 +17.53, 0.56 (-0.30 to 1.41).
- By year (average points): 2020 -1.8, 2021 +31.1, 2022 +7.6, 2023 +28.2, 2024 0.0, 2025 +57.5, 2026 (5 months) -88.6. Costs rose from about 12 to 27 points a month in 2026.
- At-the-money monthly implied volatility at entry 16.5% against India VIX 17.6%, correlation 0.992.
- Exit moved one day earlier in 1 month (Oct 2020).
- Tests: 151 passed.

## 10 Dec 2026: measured bid-ask spreads (2025 to 2 Jul 2026)
Run: `uv run python -m pdv_india.spread_check`. Tables: `reports/tables/spread_check_*.csv`. Last usable quote at or before the 15:30 bar.
- Weekly options at our trades (306 usable of 320): median spread 0.58 points (0.54% of mid), 90th percentile 1.70 (1.36%), against the assumed 1.31 (1%). Wider than assumed in 7% of trades. The weekly assumption was too harsh.
- Monthly options (68 of 68): median 4.75 points (1.72% of mid), 90th percentile 14.3 (3.15%), against the assumed 3.25 (1%). Wider than assumed in 62%. The monthly assumption was too kind.
- Near-month future (371 days): median 3.0 points, 90th percentile 7.0, against the assumed 1 point. Midday median about 2.9, so not a closing effect. Too kind.
- Rerun with half the measured spread: weekly v1 (80 weeks of 2025-2026) -0.18 -> -0.04 points a week (cheaper options, dearer hedge). Monthly (17 months) +14.51 -> +5.22 points a month. The weekly rerun with the assumed spread reproduces the backtest to 1e-13.

## 11 Dec 2026: Stage 4 after the main sample, on Dhan data (the out-of-sample check)
Rules: `docs/stage4_after_aug_rules.md`, written before this run (the user decided on 11 Dec how to price missing strikes and to use the 15:29 close). Run: `uv run python -m pdv_india.stage4_after_aug`. Tables: `reports/tables/stage4_after_aug_*.csv`. Version 1 and hold to expiry only, exactly as written; nothing tuned.
- Data: Dhan rolling 1-minute files from the senior (1 Jul to 10 Dec 2026, nearest weekly, ATM-10 to ATM+10). Against the DuckDB (1 Jul to 21 Aug): minute timestamps align; 15:29 closes identical in 57% of rows, 90th percentile gap 0.45 points (1%); daily Nifty close equal to NSE on all 108 days. Dhan has no 15:30 bar, so its close is one minute earlier. On expiry days the DuckDB had already moved to the next contract (18 Aug); not used by the backtest.
- Data check, the six weeks in both sources (version 1): P&L differences -0.46, +0.76, +0.33, +4.44, -2.17, -0.92 points. The source change matters little.
- Missing prices: in 4 of the 16 test weeks Nifty moved more than about 500 points from the held strike, so Dhan had no price on 5 days (28 Sep, 2 Nov, 5 and 6 Nov, 20 Nov). Filled with Black-76 at the out-of-the-money implied volatility of the nearest strike with prices. The held options were then deep in the money, so their value is mostly intrinsic; the filled out-of-the-money side was worth 1 to 16 points.
- **Test, 16 weeks entered 19 Aug to 2 Dec 2026 (never seen):**
  - Version 1: average **-30.97 points a week** (-0.136% of Nifty, standard error 0.161%, t = -0.85), hit rate 50%, Sharpe -1.53 (-4.64 to 0.67), maximum drawdown 3.7%, worst week -1.54% (entered 4 Nov). Total -496. Theta +2,009, gamma -2,055, vega -696, unexplained +434; gross -307, costs 188.
  - Hold to expiry: average **-11.85** (-0.060%, t = -0.31), hit rate 56%, Sharpe -0.56 (-3.43 to 1.36), total -190.
- All 19 weeks after the main sample (Dhan prices): version 1 -15.25 points a week; hold to expiry -0.99.
- Check, the 12 test weeks without filled prices: version 1 +21.60, hold to expiry +36.84. Leaving out the four big-move weeks flips the sign; this is the bias the fill rule avoids, so it is not a result.
- Reading: in-sample version 1 averaged -0.020% a week; the new weeks average -0.136% with a standard error of 0.161%, so they are consistent with no edge. Hold to expiry (in-sample +0.049%) is not confirmed: -0.060% in the new weeks, but 16 weeks cannot reject either. Implied volatility rose from about 9% (August) to 15-18% (November) and October-November had large moves (Nifty 22,600 to 25,850), which cost the seller through vega (-696) and gamma.
- Code: `dhan.py` (reader), `stage4_after_aug.py`; 8 Nov 2026 added to the muhurat list (no earlier result affected). Tests: 155 passed.

## 14 Dec 2026: numbers first computed for the report (descriptive, no new test)
- India VIX against Nifty's next-21-day realized volatility on the Stage 1 test dates (1,859 days, 1 Jan 2019 to 2 Jul 2026, the window of Figure "VIX vs realized"): VIX higher on 85.0% of days, average 17.3% against 14.8%. The 85.4% above is from 2015.
- Kernel weight relative to today, our US TSPL fit: a return 1 month (21 days) ago keeps 0.173 (R1) and 0.214 (R2); delta1 = 5.6 and delta2 = 12.7 trading days.
- Correction: the Stage 1 table above gives HAR, Nifty 21 days as 0.235; the CSV value 0.23447 rounds to 0.234, as in the report table.
- Weekly version 1 on the corrected 337 weeks (descriptive, recomputed for the report; the 7 Dec diagnosis used 336): average entry implied volatility 15.5%, average premium 267 points, gross +4.10 and costs 6.28 points a week, median cost 2.3% of the premium. The worst 17 weeks (5%) lost 5,941 points; the other 320 made 5,206. Costs were 153% of the gross (2,117 / 1,382).
- Correction: the 10 Dec entry gives version 1 on the walk-forward weeks as -1.16; the CSV value -1.155 rounds to -1.15. The walk-forward choice's Sharpe after the fix is 0.35 (-0.64 to 1.42), from `stage4_v2_walk_forward.csv`.

## 18 Dec 2026: clean rebuild and number check (no new test)
- Deleted `data/processed` and ran every command in the appendix in order (build, us_check, stage1 to stage4, stage4_v2, stage4_monthly, spread_check, stage4_after_aug, robustness, make_figures), then the tests. `uv sync --locked` passed; Python 3.11.16. Run time 25 minutes (build 4.3, Stage 1 8.7, robustness 5.9). Tests: 155 passed.
- All 59 tracked outputs in `reports/` (tables, figures, LaTeX tables) came out byte-identical. 15 of 16 Parquet files are identical to the copies made before the rebuild.
- `options_daily.parquet` differs in 13 prices on 26 Feb, 2 Mar and 4 Mar 2026. Cause: the DuckDB file has duplicate bars with the same timestamp on those days (and a few on 9 Mar and 8 Apr 2026); on 53 contracts the duplicates disagree, so "last close" is a tie that DuckDB breaks arbitrarily. None is a strike the backtest uses (held strikes 25,500 on 26 Feb and 24,500 on 4 Mar; 2 Mar is an expiry day), so no reported number changes. Code not changed (analysis frozen).
- Every number in the report and slides was checked against this log, the tables and the code. No number is wrong. Two rounding notes on this log: the hold-to-expiry Sharpe range after the fix is -0.25 to 1.23 (CSV -0.2550), not -0.26; the weekly median measured spread is 0.575 points (the report table shows 0.57).

## 20 Dec 2026: replication from public data in a fresh clone (no new test)
- Cloned the repository into an empty folder, ran `uv sync --locked`, and copied in only the 18 public raw files listed in `reference/public_data_sha256.txt` (NSE, the two Kaggle sets, skfolio's S&P 500 file, Cboe VIX). No option data, no Treasury Bill file.
- Without any raw data: 147 tests passed, 8 skipped (they need raw files). The report and slides compiled from the committed figures and tables with no warnings. `make_figures.py` stops at the first file it needs from `data/processed`, so it needs the full rebuild.
- With the public files: ran build, us_check, stage1, stage2 and stage3, then the tests. US check test R2 0.8625 (paper 0.855), as before. The 8 tables these stages write (`stage1_scores`, `stage2_break`, `stage2_event_days`, `stage2_scores`, `stage3_daily_link`, `stage3_fair_test`, `stage3_out_of_sample`, `stage3_residual`) came out byte-identical to the committed ones; `git status` clean. Tests: 155 passed.
- skfolio 1.15.10's bundled `sp500_index.csv.gz` has the same SHA-256 as ours, so that file can be fetched from the package.
- Report shortened from 18 to 10 pages the same day (detail moved to the repository; no number changed, every number in the new text checked against the old one).

## 20 Dec 2026: proofreading the 10-page report (correction, no new test)
- Error found: the report's summary (since 16 Dec) said PDV's realized-volatility gains over HAR and GARCH were significant for none of the six targets. `stage1_scores.csv` shows the lead over GARCH is significant on squared error for four (Nifty 1 day p = 0.009; Bank Nifty 1 day 0.0005, 5 days 0.041, 21 days 0.043); over HAR for none. Stage 1's own text, the slides and the README already said this. Summary corrected. The 18 Dec number check missed it.
- Wording only, no number changed: the vendor files hold the nearest weekly expiry; the weekly result sentence; the P&L split lists the four parts the figure shows; version 2's menu was fixed before any new variant ran; "lost -30.97" became "earned -30.97".

## 20 Dec 2026: planning notes out of the history (no new test)
- Before publishing, the git history was rewritten so that the three planning notes (`CLAUDE.md`, `docs/project_brief.md`, `docs/phase1_review.md`) appear in no commit, and the private Drive file ids in old versions of `scripts/fetch_tick_subset.py` read `REMOVED-ID`. Same 26 commits, dates and messages; the final files are identical; commit ids changed.
- Section 4 of the review (the plan of 3 Dec: horizons, the Stage 3 test and the monthly straddle) is published unchanged as `docs/original_plan.md`. It was first committed on 4 Dec 2026 and never edited. The one reference to it in `docs/stage4_monthly_rules.md` (10 Dec) now names the new file; no rule changed.
