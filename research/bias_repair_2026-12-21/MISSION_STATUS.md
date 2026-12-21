# GHOST6 V6 mission status (2026-12-21, after the P0 Bias pass)

Statuses use the mission's vocabulary. Nothing below is collapsed into a percentage.

## Acceptance matrix

| Module | Implementation | Unit tests | Integration | Historical replay | Chronological holdout | Baseline comparison | Conservation | Sim execution | Learning recall | Persistence | Provenance | Runtime | Independent review | Merge |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Joint TD capacity (engine 7.3.2) | IMPLEMENTED | VALIDATED (18 new) | VALIDATED (sim_v7 252/252) | VALIDATED (620 games) | VALIDATED (val+test, not worse) | VALIDATED | VALIDATED (0 integrity failures) | VALIDATED (BAL@PIT 100k) | not affected | not affected | VALIDATED | VALIDATED locally; Render NOT STARTED | NOT STARTED | awaiting review |
| QB fallback + thin-prior NaN fixes | IMPLEMENTED | VALIDATED | VALIDATED | VALIDATED | n/a (bug fix) | n/a | VALIDATED | VALIDATED | n/a | n/a | VALIDATED | local only | NOT STARTED | awaiting review |
| Opportunity integrity gate | IMPLEMENTED | VALIDATED | VALIDATED in replay; not yet wired into run_cells (draw_integrity still the live check) | VALIDATED | n/a | n/a | VALIDATED | VALIDATED | n/a | n/a | VALIDATED | local only | NOT STARTED | awaiting review |
| Bias distribution calibration | IMPLEMENTED | VALIDATED | VALIDATED | VALIDATED | NOT VALIDATED (identity wins) | VALIDATED (raw vs legacy vs repaired) | VALIDATED | VALIDATED | n/a | n/a | VALIDATED | n/a | NOT STARTED | not for production |
| Bias market-probability calibration | IMPLEMENTED (scorer) | VALIDATED | n/a | validation block only | BLOCKED WITH EVIDENCE (1 test game has verified lines) | partial | n/a | n/a | n/a | n/a | VALIDATED (verified captures only) | n/a | NOT STARTED | not for production |
| Late-season Bias challenger | RESEARCH ONLY | VALIDATED | n/a | VALIDATED | NOT VALIDATED (rec yds, team pts worse) | VALIDATED | VALIDATED | n/a | n/a | n/a | disclosed contamination | n/a | NOT STARTED | not for production |
| Target-fill engine challenger | RESEARCH ONLY (flag off) | n/a | n/a | VALIDATED | NOT VALIDATED (rejected) | VALIDATED | VALIDATED | n/a | n/a | n/a | VALIDATED | n/a | NOT STARTED | off by default |
| V5.1 scenario layer (PR 356) | IMPLEMENTED (other thread) | per PR | per PR | VALIDATED (other thread) | breakout 32/60 vs 31/60; slip log loss tie | VALIDATED | VALIDATED (PR audit) | VALIDATED | per PR | per PR | per PR | NOT STARTED | NOT STARTED | draft, unmerged |
| Week 15 postgame loop | OPERATIONAL (final watch) | existing | existing | 15/15 final, pbp, gamebooks, breakdowns, role cards | n/a | n/a | n/a | n/a | memory persisted + read back | PASS (durable store) | VALIDATED | VALIDATED (GitHub runs) | n/a | already on main |
| Week 15 forecast grading | BLOCKED WITH EVIDENCE | | | 0 frozen native sim forecasts (official 100k gates refused); 2 locked NFL43 research snapshots graded; DET@MIN not yet packet-graded | | | | | | | | | | |
| Film learning | BLOCKED WITH EVIDENCE | | | | | | | | | | | YOUTUBE_API_KEY / GEMINI_API_KEY missing | | |
| Game-script, positional, learning-memory, wk1-18 A/B/C/D, breakout, slip infra, Render (P0 5-9, P1 11-13) | NOT STARTED in this pass | | | | | | | | | | | | | |

## PR consolidation (as of 2026-12-21 12:40Z)

| PR | State | Finding |
|---|---|---|
| 356 V5.1 | draft, mergeable, checks unstable | Test reported (breakouts 32/60 alone, 35/60 averaged with champion but not pre-registered; slips tie). Code unchanged by this pass |
| 350 Codex week 15 automation | draft, updated 11:49Z by its author | Already contains the files of 347, 348, 349, 352, 353 (12 of 14 identical blobs; 353 doc and 347 board files newer in 350). Author states "no merge or deploy; readiness stays false" |
| 347, 348, 349, 352, 353 | open | Superseded by 350 for integration; close them when 350 merges |
| This PR | ready for review | Engine 7.3.2 + bias repair research; needs an independent review before merge per the matrix |

No PR was merged in this pass: the only candidates that passed their own tests either belong to an actively edited
branch whose author marked it not ready (350) or lack the independent review this matrix requires (this PR).

## Production-readiness determination

Not production ready. Bias stays refused on the protected route, which is the correct behaviour. The validated
improvements are engine-integrity fixes; the largest measured forecast error (QB passing yards +9 to +29 per game in
every season) is open and needs an engine-side passing-efficiency fix that beats raw MC on validation and test.
