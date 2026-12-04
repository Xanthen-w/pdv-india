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
