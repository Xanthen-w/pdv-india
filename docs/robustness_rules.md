# Robustness rules: two-exponential kernel

Written on 6 Dec 2026, before any two-exponential result was seen.

Question: do the main findings depend on the power-law (TSPL) kernel, or only on volatility depending on the past path of returns?

## The kernel
Each of the two kernels (for R1 and R2) becomes

    K(tau) = (1 - theta) * lam0 * exp(-lam0 * tau) + theta * lam1 * exp(-lam1 * tau)

with tau in years, lam0 >= lam1 > 0 (a fast and a slow memory) and theta in [0, 1] (the weight on the slow one).
As with TSPL, the 1,000 weights are scaled so that their sum times dt is 1. The model is otherwise unchanged:
volatility = b0 + b1 * R1 + b2 * sqrt(R2). Parameters: 3 betas and 6 kernel numbers (9 in all, against 7 for TSPL).
Fitting is the same: betas from least squares inside a search over the kernel numbers, from several starting points.

## What is rerun
1. US check: train 2000 to 2018, test 2019 to 15 May 2022, VIX. Compared with our TSPL fit and the paper.
2. Stage 1 main cases (India VIX; Nifty and Bank Nifty realized volatility at 1, 5 and 21 days): the same walk-forward, monthly refits, embargo and scores. Diebold-Mariano (squared error and QLIKE) of two-exponential PDV against TSPL PDV, HAC lags max(21, 2h).
3. Stage 3 with the residual from the two-exponential model: the fair test (c with and without the control, 21, 5 and 1 days) and the out-of-sample check (Clark-West, B against A).
4. Stage 4 timing test with the new residual signal, on the same weeks and P&L as the main backtest. The trades themselves do not change.

## What counts as "the findings hold"
- Stage 1: the ranking of PDV against HAR, GARCH and "same as yesterday" is the same for each target.
- Stage 3: c stays between 0 and 1 with the same tests passing at 5%.
- Stage 4: the timing test still finds no gain at 5%.
Any change is reported, whichever way it goes. Nothing in the main results is replaced.
