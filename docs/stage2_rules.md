# Stage 2 rules

Written on 4 Dec 2026, before any Stage 2 score was seen.

Question: do overnight gaps and known event dates improve the PDV model, and did its behaviour change after SEBI's option rules?

## Data
- Targets, test period (1 Jan 2019 to 31 Jul 2026), monthly refits, embargo and scores are the same as Stage 1.
- All Stage 2 models, including plain PDV, are trained from 9 Jan 2015. Plain PDV for VIX therefore differs from Stage 1.
- Opening prices are used from 3 Jan 2011. Overnight return = open / previous close - 1. The few older days inside a 1,000-day window count as zero.
- Event dates are in `reference/events.csv`, with the day each date became known. A date counts only between `known_from` and `known_until`.
- Surprise RBI decisions are never used as features.
- Regular Budgets are assumed known 30 calendar days ahead. The Budgets of 5 Jul 2019 and 23 Jul 2024 use their announcement days.
- Expiry days follow NSE's rules, applied to the trading calendar. An expiry on a holiday moves to the previous trading day. They will be checked against the option files in Stage 4. The trading calendar of the next 21 days is treated as known.

## Models
The kernel settings (alpha, delta) come from plain PDV in each month's fit. Only the linear part is refitted.

| Name | Added inputs |
|---|---|
| PDV | none |
| PDV + gap | R1 and sqrt(R2) of overnight returns only, with PDV's kernels |
| PDV + events | RBI days and Budget days in the window; for 1 and 5 days also monthly expiry days; for 1 day also weekly expiry days |
| PDV + both | all of the above |
| HAR, Same as yesterday, Training average | as in Stage 1 |

The window is the next h trading days. For India VIX it is the next 21 trading days. Counts are divided by the window length.

## Tests
- A larger model is compared with plain PDV by Clark-West (one-sided) and by Diebold-Mariano (two-sided) on squared error, plus Diebold-Mariano on QLIKE. HAC lags max(21, 2h).
- The gain must be out of sample. A model is called better only if R2 rises and the Clark-West p-value is below 0.05 / 21, because there are 7 targets and 3 larger models. All p-values are reported.
- The same scores are reported without 20 Feb to 30 Jun 2020.

## Description only
- Average log(actual / plain PDV forecast) for 1-day volatility on RBI, Budget, expiry and surprise-RBI days.
- Election result days (23 May 2019, 4 Jun 2024). Too few to test.

## SEBI break test
- Break date: 20 Nov 2024. Targets: India VIX; Nifty and Bank Nifty 1 and 5 days.
- Kernel settings are fitted once on rows whose target was known before the break.
- Window: 20 months before and after the break (after ends 31 Jul 2026). Regression: target on [1, R1, sqrt(R2)] and the same three terms after the break. Wald test that the three extra terms are zero, with HAC errors.
- Fake dates: first trading day of each month for which a full 20 months before and after lie between 9 Jan 2015 and 19 Nov 2024. Rows whose target crosses the date are dropped.
- Reported: the Wald statistic, its p-value and the share of fake dates with a larger statistic, with and without windows that touch 20 Feb to 30 Jun 2020. Also the change in average log(actual / fitted).
- Fake dates overlap, so the share is a rough guide. A change shows timing, not cause: other rule changes happened close by.
