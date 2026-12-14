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

Week 14 grades use the latest blueprint thesis whose `created_at` is before kickoff, joined to a `STATUS_FINAL` ESPN box. 16 of the 17 queued names matched one player on the thesis team. Josh Downs did not: the final line is on Kansas City, and the Indianapolis thesis row was not given that line. Every matched name is `insufficient_evidence`. Injury clearance was not refreshed and the thesis has no measured mechanism or opportunity gate. The class was not retuned on these games. A hit is not sound reasoning, and a miss is not proof a mechanism failed. Counts are in `reports/week14_grades.json`.

One challenger, packet p50 against the stored point, was scored once. Holdout week 13. Train rows 280. Holdout rows 34. Holdout point MAE 16.5706. Holdout p50 MAE 16.9559. Holdout line MAE 15.8235. Recommendation: reject. It does not beat the frozen baseline. It was not scored again. The other nine hypotheses were not executed.

Reliability uses the same pregame forecast rows. A player, team, and market with two or three games is pooled toward that market's mean absolute error with k=8. 147 profiles. 144 one-game rows stay unprofiled. Blacklist is false. Offense snap share, target share, and carry share were measured from the snap file and official books through week 13, not from week 14. 147 profiles have a snap coefficient of variation, 127 a target-share coefficient, 78 a carry-share coefficient. On receiving yards, the high snap-variation half has pooled MAE 23.122 and the low half 22.545. The high target-share-variation half has pooled MAE 22.334 and the low half 23.262. Those gaps do not change a class. Receiving-yard error was 25.523 on 26 games with a different earlier passer and 23.196 on 138 games with the usual passer. Route participation, pressure, coverage, game script, injury return, explosive rate, third down, and fourth quarter were not measured. The rows are in `reports/reliability.json`.

Recall ran in memory through `engines.learning_memory.recall` for the 16 graded players. Applied lessons: 0. `ledger.json` was not rewritten. No lesson id was issued. Pittsburgh at Jacksonville, thesis `2026-12-14T15:08:23+00:00` before the `2026-12-15T01:15:00+00:00` kickoff, classified 17 players as insufficient evidence. The slip is no action. Board prices were not treated as current, and no expected value was computed.

## What was not completed

- Strong-read classes were not separated on Week 14. The missing gates are real, so every matched player stays insufficient evidence. No confidence percent was emitted.
- Nine challenger hypotheses still lack the feature series they need. Nothing was promoted from Week 14 or from the week 13 holdout.
- Quarterback and back adapters return `incomplete` when a required input is missing. They were not filled from season averages. Week 14 uses the published thesis means. It does not recompute the simulation.
- Route, pressure, coverage, script, injury-return, explosive, third-down, and fourth-quarter variability remain unmeasured. No blacklist was created to stand in for them.
- `append_lesson` was not called. Future recall is not stored in `ledger.json`.
- The Codex scheduler was not replaced. This pass does not place a bet.
- Production readiness is false.

The ledger replay counts are in `reports/historical_replay.json`.

## Run

```bash
cd research/ghost6_predictive_intelligence
python3 -m unittest test_decision.py test_adapters.py test_week14.py
python3 replay.py
python3 advance.py
```