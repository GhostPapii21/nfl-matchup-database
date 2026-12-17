# Ghost6 hurdle + joint RB challengers (research only)

`research_only=true`, `production_weight=0.0`, `projection_ready=false`. Not wired into
locks, board, or production weights. The frozen 31/60 champion
(`BASE + VOL + EFF + DIB`) is untouched.

## Modules

| File | Role |
|------|------|
| `engines/matchup12/hurdle_joint_challengers.py` | Model A (WR/TE hurdle exceedance) + Model C (joint RB rush+rec) |
| `engines/matchup12/hurdle_joint_eval.py` | Walk-forward eval vs frozen champion family |
| `engines/matchup12/tests/test_hurdle_joint_challengers.py` | Offline governance / joint / coverage tests |

## Model A — receiving yards / breakout exceedance

Two-stage hurdle: Negative-Binomial opportunity (targets → receptions) × explosive-conversion
logit (20+ catch path) × per-catch lognormal yardage tails. Outputs calibrated-style
`P(rec_yds > T)` ladders and `P(breakout)` with `breakout = rec_yds > 110 OR ppr > 22`.

Charting / route / pressure features are never imputed as observed zeros. Missing rows keep
explicit missingness flags; columns below the 0.85 coverage gate contribute only a neutral
centered term.

## Model C — RB rushing + combined yards

Joint paired simulation with a 3-factor correlation (`z_rush`, `z_rec`, `z_script`) so
checkdown / game-script dependence is in the draws. Outputs:

- `P(rush_yds > T_rush)`, `P(rec_yds > T_rec)`
- `P(combined_yds > 130 AND td >= 1)` and `P(ppr > 22)`
- Combined yards always equal rush + rec on the **same** draw (no independent marginal
  percentiles).

Explosive-run prior is ~4% (descriptive W1–11 rate from the Dec-17 review), not fitted on
W9–14.

## Ranking merge

Because A and C sit on different absolute probability scales with fixed priors, the eval
top-10 uses **within-position percentile ranks** before merging. That equalizes scales
without fitting any parameter to W9–14 outcomes.

## Retrospective diagnostic (2026 W9–14, not promotion evidence)

Re-run:

```bash
python -m engines.matchup12.hurdle_joint_eval \
  --cache-dir runs/matchup12 \
  --out research/ghost6_hurdle_joint_2026-12-17 \
  --end 14 --n-sims 800
```

This environment lacked DIB injury caches, so the walk-forward champion here is
`BASE+VOL+EFF` (29/60), not the exact DIB 31/60 parity run. Frozen scoreboard reference
still records A_champion_31of60 = 31 on W9–14.

| Metric (mean weekly) | Champion (BASE+VOL+EFF) | Hurdle+Joint challenger |
|----------------------|-------------------------|-------------------------|
| Precision@10         | 0.483 (29/60)           | 0.333 (20/60)           |
| Brier                | 0.039                   | 0.043                   |
| Log loss             | 0.145                   | 0.169                   |
| ECE                  | 0.024                   | 0.023                   |
| MAE / RMSE           | 3.92 / 5.57 (PPR)       | 19.1 / 28.7 (yards*)    |

\*Challenger continuous error is on position-native yards (rec or rush+rec), not PPR — not
directly comparable to champion PPR RMSE.

Do **not** retune A/C priors on these W9–14 hits.

## Prospective protocol (Weeks 15–18)

- 10 selections per week after games are final
- Features from weeks strictly earlier + pre-kick quotes only
- Same frozen A/C priors and within-position merge rule
- Promote only if prospective Precision@10 leads the frozen champion by more than binomial
  noise **and** supporting Brier/log-loss/ECE do not degrade

Status in `results.json`: `prospective_wk15_18.status = not_yet_scored`.
