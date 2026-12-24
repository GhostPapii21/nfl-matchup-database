#!/usr/bin/env bash
# Run every offline test suite in the repository. Each suite resolves its imports
# relative to its own directory, so they run as separate pytest invocations.
# No network, no data fetch, no model fit. Tests that need local-only inputs
# (saved quote CSVs, optional Outlier exports) report as skipped with the reason.
# Not covered: research/nfl_sim_integration_2026-11-06/integration, an archived
# record bound to the original /workspace paths and file hashes.
#   pip install -r requirements-test.txt && bash scripts/test_offline.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
status=0
run() {
  local dir="$1"; shift
  echo "== $dir"
  ( cd "$ROOT/$dir" && python3 -m pytest -q -p no:cacheprovider -rs "$@" ) || status=1
}
run .                                   test_*.py
run core/period_engine_v0               tests
run core/possession_engine_v0           tests
run data/gamebooks                      tests
run data/scheme_profiles                tests
run data/coverage/positional_allowances_2026 tests
run .                                   pregame/tests
run .                                   dashboard/tests
run .                                   pipeline/tests
run .                                   grading/tests
run data/redistributable/teams          tests
run market_calibration                  tests reviews/test_independent_false_pass.py
run research/nfl_sim_integration_2026-11-06/source_run_gate tests
run .                                   rocket_gate/tests
run .                                   phase15/tests
run .                                   snapshots/tests
run .                                   calibration/tests
run .                                   slips/tests
run .                                   evaluation/tests
run .                                   betmath/tests
run .                                   data_ingest/odds_history/tests
run .                                   data_ingest/odds_backfill/tests
run .                                   market_scanner/tests
run .                                   wf_backtest/tests
run .                                   tests/test_postgame_learning_loop.py
run .                                   model_v1/tests
run .                                   sweetspot/tests
run .                                   engines/coverage_map/tests
run .                                   engines/intelligence/tests
# The native SIM V7 tests contain data-backed draw-sensitivity checks for
# defensive profiles and the RB_V3 allocation flag. Keep them in CI.
run .                                   engines/sim_v7/tests
run . tools/tests/test_dual_board_data.py tools/tests/test_dual_board_gate.py tools/tests/test_dual_board_pbp.py tools/tests/test_ghost6_dual_board_render.py tools/tests/test_spatial_v4_gate.py tools/tests/test_dual_board_interactive.py tools/tests/test_dual_board_template_lock.py ghost6/tests/test_dual_board_learning.py
run .                                   tests --ignore=tests/test_postgame_learning_loop.py
# Needs requirements-ghost6.txt. .github/workflows/ghost6-ci.yml installs it and always runs this suite.
if python3 -c "import graphql" 2>/dev/null; then
  run .                                 ghost6/tests --ignore=ghost6/tests/test_dual_board_learning.py
else
  echo "== ghost6/tests NOT RUN: pip install -r requirements-ghost6.txt"
fi
[ "$status" = 0 ] && echo "test_offline: all suites passed" || echo "test_offline: FAILURES above"
exit "$status"
