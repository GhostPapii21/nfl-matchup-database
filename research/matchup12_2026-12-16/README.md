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
| 2026 | 9-14 | 22 / 60 | 22 / 60 | 1.148 | 1.161 | 5.650 | 5.651 |
| 2025 | 9-18 | 33 / 100 | 32 / 100 | 1.150 | 1.174 | 5.63 | 5.68 |

The champion's zone features were chosen on 2025 (features whose hit gain had a CI lower bound of 0 or more), so 2025
is in-sample for that choice and 2026 is the real test. Table = champion with the role-context features (see below);
without them it was 23/60, q90 1.151, RMSE 5.67. 2026 promotions: refit after weeks 11, 13, 14; no rollback. Week-by-week table: `runs/matchup12/loop_2026/MODEL_LOG.md`. A plain expanding refit of the same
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

## Role changes (added 2026-12-16 evening, Rico's ask)

`engines/matchup12/context.py`, test `python -m engines.matchup12.role_study`. Lift = breakouts seen / breakouts the
walk-forward usage-only model expected for the same players. Above 1 = usage under-rates the spot.

| signal (pre-game knowable) | 2025 lift (CI) n | 2026 lift (CI) n |
|---|---|---|
| WR/TE: teammate at his position out (10%+ targets vacated) | **1.71 (1.05-2.47)** 118 | 1.51 (0.87-2.22) 84 |
| WR/TE: expected inherited target share 3%+ | **1.57 (1.02-2.20)** 270 | 1.49 (0.91-2.14) 192 |
| RB: other RB out (25%+ carries vacated) | **2.22 (1.02-3.61)** 140 | 1.52 (0.60-2.71) 133 |
| WR/TE: 1+ opposing secondary starter out | 1.07 (0.62-1.52) 193 | 1.02 (0.50-1.61) 107 |
| RB: 1+ opposing LB starter out | 0.96 (0-1.68) 24 | 2.09 (0.66-4.67) 22 |
| RB: 1+ opposing DL starter out | n 9 | n 5 |
| own QB change (new starter in last 3 games) | 0.82 (0.53-1.14) 306 | 0.91 (0.59-1.27) 239 |
| opposing QB weak (EPA/dropback 0.05+ below league) | 1.10 (0.81-1.44) 334 | 0.95 (0.70-1.23) 289 |
| opposing QB very weak (0.10+ below) | 0.98 (0.55-1.44) 134 | 1.27 (0.75-1.82) 92 |
| opposing QB collapses vs blitz x our blitz rate (top 20%) | 1.13 (0.84-1.45) 366 | 0.89 (0.61-1.21) 269 |
| opposing offense 3-and-out rate 5+ pts above league | 1.22 (0.94-1.52) 407 | 1.02 (0.76-1.30) 335 |
| control (none of the above) | 1.02 | 0.98 |

* A teammate out at the same position is real and usage under-rates it by about 1.5x, the same sign in both
  seasons (significant in 2025). An earlier test (breakout-triggers, PR 223) found FanDuel already prices it.
* Defensive starters out (DL / LB / secondary), a QB change, and a weak or blitz-weak opposing QB show no proven
  effect beyond usage. The secondary and LB samples are small (6-193 spots).
* Of the volume-driven misses, only 1 in 3 was visible before kickoff (2025: 30 of 87; 2026: 20 of 60, mostly a
  teammate already out). The other 2 in 3 came from something in the game: an injury to a teammate, or a coaching
  role change.
* In the loop, the champion now also uses vacated target share (any and same position), QB change and own-QB EPA
  (picked by the same 2025 rule). 2026 wk9-14: top-10 hits 22/60 (baseline 22), q90 loss 1.148 vs 1.161, RMSE
  5.650 vs 5.651. 2025: 33/100 vs 32. The role features sharpen the ceiling number (q90), not the top-10 list.
* Live reports show, per offense: teammates out and share vacated, each player's expected inherited target / carry
  share, QB and opposing QB EPA, the opposing QB's blitz split, the opposing 3-and-out rate, and opposing DL / LB /
  DB starters out. Until a week's injury report posts (Wednesday), those columns are empty: re-run after it and after
  inactives, or pass `--ruled-out TEAM=Player`.

## Sharp Football and Next Gen Stats coverage / route check (2026-12-16)

* Sharp's free pages give TEAM season-to-date tables, updated December 15: coverage (man, zone, single-high,
  two-high), yards per target allowed to WR / TE / RB and to outside vs slot receivers, blitz / light box / heavy box
  / sub package rates, pressure rates, and offensive tendencies. `python -m engines.matchup12.sharp_snapshot` stores a
  dated copy (raw HTML + CSV) in `data/coverage/sharp_snapshots/<date>/`; the weekly job refreshes it. Every week-15
  game report now shows these numbers, plus each WR's slot / outside fit.
* Check: Sharp's blitz rate matches our FTN per-play blitz rate almost exactly (r = 0.98), so the blitz features were
  already right. Light box differs (r = 0.46; Sharp counts it on a different set of plays).
* Not on Sharp's free pages: anything per player (routes, alignment, coverage faced), anything per week. Without
  dated history these tables cannot be tested walk-forward yet (the only older copy is the 2026-12-01 coverage table),
  so they stay context, not model inputs, until enough weekly snapshots pile up.
* Next Gen Stats: the public site's numbers per player and week (separation, cushion, intended air yards, YAC over
  expected, time to throw, RYOE) are what nflverse republishes, and those are already in the model through week 14.
  The route charts are pictures of where routes went, not counts, and the site loads them from a private app API
  that this project does not scrape. No NGS page publishes routes run, route participation or coverage per player.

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
