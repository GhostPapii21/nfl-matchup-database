# Execution receipt — PR #207 data refresh follow-up

PR #207 is already merged; this report documents the separate, current-main follow-up.

## Revision and sources

- Base main: `8360d15c86897302643337bc2ac7b8248627a445` (fetched and merged on Dec. 10, 2026).
- Local integration branch: `research/pr207-current-data-20261210`.
- Published follow-up branch: `research/pr207-refresh-0d32ff5a-20261210`.
- Source inventory and SHA-256 values: `engines/spatial/DATA_MANIFEST.json` and each NGS `.provenance.json`.
- Pregame spatial input cutoff: exclusive `game_date < 2026-12-10`.
- PBP output includes regular-season games through Week 13 (last game date Dec. 7); no Week 14 game outcome is included.
- NGS receiving/passing source release modified Dec. 9 22:20 UTC, pulled Dec. 10 05:09 UTC; 2026 regular season Weeks 1–13.
- Weekly roster snapshot includes Week 14 roster rows but was pulled before Week 14 games; these rows are not game outcomes.

## Profile build

Command:

```sh
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 /private/tmp/nfl-intel-venv/bin/python \
  -m engines.spatial.profiles --cutoff 2026-12-10 --season 2026 \
  --out research/pr207_current_data_2026-12-10/spatial
```

Generated `coverage_manifest.json` reports 32 defenses, 173 QBs, 154,544 QB-zone rows, 1,061 QB-response rows, 13,748 targeted-route rows, 4,667 receiver profiles, 84,787 defense-zone rows and 224 defense-tendency rows. The current season has 14,120 dropbacks / 11,993 targets in the source window.

2026 evidence coverage: FTN blitz charting 87.8%; measured pressure 0%; man/zone or shell coverage 0%; complete route participation 0%; NGS play-level time-to-throw 0%. 2026 NGS player-week aggregates provide passing time-to-throw/CPOE and receiver separation/cushion/air-yard/YAC summaries. These aggregates do not establish play-level routes, coverage assignments or pressure origin.

The source manifest distinguishes `historical_complete` from current-feed freshness while retaining retrieval age. The final build was run after that correction; current-feed timestamps, hashes and freshness remain in the generated manifest. Focused tests validate the result.

## Regression tests

Focused command:

```sh
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 /private/tmp/nfl-intel-venv/bin/python \
  -m pytest -q -p no:cacheprovider \
  engines/spatial/tests/test_current_week13_inputs.py \
  engines/sim_v7/tests/test_rb_v3_flag.py \
  dashboard/tests/test_rb_equations.py dashboard/tests/test_rb_equations_v3.py
```

Result: **35 passed** (Dec. 10, 2026). This was run after the canonical PBP path, NGS source refresh, manifest provenance and RB-V3 correction were in place.

Compilation and whitespace validation:

```sh
PYTHONPATH=. /private/tmp/nfl-intel-venv/bin/python -m py_compile \
  engines/spatial/data.py engines/spatial/profiles.py engines/sim_v7/engine.py \
  engines/spatial/tests/test_current_week13_inputs.py engines/sim_v7/tests/test_rb_v3_flag.py
git diff --check
```

Result: exit 0.

Complete offline suite:

```sh
PATH=/private/tmp/nfl-intel-venv/bin:$PATH PYTHONPATH=. bash scripts/test_offline.sh
```

Result on main `5eb874069db4156b42d1c84114d8641b76a38eeb`: **exit 0; `test_offline: all suites passed`**. The script reports expected skips for unavailable local-only inputs, including saved quote CSVs and one uncached 2026 play-by-play fixture. Main advanced to `8360d15c86897302643337bc2ac7b8248627a445` after this run; the focused refresh and engine suites below were rerun after that merge.

Engine-specific suite (SciPy 1.18.1 installed only in `/private/tmp/nfl-intel-venv` after the clean environment initially failed collection; no project dependency files changed):

```sh
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 /private/tmp/nfl-intel-venv/bin/python \
  -m pytest -q -p no:cacheprovider engines/spatial/tests engines/sim_v7/tests
```

The latest-main engine suite completed successfully after the RB-V3 allocation path was aligned with the current `fill_reserve` contract. Result: **237 passed, 3 warnings**. The earlier failures observed against an older main baseline were not reproduced on the current baseline.

After main advanced to `8360d15c86897302643337bc2ac7b8248627a445`, the refresh-specific suite completed with **35 passed** and the spatial/SIM V7 engine suite completed with **237 passed, 3 warnings**. The full offline suite had completed with exit 0 immediately before that advance, on `5eb874069db4156b42d1c84114d8641b76a38eeb`; it was not rerun after `8360d15` because that upstream change was unrelated research and forecast material.

Refresh-specific command on `8360d15c86897302643337bc2ac7b8248627a445`:

```sh
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 /private/tmp/nfl-intel-venv/bin/python -m pytest -q -p no:cacheprovider engines/spatial/tests/test_current_week13_inputs.py engines/sim_v7/tests/test_rb_v3_flag.py dashboard/tests/test_rb_equations.py dashboard/tests/test_rb_equations_v3.py
```

Result: **35 passed in 6.45s**. Engine suite result: **237 passed, 3 warnings in 133.24s**. `git diff --check` passed after the merge.

## Scope safeguards

RB-V3 remains opt-in and default-off. Legacy MC defaults and `projection_ready` were not changed. Profile outputs are descriptive research artifacts and do not modify forecasts or production weights. Full offline validation was performed before the last upstream main advance; after the advance, the engine suite and refresh-specific tests were rerun. No production forecasts or weights were changed.
