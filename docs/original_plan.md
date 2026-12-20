# The original plan (section 4 of the project review)

This is section 4 of the project's planning review, approved on 3 December 2026 and first committed on
4 December 2026, before any test was run. It fixed the forecast horizons, the Stage 3 test and the
monthly straddle that `stage4_monthly_rules.md` builds on. It is copied here unchanged on 20 December 2026;
the rest of the review was a working document and is not published.

---

## 4. Horizon and option position

**Match everything to about 30 calendar days (about 21 trading days):**
- **Forecast:** fit PDV directly to volatility over the next *h* trading days, for h = 1, 5 and 21. Do the same for HAR; sum GARCH's daily forecasts.
- **Units:** annualise realized variance with 252. Score QLIKE on variance. QLIKE punishes guessing too low more heavily.

**Fair Stage 3 test:** future realized vol = a + b·(predicted VIX) + c·(residual)
- **c ≈ 0:** the fear was only a premium, so selling may pay.
- **c > 0:** the fear carried real information, so selling is riskier than it looks.

**Position:** one at-the-money monthly Nifty straddle (sell a call and a put at the same strike).

| Step | Rule |
|---|---|
| Signal | Close of monthly expiry day |
| Enter | Next day's close, into the next monthly expiry (about 30 days) |
| Sell when | Residual is above its own past median |
| Hedge | Daily, with same-expiry Nifty futures |
| Exit | 5 trading days before expiry, avoiding the riskiest days |
| Check | Hold to expiry; add protective wings |

At-the-money volatility isn't VIX, because VIX also includes far-out options. I'll report both.

