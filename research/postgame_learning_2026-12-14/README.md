# Postgame learning loop: blockers fixed, every evidence source wired in (2026-12-14)

Extends what was already on main (pbp log + game reviews #221, learning ledger #280/#286, blueprint theses #284,
readiness #288, film watcher, Render cron). Nothing here changes a projection weight; everything new is recall.

## Architecture inventory (main at 56dda92c)

| Piece | State before | Now |
|---|---|---|
| Play-by-play log (`postgame_review/pbp_log.py`, `nfl-pbp-log.yml`) | Operational, fixed Sun/Mon/Thu times | Unchanged; the new final-status watcher drives it per game |
| Game reviews (`postgame_review/game_review.py`) | Operational, but Week 14 never ran (silent `continue-on-error`) | Week 14 written; failures now retry and dead-letter |
| Native ledger (`engines/learning_memory.py`, `tools/run_learning_cycle.py`) | Operational, append-only, duplicate-safe | Unchanged (only takes pre-registered signals); research notes are recalled beside it |
| Positional memory (`engines/positional_memory.py`) | RB/WR/TE totals allowed per defense | Extended by role cards (WR1/WR2/WR3/TE1/TE2/RB1/RB2 by pregame role) |
| Film (`engines/film_watch.py`) | xAI frames on archived wk1-9 files only | + YouTube discovery, Gemini video, verifier, exam (`engines/film_providers.py`); pending without keys |
| Gamebooks (`tools/pull_gamebooks.py`) | Manual runs | Own sub-state in the watcher; Week 14 14/14 pulled |
| Render persistence (`tools/persist_learning_state.sh`) | Written, never ran (no token, no `data/learning-state` branch) | Shares game state + receipts too; GitHub Actions uses it with its own token; continuity check |
| Test discovery | 28 import errors on a fresh machine | Root `conftest.py` + requirements; 2,536 collected, 0 errors |

## What was added
- `postgame_review/final_watch.py` + `.github/workflows/nfl-final-watch.yml`: ESPN final status (nflverse result as recovery), per-game state machine, idempotent steps, retries with backoff, dead letter, leases, receipts in `research/learning_state/`.
- `postgame_review/game_breakdown.py`: per game, offenses (firing or not, halves), quarterbacks (shut down + why: pressure, blitz, accuracy, drops, drives, backup), ceiling/breakout players and how they got there (opportunity vs efficiency vs one big play, Q4, red zone, side/depth, blitz/play action when FTN posts), where each defense broke vs the players' own norms, Q4 lean, TDs.
- `engines/defense_role_memory.py`: role cards for 32 defenses (`research/defense_role_cards/`), roles set before kickoff from prior target share.
- `engines/usage_reliance.py`: Q4 targets/carries by score state (incompletions count), red zone, inside-5, TDs, multi-TD games (`research/usage_reliance/`).
- `engines/matchup_recall.py`: mandatory pregame recall receipt per game, fails closed on leakage (`research/pregame_recall/`). Wired into `nfl-pregame-packets.yml`.
- `tools/reconcile_research_intake.py`: PR 290/291 claims checked against the official play-by-play (`research/learning_memory/research_intake/week14_2026.json`).
- `tools/verify_durable_store.py`: GitHub<->Render continuity markers and stalled-game alert.

## What this PR contains (review split, 12-14)
Runtime, workflows, tests and small curated inputs only. The generated Week 13/14 backfill (gamebooks,
reviews, breakdowns, role cards, reliance, receipts, game states, wk15 recall) is in a separate stacked PR
(branch `claude/postgame-backfill-wk13-14`). If that PR is not merged, the first final-watch run on main
regenerates the same outputs from scratch, which is also the post-merge execution check.

## Durable store acceptance gate
`python -m tools.verify_durable_store check --env github|render [--strict]` reports `continuity_gate`
PASS only when the environment restored its own earlier save AND read the other environment's save.
Until then it is FAIL, the workflow shows a failed "continuity gate" step and an error annotation, and
every receipt carries `durable_store_continuity: FAIL`, `production_ready: false`, and never
`learning_status: COMPLETE`. Statistical grading still runs. Passing offline CI does not prove Render
continuity, visual film processing, or post-merge execution on main.

## Week 14 results (from the backfill run)
- 14/14 finals detected, graded, broken down, gamebooks ingested; MNF PIT@JAX waits for its final. Film: PENDING_NO_CREDENTIAL on every game.
- PR 290/291: 9/9 scores and 8/8 player lines match the official play-by-play. Saints RB 107.8 rush + 36.8 rec = 144.7 per game (W9-14) matches; Carolina made 65% of the RB receiving.
- Saints WR3 read, tested by pregame role: NO's WR3s were under their own average in 5 of 5 recent games. What does hold: NO squeezed the opponent's top-2 WRs 40+ yds under norm and pushed receiving share to TEs/RBs in 3 of 5 (wk10-12); it broke vs GB and CAR in wk13-14. Recall says "check the TE1/RB1", not "bet the WR3".
- Tremble's 58-yd TD: the official description does not say tipped; deflection needs film.
- QBs shut down: Milton (PHI, -0.60 EPA/db, 3 sacks + 5 hits, 6 of 10 drives without a first down, backup), Daniels (WAS), G. Smith (NYJ), DeVito (NE).
- Multi-TD games: Hubbard 3, Smith-Njigba 3, R. Sanders, Cook, Golden, Tremble, Rattler, Cuevas, Hurst, J. Williams, Pollard 2.

## Film workaround: notes from another AI (added 12-14 on Rico's idea)
Until Ghost6 has its own video keys, another AI (e.g. Rico's ChatGPT) can watch the official highlight and save JSON notes to
`research/film_intake/<season>_wkNN/<game_id>.<analyst>.json` (prompt + schema: `research/film_intake/TEMPLATE.md`).
`engines/film_intake.py` checks every note against the official play-by-play (quarter + clock within 30 s, that player on that play,
yards within 3), quarantines the rest, and grades the same 4-question exam. A push of a note triggers the final-status workflow.
The receipt then says `STATS_COMPLETE_FILM_VIA_EXTERNAL_ANALYST`; `visual_video_processing_completed` stays false because Ghost6 did not watch it.

## What stays blocked (needs Rico)
- Film: `YOUTUBE_API_KEY`, `GEMINI_API_KEY` (and optional `GEMINI_VIDEO_MODEL`) as GitHub Actions secrets. Without them no video is found or watched, and no game is marked film-complete.
- Render: `LEARNING_STATE_TOKEN` on the Render cron (see learning/README.md). GitHub->Render continuity is unproven until Render runs with it.
- FTN charting for Week 14 has 1 of 14 games so far; blitz splits fill in when it posts.

## Commands
```
python -m postgame_review.final_watch status
python -m postgame_review.final_watch replay --game 2026_14_NO_CAR
python -m postgame_review.game_breakdown --week 14
python -m engines.matchup_recall --week 15
python -m engines.film_providers status
python -m pytest -q tests/test_postgame_learning_loop.py
```
