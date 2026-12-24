# Defects

"Production" says whether a real scheduled or manual production run has shown the fix. See the pull request and run receipts for the evidence.

| ID | Defect and cause | Fix | Regression test | Limits |
|---|---|---|---|---|
| G6-01 | **Continuity failure was ignored.** The Render script ran the check, then threw its result away | Strict check, recorded as certifying. A failure blocks certification and exits 8 at the end; research continues | `tests/test_production_safety.py` | |
| G6-02 | **Lesson store failure was swallowed** by `\|\| echo` | `tools/lesson_store_guard.py`: 3 attempts, integrity checks, last good copy restored, status FRESH, STALE, DEGRADED or UNAVAILABLE | `tests/test_production_safety.py` | |
| G6-03 | **Boards and simulations were lost after each run.** State was saved before they were made, and they were written to a temporary folder | Write-once game bundles on `data/learning-state`, boards saved before simulations start | `tests/test_production_safety.py`, `tests/test_game_bundle.py` | About 2.5 MB per run |
| G6-04 | **A half-working run looked green.** Only the exit code was visible | A receipt per stage and one certification line | `tests/test_production_safety.py` | |
| G6-05 | **Monday's NE at KC original forecast was reported missing.** The finder looked only at current files, not earlier git versions | `postgame_review/original_forecasts.py` finds the last version proven public before kickoff | `tests/test_learning_gates.py` | Git push time is the proof |
| G6-06 | **"Statistical learning complete" read as fully learned** | Thirteen separate gates per game | `tests/test_learning_gates.py` | |
| G6-07 | **Original, retrospective and proxy grades were counted together** | Four inventories, never summed | `tests/test_learning_gates.py` | |
| G6-08 | **Week 14 grading hash no longer matched** after a later commit rewrote its source files. The next replay would have stopped | Frozen result hashes in `grading/frozen_results.json` | `grading/tests` | It had not yet hit production |
| G6-09 | **Four tests failed on `main` unnoticed.** `tests/` was not in the CI script | Fixed, and `tests/` and `ghost6/tests/` now run in `scripts/test_offline.sh` | the script itself | |
| G6-10 | **Game watch never gave up or complained** on a game making no progress | Stalled state, printed in every run | `tests/test_learning_gates.py` | |
| G6-11 | **Rushing board prints "Unknown" above every defender** because the position label is empty | Not applied: the board template is locked and only the owner may change it. Ready as [a patch](../05_dashboards/PROPOSED_defender_label_fix.patch) | Template lock: `tools/tests/test_dual_board_template_lock.py` | The owner approved the design as shown, captions included. The patch stays available and needs a new approval |
| G6-12 | **Learning cycle crashed on integrity errors** (`ValueError`) without a clear message | Named failure, exit 6, nothing saved | `tests/test_production_safety.py` | |
| G6-13 | **No lesson reaches the simulations, silently.** Lessons have no approval record, so the protected run holds all of them | Not activated. Now reported for every game with the reason | `tests/test_lesson_application.py` | Open by design, see [known limitations](KNOWN_LIMITATIONS.md) |
| G6-14 | **Film never analyzed.** `GEMINI_API_KEY` and `YOUTUBE_API_KEY` are missing in GitHub Actions | Reported as BLOCKED, statistics still graded | `tests/test_learning_gates.py` | Owner must add the keys |
| G6-15 | **Recall blocked a game when two runs started together.** Both created the memory index at once ("database is locked", duplicate migration) | One process at a time opens and migrates the index | `ghost6/tests/test_memory_concurrent_open.py` | Found while building HOU at PHI and TB at ATL side by side |
| G6-16 | **Four domed games could not be simulated.** The roster check read the kickoff only from the weather block, which indoor games do not have | Fixed by pull request 376 (`engines/input_manifest.py`); game bundles now build and pass its input manifest | `engines/sim_v7/tests/test_input_manifest.py` | |
