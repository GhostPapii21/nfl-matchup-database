# Game-day learning acceleration report — 2026-12-10

Branch: `research/learning-accel-20261210`  
Base: `origin/main` at `8360d15c86897302643337bc2ac7b8248627a445`  
Projection readiness: **false**

## Acceptance status

| Workstream | Status | Evidence / blocker |
|---|---|---|
| Repository baseline and ownership | PASS | Fetched `main` and integration branch; reviewed the Dec. 10 acceptance report and open PRs #232, #244, #246, #251, #258, #267. Kept edits outside Grok-owned GR/Bias/Render files and the #246 CLI gate. |
| Historical inventory | PARTIAL | `learning-memory` has 7,107 grades, 7,107 diagnoses, 7,107 recalls, 54 lesson rows (53 effective after supersession). Current walk-forward engine archive has 30,471 rows over 266 games. Marginal projection counts: 3,747 receiving-yard, 3,747 receptions, 4,201 rushing-yard, 454 passing-yard. No eligible paired trial archive or new authentic forecasts were found/imported. |
| Combined-yard distribution/grading | IMPLEMENTED + TESTED | New paired draw validator and combined-yard grading path. Index-wise rush+receive draws preserve dependence and allow negative values. Missing components are rejected, never treated as zero. No paired archive exists, so there are 0 valid combined-yard forecast grades. |
| Lesson chronology and memory integrity | IMPLEMENTED + TESTED | Active lessons now require evidence availability, training/validation cutoffs, approval/activation timestamps, memory version and evidence references in chronological order. Recall rejects legacy active lessons without provenance or activation after the forecast lock. Saved history cannot be deleted/truncated. Derived chronology now reports 51 learned failures, 2 active rows with unverified timing, 0 applicable kept lessons. |
| Recall bypass certification | PARTIAL | Existing mandatory-recall tests were executed in the focused suite. There is no complete, executed six-engine/entry-point negative-and-positive certification matrix in this change. PR #246 owns the operational CLI gate; raw/direct entry points remain outside this certification. |
| GR scoring regression | PARTIAL | Existing exact-score/integer-drive regression suites were run. They do not establish a full end-to-end acceptance across all scoring transitions, possession changes and historical GR fixtures. Grok owns the score repair in PR #258. |
| Bias calibration regression | PARTIAL | Existing calibration and refusal suites were run. Current `calibration_v7.json` is V7.0.0 while current engine is newer and the required verified-line/feature-signature gates fail. Bias is not eligible; no fallback used. |
| Historical baseline-vs-learning backtest | BLOCKED | No independent applied holdout observations and no archived paired trial distributions. Existing grades alone cannot recover frozen pregame joint draws or establish lesson lift. |
| Hosted GitHub/Render execution | BLOCKED | No verifiable current hosted run receipts, provider execution IDs, durable-memory hashes or recovery receipts were available in repository artifacts. No hosted jobs were launched. |
| Nine-cell acceptance | BLOCKED | The runner has a nine-cell receipt gate, but current Bias calibration is ineligible, existing GR cells failed in the prior run, and MN–NE model data cutoff is Nov. 24. No new nine-cell run was certified. |
| MIN–NE pregame package | PARTIAL / NOT READY | Official final injury report and kickoff were checked; historical packet is stale and no current market/weather lock or accepted nine-cell results exist. Do not publish as certified projections. |
| Merge/Linear closure | BLOCKED ON ACCEPTANCE | Draft PR [#268](https://github.com/GhostPapii21/nfl-matchup-database/pull/268) is open at `0ec694e9ca39b244be0427c1f2a8fee1742b2133`. No merge or issue closure: historical paired data, full recall certification, hosted execution, and game-day acceptance remain open. |

## Combined-yard data accounting

The current postgame grader previously constructed 3,747 combined-yard rows by adding two marginal quantile grids as if their samples were independent. That does not preserve within-player rushing/receiving correlation. After this change, a rebuild with price-lines isolated (the odds-history clean CSV is missing on this branch) yields 16,882 total forecast-market rows and **0 combined-yard forecast rows**. The stored learning ledger remains unchanged at 7,107 historical grades; the grader does not retroactively rewrite those append-only records. Authentic combined-yard forecast recovery remains outstanding.

`POSTGAME_PAIRED_DRAWS` can provide a long-form archive, but each player/game/method/scenario/execution needs complete paired trial rows, stable GSIS IDs, pre-kickoff timestamps, seed, input SHA-256 and code SHA. The repository does not currently contain the required archive. A historical replay may be added later only by rerunning the archived pregame inputs and labeling it a replay; it must not be called an original forecast.

## Tests executed

Environment: `/private/tmp/nfl-intel-venv/bin/python` with `PYTHONPATH=.`.

- `pytest -q -p no:cacheprovider postgame_review/tests/test_combined_yards.py postgame_review/tests/test_postgame_review.py tests/test_learning_memory.py tests/test_gamebook_intelligence.py engines/sim_v7/tests/test_lesson_chronology.py` — **38 passed** before the broad integration run identified stale expectations that legacy active lessons applied. Those assertions were corrected to require zero weight and an explicit rejection reason.
- `pytest -q -p no:cacheprovider engines/sim_v7/tests/test_exact_team_scores.py engines/sim_v7/tests/test_calibration_gate_integrity.py engines/sim_v7/tests/test_operational_bias_refusal.py engines/sim_v7/tests/test_acceptance_receipt.py engines/sim_v7/tests/test_gr_integer_drives.py` — **37 passed**.
- Broad `pytest -q -p no:cacheprovider engines/sim_v7/tests tests/test_learning_memory.py tests/test_gamebook_intelligence.py postgame_review/tests` — **239 passed** on final rerun. The earlier 237/2 run exposed stale application expectations; corrected the assertions and refined rejection reason ordering, then reran successfully.
- `compileall` for changed Python modules — **passed**.
- `git diff --check` — **passed** before branch publication.

## Game-day source state

Official Patriots injury report dated Wednesday Dec. 9 lists Drake Maye out (fibula); Tommy DeVito full practice with no game status. Minnesota lists Myles Price, Isaiah Rodgers and Andrew Van Ginkel out; Blake Cashman questionable despite full practice. Full participation is not evidence of full workload. Official kickoff is 8:15 PM ET / 7:15 PM CT. Final inactives and a verified point-in-time weather/market snapshot still need a pre-kickoff refresh.

The checked-in intelligence packet’s forecast lock is Dec. 9 at 12:00 UTC and its pinned source cutoff is Nov. 24. It predates the final injury report and is not a current-input forecast. No baseline/learning pair should be frozen from it.

## Remaining executable work

1. Add a writer-side paired-draw export from new SIM V7 runs; do not reconstruct historical dependence from quantiles.
2. Expand recall certification across all six engines and every production publication route without overlapping PR #246.
3. Wait for Grok’s GR/Bias/Render changes, then independently execute the full transition, calibration, nine-cell and hosted persistence tests.
4. Refresh game-day inputs and only lock baseline/learning forecasts if the full gates are met.

