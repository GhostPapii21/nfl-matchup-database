# Three concurrent advanced challenger architectures — 2026-12-16
Research only. No production model, engine, lock or ledger changes. The 2026 champion remains 31/60 (51.7%). Three fixed alternatives ran without optimizing to the results:

1. **Protected position-specific residual:** a per-position, ridge-penalized logistic offset on strictly earlier out-of-fold baseline scores, using prior target/carry misses, opportunity upside and per-opportunity efficiency residuals. No intercept, bounded logit adjustment ±0.35; no measured residual means unchanged baseline; PPR point mean unchanged.
2. **Conditional empirical analogs:** 60 nearest earlier same-position player-games, weighted by opportunity, efficiency, matchup and role; shrink empirical breakout outcomes and PPR means toward the earlier position prior. Observed player-game labels are joint outcomes, not independent event multiplications or a new production simulation.
3. **Regularized nonlinear interaction model:** shallow histogram gradient boosting (7 leaves, minimum 40 rows/leaf, L2=8, 100 iterations, no early stopping), common champion inputs plus supported prior role/efficiency context and residuals. Learns interactions without handcrafted positive matchup multipliers.

Same evaluation weeks 9–14 and top 10 per week, labels and candidate rows. Fit on earlier weeks only (starts W3, expands weekly). The reconstructed champion exactly reproduces all 60 selections from the frozen 1,826-row benchmark, not bit-identical probabilities. Three concurrent process workers; no feature/parameter adjustment following the evaluation. Week 9–14 is already examined development data, not a new holdout.

| Method | 2026 hits/60 | PPR RMSE | mean weekly Brier | 2025 hits/100 |
|---|---:|---:|---:|---:|
| Reference | 31 | 5.5721 | .03933 | 29 |
| Protected residual | 28 | 5.5721 | .03961 | 30 |
| Empirical analog | 28 | 5.8316 | .04199 | 31 |
| Nonlinear trees | 20 | 5.6026 | .04154 | 33 |

2025 is a separate common-feature diagnostic (different season and no exact DIB feature support), not a direct replication of the 2026 defensive-injury champion. No candidate beats the 2026 benchmark or its probability score. The residual reranker loses three hits from six replaced calls, gaining zero; analog loses nine hits and adds six from 27 changes; trees lose 15 and add four from 30 changes. Analog has 20 RB hits vs champion 18, but uses 48 RB calls vs 32, and WR hits fall from 13 to eight. More RB hits do not establish a more accurate RB model. The protected residual has the lowest displacement and least 2026 error degradation of the challengers. Retain as a research reference only. No ensemble of the outcomes or post-hoc retuning.

## Required next evidence
The existing benchmark is retrospective (same-game snap candidate filter, actual passer identity and historical context inputs), and the new alternatives do not repair that inherited limitation. Additional independent measurements, not a fourth variation of the same proxy columns, are needed: pre-kickoff identity/role availability, QB pressure-to-target attribution and drive survival, route/alignment vs defense-specific zone/conversion, target depth and catch/YAC conditional on route. RB carry/target allocation by score state and pass protection/route role. Build event-linked earlier-game features with missing inputs kept distinct from zero, opportunity and efficiency separated, source timestamps and availability at the historical forecast lock. Validate once on forward games, not by tuning Weeks 9–14; 40/60 is a research target, not a promised hit rate. No durable memory write, production integration, or readiness change.

Reproduce with the pinned cache sources in results.json and scikit-learn 1.8.0:
```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m engines.matchup12.advanced_breakout_challengers --cache-dir CACHE --out NEW_DIR
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m unittest discover -s engines/matchup12/tests -p 'test*.py' -v
```
26 focused tests passed (8 new + 18 previous), not a full-repo suite. Results include all weekly metrics and source hashes; picks.csv contains all 640 method/season selection records.
