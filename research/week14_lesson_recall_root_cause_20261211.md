# Week 14 mandatory recall blocker — root cause and repair

Date: 2026-12-11
Game: `2026_14_TEN_DET`
Workflow run: [48818766773](https://github.com/GhostPapii21/nfl-matchup-database/actions/runs/48818766773)
Workflow commit: `ed437b63564393374d34461e0b216f0e56756b64`

## Root cause

The run failed before simulation or recall validation. In `engines/sim_v7/cli.py`, the runner loaded `dashboard/data/2026_14_TEN_DET.json` and called `receipt_for_board`. That function called `kickoff_of` in `engines/sim_v7/lesson_gate.py`. `kickoff_of` looked only for `board.weather.kickoff_utc`; the indoor TEN–DET board has `weather.status=INDOOR` and `weather.roof=dome`, but no weather kickoff field. It raised `ValueError('mandatory pregame lesson recall missing')` before loading the lesson ledger or creating a receipt. Thus the exception mislabeled missing weather metadata as missing recall.

The board and schedule file were present in the exact workflow checkout. The board is `game.date=2026-12-13`, `game.kickoff_et=13:00`; the scoped official schedule capture `data/schedule/nfl_official_schedule_2026_14.json` resolves TEN–DET to `2026-12-13T18:00:00+00:00`. The capture was retrieved and current before the workflow's `2026-12-11T15:51:00Z` forecast cutoff. GitHub Actions logs show checkout with LFS enabled and successful fetch. The failure was not caused by an absent ledger, missing LFS object, wrong checkout root, stale PR branch, or nonexistent game board.

Run 48818766773 had eight successful matchup jobs and one failure (TEN–DET). The successful jobs logged MC and GR acceptance of 100,000 trials in each of the three named scripts. Bias remained subject to its calibration gate.

## Repair

Operational recall now resolves kickoff through the scoped, cutoff-validated official NFL schedule capture. A present board/weather kickoff must match that schedule; unavailable, malformed, conflicting, or future-dated schedule evidence fails closed. The CLI passes its repository root to both receipt generation and operational-board validation. This does not synthesize an empty receipt: the receipt is generated from the persistent ledger after kickoff is established.

## Local verification

On an isolated worktree at `8360d15c86897302643337bc2ac7b8248627a445` (engine and data-layer blobs match the PR head), the TEN–DET indoor board resolved via the official schedule. Targeted tests: `5 passed` for `engines/sim_v7/tests/test_lesson_gate.py` and `engines/sim_v7/tests/test_lesson_draw.py`. `py_compile` and `git diff --check` passed.

A local 100,000-trial-per-script research execution then completed MC and GR for TEN–DET (each accepted 100,000 trials for favorite-controls, competitive, and underdog-chases). The local board blob differs from the current PR board, so this is diagnostic evidence only, not the final PR execution receipt. Bias was correctly refused: calibration status `MISSING`, `REFUSED_INELIGIBLE_CALIBRATION_ARTIFACT`, 0 trials.

The workflow trigger was expanded to rerun when the recall gate, CLI, or gate tests change. Final target-branch simulation receipts must come from the resulting workflow run; no projection-readiness or production promotion is implied.
