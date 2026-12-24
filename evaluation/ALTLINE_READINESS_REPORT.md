# Alt-Line & Target-Markets Readiness Gate (report only; projection_ready stays false)

Unseen = 2026 week >= 10. Approved books only: fanduel, draftkings, pinnacle, betmgm.

## Part 1 - Projection & quantile accuracy

| Model | Market | N | MAE | RMSE | CRPS | 80% cov | 90% cov | dMAE vs season [95% CI] | dMAE vs L5 [95% CI] | dMAE vs L10 [95% CI] | dCRPS vs season [95% CI] | dCRPS vs L10 [95% CI] | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- | --- |
| packet_baseline | combined_yards | 114 | 35.012 | 45.771 | 27.207 | 0.649 | 0.711 | -0.469 [-2.028, +1.064] | -1.586 [-3.636, +0.328] | -0.469 [-2.028, +1.064] | +0.231 [-0.603, +1.134] | +0.231 [-0.603, +1.134] | FAIL |
| packet_baseline | rushing_yards | 284 | 26.122 | 33.842 | 19.522 | 0.581 | 0.634 | -0.009 [-0.694, +0.708] | -0.799 [-1.840, +0.180] | -0.009 [-0.694, +0.708] | +0.070 [-0.393, +0.560] | +0.070 [-0.393, +0.560] | FAIL |
| packet_baseline | receptions | 741 | 1.658 | 2.096 | 1.232 | 0.615 | 0.679 | -0.011 [-0.038, +0.015] | -0.034 [-0.066, -0.001] | -0.011 [-0.038, +0.015] | +0.012 [-0.006, +0.030] | +0.012 [-0.006, +0.030] | FAIL |
| packet_baseline | receiving_yards | 741 | 24.232 | 31.802 | 17.568 | 0.623 | 0.694 | +0.230 [-0.098, +0.575] | -0.928 [-1.450, -0.397] | +0.230 [-0.098, +0.575] | +0.105 [-0.104, +0.314] | +0.105 [-0.104, +0.314] | FAIL |
| packet_baseline | passing_yards | 144 | 65.166 | 81.835 | 51.443 | 0.639 | 0.722 | -1.396 [-3.595, +0.849] | -0.958 [-4.198, +2.119] | -1.396 [-3.595, +0.849] | -0.114 [-1.374, +1.191] | -0.114 [-1.374, +1.191] | FAIL |
| sim_v7_replay | combined_yards | 1424 | 22.385 | 31.540 | 15.733 | 0.791 | 0.893 | -2.362 [-4.314, -0.473] | -3.905 [-6.629, -1.252] | -2.362 [-4.314, -0.473] | -2.924 [-4.177, -1.754] | -2.924 [-4.177, -1.754] | PASS |
| sim_v7_replay | rushing_yards | 376 | 20.579 | 29.689 | 14.681 | 0.798 | 0.870 | -0.895 [-2.160, +0.370] | -1.728 [-3.379, -0.125] | -0.895 [-2.160, +0.370] | -1.482 [-2.248, -0.715] | -1.482 [-2.248, -0.715] | FAIL |
| sim_v7_replay | receptions | 1259 | 1.386 | 1.951 | 0.977 | 0.895 | 0.942 | -0.047 [-0.109, +0.012] | -0.071 [-0.127, -0.018] | -0.047 [-0.109, +0.012] | -0.077 [-0.107, -0.049] | -0.077 [-0.107, -0.049] | FAIL |
| sim_v7_replay | receiving_yards | 1259 | 18.991 | 28.418 | 13.264 | 0.840 | 0.921 | -0.459 [-1.338, +0.391] | -1.667 [-2.587, -0.740] | -0.459 [-1.338, +0.391] | -1.059 [-1.503, -0.619] | -1.059 [-1.503, -0.619] | FAIL |
| sim_v7_replay | passing_yards | 165 | 62.679 | 79.643 | 45.074 | 0.812 | 0.885 | -6.860 [-11.808, -2.233] | -6.684 [-12.559, -0.986] | -6.860 [-11.808, -2.233] | -8.631 [-11.873, -5.653] | -8.631 [-11.873, -5.653] | PASS |
| sim_v7_replay | alt_totals | 46 | 9.674 | 12.763 | 7.169 | 0.891 | 0.978 | -1.384 [-2.961, +0.103] | -0.973 [-2.284, +0.318] | -0.973 [-2.284, +0.318] | -1.496 [-2.848, -0.285] | -0.614 [-1.336, +0.072] | FAIL |
| sim_v7_replay | alt_spreads | 46 | 8.978 | 12.243 | 6.944 | 0.870 | 0.935 | -2.071 [-3.256, -0.894] | unknown | -1.620 [-3.069, -0.129] | -1.563 [-2.687, -0.524] | -0.617 [-1.440, +0.234] | FAIL |
| gauge | receiving_yards | 923 | 21.788 | 29.434 | 15.156 | 0.842 | 0.931 | -0.726 [-1.308, -0.146] | -1.911 [-2.647, -1.126] | -0.570 [-1.167, +0.026] | -0.477 [-0.755, -0.216] | -0.399 [-0.683, -0.124] | FAIL |
| gauge | receptions | 923 | 1.517 | 1.940 | 1.046 | 0.897 | 0.951 | -0.090 [-0.132, -0.047] | -0.115 [-0.158, -0.071] | -0.086 [-0.128, -0.044] | -0.058 [-0.080, -0.035] | -0.054 [-0.076, -0.031] | PASS |
| gauge | rushing_yards | 340 | 23.042 | 30.660 | 16.353 | 0.785 | 0.900 | -1.218 [-2.357, -0.138] | -2.277 [-3.795, -0.840] | -1.246 [-2.337, -0.202] | -0.605 [-1.325, +0.073] | -0.654 [-1.372, +0.031] | FAIL |

## Part 2 - Selective alt-line hit rate (approved books, pre-kickoff)

| Model | Market | Spots | Weeks | Hit % | Break-even % | Edge (pp) | 90% CI | 95% CI | Tier | Note |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- | --- | --- | --- |
| packet_baseline | combined_yards | 0 | - | unknown | unknown | unknown | unknown | unknown | NO ALT QUOTES ARCHIVED | packet baseline has no paired rush+rec distribution |
| packet_baseline | rushing_yards | 154 | 10,11,12,13,14,15 | 42.9 | 46.6 | -3.76 | [-9.36, +2.01] | [-10.45, +3.06] | FAIL | safer_below 43, upside_above 111; split W10-12: 66 spots, -3.10 pp; W13-15: 88 spots, -4.25 pp |
| packet_baseline | receptions | 384 | 10,11,12,13,14,15 | 41.7 | 45.8 | -4.16 | [-8.60, +0.16] | [-9.60, +1.12] | FAIL | safer_below 137, upside_above 247; split W10-12: 137 spots, -6.49 pp; W13-15: 247 spots, -2.87 pp |
| packet_baseline | receiving_yards | 469 | 10,11,12,13,14,15 | 46.3 | 46.6 | -0.33 | [-3.63, +2.94] | [-4.27, +3.57] | FAIL | safer_below 127, upside_above 342; split W10-12: 173 spots, -4.93 pp; W13-15: 296 spots, +2.35 pp |
| packet_baseline | passing_yards_alt | 48 | 13,14,15 | 39.6 | 43.3 | -3.76 | [-14.57, +7.15] | [-16.43, +9.25] | FAIL | safer_below 10, upside_above 38; split W10-12: 0 spots; W13-15: 48 spots, -3.76 pp |
| packet_baseline | alt_totals | 0 | - | unknown | unknown | unknown | unknown | unknown | NOT EVALUATED | no archived full total/spread distribution for this model (packet stores only p10/p50/p90; gauges are player-level) |
| packet_baseline | alt_spreads | 0 | - | unknown | unknown | unknown | unknown | unknown | NOT EVALUATED | no archived full total/spread distribution for this model (packet stores only p10/p50/p90; gauges are player-level) |
| sim_v7_replay | combined_yards | 0 | - | unknown | unknown | unknown | unknown | unknown | NO ALT QUOTES ARCHIVED | no alternate combined-yards (rush+rec) ladder is archived; only the two-sided main rush_rec_yards line exists |
| sim_v7_replay | rushing_yards | 111 | 10,11,12,13,14,15 | 44.1 | 37.7 | +6.43 | [-1.58, +14.38] | [-2.87, +15.75] | FAIL | safer_below 0, upside_above 111; split W10-12: 53 spots, +13.61 pp; W13-15: 58 spots, -0.13 pp |
| sim_v7_replay | receptions | 188 | 10,11,12,13,14,15 | 36.2 | 33.4 | +2.74 | [-2.52, +8.27] | [-3.33, +9.22] | FAIL | safer_below 13, upside_above 175; split W10-12: 74 spots, +4.77 pp; W13-15: 114 spots, +1.42 pp |
| sim_v7_replay | receiving_yards | 244 | 10,11,12,13,14,15 | 45.1 | 41.1 | +4.03 | [-1.19, +9.16] | [-2.24, +10.16] | FAIL | safer_below 2, upside_above 242; split W10-12: 98 spots, +1.81 pp; W13-15: 146 spots, +5.52 pp |
| sim_v7_replay | passing_yards_alt | 56 | 13,14,15 | 37.5 | 35.5 | +2.00 | [-6.41, +10.56] | [-8.36, +12.02] | FAIL | safer_below 0, upside_above 56; split W10-12: 0 spots; W13-15: 56 spots, +2.00 pp |
| sim_v7_replay | alt_totals | 38 | 11,12,13,14,15 | 50.0 | 44.7 | +5.31 | [-7.62, +18.40] | [-10.40, +20.91] | FAIL | safer_below 0, upside_above 38; split W10-12: 16 spots, -7.25 pp; W13-15: 22 spots, +14.45 pp |
| sim_v7_replay | alt_spreads | 68 | 11,12,13,14,15 | 41.2 | 43.1 | -1.91 | [-12.31, +8.10] | [-13.90, +9.75] | FAIL | safer_below 0, upside_above 0; split W10-12: 25 spots, -10.84 pp; W13-15: 43 spots, +3.28 pp |
| gauge | combined_yards | 0 | - | unknown | unknown | unknown | unknown | unknown | NOT EVALUATED | gauges do not project this market; combined yards would also need paired trials |
| gauge | rushing_yards | 60 | 10,11,12,13,14,15 | 40.0 | 37.2 | +2.77 | [-7.46, +12.88] | [-9.36, +14.53] | FAIL | safer_below 1, upside_above 59; split W10-12: 29 spots, +6.18 pp; W13-15: 31 spots, -0.41 pp |
| gauge | receptions | 164 | 10,11,12,13,14,15 | 36.6 | 33.6 | +3.01 | [-2.72, +8.59] | [-3.67, +9.74] | FAIL | safer_below 11, upside_above 153; split W10-12: 57 spots, +6.28 pp; W13-15: 107 spots, +1.27 pp |
| gauge | receiving_yards | 235 | 10,11,12,13,14,15 | 44.3 | 41.2 | +3.05 | [-2.04, +7.97] | [-2.94, +8.96] | FAIL | safer_below 0, upside_above 235; split W10-12: 80 spots, +1.20 pp; W13-15: 155 spots, +4.00 pp |
| gauge | passing_yards_alt | 0 | - | unknown | unknown | unknown | unknown | unknown | NOT EVALUATED | gauges do not project this market |
| gauge | alt_totals | 0 | - | unknown | unknown | unknown | unknown | unknown | NOT EVALUATED | no archived full total/spread distribution for this model (packet stores only p10/p50/p90; gauges are player-level) |
| gauge | alt_spreads | 0 | - | unknown | unknown | unknown | unknown | unknown | NOT EVALUATED | no archived full total/spread distribution for this model (packet stores only p10/p50/p90; gauges are player-level) |

## Approved-book quote coverage (latest pre-kickoff direct_lines snapshot per game, from git history)

| Week | Games | Alt rec yds | Alt rush yds | Alt pass yds | Receptions ladder | Alt totals | Alt spreads | Rush+rec main |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 |
| 11 | 13 | 12 | 12 | 0 | 13 | 12 | 13 | 12 |
| 12 | 16 | 16 | 16 | 0 | 16 | 16 | 16 | 16 |
| 13 | 14 | 14 | 14 | 13 | 14 | 14 | 14 | 14 |
| 14 | 15 | 15 | 15 | 15 | 15 | 15 | 15 | 15 |
| 15 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 |

## 3-round self-critique

1. **Leakage.** Part 1 and Part 2 use only pre-kickoff information: all 88 graded W10-15 packets were generated before kickoff, the
   sim_v7 replay is walk-forward with inputs dated before each game, gauge features are strictly week < t (College DropOut's scramble check
   changed 0 of 139 feature columns), and every quote comes from the latest direct_lines snapshot with retrieved_utc before kickoff.
   Packet baselines are scored on the graded rows, and their logs contain only prior games. Caveat: W10-15 outcomes were already
   inspected by earlier audits in this wave, so this is a retrospective walk-forward test, not a blind prospective one.
2. **Approved books and vig.** Only FanDuel, DraftKings, Pinnacle and BetMGM rows are used; the best approved-book price per rung is taken.
   Break-even is computed from the posted American price and therefore includes the vig (player alt rungs are FanDuel over-only ladders,
   so there is no no-vig conversion). Sensitivity (not the gate): choosing the safer-below rung nearest p50 without requiring positive edge
   hits about 60-75% but loses to heavy juice (negative edge on every model/market), so the edge filter is not hiding a winning subset.
3. **Week splits / small samples.** No Part 2 market has a 90% or 95% CI above zero, so no passing result can be a small-sample illusion.
   The best point estimates are unstable across halves: sim_v7 rushing was +13.61 pp in W10-12 but -0.13 pp in W13-15, and sim_v7 alt
   totals were -7.25 pp in W10-12 but +14.45 pp in W13-15 (22 spots). Positive sim/gauge edges on receiving yards, receptions and rushing
   are not distinguishable from zero. About 14 correlated market/model cells were inspected, so an uncorrected positive CI would also
   need a multiple-testing check before any promotion.

## Verdict

No target market reaches PILOT or FULL LIVE on Part 2. sim_v7 passes Part 1 for combined yards and passing yards; the gauge passes Part 1
for receptions; the packet baseline fails Part 1 everywhere (intervals severely under-covered). Combined-yards alt lines cannot be graded
because no alternate rush+rec ladder is archived (only the two-sided main line). projection_ready stays false.

