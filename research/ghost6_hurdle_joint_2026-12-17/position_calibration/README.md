# Position-calibration board comparison (research only)

Board-construction layer on top of fixed Model A / Model C probabilities.
Does **not** modify A/C equations, the frozen 31/60 champion, or permanent ledgers.

Governance: `research_only=true`, `production_weight=0.0`, `projection_ready=false`.

## Protocol

- Pure-NumPy PAVA (`IsotonicPositionCalibrator`) fit per calibration pool on `week < w`.
- Pools: `WR_TE` (Model A) and `RB` (Model C).
- Prospective Weeks 15–18 labels forced to NaN before any fit.
- No parameter / threshold tuning on Weeks 9–14 (diagnostic only).
- Within-pool rank order preserved (weakly monotone map; raw tie-break).

## Boards

| Key | Description |
|--|--|
| `a_raw` | Uncalibrated raw P(breakout) top-10 |
| `b_pava_uncapped` | Pool PAVA, caps `{RB:10, WR:10, TE:10}` |
| `c_pava_capped` | Pool PAVA, structural caps `{RB:6, WR:6, TE:3}` |

## Comparison (2026 W9–14, n_sims=800)

| Board | P@10 | Mix (WR/RB/TE) | Brier | Log loss | ECE |
|--|--|--|--|--|--|
| a_raw | 0.367 (22/60) | 2 / 58 / 0 | 0.0426 | 0.169 | 0.0226 |
| b_pava_uncapped | 0.433 (26/60) | 15 / 41 / 4 | 0.0427 | 0.166 | 0.0194 |
| c_pava_capped | 0.400 (24/60) | 21 / 35 / 4 | 0.0427 | 0.166 | 0.0194 |

Within-pool ranks preserved: **true** for all weeks.

## Receipts

- `position_calibration_comparison.csv` — summary table
- `position_calibration_boards.json` — weekly detail + fit counts
- `pytest_receipt.txt` — unit tests (walk-forward isolation, rank preservation, caps)

## Run

```bash
PYTHONPATH=. python -m engines.matchup12.hurdle_joint_eval \
  --cache-dir runs/matchup12 \
  --out research/ghost6_hurdle_joint_2026-12-17/position_calibration \
  --end 14 --n-sims 800 --calibration-only
```
