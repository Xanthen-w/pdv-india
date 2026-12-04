# Stage 1 rules

Written on 4 Dec 2026, before any forecast was scored on India.

## What we predict
| Target | Index | Known on |
|---|---|---|
| India VIX at the close, same day | Nifty | same day |
| Volatility over the next 1, 5 and 21 trading days | Nifty, Bank Nifty | last day of the window |

Future volatility = square root of (average daily total variance x 252). Total variance includes the overnight move.

## Dates
- Main test period: 1 Jan 2019 to 31 Jul 2026. The paper's test also starts in 2019. A target must end by 31 Jul 2026.
- Training starts: India VIX 2 Mar 2009; realized volatility 9 Jan 2015 (first 5-minute day).
- Models are refitted at the start of each month on all earlier rows. A row is used only if its target was known by the last trading day before that month.
- Dates after 31 Jul 2026 are not scored in this stage.

## Models
| Name | Inputs known at the close of day t |
|---|---|
| PDV | Last 1,000 daily returns. Seven parameters, least squares on volatility |
| HAR | Square root of the 1, 5 and 22-day average of total variance, linear regression. For VIX: same inputs, fitted to VIX |
| GARCH(1,1) | Daily returns from 2000, constant mean, normal errors. Average forecast variance over the next h days. For VIX: 21-day GARCH volatility, put through a fitted straight line |
| Same as yesterday | VIX: yesterday's VIX. Volatility: the last h days' own volatility |
| Training average | Average of the training target |

## Scores
- R2 against the test average (as in the paper), and R2 against the training average.
- RMSE on volatility. QLIKE on variance: y/f - ln(y/f) - 1. Lower is better.
- Forecasts below 1% yearly volatility are raised to 1%. The number raised is reported.
- Diebold-Mariano: PDV against each other model, on squared error and on QLIKE. HAC (Newey-West) errors with max(21, 2h) lags and the small-sample correction. Two-sided p-values.
- With several tests, a p-value just under 0.05 is weak evidence. All of them are reported.

## Checks
1. VIX training from 1 Jul 2010.
2. VIX tested from 1 Jan 2015.
3. Volatility without the overnight move.
4. Range-based volatility for all dates, training from 2 Jan 2006.
5. Main test without 20 Feb to 30 Jun 2020 (COVID).

The two-exponential kernel is checked later, with the other robustness work.

## How to read the results
- For VIX, "same as yesterday" sees past VIX and PDV does not. Losing to it is not failure.
- For future volatility, HAR and GARCH are fair rivals. If PDV loses to them, we say so.
