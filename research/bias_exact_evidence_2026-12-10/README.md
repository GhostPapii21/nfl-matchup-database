# Exact SIM V7 Bias input inventory

**Result: blocked, no fit executed.** The Dec 10 code is `sim_v7.3.1-rush-fill-reserve`. The bundled `calibration_v7.json` is for `sim_v7.0.0`; its runtime receipt refuses calibrated status for engine, feature signature, price provenance and exact chronological holdout mismatches. Leave it labeled legacy experimental sensitivity. Bias derives from MC and is not an independent method.

The audit counts genuinely observed, two-sided pregame rows with verified raw payload hashes, event/team/quote matches, and separate market and book freshness clocks. Capture must predate both quoted scheduled start and the tracked NFL gamebook's actual local start. It reports the audited prices, old q101 summaries and zero exact current joined rows separately. An odds row does not prove stable GSIS mapping, a settled outcome, or a matching forecast. Book observations are not independent games or players.

| Existing chronological fold | Audited paired-price observations | Legacy q101 MC rows | Exact current-engine matched rows |
|---|---:|---:|---:|
| Train: 2025 Weeks 5–18 | 0 | 10,263 | 0 |
| Validation: 2026 Weeks 3–7 | 5,531 | 4,308 | 0 |
| Test: 2026 Weeks 8–11 | 1,368 | 4,053 | 0 |

The passing-yard anchor has 160 verified raw two-sided lines in 27 validation games and 76 in 14 test games. The test therefore has at most 28 distinct starting-QB/game anchors before pairing, not 76 independent cases. The audited canonical training census has no rows. Separately, 270 raw 2025 payloads contain FanDuel receiving, receptions, rushing, and touchdown offers but no passing-yard anchor; these discovery-only rows were not admitted. The overlapping Ghost6 canonical source contains 104,742 rows, all 2026, and is not added to BLITZ counts.

All 49 tracked `.sim_v7.json` files were enumerated; 28 carry the current semantic engine label, all Weeks 12–14 outside the study folds. They are summaries, not jointly recoverable trial rows. The old q101 archive has neither passing-yard anchors nor a joint draw ledger. The 16-game frozen moneyline pilot was NFL-43 possession, not SIM V7. The earlier NO–CIN prospective receipt is another engine/version and one game, not a final calibration test. Weeks 13–16 remain excluded.

## Reproduce

Run in a full checkout (or sparse-checkout the mentioned quote archives, tracked gamebook headers/provenance, walk-forward grid, all `*.sim_v7.json` receipts, and `engines/sim_v7`):

```sh
PYTHONPATH=. python research/bias_exact_evidence_2026-12-10/audit.py > /path/to/new-audit.json
PYTHONPATH=. python -m pytest -q research/bias_exact_evidence_2026-12-10/test_audit.py engines/sim_v7/tests/test_calibration_gate_integrity.py
```

Next eligible experiment: choose fit/validation/test windows before observing evaluation outcomes. Persist original full-pipeline MC joint rows, engine/source hashes, verified pregame book observations and stable IDs, gamebook settlement, personnel fingerprints, and row keys at each cutoff. Compare unchanged raw MC to the *actual sequential two-QB whole-row reweighting* with paired Brier on genuine lines, CRPS, and game-cluster uncertainty and side/count conservation. The existing fitter's marginal q101 remapping and historical-median `proxy_line` scoring do not test that mechanism. Do not reuse sealed prospective weeks as fit input, stamp a legacy/neutral map as validated, or adjust release flags on an inventory.


The real CLI MIN–NE research smoke ran at 100 accepted trials in each method/scenario cell (three primary plus residual). Exit 0 is not strict acceptance: Bias stayed ineligible and legacy experimental, and this audited base explicitly refused GR team-score records. See `CLI_SMOKE.json`. The targeted suite returned **9 passed**.
