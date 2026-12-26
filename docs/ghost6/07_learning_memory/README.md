# Learning memory

[Command center](../../GHOST6_COMMAND_CENTER.md)

Current memory is on the branch `data/learning-state`. The copy on `main` is older. Only `tools/persist_learning_state.sh` writes it.

- [What was repaired and what is still open](../../GHOST6_LEARNING_REPAIR.md)
- [Does a lesson change a number? Week 16 trace](lesson_application_2026_w16.json)
- [HYPOTHESES.md](../../../HYPOTHESES.md)

**Four grade inventories, never added together**

| Inventory | Meaning |
|---|---|
| Original | The packet is proven to have been published before kickoff |
| Retrospective | Built later from earlier data |
| Proxy | Kickoff or time was estimated |
| Diagnostic counterfactual | "What if" runs |

**Recovery.** Restore with `bash tools/persist_learning_state.sh restore`. To go back, use an earlier commit of `data/learning-state`; its history is never rewritten. A save is refused when the branch moved since the restore, so restore again first. If the lesson store cannot be rebuilt, the last good copy stays in use and its status says `DEGRADED_LAST_KNOWN_GOOD`.

**Decision learning.** `python -m engines.intelligence.learn pending --season 2026 --write` grades each finished game's frozen pregame run by stage and by error type, in `research/learning_state/decision_learning/`. The production job runs it daily. Results are observations: they never edit the run, a lesson, a model or a weight. Only runs saved before kickoff count.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `lesson_ledger` | ACTIVE | [engines/learning_memory.py](../../../engines/learning_memory.py) | Lesson schema, holdout activation, recall, authorized shift | game books | research/learning_memory/ledger.json | [engines/sim_v7/tests/test_bound_game_recall.py](../../../engines/sim_v7/tests/test_bound_game_recall.py), [engines/sim_v7/tests/test_downstream_frozen_recall.py](../../../engines/sim_v7/tests/test_downstream_frozen_recall.py), [engines/sim_v7/tests/test_lesson_chronology.py](../../../engines/sim_v7/tests/test_lesson_chronology.py) and 18 more |
| `learning_cycle` | ACTIVE | [tools/run_learning_cycle.py](../../../tools/run_learning_cycle.py) | Weekly learning on GitHub Actions and Render | final games | ledger | [tests/test_learning_cycle_source_revision.py](../../../tests/test_learning_cycle_source_revision.py), [tests/test_learning_memory.py](../../../tests/test_learning_memory.py), [tests/test_learning_persistence_idempotent.py](../../../tests/test_learning_persistence_idempotent.py) and 1 more |
| `final_watch` | ACTIVE | [postgame_review/final_watch.py](../../../postgame_review/final_watch.py) | Detects finals and runs postgame learning per game | ESPN | watch state | [tests/test_ghost6_postgame_bridge.py](../../../tests/test_ghost6_postgame_bridge.py), [tests/test_learning_gates.py](../../../tests/test_learning_gates.py), [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `original_forecasts` | ACTIVE | [postgame_review/original_forecasts.py](../../../postgame_review/original_forecasts.py) | Finds forecasts proven to predate kickoff; keeps four inventories apart | git history | inventory | [one_model/tests/test_loop.py](../../../one_model/tests/test_loop.py), [tests/test_learning_gates.py](../../../tests/test_learning_gates.py) |
| `learning_gates` | ACTIVE | [postgame_review/learning_gates.py](../../../postgame_review/learning_gates.py) | Thirteen completion gates per game and the backlog | all learning state | backlog | [one_model/tests/test_loop.py](../../../one_model/tests/test_loop.py), [tests/test_learning_gates.py](../../../tests/test_learning_gates.py) |
| `learning_effectiveness` | ACTIVE | [postgame_review/learning_effectiveness.py](../../../postgame_review/learning_effectiveness.py) | Forecasts with and without lessons, walk-forward | ledger grades | report | [tests/test_learning_gates.py](../../../tests/test_learning_gates.py) |
| `lesson_application` | ACTIVE | [postgame_review/lesson_application.py](../../../postgame_review/lesson_application.py) | Traces each lesson from ledger to simulation factor | ledger, recall | application report | [tests/test_lesson_application.py](../../../tests/test_lesson_application.py) |
| `recall` | ACTIVE | [ghost6/recall.py](../../../ghost6/recall.py) | Mandatory pregame recall with receipts | memory | receipt | [ghost6/tests/test_integration.py](../../../ghost6/tests/test_integration.py), [ghost6/tests/test_recall.py](../../../ghost6/tests/test_recall.py), [ghost6/tests/test_reconciled_research_intake.py](../../../ghost6/tests/test_reconciled_research_intake.py) and 2 more |
| `lesson_store` | ACTIVE | [tools/lesson_store_guard.py](../../../tools/lesson_store_guard.py) | Rebuilds the shadow store or keeps the last good one and says so | ledger | lesson_store_status.json | [tests/test_production_safety.py](../../../tests/test_production_safety.py) |
| `quarantine` | ACTIVE | [engines/learning_quarantine.py](../../../engines/learning_quarantine.py) | Holds lessons that failed the holdout, with the reason | ledger | quarantine rows | [engines/tests/test_sunday_team_style.py](../../../engines/tests/test_sunday_team_style.py), [tests/test_learning_quarantine.py](../../../tests/test_learning_quarantine.py) |
| `error_attribution` | RESEARCH_ONLY | [postgame_review/attribute.py](../../../postgame_review/attribute.py) | Why a miss missed | grades | diagnoses | none found |
| `durable_store` | ACTIVE | [tools/persist_learning_state.sh](../../../tools/persist_learning_state.sh) | Restore and save on data/learning-state with a stale-base guard |  | branch data/learning-state | [tests/test_persist_learning_concurrency.py](../../../tests/test_persist_learning_concurrency.py), [tests/test_production_safety.py](../../../tests/test_production_safety.py), [tests/test_repository_structure.py](../../../tests/test_repository_structure.py) |
| `continuity` | ACTIVE | [tools/verify_durable_store.py](../../../tools/verify_durable_store.py) | Proves state survived a restart and crossed environments | ledger, markers | continuity.json | [tests/test_durable_original_grade_telemetry.py](../../../tests/test_durable_original_grade_telemetry.py), [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `film_learning` | BLOCKED | [engines/film_providers.py](../../../engines/film_providers.py) | Video model review of highlights. Needs GEMINI_API_KEY and YOUTUBE_API_KEY in Actions secrets | NFL.com, YouTube | film notes | [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `decision_learning` | ACTIVE | [engines/intelligence/learn.py](../../../engines/intelligence/learn.py) | Grades each stage of a frozen pregame run. Observations only | finished games, saved runs | research/learning_state/decision_learning/ | [engines/intelligence/tests/test_learn.py](../../../engines/intelligence/tests/test_learn.py) |
| `line_results` | ACTIVE | [engines/intelligence/line_results.py](../../../engines/intelligence/line_results.py) | Who beat their line, in what conditions, and which patterns repeat | saved pregame lines, pinned play data | research/learning_state/line_results | [engines/intelligence/tests/test_brain.py](../../../engines/intelligence/tests/test_brain.py), [engines/intelligence/tests/test_line_results.py](../../../engines/intelligence/tests/test_line_results.py) |
| `daily_brain` | ACTIVE | [engines/intelligence/brain.py](../../../engines/intelligence/brain.py) | Daily loop: grade, find misses, test one idea, freeze the coming projections. Research only | line results, pinned play data, boards, saved lines | research/learning_state/brain | [engines/intelligence/tests/test_availability.py](../../../engines/intelligence/tests/test_availability.py), [engines/intelligence/tests/test_brain.py](../../../engines/intelligence/tests/test_brain.py), [engines/intelligence/tests/test_checkup.py](../../../engines/intelligence/tests/test_checkup.py) |
| `player_availability` | ACTIVE | [engines/intelligence/availability.py](../../../engines/intelligence/availability.py) | Who can play: live rosters, depth charts, injury reports and game-day inactives, strongest source first | ESPN, NFL.com, CBS, Sleeper, dated beat reports | research/learning_state/availability | [engines/intelligence/tests/test_availability.py](../../../engines/intelligence/tests/test_availability.py) |
| `slip_coach` | RESEARCH_ONLY | [rico_slips/coach.py](../../../rico_slips/coach.py) | Checks tickets for repeated mistakes, and splits settled losses into bad picks and bad luck | owner slips, frozen forecasts, saved FanDuel prices, player status | rico_slips/out/LESSONS.md | [rico_slips/tests/test_coach.py](../../../rico_slips/tests/test_coach.py) |
| `in_game_lessons` | ACTIVE | [one_model/live.py](../../../one_model/live.py) | Checks play-by-play against the frozen projections after each quarter and drafts lessons | ESPN summary, frozen projections | research/learning_state/one_model | [one_model/tests/test_loop.py](../../../one_model/tests/test_loop.py) |
| `game_lessons` | ACTIVE | [one_model/learn.py](../../../one_model/learn.py) | Grades a finished game, keeps the lessons that held, stores them at weight 0 | game book, live drafts | research/learning_state/one_model | [one_model/tests/test_loop.py](../../../one_model/tests/test_loop.py) |

### Entry points

| File | Status | Runs on | Schedule (UTC) | Purpose |
|---|---|---|---|---|
| [postgame_review/final_watch.py](../../../postgame_review/final_watch.py) | ACTIVE | command line and workflows |  | Postgame learning |
| [ghost6/__main__.py](../../../ghost6/__main__.py) | ACTIVE | command line and workflows |  | Ghost6 CLI |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/07_learning_memory/` | ACTIVE | Navigation and records for this category |
| `HYPOTHESES.md` | ACTIVE | Testable ideas and their results |
| `ghost6/` | by use | Ghost6 memory, journal, recall, health and jobs |
| `data/historical/original_forecasts/` | ACTIVE | Proven original pregame packets |
| `data/historical/postgame_lessons/` | ACTIVE | Postgame lesson records |
| `data/historical/postmortems/` | ACTIVE | Postgame reviews |
| `research/learning_memory/` | ACTIVE | Lesson ledger snapshot (current copy: data/learning-state) |
| `research/learning_state/` | ACTIVE | Continuity, watch and receipt state |
| `research/ghost6_state/` | ACTIVE | Append-only Ghost6 journal and health |
| `research/week14_p2_native_grading/` | ACTIVE | Original forecast grading |
| `learning/` | by use | Shadow lesson store and its loader |
| `postgame_review/` | by use | Postgame loop, gates and grading inventories |
| `grading/` | by use | Pick and forecast grading |
<!-- /generated -->
