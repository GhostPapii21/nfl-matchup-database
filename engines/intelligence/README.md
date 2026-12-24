# Mandatory game intelligence chain

Research only. `projection_ready` stays false and nothing here places a bet.

```bash
python -m tools.ghost6_game_bundle --game-id 2026_16_HOU_PHI --stage pregame --full-intelligence --validate   # run everything
python -m engines.intelligence.pipeline audit --run <run folder> --deep     # check it, by running the stages again
python -m engines.intelligence.learn grade --run <run folder> --write       # after the game
python -m engines.intelligence.backtest run                                 # which parts may change a number (about 3 minutes)
```

The first line is the only way to make a run. A missing, reordered or changed stage stops it.

## Order

| Step | Stage | Kind |
|---|---|---|
| 1 | `historical_recall` | Lessons for this game, with status. Only an enabled, validated lesson in the ledger could change a number; none does today |
| 2 | `team_personnel` | Roster, quarterbacks, injuries, evidence age |
| 3 | `environment` | Weather and roof |
| 4 | `positional_defense` | What each defense allows by position |
| 5 | `tactical_v5` | Reads the approved Tactical V5 board. Never changes it |
| 6 | `rushing_v4` | Reads the approved Rushing V4 board. Never changes it |
| 7 | `situational_football` | Red zone, third down, pace |
| 8 | `breakout_environment` | Ideas for big games, before any simulation |
| 9 | `game_script` | How the score could go, and volume in each case |
| 10 | `coaching_decisions` | What each staff did by score and down |
| 11 | `opportunity` | Team volume, then player targets and carries that add up to it |
| 12 | `game_randomness_intelligence` | How often games like this surprise |
| 13 | `production_requirements` | Volume and efficiency each line needs |
| 14 | `historical_counterevidence` | The case against each line |
| 15 | `independent_analyst_projections` | The forecast, saved before any simulation starts |
| 16 | `three_independent_simulations` | `mc`, `gr`, `sp`, 100,000 games each |
| 17 | `projection_reconciliation` | Four forecasts side by side, and the certification gate |
| 18 | `scenario_resilience` | Each pick in other game scripts, with less work and less efficiency |
| 19 | `probability_and_pricing` | Estimate against real saved prices |
| 20 | `portfolio_exposure` | What picks have in common |
| 21 | `weighted_decision` | Fifteen readings, equal weights, research baseline |
| 22 | `slip_eligibility` | ELIGIBLE, REVIEW_REQUIRED, REJECTED or BLOCKED, with reasons |
| 23 | `slip_generator` | Eligible picks only. It may return none |

## Two gates

- **To run:** every stage before it must exist, in order, for the same game, run and time, with matching hashes and no source newer than the cutoff.
- **To certify:** as above, and no stage may have missing evidence. Certified also needs three finished simulations and calibrated probabilities. **No forecast has calibrated probabilities today, so nothing can be certified and no pick can be eligible.** To open this gate, a calibration for the current engine must beat the market price on unseen games.

A finished stage lists what it could not find. Research goes on; certification does not.

## What may change a number

`research/intelligence_pipeline/validation.json` holds a verdict for each part. Only `VALIDATED` parts are used, and only while the hash of `history.py` and `model.py` matches the tested code, and only if that exact combination was scored as its own forecast. Today that is **opportunity**. Script, coaching, personnel changes, matchup and weather are shown but change nothing. Numbers: [BACKTEST.md](../../research/intelligence_pipeline/BACKTEST.md).

## Who beat their line, and why

`line_results.py` keeps one row for every saved player line: the line, the result, what was known before kickoff (`pre_` columns) and what happened (`got_` columns). The daily job saves the coming lines, grades finished games and checks every pattern again. A pattern is learned on 2024 and 2025 and must repeat in 2026 to be called `HELD`. It changes no forecast. A game is graded once its play data is pinned in `engines/current_inputs.json`.

Read [REPORT.md](../../research/learning_state/line_results/REPORT.md). All rows: `results.csv.gz` in the same folder.

Limits: no saved lines for 2026 weeks 1 and 2, few for week 10, no snap counts for 2024 (a 2024 player who never touched the ball is left out, which lifts that season's rate a little), no wind for 2026.

## The learned forecast and the daily loop

`learner.py` forecasts each player from what was known before kickoff. `brain.py` runs the day: grade frozen projections, score past weeks, find where it leans wrong, test the next idea in `ideas.json`, project the coming games. An idea becomes the champion only if it has clearly less error in 2025 and again in 2026. It is separate from the 23-step run above and changes none of its numbers.

    python -m engines.intelligence.brain run --write

Read [REPORT.md](../../research/learning_state/brain/REPORT.md). What a session does each day: [DAILY.md](DAILY.md).

## Files in a run

| Path | Content |
|---|---|
| `intelligence/stages/NN_<stage>.json` | One stage: `data`, `missing_evidence`, `critical_blockers`, `unavailable_disclosed` |
| `intelligence/receipts.json` | One receipt per stage: input, output and file hashes, source times, the hash of every earlier receipt, versions |
| `intelligence/inputs/` | The prices, quarterback evidence, lessons and owner tickets that were read |
| `intelligence/decision_board.html` | The eleven-page decision board |
| `manifest.json`, `intelligence` | Run id, last receipt hash, blockers, counts |

The field list is `StageReceipt` in [contract.py](contract.py). The branch `data/learning-state` keeps the write-once copy. `audit` compares against it, and `--deep` computes stages 1 to 15 again from the saved inputs, so a hand-edited stage with corrected hashes is still found. Stages 16 to 23 are protected by their hashes and the saved copy; they are not computed again.

## Code

`contract.py` order, receipts, gate. `facts.py`, `history.py` numbers from past games. `model.py` forecast. `stages.py` steps 1 to 14. `decide.py` steps 15 to 23. `pipeline.py` runs and checks. `learn.py` postgame. `line_results.py` lines against results. `learner.py` the learned forecast. `brain.py` the daily loop. `availability.py` who can play, from six live sources. `board.py` the board. Exposure and eligibility are in [rico_slips](../../rico_slips/README.md).
