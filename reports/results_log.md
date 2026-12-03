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
