# Breakout challengers: Model A (WR/TE hurdle) and Model C (joint RB), Dec 17, 2026

Research only. `research_only` true, `production_weight` 0.0, `projection_ready` false (the governance class refuses
anything else). Not wired into the board, the brief, any lock or any betting rule. Source: pasted by the user.

- `challenger_models.py`: the pasted code. **One change:** numeric inputs are read through `_num`. Before, a missing
  column such as `exp_team_dropbacks` raised `AttributeError: 'float' object has no attribute 'fillna'`.
- `test_challenger_models.py`: 7 offline tests (governance, valid outputs, determinism, missing columns, the feature
  gate, correlation matrix). All pass: `python3 -m pytest -q -p no:cacheprovider research/breakout_challengers_2026-12-17`.
- Speed: Model A 300 rows x 10,000 sims in 0.9 s; Model C 300 rows x 5,000 sims in 0.7 s.

## Not validated. Do not use for picks yet

**Model C overshoots.** Its constants are hand-set, not fitted. On default inputs and a typical carry load:

| | Model C | 2026 Weeks 1-11, RBs with 8+ carries |
|---|---|---|
| Yards per carry | about 5.9 (11% explosive runs averaging 21 yds + 3.96 base) | 4.16 (explosive runs of 15+ are 4%, base 3.4) |
| Combined rushing + receiving yards | about 107 | 80 (392 games, 14.9 carries each) |
| Breakout rate | about 30% | 18.1% |

Model A has no comparable check yet: its yardage per catch and explosive-catch rate have not been compared with 2026 data.

## Other things to know
- `FeatureCoverageAuditor.audit` is never called, so the 0.85 `min_feature_coverage` is not enforced. A missing input
  is treated as 0.0, which is neutral only if the feature is centred; raw rates like `opp_20plus_rec_rate_allowed`
  are not.
- `audit` counts a non-numeric string as present; the gate treats it as missing.
- Model A's yardage multiplier is drawn once per simulated game, not per catch, so yardage spread is understated.
- One random generator runs across chunks, so results depend on row order and chunk size.
- Next step if wanted: fit the yardage, explosive-rate and TD constants on 2022-2025, score on 2026 forward, and compare
  with the 80-yard star model (`dashboard/watch_model.json`) before anything is promoted.
