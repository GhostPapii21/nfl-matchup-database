# Repository game grades after CAR–TB, November 30, 2026

The record of truth is [the evidence-tiered JSON inventory](FINAL_GAME_GRADE_INVENTORY_20261130.json). **All 38 listed IDs are unique.**

| Grade tier | Games | Evidence |
|---|---:|---|
| Legacy final-game packet grades (weeks 10–11) | **14** | `grading/results/<game>.summary.json` and `.jsonl`; 584 player-market forecasts, 14-game `SCORECARD.md` |
| Week 9 Sunday postgame forecast grades | **13** | `research/WEEK9_SUNDAY_FINAL_FORECAST_GRADES_20261108.csv` (1,599 graded records), `WEEK9_SUNDAY_FINAL_PLAYS_20261108.csv` (2,441 events), player results CSV, detailed final rollup |
| Week 12 Friday DEN–PIT | **1** | `runs/2026-11-27_DEN@PIT/POSTGAME_REVIEW.md`, final ESPN summary JSON and complete plays CSV |
| Week 12 Monday CAR–TB | **1** | `evaluation/graded_games/2026_12_CAR_TB_FINAL.json`, `research/live_2026_w12/2026_12_CAR_TB_FINAL_183_espn_pbp.jsonl`, live grader 55 graded player-market observations |
| **Subtotal, complete game-grade evidence persisted** | **29** | Auditable committed data, though certain individual projections can be unknown and probability calibration is not certified |
| Week 12 Sunday Nov 29 nine games | **9** | `research/live_2026_w12/FINAL_NINE_GAME_GRADE_20261129.md`; nine final box/MAE summaries and 1,658 plays *described*, but game-specific raw files were in an external, expiring Vercel snapshot, not in GitHub |
| **Total with documented game-final grading** | **38** | 29 committed detailed game grades plus 9 final-grade summaries |

A strict new-schema `FINAL_GRADED` JSON search alone finds **1** (CAR–TB). That is **not** the total because the older 14 used `grading.summary.v1`, Week 9 used CSV batches, and Week 12 used different report formats.

**Incomplete ≠ no grade:** The nine Nov 29 reports have game-level final grade summaries but aren't fully archived as independently replayable GitHub player/plays snapshots. Do not upgrade them to the 29-machine-readable tier until the missing raw files are copied and verified. Neither a historical box-score source alone nor a simulation without postgame comparison qualifies as a final game grade.

**Calibration caveat:** The counts above represent *postgame observational grades*, not 29 or 38 sealed exact-engine chronological out-of-sample tests. Some forecasts were recorded post-kickoff or use missing/uncertified live lines; today's TD probabilities remain experimental.

To re-audit inventory, execute: `python tools/inventory_full_game_grades.py`.
