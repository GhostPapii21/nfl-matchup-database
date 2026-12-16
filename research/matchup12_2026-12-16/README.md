# 12-zone matchup engine: what the Weeks 1-14 replay shows (2026-12-16)

Code: `engines/matchup12/` (how to run: `engines/matchup12/README.md`). Outputs: `runs/matchup12/`.
All numbers are walk-forward: each week is predicted from earlier weeks only. Backtest rows are players who took a
snap that week (the "after inactives" run). Top 10 = the 10 highest P(breakout) across every WR/TE/RB that week.

## Bottom line

* The usage model finds ceiling games well: about 4 of every 10 top-10 calls hit in 2026 (23/60), against a base rate
  of 5.6% for a random player. Calibration is close (predicted 52% vs actual 45% in the top bucket, n=20).
* The 12-zone overlap and the interaction features do **not** beat usage alone by a margin we can trust. The best
  single add-ons gain 2-3 hits out of 60-100 calls, with 95% intervals that touch zero.
* Half of all missed breakouts are volume shocks (an injury or role change gave him far more targets or carries than
  his recent games). No pre-game zone grid can see those; game-day inactives and depth-chart news can.

## Weekly loop replay (champion vs static usage-only baseline)

| season | weeks | top-10 hits champion | baseline | q90 PPR loss | baseline | RMSE | baseline |
|---|---|---|---|---|---|---|---|
| 2026 | 9-14 | 23 / 60 | 22 / 60 | 1.151 | 1.161 | 5.67 | 5.65 |
| 2025 | 9-18 | 32 / 100 | 32 / 100 | 1.179 | 1.174 | 5.69 | 5.68 |

The champion's zone features were chosen on 2025 (features whose hit gain had a CI lower bound of 0 or more), so 2025
is in-sample for that choice and 2026 is the real test. 2026 promotions: refit after weeks 10 and 11 (v003, v004);
no rollback triggered. Week-by-week table: `runs/matchup12/loop_2026/MODEL_LOG.md`. A plain expanding refit of the same
features (no drift cap) scored 26/60 vs 23/60 for usage-only, but with slightly worse RMSE (5.634 vs 5.630), so the
promotion rule would not pass it either.

## Feature ablation (usage baseline + one feature, paired by week, bootstrap 95% CI on the hit difference)

| feature | 2026 wk9-14 hits vs base (CI) | 2025 wk9-18 hits vs base (CI) | q90 loss (lower = better) |
|---|---|---|---|
| all zone + interaction | +3 (-1 to +6) | -1 (-6 to +4) | 2025 worse (CI excludes 0) |
| mismatch (product score) | +2 (-2 to +5) | 0 (-3 to +3) | flat |
| qb_fit | 0 | +4 (+1 to +7) | flat |
| def_fit | +3 (-1 to +7) | +2 (0 to +5) | flat |
| opp positional PPR allowed | -1 (-3 to 0) | +2 (0 to +5) | better both seasons (2025 CI excludes 0) |
| mismatch x target share | +2 (-2 to +5) | -1 (-3 to 0) | 2025 worse |
| deep overlap with weather | -1 (-3 to 0) | 0 | 2026 better |
| blitz x quick game | 0 | 0 | flat |
| light box x RB | +2 (-2 to +5) | +1 (0 to +3) | flat |
| CROE | 0 | +1 (0 to +3) | flat |
| RYOE / att | 0 (-4 to +4) | +2 (0 to +5) | 2026 better (CI touches 0) |

Only `def_fit` (the defense is weak where this player's targets land) has the same sign in both seasons. Nothing is
proven: 60 and 100 calls are far too few, and every interval includes or touches zero.

## Phase 2 audit: missed breakouts (2026 weeks 4-14, expanding fit)

183 breakouts among 3,269 player-games. FN = breakout outside the week's top 20; FP = top-10 call that busted.

| | n | volume-driven | efficiency / environment | causes |
|---|---|---|---|---|
| FN | 117 | 59 | 58 | injury_role 59, scheme_zone 41, turnover_luck 12, variance 5 |
| FP | 68 | 18 | 50 | scheme_zone 31, injury_role 18, variance 12, turnover_luck 7 |

2025 weeks 4-18 looks the same: FN 165 (87 volume / 78 efficiency), FP 106 (26 / 80).
By position (2026 FN): WR 34 volume / 26 efficiency, RB 17 / 25, TE 8 / 7.
Among receivers with 20%+ target share, the high-mismatch third broke out 22.8% vs 19.0% for the low third
(n=127 each), a lean, not a finding. For lead RBs (40%+ carries) `def_fit` showed no difference (20.8% vs 20.8%).
Week 14 misses: `runs/matchup12/loop_2026/weeks/misses_w14.csv`; all weeks: `runs/matchup12/audit_2026/misses.csv`.

## Data used and what is missing

Used: 2026 play-by-play weeks 1-14 (all games final), FTN charting (blitzers, box count), NGS weekly passing/receiving/
rushing pulled fresh today (now through week 14, new timestamped files), snap counts, weekly rosters, NWS forecast for
week 15, Sharp season tables (context only).

Not available anywhere free for 2026, so not built as asked: NGS route charts as numbers (the stored charts are
images), routes run / route participation / YPRR, pre-snap alignment (left wide / slot / inline / backfield), per-play
coverage shell and per-play time to throw. Week-stamped Sharp coverage and personnel would let the shell x route and
personnel x box interactions be tested; today they are shown in reports as context only.

## Next

1. Add the QB ceiling model (thresholds are in `usage.BREAKOUT`; QBs are not scored yet).
2. Feed game-day inactives and depth-chart changes into the volume features: that is where half the misses come from.
3. Score the ceiling list against FanDuel ladder prices once rung lines are saved weekly.
