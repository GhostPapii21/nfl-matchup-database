# Open PR reconciliation, 2026-12-02 (research only; nothing merged)

Method: every open PR head in #189-#200 was fetched by exact SHA and merged, one after another, onto this branch
(`claude/project-thread-2nkbae`, itself main `6650b60` + round 3 + the personnel hook) in a scratch worktree. Conflicts
were resolved there only to test the combination; **no PR branch was changed and nothing was merged into main.**
The combined regression suite was then run on that merged tree (results below).

| PR | head | scope | merges onto this branch | GitHub checks at head | note |
|---|---|---|---|---|---|
| #191 | 9fe2aa8 | point-in-time starting-QB resolver + 5 Week-13 QB configs | **conflict** in `engines/sim_v7/cli.py` (additive: its `--as-of/--qb-scenario-file` vs this branch's `--personnel`) | offline-tests not reported | resolution keeps both arguments; three hunks, no logic overlap. Covers all of P4: BUF-NE confirmed, SF-NYG Purdy / Mac Jones conditional, PHI-ARI Beck / Slovis conditional, no weights |
| #192 | 9aba9e4 | quantile archive + lagged tail features (tools/) | clean | offline-tests fail (inherited from main, see below) | no overlap with engines |
| #193 | 430fabe | readiness from official evidence | clean alone; **conflicts with #198** | green | #193 and #198 rewrite the same `evaluation/readiness.py`; they are alternatives, not a stack |
| #194 | 2d2cdec | personnel ledger contract | clean | inherited fail | contract only, not wired to engines. This branch's `--personnel` JSON is the engine-side carrier; an adapter ledger snapshot -> personnel JSON is the integration step |
| #196 | 88b9c73 | DOOE ru_maxrss on macOS | clean | inherited fail | |
| #197 | 734fb3f | checkpointed local research workflow CLI | clean | inherited fail | stand-alone `research_workflow/`; it does not call sim_v7/spatial/DOOE (says so). Integration with the canonical runner = have its per-game stage call `engines.board_feed run` (or the three engine CLIs) behind its checkpoint; not done here because #197 is unreviewed |
| #198 | a9f64ab | readiness re-derived from live lock evidence | clean alone; **conflicts with #193** | **green** | fixes main's only failing test (below). Test merge took #198's version |
| #200 | cc3786a | defensive 12-zone heatmap export | clean | inherited fail | |
| #189 | (claude) | boom-signal research | clean | inherited fail | research folder only |

## Main is red, and why

`offline-tests` on main `6650b60` fails one test: `evaluation/tests/test_readiness.py:97`, `assert 19 == 14`
(a stored expected count of pristine games; 19 verified games now exist). Every PR based on main inherits that failure.
#198 (and #193) replace the stale count with a derivation from the lock/score artifacts; #198's head is green.
So "CI green" cannot be claimed for main or for any PR except #193/#198 until one of them merges.

## Regression results (run 2026-12-02, this container)

| tree | result |
|---|---|
| this branch (main + round 3 + hook), engines/{sim_v7,spatial,dooe,equations} | 208 passed, 1 skipped |
| this branch, dashboard + evaluation + pipeline + tools | 317 passed, **1 failed**: `test_readiness.py:97` (19 == 14), the same failure main has |
| all PRs merged as above (#191 resolved, #198 over #193) | 581 passed, 1 skipped, **5 failed**, 1 deselected (below). The readiness failure is gone (#198) |
| #191 at its exact head 9fe2aa8 | the same 5 failures plus the deselected one, so none come from the merge |

Two defects found in #191 (draft, so for its author):

1. `test_week13_qb_scenarios.py` (5 cases) fails at #191's own head: its locked scenario inputs declare the
   2026-12-01T11:05Z roster snapshot (sha 7b9f59ca...) but every Week-13 board already carried the 2026-12-02T12:08Z
   roster (sha 83463e87...) from the 12:12Z packet refresh, so its own guard raises `QB_SCENARIO_ROSTER_HASH_MISMATCH`.
   The five configs cannot run on current main until they are re-locked.
2. `test_sim_v7.py::test_deterministic_seed` fails at #191's head (and pytest then spends >25 min diffing the JSON,
   which is why its offline-tests check never reports). Same seed, same draws, but `input_hash` differs between runs:
   with no `--as-of`, the personnel cutoff defaults to the wall clock and goes into the hash. Fix: leave the
   execution time out of `input_hash` when as-of is not given, or have the test pass a fixed as-of.

Because of (1), the Sunday QB branches were run on this branch through `--personnel` (same QBs, same evidence,
starter override + exclusion): `research/sunday_w13_2026-12-06/`.

## Duplicate-module check

No two PRs add the same module. The only shared files are `engines/sim_v7/cli.py` (#191 and this branch, additive) and
`evaluation/readiness.py` (#193 vs #198, competing). Round-3 code lives in new files `engines/equations/{eq_w3,eq_x3,tiers_r3,flags_r3}.py`
and reuses rounds 1-2 (`common`, `eq_w`, `eq_x`); nothing in rounds 1-2 was rebuilt.

## Suggested merge order (needs Rico's OK; nothing auto-merged)

1. #198 (fixes main's red test; close #193 as superseded or fold its official-gamebook checks into #198).
2. #196, #200, #192 (independent tools).
3. #191, then this branch (resolve the cli.py hunk by keeping both argument sets, as tested).
4. #194, then an adapter so the ledger feeds `--personnel`.
5. #197 once it calls the engines.

## Update 18:50 UTC: main moved

Rico merged #191, #192, #196, #198 and #200 into main. This branch merged main (e377724), keeping both the
QB-resolver arguments and `--personnel`; the `--personnel` starter override now also replaces the board's stable QB id.
Suite on the merged branch (dashboard, dooe, equations, sim_v7, spatial, evaluation, pipeline, tools):
**562 passed, 1 skipped, 5 failed**. The 5 are #191's `test_week13_qb_scenarios.py` roster-hash cases, which fail on
main the same way (its locked inputs need re-locking to the current board roster). The determinism hang is fixed
here by pinning the as-of in `test_deterministic_seed` (7/7 pass); main still has it.
