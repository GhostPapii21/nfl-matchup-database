# Week 14 P0 · Phase 1: game-book source conflicts (research only)

refs t628u. projection_ready stays false. Production weights, calibration and historical grades are unchanged.

## The 202 conflicts
PR #312 turned game-book learning off because rebuilt books would change 202 graded outcomes
(`GAMEBOOK_SOURCE_REVISED_NO_PROMOTION`). That also blocked every Week 13-14 book forecast.

Cause, reproduced row by row by `build_registry.py`:
- The first book learner (e45f449c, 2026-12-08T12:15Z) read every row of each parsed table, so a
  player's `final`, `first_half` and `overtime` rows were summed into one game.
- 67cc2216 (12 minutes later) kept `scope == "final"` only. The grades written in between settled
  "beat his own trailing average" on double-counted totals.
- Old parser reproduces the historical outcome: 202/202. Current parser gives the corrected outcome: 202/202.
- nflverse weekly player file (independent public source) gives the same per-game value as the
  final-scope book for the graded game and every prior game in the trailing mean: 202/202. It gives the
  same corrected outcome: 202/202. Unresolved: 0.
- No parsed game-book CSV was modified after it was added (git history). The conflicts come from the parser, not the books.

## What changed
- `data/gamebooks/source_revisions/2026_gamebook_scope_v2.json`: versioned registry with evidence
  (ledger sha, nflverse sha, per-game values, verdict).
- `engines/gamebook_intelligence.py`: `load_source_revisions`; `grade_learned_rows(..., revisions)`
  keeps a verified forecast's historical grade, doesn't re-grade it, and grades everything else.
  A conflict that isn't in the registry, or doesn't match it, still raises `immutable grade mutation`.
- `tools/run_learning_cycle.py`: passes the registry and logs an append-only `source_revisions` record.
- `tests/test_gamebook_source_revisions.py`: 5 tests.

## Dry run (copy of data/learning-state ledger, nothing pushed to state)
See `dry_run_receipt.json`. Gamebooks status is RESEARCH_ONLY, not skipped. 202 historical grades preserved.
1,424 new grades (Week 13: 644, Week 14: 735, Weeks 2-12: 45 rows first produced by the final-scope parser).
Existing grades, diagnoses, recalls and lessons stay byte-identical as a prefix. 0 logical duplicates.
The constraint checklist passed. A second run adds 0.
`new_weeks_crosscheck.json`: 528/528 Week 13-14 book values agree with nflverse.

## Interaction with the SIM V7 lesson tests (PR #318)
Once the cycle writes these new lessons, the live ledger grows. On main, `test_lesson_chronology`,
`test_lesson_draw` and `test_pregame_packet` then fail (3 failed). They pin exact counts to the live file.
PR #318's frozen-fixture split passes on the same grown ledger (4 passed). Land #318 before or with this.
