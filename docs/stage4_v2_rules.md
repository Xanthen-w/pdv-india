# Stage 4, version 2 rules: fixes from the diagnosis

Written on 7 Dec 2026, before any version 2 result was computed. Asked for by the user on 7 Dec 2026.
The main Stage 4 results (`docs/stage4_rules.md`) are not changed or replaced.

## Why there is a version 2
Version 1 (sell a weekly at-the-money straddle, hedge every close, exit the day before expiry) earned
+0.57 points a week after costs, Sharpe 0.10. The diagnosis (7 Dec 2026) found:
- Costs took 92% of the gain before costs; the hedge was almost half of all costs (968 of 2,099 points).
- Daily hedging paid for moves that later reversed (variance ratio 0.83 over 2020-2026).
- Exiting the day before expiry bought back on average 48 points of time value (18% of the premium).

## What we knew before writing this (honest disclosure)
Two of the fixes were already run as checks of version 1 and their results were seen:
hold to expiry (+13.08 points a week, Sharpe 0.69) and no hedge (+17.18, Sharpe 0.82).
So the full-sample numbers below are **not** clean evidence. They are in-sample.
The cleaner evidence is the walk-forward choice (below), which cannot use hindsight inside the menu.
The choice of the menu itself was still made after seeing version 1. This is stated in every report of these results.

## The fixed menu (8 versions, all reported)
Everything else is exactly as in version 1: the same weeks, strikes, entry day, costs, 10 lots per order, rate.

| Hedge rule | Exit the day before expiry | Hold to expiry |
|---|---|---|
| Every close (band 0) | version 1 (main) | check already seen |
| Band 0.25 | new | new |
| Band 0.5 | new | new |
| No hedge | check already seen | new |

**Band hedging.** At each close (and at entry), the net delta of the position is the straddle's delta minus the
futures held. Futures are traded only if the size of the net delta is above the band; then they are traded to
bring it to zero. The band is in units of delta per straddle (a straddle's delta runs from -1 to +1).

Why 0.25 and 0.5: a weekly at-the-money Nifty straddle has gamma of about 0.002 per index point, and a typical
day moves Nifty about 1% (about 230 points), so delta changes by about 0.45 on a typical day. A band of 0.25 skips
hedges after quiet days; 0.5 hedges only after days larger than typical. These two values are fixed here and not tuned.

**Hold to expiry.** As in version 1's check: no buy-back, the options settle at intrinsic value on the
expiry close, the futures settle at the same price with no trade. Exercise STT is paid by the holder, not the seller.

## The headline test: walk-forward choice
At each signal date, look only at the weeks already finished (all earlier weeks). Choose the version from the
menu with the highest average weekly P&L (% of spot) over the last 104 finished weeks (2 years). Trade that
version this week. Start when 104 finished weeks exist. Compare with version 1 over exactly the same weeks.

Reported: average points, Sharpe with 95% block-bootstrap range (4-week blocks, seed 20261220), maximum drawdown,
worst week, and the difference in weekly P&L (% of spot) against version 1 with a HAC t-test (4 lags).
Also how often each version was chosen.

## Also reported
- Full-sample results for all 8 versions (in-sample, labelled as such), with costs split into options and hedge.
- The same 8 without 20 Feb to 30 Jun 2020.
- Number of hedge trades per week for each hedge rule.

## How to read it
- If the walk-forward choice beats version 1 with a p-value below 0.05, the fixes probably help beyond hindsight.
  If not, any full-sample gain may be luck or sample-specific.
- Band hedging and no hedge gain from within-week reversals, which were present in 2020-2026 but not in
  2010-2019 (variance ratio 1.09). A gain from them may not last.
- Fewer hedges mean bigger losses in a crash. Drawdown and worst week are reported next to every average.
