# Engine integration report, 2026-12-08

projection_ready stays false. Nothing in this pass was merged to main.

## What was already on main

- PRs #219, #228, #229, #230, and #231 are merged. They are the learning ledger, defensive identity, clearance, ranks and coverage, and forecast accuracy.
- PR #207 is still open. It was not merged. It is research RB material, not a validated production change.
- Main tip at the start of this branch: `b4e7dbb`.
- Learning recall already exists in `engines/learning_memory.py` (`recall`, `require_recall`). The Monte Carlo batch did not call it.
- The sim already tilts receiving and rushing yards for opponent rate (`opp_ypt`, `opp_ypc`). A second defensive tilt would double-count that.

## What this branch adds

- Positional memory for backs, receivers, and tight ends, recalled with the defense already on file. Missing book fields stay missing. One receiver window (last 5) beat the later weeks by about 1.7 yards and may adjust a research mean. Backs and tight ends stay recall-only.
- `engines/sim_v7/shared_intelligence.py`, called from `mc_batch`. Off by default, so existing plans do not move. When a plan sets `shared_intelligence.enabled`, a lesson recall is mandatory and an accepted positional feature replaces the opponent yard factor. It does not stack. The move is capped at 8 percent.
- Tests: `tests/test_positional_memory.py`, `engines/sim_v7/tests/test_shared_intelligence.py`. Seven passed locally. The full sim suite was not run here because pandas and numpy are not installed.

## Not done, and not claimed

- Render has no service definition in this repo. A Render run was not executed. GitHub Actions is the path that can run on push of this branch.
- Cursor was not available, so there is no independent Cursor review.
- No 100,000-trial Thursday simulation was run. See `research/thursday_min_ne_20261210.json`.
- Quarterback learning was not rewritten. That track stays with its existing module.
- NFL-98 through NFL-102 are reinforcement-learning phases. This pass did not invent a new RL stack. NFL-103 constraints that already exist remain: immutable lessons, holdout before a nudge, shrinkage, and projection_ready false. The new sim hook adds the missing recall check and the no-stack rule.

## Historical games

From `research/graded_game_inventory_20261207.json`, which is an evidence inventory, not an acceptance certificate:

- 36 unique games identified.
- 19 have a score artifact.
- 18 have a grading summary.
- 14 have both.
- 13 have a postgame review.

`research/breakout_triggers_2026-12-07/out/A_props_graded.csv` is a different set: 647 props, 42 game ids, weeks 10-13. Every row has a line, a price, a kickoff, and a result. `projection_ready` is false on every row. Three inventory games are not in that prop file. Nine prop-file games are not in the 36. The owner has accepted that more than 30 historical games exist. That acceptance is recorded here and is not the same as technical acceptance. No row was marked accepted to fill a gap.

## Thursday

Minnesota and New England are remembered through week 14 books. New England has allowed more receiver yards (126.5) than Minnesota (96.2). Justin Jefferson is at 62.7 receiving yards a game. Aaron Jones is at 53.7 rushing. Rhamondre Stevenson is at 46.5 rushing. No Thursday injury report, weather, or market lock was pulled. No probability distribution was produced.
