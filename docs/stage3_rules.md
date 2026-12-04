# Stage 3 rules

Written on 4 Dec 2026, before any Stage 3 number was seen.

Question: is the part of India VIX that past Nifty returns cannot explain real information about future movement, or a premium paid for protection?

## The residual
- e(t) = log(VIX(t) / PDV forecast of VIX(t)).
- The PDV forecast is the Stage 1 walk-forward forecast (training from 2 Mar 2009, monthly refits). It uses returns up to day t only, so e(t) is known at the close of day t.
- Dates: 1 Jan 2019 to 31 Jul 2026. India VIX belongs to Nifty, so Bank Nifty is not used.

## 1. How the residual behaves (description)
- Average, spread, share above zero, average by year.
- Memory: autocorrelation at 1, 5 and 21 days. AR(1) slope and half-life = ln(0.5) / ln(slope) trading days.

## 2. Daily link with returns (as in the paper, Figure 5.1)
- Correlation between the daily change in VIX / forecast and the daily return divided by yesterday's VIX.
- Paper, US training set: 0.005. We report India in training (fit 2 Mar 2009 to 31 Dec 2018), India in testing (walk-forward), and our own US training fit as a check.
- Near zero: the residual moves for reasons separate from returns.

## 3. Fair test (main result)
Target y: Nifty volatility over the next 21 trading days, including overnight moves. Forecast made at the close of day t.

    log y = a + b * log(PDV forecast of VIX) + c * e

- log VIX = log(forecast) + e. So b is the weight on the part of VIX that past returns explain, and c the weight on the rest.
- c = 1: the unexplained part fully carries over into future movement (information).
- c = 0: none of it does (premium).
- c = b: both parts of VIX carry the same information.
- Tests: c = 0, c = 1 and c = b. HAC (Newey-West) errors with 42 lags. Two-sided p-values.
- With control: add log(Stage 1 PDV forecast of 21-day volatility). This asks whether e adds anything beyond the best forecast from past returns.
- Why not regress VIX minus future volatility on e: both sides contain VIX, so they move together automatically. That version is reported only to show the size of the effect.

### Checks
1. Horizons of 5 and 1 days.
2. Without 20 Feb to 30 Jun 2020.
3. One row per month (first trading day), so windows barely overlap. HAC with 2 lags.
4. Out of sample: from 1 Jan 2021, monthly refits on rows from 1 Jan 2019 whose target ended by the refit day. Each model predicts log y; the forecast is exp(predicted log y). Models:
   - A: log(PDV volatility forecast)
   - B: A + e
   - C: log VIX only
   Scores as in Stage 1: R2, RMSE, QLIKE, Diebold-Mariano. Clark-West for B against A.

## What counts as an answer
- Information: c > 0 with p < 0.05, both with and without the control, and B beats A out of sample (Clark-West p < 0.05).
- Premium: c is not above 0 at p < 0.05, or c is far below 1 (p < 0.05 for c = 1). Then a high residual means a larger gap between VIX and later movement, which is what an option seller earns.
- Both are possible: 0 < c < 1 means the residual is partly information, partly premium. We report the estimate and its range, not a single word.
- Many tests are run, so a p-value just under 0.05 is weak evidence.
