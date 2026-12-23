# Opportunity + efficiency models and the ablation gate (2026-12-16)

Code `engines/matchup12/volume_efficiency.py` (`python -m engines.matchup12.volume_efficiency`, ~3 min).
Numbers: `walkforward.json` here. Same chronological splits for every step: fit on weeks < w, score week w.

## Ablation (plain walk-forward, top 10 per week)

| step | 2026 wk9-14 hits | vs usage (95% CI) | RMSE | q90 | 2025 wk9-18 hits | vs usage (CI) | RMSE | q90 |
|---|---|---|---|---|---|---|---|---|
| a usage only | 23/60 (38%) | - | 5.630 | 1.153 | 28/100 | - | 5.661 | 1.170 |
| b + volume | **29/60 (48%)** | **+6 (+2 to +10)** | 5.569 | 1.129 | 30/100 | +2 (-2 to +6) | 5.616 | 1.143 |
| c + efficiency | 26/60 (43%) | +3 (-2 to +7) | 5.626 | 1.151 | 31/100 | +3 (0 to +8) | 5.660 | 1.171 |
| d combined | 29/60 (48%) | +6 (+2 to +10) | 5.571 | 1.127 | 28/100 | 0 (-4 to +4) | 5.618 | 1.142 |

Gate (more hits and RMSE not worse): b and c pass in both seasons; d passes 2026 only.

Inside volume, the betting line does most of the work: implied team total + pregame win probability alone gave
27/60 and 31/100. Expected targets / carries and inherited share add the RMSE and q90 gains.

## Deployed in the drift-capped loop (5% weekly cap, rollback vs frozen usage-only baseline)

| champion features | 2026 wk9-14 | 2025 wk9-18 |
|---|---|---|
| usage-only baseline | 22/60 | 32/100 |
| previous (zone + role) | 22/60 | 33/100 |
| volume | 27/60 | 31/100 |
| **volume + efficiency (now deployed)** | **29/60 (48.3%), RMSE 5.594 vs 5.651** | 31/100, RMSE 5.646 vs 5.676 |

Milestones: 29/60 = 48.3% clears the 45% first milestone on 2026, but 2025 does not confirm it (31%). 60 calls is a
small sample (a 95% interval on 48% is about 35-61%). 62% has not been reached by anything tested.

## Volume error vs efficiency error (every week 5-end, fit on earlier weeks)

| | 2025 | 2026 |
|---|---|---|
| opportunities MAE, model vs last-7 average | 2.18 vs 2.21 | 2.23 vs 2.26 |
| PPR per opportunity MAE, model vs raw rolling | 0.592 vs 0.602 | 0.609 vs 0.623 |
| PPR MAE, model vs last-7 average | 4.00 vs 4.00 | 4.10 vs 4.03 |

Both parts beat the naive rolling numbers by a little. The ranking gain comes from separating game script (team
total) from role, not from a big drop in average error.

## Dampeners

Any single play's yards capped at 25, touchdowns replaced by the league TD rate for that field position, plays at
win probability under 5% or over 95% weighted 0.3. Tipped passes and busted coverages are not charted in any free
source, so they cannot be removed directly; the 25-yard cap catches most of their effect on yards.

## Not used, and why

Coverage shell and man/zone splits: 2026 has no per-play coverage, and Sharp's free tables have no weekly history,
so they would leak later weeks into a backtest. Personnel: Sharp season rates only, same problem. Both stay as
context in the reports until weekly snapshots build up (`engines/matchup12/sharp_snapshot.py` now saves them).
