# Position-calibration board comparison (research only)

Board-construction layer on top of fixed Model A / Model C probabilities.
Does **not** modify A/C equations, the frozen 31/60 champion, or permanent ledgers.

Governance: `research_only=true`, `production_weight=0.0`, `projection_ready=false`.

## Protocol

- Fit per-position PAVA (isotonic) on scored rows with `week < w` only.
- Prospective Weeks 15–18 labels forced to NaN before any fit.
- No parameter / threshold tuning on Weeks 9–14 (diagnostic only).
- Within-position rank order preserved (weakly monotone map; raw tie-break).

## Boards

| Key | Description |
|--|--|
| `a_raw` | Uncalibrated raw P(breakout) top-10 |
| `b_pava_uncapped` | Per-position PAVA, caps `{RB:10, WR:10, TE:10}` |
| `c_pava_capped` | Per-position PAVA, structural caps `{RB:6, WR:6, TE:3}` |

## Comparison (2026 W9–14, n_sims=800)

| Board | P@10 | Mix (WR/RB/TE) | Brier | Log loss | ECE |
|--|--|--|--|--|--|
| a_raw | 0.367 (22/60) | 2 / 58 / 0 | 0.0426 | 0.169 | 0.0226 |
| b_pava_uncapped | 0.467 (28/60) | 16 / 44 / 0 | 0.0422 | 0.170 | 0.0210 |
| c_pava_capped | 0.417 (25/60) | 24 / 36 / 0 | 0.0422 | 0.170 | 0.0210 |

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
