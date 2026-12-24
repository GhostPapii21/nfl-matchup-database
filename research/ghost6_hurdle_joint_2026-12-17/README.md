# Ghost6 hurdle + joint RB challengers (research only)

`research_only=true`, `production_weight=0.0`, `projection_ready=false`. Not wired into
locks, board, or production weights. The frozen 31/60 champion
(`BASE + VOL + EFF + DIB`) is untouched.

## Modules

| File | Role |
|------|------|
| `engines/matchup12/hurdle_joint_challengers.py` | Model A (WR/TE hurdle exceedance) + Model C (joint RB rush+rec) |
| `engines/matchup12/hurdle_joint_eval.py` | Walk-forward eval vs frozen champion family (+ optional PAVA board compare) |
| `engines/matchup12/position_calibration_slate.py` | Research-only per-position PAVA + structural caps (board layer) |
| `engines/matchup12/tests/test_hurdle_joint_challengers.py` | Offline governance / joint / coverage tests |
| `engines/matchup12/tests/test_position_calibration_slate.py` | Walk-forward isolation, rank preservation, weekly caps |

## Model A — receiving yards / breakout exceedance

Two-stage hurdle: Negative-Binomial opportunity × explosive-conversion logit × per-catch
lognormal yardage. Breakout = `rec_yds > 110 OR ppr > 22`.

Charting / route / pressure features are never imputed as observed zeros. Missing rows keep
explicit missingness flags; columns below the 0.85 coverage gate contribute only a neutral
centered term.

## Model C — RB rushing + combined yards

Joint paired simulation with correlated (`z_rush`, `z_rec`, `z_script`) factors. Combined
yards only from the same draw (no independent marginal percentiles). Explosive-run prior
~4% (descriptive W1–11), not fitted on W9–14.

## Ranking

Top-10 by **raw** Model A / Model C breakout probability. The position-normalized merge was
removed after the split diagnosis showed it forced ~18 TE picks vs the champion’s 0 TE.

See `split_20of60_diagnosis.json`: within-WR and within-RB are near champion parity; the
broken merge was the miss.

## Retrospective diagnostic (2026 W9–14 — not promotion evidence)

```bash
python -m engines.matchup12.hurdle_joint_eval \
  --cache-dir runs/matchup12 \
  --out research/ghost6_hurdle_joint_2026-12-17 \
  --end 14 --n-sims 800
```

DIB caches absent here → walk-forward champion is `BASE+VOL+EFF` (29/60), not exact DIB
31/60 parity. Frozen scoreboard still records A_champion_31of60 = 31.

| Metric (mean weekly) | Champion (BASE+VOL+EFF) | Hurdle+Joint (raw probs) |
|----------------------|-------------------------|--------------------------|
| Precision@10         | 0.483 (29/60)           | 0.367 (22/60)            |
| Position mix (60)    | 29 WR / 31 RB / 0 TE    | 2 WR / 58 RB / 0 TE      |
| Brier                | 0.039                   | 0.043                    |
| Log loss             | 0.145                   | 0.169                    |
| ECE                  | 0.024                   | 0.023                    |
| MAE / RMSE           | 3.92 / 5.57 (PPR)       | 19.1 / 28.7 (yards*)     |

\*Challenger continuous error is on position-native yards, not PPR.

Within-position (from split diagnosis, unchanged): WR A 20/60 vs champ 21/60; RB C 22/60 vs
champ 24/60. Raw-prob board is RB-heavy because C’s absolute probs sit above A’s — a scale
issue for board construction, not a within-RB ranking failure.

Do **not** retune A/C priors on these W9–14 hits.

## Position-calibration board diagnostic (no A/C retune)

See `position_calibration/` for raw vs pure-NumPy pool PAVA (uncapped / structural caps).
Walk-forward `week < w` fits only; pools `WR_TE` + `RB`; W15–18 labels NaN; ranks preserved.

| Board | P@10 | Mix (WR/RB/TE) | Brier | Log loss | ECE |
|--|--|--|--|--|--|
| a_raw | 0.367 (22/60) | 2 / 58 / 0 | 0.0426 | 0.169 | 0.0226 |
| b_pava_uncapped | 0.433 (26/60) | 15 / 41 / 4 | 0.0427 | 0.166 | 0.0194 |
| c_pava_capped | 0.400 (24/60) | 21 / 35 / 4 | 0.0427 | 0.166 | 0.0194 |

## Prospective protocol (Weeks 15–18)

- 10 selections per week after games are final
- Features from weeks strictly earlier + pre-kick quotes only
- Same frozen A/C priors; raw-probability top-10 (no position-normalized merge)
- Promote only if prospective Precision@10 leads the frozen champion by more than binomial
  noise **and** supporting Brier/log-loss/ECE do not degrade

Status in `results.json`: `prospective_wk15_18.status = not_yet_scored`.
