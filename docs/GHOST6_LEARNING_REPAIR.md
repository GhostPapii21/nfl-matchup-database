# GHOST6 learning repair

State on December 23, 2026. Numbers come from `data/learning-state` and can be reproduced with the commands shown.

## What was repaired

| Part | Before | Now |
|---|---|---|
| Monday, NE at KC | Reported as having no original projections | Recovered from the packet pushed 2026-12-22 00:53 UTC, 22 minutes before kickoff. 271 of 297 rows had a result to grade |
| Original forecasts | One mixed count | 224 finished games: 88 with a proven original, 136 without. 39 games newly graded |
| Completion | One "complete" flag | Thirteen gates per game: `python -m postgame_review.learning_gates` |
| Effect of learning | Not measured | `python -m postgame_review.learning_effectiveness` |
| Application | Text only | `python -m postgame_review.lesson_application --season 2026 --week 16` |

## What it shows

- **No game is fully learned.** 0 of 224 pass all thirteen gates. Film is the common gap: 44 blocked, 179 waiting, 1 partial.
- **Lessons do not measurably help yet.** Brier change −0.0020, 95% interval −0.0046 to +0.0006. One lesson ever moved a graded forecast.
- **No lesson changes a Week 16 simulation.** 107 lessons are stored: 40 marked active, of which pull request 378 disabled 35, and 67 quarantined. None has the approval and activation record a protected forecast requires, so all are held.
- **Original forecast accuracy** (average miss): receiving yards 24.2, rushing yards 26.1, passing yards 65.2, receptions 1.66. Home margins run 2.8 points too high.

## Why lessons were not switched on

Writing the missing approval record would make every number look "learned". The evidence does not support that: no clear effect, an activation check that compares with a flat 50%, and a unit problem in the one signal the simulator reads. The tests that would settle it are H2, H3 and H4 in [HYPOTHESES.md](../HYPOTHESES.md).

## Topics with no lessons

Game script, coaching, quarterback decisions, opportunity redistribution, personnel changes, breakouts, successful projections, simulation calibration, slip construction. Running backs, receivers, tight ends, defensive weak spots, coverage direction, sacks, touchdown rate and failed projections have some.

## Still open

1. Film keys (owner). 2. H1 to H5. 3. Lessons for the nine topics above. 4. Originals for the 136 games cannot be recovered; every new packet is now proven by its push time.
