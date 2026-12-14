# Ghost6 final operational acceptance: 2026-12-14

Machine-readable version: `docs/ghost6/COMPLETION_2026-12-14.json`.

| Gate | Status |
|---|---|
| architecture_complete | **true** |
| operational_ready | **false**: Render has never run the current code or written to shared memory |
| predictive_validated | **false**: no independent predictive evidence; `projection_ready` stays false |

## Main and pull requests

Main is `58dc2c08`: the final-watch bot commit on top of `8da84de9`, which is PR #303.

- **#300 and #302:** Rico merged both at 21:46Z and 21:48Z.
- **#303 (integration):** carried #301 and #299 and added the fixes below. Its CI passed: rocket 49401668308, ghost6-tests 49401668250, offline-tests 49401668227, optional connectors 49401668255.
- **#301 and #299:** closed as carried. Their content is identical on main.
- **#296:** stays closed. Week 13 and 14 outputs were regenerated on main by run 49404367661.
- **#290 and #291:** left open as drafts. Their evidence is already in the Ghost6 journal as quarantined external lessons with weight 0.
- **#293:** left open as a draft. Its 13 links are on main as highlight references and are never counted as watched film.

## Fixes in #303

1. **Week 14 grading.** Codex's #302 changes (empty-frame schema, `.grade.json` manifests, explicit `NO_FORECAST_ROWS`) were combined with #301's bool mask and the saved pre-kickoff Week 14 card flags, which were written 12-12 21:23Z. The watcher tests that #302 broke were updated to the new receipt gate.
2. **Experience recall (#300).** Recall now returns one episode per prior game, using the newest evidence version. The GraphQL `recallPreflight` also exposes these episodes.
3. **Shared memory from Actions.** Before this fix, `nfl-final-watch` and `nfl-pregame-packets` never committed `research/ghost6_state/journal`, so episodes and recall receipts vanished with the runner. Each workflow now commits under its own writer id.
4. **Episode status.** Episodes were written with `learning_status: null` and now carry the statistical status.

## Real runs

- **Postgame (run 49404367661 on main):** all 14 final Week 14 games moved from OFFICIAL_RESULTS_INGESTED to STATS_LEARNING_COMPLETE.
  - 4 games are GRADED from the saved card flags (5 rows).
  - 10 games are `NO_FORECAST_ROWS`. Nothing was fabricated.
  - Film is PENDING_NO_CREDENTIAL. NO@CAR's external analyst notes are verified at 0.96 and are labeled external.
  - 112 postgame episodes were committed to `research/ghost6_state/journal/github_actions_final_watch/`. The state branch is at `7f839017`.
- **Future recall:** the receipt for 2026_15_NO_TB is RESEARCH_ONLY because learning is not fresh yet.
  - It returns the real episodes for 2026_14_NO_CAR (NO) and 2026_14_TB_BAL (TB), both `episodic_recall_only` with weight 0.
  - It also returns the mandatory Saints redistribution lesson.
- **Full suite** (`--continue-on-collection-errors`, integration branch): 2,603 passed, 11 failed, 50 skipped, 0 collection errors.
  - The 11 failures are the same baseline failures as on main. Causes are in AUDIT.md section 5.
  - None of them is on a scheduled workflow path.

## Cross-environment memory

| Check | Result |
|---|---|
| GitHub Actions to this cloud session | PASS: run 49400463505's marker was read here |
| Cloud session to GitHub Actions | PASS: the Actions health run counted the claude-cloud records |
| Deduplication | PASS: re-ingesting the 54 lessons still gives 54 |
| Evidence integrity, backup and restore | PASS: `docs/ghost6/receipts_xenv_2026-12-14.json` |
| Concurrent writers | PASS in tests; each workflow now has its own writer id |
| GitHub to Render, Render to GitHub, restart on Render | **NOT RUN**: no Render access from here |

## What Rico must do on Render

The cron is `nfl-autonomous-learning-research`.

1. Point the cron at `main`. An earlier diagnosis found it running a research branch far behind main; that has not been re-checked.
2. Set `LEARNING_STATE_TOKEN`: a fine-grained token for this repo only, with Contents read and write.
3. Set `GHOST6_WRITER_ID=render`.
4. Add `python -m ghost6 continuity-marker` after `tools/persist_learning_state.sh save`.

After the next run, `python -m ghost6 health` should list a `render` environment. The verdict changes to VERIFIED only once both markers exist.

## Other credentials

- `GEMINI_API_KEY`: GitHub Actions secret, needed for film.
- `YOUTUBE_API_KEY`: GitHub Actions secret. Only MIN@NE lacks a manifest video.

## GraphQL

These resolvers returned real data: game, relevantLessons, learningStatus, forecastGrades, and recallPreflight including episodes. A request without a token gets UNAUTHENTICATED.

Two return null with a reason today:
- `gameIntelligence` for Week 15, because there is no Week 15 board yet.
- `simulationRuns` for NO@CAR, because no sim runs are committed for it.

The engines (sim_v7 run and simulate_game, the Sunday slate engine, and the slip generator) consume the same data in-process through `ghost6.recall` receipts. No code calls the HTTP endpoint yet, including Grok's bridge.

## Not done

- **Render:** deployment and the live Render persistence test.
- **End-to-end on an upcoming game:** PIT@JAX (MNF tonight) has its pregame thesis from 15:08Z and will be graded by the scheduled final watch. It has not been observed yet.
- **PR 292:** checked only through its 20 tests and this real run, not item by item.
