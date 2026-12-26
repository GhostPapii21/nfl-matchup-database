# Two-legs-per-game pod slips vs the current generator (2026-12-21)

Rico sent a Google AI answer recommending 5-6 leg slips built as **2+2+2** (three games, two legs each) or **2+2+1**,
with a pod pricer for the joint chance of each same-game pair and a slip assembler across games. This tests that
structure against the current generator before it can become the default. Research only.

## Setup
- **Legs:** FanDuel alt-over yardage ladders, 2026 wk8-12, 56 games, 9,082 rungs with results
  (`research/parlay_reads_2026-12-05/legs.csv`).
- **Chance per leg:** the validated read, `logit P = a + b*logit(break-even) + c*gap`, **cross-fit** (fit on wk8-9 to
  score wk10-12 and the reverse). Fits: A = (-0.18, 0.92, 0.33), B = (-0.14, 1.02, 0.61).
- **Shared simulated realizations:** DOOE V4_full (correlated latent, personnel), walk-forward fits (only games before
  each week's first kickoff), 2,000 trials per game, every player from the same trial (`build_trials.py`). The pod
  pricer keeps each leg's read as its chance and takes only the dependence from the sims (rank copula), so nothing
  inside a game is assumed independent. Games are multiplied with each other.
  Caveat: walk-forward active sets come from who actually played (post-inactives knowledge, same as the DOOE
  walk-forward).
- **Leg rules (both structures):** the generator's own: no FADE overs, no NO_READ, read >= 55%, price >= -700,
  one leg per player.
- **Structures, same slip price:** current = `best_block` 3 legs per game, two games stacked (6 legs);
  pods_222 = `pods.best_pod` 2 legs per game x 3 games (6 legs); pods_221 = two pods + one single (5 legs).
  Slip price = product of FanDuel leg prices (FanDuel's real SGP+ price is shorter). Each result averages every
  disjoint game combination inside a week; 90% CIs are game bootstraps. Only 56 games, so treat all of it as small.

## 1. Does the pod pricer's joint chance beat independence? No.
Every eligible same-game pair (8,895 pairs, 56 games): pairs hit 50.1%.

| | log loss | Brier | mean predicted |
|---|---|---|---|
| Shared sims (DOOE) | 0.6821 | 0.2445 | 49.5% |
| Independent (multiply reads) | 0.6818 | 0.2443 | 49.7% |

Difference (shared minus independent) 90% CI -0.0004 to +0.0010: **a tie**. The sims move a pair's chance by about
a quarter of a point on average. That matches the 12-05 finding that same-game residual correlations are near zero
for these legs. The "correlation boost" the AI answer describes does not show up in our data for alt yardage legs.

## 2. Slip hit rate at the same price
| slip price | current 3+3 | pods 2+2+2 | pods 2+2+1 |
|---|---|---|---|
| about +600 | **12.1%** (CI 5-20%), return -14% | 8.0% (CI 2-16%), -39% | 11.9% (CI 6-19%), -10% |
| about +1000 | 6.8% (CI 2-13%), -26% | **9.7%** (CI 3-20%), +13% | 6.2% (CI 2-12%), -26% |
| about +2000 | 0% (20 games had a block) | 1.5% (30 games) | not enough games |

Predicted chance (shared sims) vs actual: current +600 12.3% vs 12.1%, pods 2+2+2 +600 12.0% vs 8.0%,
+1000 8.0% vs 9.7%. Returns are at the leg-price product, so they are better than FanDuel would really pay.

- **No structure wins.** The CIs overlap at every price, and the winner flips between +600 and +1000.
- Choosing the pair by shared-sim chance instead of independence did not help either (+600: 8.0% vs 10.8%;
  +1000: 9.7% vs 8.3%).
- What 2+2+2 does buy: more games, so one bad game script kills less of the slip. That is a style choice, not an
  edge we can measure yet.

## Verdict
**Keep the current generator as the default.** The pod structure is in the code as an option
(`python -m rico_slips.generate --structure pods_222 --trials-dir <dooe keep dir> --slip-target 800`).
Re-run this backtest when wk13-16 ladders are graded; switch only if pods beat current at matched price over a much
bigger sample.

## Re-run
```
PYTHONPATH=. python research/slip_pods_2026-12-21/build_trials.py --weeks 8 9 10 11 12 --n 2000 --procs 3   # ~5 min
PYTHONPATH=. python research/slip_pods_2026-12-21/backtest.py                                            # ~15 min
```
Outputs: `results.json`, `units.csv` (every game unit picked, its hit and predicted chance).
Trials (`runs/slip_pods_trials`, 7.6 MB) are not committed.
