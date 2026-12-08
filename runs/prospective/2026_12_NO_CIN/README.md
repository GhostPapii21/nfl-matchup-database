# Immutable NO–CIN prospective probability checkpoint

This checkpoint was sealed **2026-11-29T00:54:26Z**, before verified
2026-11-29T18:00:00Z kickoff. It contains 2,130 fixed-threshold player
probabilities (710 per MC, Bias and GR method) from a full 100,000-trial-cell
SIM V7.3 run. Forecast data, event definitions, model version and lock
timestamps were recorded **without looking at any outcomes**.

- Simulation source revision: `c32cce107ea8f58fe811d6d502b1d14521079df6`
- Game: `2026_12_NO_CIN`
- Model: `sim_v7.3.0-opportunity-last5` (research-only, UNCALIBRATED)
- Full uncompressed lock SHA-256:
  `2bc04398e5ff748910e48c8234d7b541e9f0d7732b8579b18c1754f97c6ce367`
- Compressed lock SHA-256:
  `b741c1ea4eb82dba2b444a16d3c00769eb3888665bf254f81f063aa002155f2e`
- Freeze is committed across `frozen/part_00.b64` to
  `frozen/part_15.b64`. These are 16 independent base64-encoded chunks
  of the same gzip archive. Concatenate **decoded bytes in numeric order**.
- `bash tools/restore_no_cin_frozen_probabilities.sh` reconstructs the
  archive and verifies both cryptographic checksums. Do not edit it to
  "correct" projections after the fact.

## Independence and scoring rule

After the final game, obtain the official NFL Gamebook or independently
retrieved nflverse play-by-play, verify player GSIS IDs and actual
stat definitions, and record source and retrieval timestamps. Do not
use injury/market feeds pulled after the freeze as pregame inputs.
Do not infer a missing or inactive player's graded stat as zero.
Use `python -m engines.sim_v7.prospective score --lock <locked-json>
--outcomes <official-outcome-json> --out <immutable-game-score.json>`.

Then use `python -m engines.sim_v7.prospective_reliability
--scores <frozen-scored-game-files...> --out <scorecard>`.
This computes Brier scores, logarithmic loss, ECE bins and game-clustered
uncertainty. Thresholds for a single player and three method outputs are
correlated; **2130 forecasts are not 2130 independent game outcomes**.
One-game scoring cannot establish calibrated probabilities. A provisional
reliability audit should use at least 30 untouched games and >=100 scored
events in each specific market/threshold/method; larger cohorts and
independent external baseline comparisons are still required.

## What cannot be called calibrated

The legacy `calibration_v7.json` belongs to `sim_v7.0.0`, not V7.3.
It also used proxy betting lines. Historical seasons 2024–26 supply
independent raw game outcomes, but do **not** by themselves prove historical
V7.3 forecasts were actually generated before those games. Backtest
reconstructions using old outcomes to choose features or tune parameters
cannot be scored as an untouched prospective test.

The bias method still carries a legacy sensitivity prior; it remains
experimental. The `calibration_eligibility` gate must stay false until
an exact-engine, chronological, leakage-safe holdout with verified lines
and the specified minimum sample has actually passed.

No existing `projection_ready` promotion is authorized.
