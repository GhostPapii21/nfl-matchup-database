# Week 14 P0 · Phase 2: native grading of original pregame forecasts (research only)

refs t628u. Research only. Not validated. Not betting advice. projection_ready stays false and production weights are unchanged.
No game is marked learning-complete. The shared ledger and data/learning-state were not written.

## Originals
The committed `pregame/packets/2026_14_*/packet.json` are refreshed copies. Each original is the newest packet
generated before kickoff in git history. That is the same rule as `grading.sources.packet_before_kickoff`.
For every game, the identical packet blob was pushed to GitHub before ESPN kickoff. Proof is GitHub's server-side
push time from the repository activity API, in `supplement.json` → games[]: 15/15.
For BUF_GB, MIN_NE and PIT_JAX the committed grade files name merge commit 5a434e1e. That commit holds the same
bytes as the earlier pre-kickoff commits cae39fd7, 10d129bc and ae2f82bc.

## What was graded
- `grading/results/2026_14_*.{jsonl,summary.json,research.jsonl,md}`: the native packet grader (`python -m grading.grade --write`),
  run for the 12 games not yet graded on main.
  - The 3 already on main were re-run. Values matched exactly (0 differences), so the committed files were kept.
  - Covers flagged props (market lean = sign of baseline minus line, not an edge), player baselines (receiving yards,
    receptions, targets, rushing yards, carries, passing yards, attempts), team points/total/margin, team markets,
    and locked 100k snapshot team summaries.
- `grade_supplement.py` → `supplement.json`: game script (quarters, first half, half-time leader, home-win Brier),
  combined rush+rec derived from baseline means, the executed MIN_NE official 100k sim (player box and vs_market Brier),
  and an execution class per game.
- `blueprint_summary.json`: all 62 blueprint theses were pushed before their kickoff. They are original pre-kickoff forecasts
  of a separate research engine, not retrospective. Grades come from PR #318's `audit.py`.
- Breakout candidates: no original Week 14 record exists. The 31/60 breakout work is retrospective.
- `aggregate.py` → `summary.json`: totals.

## Execution class
- MIN_NE: official 100k sim executed.
- BUF_GB, LA_SF, PIT_JAX, TB_BAL: the official gated 100k failed (G4: GitHub 403 rate limit, or snap/FTN coverage gaps).
  An ungated locked 100k snapshot sim was pushed before kickoff and is graded as research.
- The other 10: no 100k sim. Only packet engines ran (period_engine_v0 team projection and player baselines).
- Retrospective, not graded as original: refreshed packets, and `research/pregame_recall/2026_wk14`
  (first committed Dec 14, 22:38Z, after 14 of 15 kickoffs).

## Ledger
`reconcile_ledger.py` adds an append-only `original_forecast_grades` collection to a COPY of the
data/learning-state ledger (6449d1f5). See `ledger_receipt_run1.json` and `ledger_receipt_run2.json`.
Native lessons, grades, recalls and diagnoses are unchanged. The second run adds 0.
