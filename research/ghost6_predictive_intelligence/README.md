# Ghost6 predictive intelligence

Isolated decision layer for strong reads, mechanism projections, script checks, beneficiary allocation, challenger protocol, simulation checks, prices, slips, joint probability, and postgame grades.

It consumes existing engine outputs. It does not rebuild Monte Carlo, spatial, DOOE, the possession sim, learning memory, or `slips/joint.py`.

## Rules that are enforced

- A mean above the sportsbook number is not a strong read.
- No confidence percentage is emitted.
- Bias is a recalibration, not a second simulation.
- Missing prices are not invented. Stale and mismatched quotes are rejected.
- A requested 4- or 5-leg slip is a cap. If two candidates qualify, two are returned.
- Joint probability comes from paired trials. Marginal probabilities are not multiplied.
- Rushing plus receiving uses paired trial sums, not added percentiles.
- Scenario weights must be historical. Missing rates are refused.
- Unmeasured beneficiaries are withheld instead of being dumped on the star.
- A challenger cannot be tuned twice on the same holdout.
- Completing 100,000 trials does not certify predictive accuracy.
- A winning leg whose stated assumption failed is favorable variance, not confirmation.
- The generator can recommend no action. It does not place a bet.
- Banned wording: guaranteed, risk-free, certain winner.

`shared_yard_factor` copies the published replacement rule in `engines/sim_v7/shared_intelligence.py` (cap 0.08, one application per player and feature). It is a contract check, not a second production tilt.

## What this pass ran

Repository access was verified as GhostPapii21. The branch is `research/ghost6-predictive-intelligence`.

`replay.py` reads `grading/results/*.jsonl` and `snapshots/*/*/LOCK.json` plus `SCORE.json`. It does not read the Desk fixtures.

Scored player rows are pregame packet baselines with a numeric point, a numeric actual, a timestamp strictly before kickoff, a supported market, and a player match that is not an explicit multi-roster collision. The same game, player, market, engine, timestamp, and point is scored once. Book repeats of that point are withheld.

From the committed ledger at this branch:

| Market | n | MAE | Signed bias (point minus actual) |
|---|---:|---:|---:|
| Passing yards | 35 | 64.8086 | +2.3457 |
| Rushing yards | 120 | 31.5367 | -1.9483 |
| Receiving yards | 285 | 24.0463 | +3.3305 |
| Receptions | 285 | 1.7305 | +0.3516 |

Engines on those rows: `baseline_weighted_mean` (277) and `player_projection_packet_baseline` (448). Neither is Monte Carlo, spatial, or DOOE. CRPS is null because those files do not contain trial samples. Player probabilities are the string `unknown`, so Brier and log loss were not computed. No price was invented. Market-relative prop performance is null.

20 grading files were read. 2,202 rows were rejected. 1,340 duplicate point rows were withheld. 725 rows were scored. Post-kickoff rejections: 0. Rejection reasons overlap: missing point 1,569, market outside the decision contract 601, actual missing 302, ambiguous player 213, forecast timestamp missing 120.

43 possession-sim locks, each with `projection_ready: false` and 100,000 accepted trials, were scored separately. Team total MAE 13.3229 (n=43). Team margin MAE 9.2518 (n=43). Home-win Brier 0.2116 (n=43). Trial count is not predictive validity.

## What was not completed

- No `grading/results/2026_14*` file exists. All 17 Week 14 names stay ungraded. Some names appear in earlier weeks. Those appearances are not Week 14 grades and were not turned into mechanism judgments. Nico Collins and Bijan Robinson have no exact player-field hit in the ledger.
- `classify()` was not run on the ledger. The rows do not carry mechanism, memory-recall, or distinct-simulation gates. No strong-read class was assigned and no confidence percent was emitted.
- The ten challenger hypotheses are registered as `not_executed`. No holdout was scored, so none can be reused later as if it had been.
- Quarterback and back adapters return `incomplete` when a required input is missing. They were not filled from season averages, and they were not run on a live engine packet.
- Reliability profiles were not fit. One bad game does not create a blacklist.
- `append_lesson` was not called. Submitted lessons: 0. Lesson ids: none.
- No upcoming-game decision was executed. The Codex scheduler was not replaced.
- Production readiness is false.

The full counts are in `reports/historical_replay.json`.

## Run

```bash
cd research/ghost6_predictive_intelligence
python3 -m unittest test_decision.py test_adapters.py
python3 replay.py
```
