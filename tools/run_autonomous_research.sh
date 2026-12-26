#!/usr/bin/env bash
# Daily learning run: GitHub Actions (.github/workflows/autonomous-learning.yml) or the Render cron. Every stage writes a receipt (tools/execution_receipts.py), and the run ends with one line:
#   PRODUCTION_CERTIFICATION=ELIGIBLE|BLOCKED
# A failed continuity check or a lesson store that could not be rebuilt blocks certification. Research still continues,
# and says so. Exit codes: 1 tests, 2 sim tests, 3 engine audit, 4 calibration, 5 film gamebook, 6 learning cycle,
# 7 durable state, 8 finished but continuity, the lesson store or durable artifacts failed; otherwise the refresh code.
set -uo pipefail
export PYTHONPATH="$PWD"
if [ "${GITHUB_ACTIONS:-}" = true ]; then LEARNING_ENV=github; else LEARNING_ENV=render; fi
export GHOST6_RUN_ID="${GHOST6_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$LEARNING_ENV}"
OUT=$(mktemp -d)
OPERATIONAL_FAILURE=0
stage() { python -m tools.execution_receipts run "$@"; }

# Learning is saved once, right after the learning cycle. Receipts and game bundles are made later, so they need their
# own restore + save. restore first: it takes whatever another environment saved meanwhile. It also brings back this
# run's receipt as it was at the previous publish, so the current one is kept aside and put back before saving.
RECEIPT="research/learning_state/execution_receipts/$GHOST6_RUN_ID.json"
publish() {
  local n
  if [ -f "$RECEIPT" ]; then cp "$RECEIPT" "$OUT/receipt.json"; fi
  for n in 1 2 3; do
    if bash tools/persist_learning_state.sh restore && { [ ! -f "$OUT/receipt.json" ] || { mkdir -p "$(dirname "$RECEIPT")" && cp "$OUT/receipt.json" "$RECEIPT"; }; } \
       && bash tools/persist_learning_state.sh save; then
      echo "DURABLE_PUBLISH=OK attempt=$n what=$1"; return 0
    fi
    echo "DURABLE_PUBLISH=RETRY attempt=$n what=$1"; sleep $((n * 10))
  done
  echo "DURABLE_PUBLISH=FAILED what=$1"
  return 1
}

on_exit() {
  local rc=$?
  trap - EXIT
  python -m tools.execution_receipts finish --exit-code "$rc" --expect continuity_check --expect learning_cycle \
    --expect lesson_store --expect learning_state_save --expect game_bundles || true
  if [ -n "${LEARNING_STATE_TOKEN:-}" ]; then publish run_receipt || { [ "$rc" -ne 0 ] || rc=8; }; fi
  exit "$rc"
}
trap on_exit EXIT

stage --component film_gamebook --certifies -- python -m tools.phase1_film_gamebook_learning || exit 5
stage --component learning_tests --certifies -- python -m pytest -q tests/test_autonomous_learning.py tests/test_autonomous_engine_adapters.py tests/test_learning_memory.py tests/test_qb_learning.py tests/test_gradient_adapt.py tests/test_gamebook_intelligence.py tests/test_big_game_study.py tests/test_player_tier_study.py tests/test_target_share_study.py tests/test_throw_location_study.py tests/test_defense_side_study.py tests/test_pregame_board.py tests/test_player_allowed.py tests/test_team_identity.py tests/test_clearance_study.py tests/test_defense_rankings.py tests/test_forecast_accuracy.py tests/test_positional_memory.py tests/test_production_safety.py || exit 1
stage --component learning_state_restore --certifies --retries 2 --output research/learning_memory/ledger.json -- bash tools/persist_learning_state.sh restore || exit 7
# Strict: an unproven round trip blocks certification. Research goes on so the evidence is still collected.
stage --component continuity_check --certifies --output research/learning_state/continuity.json -- python -m tools.verify_durable_store check --env "$LEARNING_ENV" --strict || OPERATIONAL_FAILURE=1
python -m tools.verify_durable_store stalled
stage --component learning_cycle --certifies --output research/learning_memory/ledger.json -- python -m tools.run_learning_cycle --ledger research/learning_memory/ledger.json || exit 6
stage --component lesson_store --certifies --input research/learning_memory/ledger.json --output learning/lessons_store/lessons_shadow.json -- python -m tools.lesson_store_guard build || OPERATIONAL_FAILURE=1
# Which lessons reach a number in the coming week's simulations, and why the others do not.
WEEK=$(python -c "from datetime import datetime, timezone; from ghost6.core import parse_ts; from ghost6.schedule import catalog; now=datetime.now(timezone.utc); n=min((g.kickoff_utc, k) for k, g in catalog().items() if g.kickoff_utc and parse_ts(g.kickoff_utc) > now); print(*n[1].split('_')[:2])") || WEEK=""
if [ -n "$WEEK" ]; then
  stage --component lesson_application --output research/learning_state/lesson_application.json -- python -m postgame_review.lesson_application --season "${WEEK% *}" --week "${WEEK#* }" --out research/learning_state/lesson_application.json || echo "LESSON_APPLICATION_TRACE_FAILED"
fi
python -m tools.verify_durable_store mark --env "$LEARNING_ENV"
# Ghost6 continuity marker (writer "render" via RENDER_SERVICE_ID, GHOST6_WRITER_ID on GitHub Actions); saved to data/learning-state with the journal.
stage --component ghost6_continuity_marker -- python -m ghost6 continuity-marker || echo "GHOST6_MARKER_FAILED"
python -m ghost6 health >/dev/null 2>&1 || echo "GHOST6_HEALTH_FAILED"
# What the finished games say about our saved pregame decisions. Observations only: nothing here changes a model.
stage --component decision_learning --output research/learning_state/decision_learning -- python -m engines.intelligence.learn pending --season "${WEEK% *}" --write || echo "DECISION_LEARNING_FAILED"
# Save today's player lines before kickoff, grade the finished ones and recheck every pattern. Changes no forecast.
stage --component line_results --output research/learning_state/line_results/patterns.json -- python -m engines.intelligence.line_results update --write || echo "LINE_RESULTS_FAILED"
stage --component daily_brain --output research/learning_state/brain/state.json -- python -W ignore -m engines.intelligence.brain run --write --ideas 1 --jobs 1 || echo "DAILY_BRAIN_FAILED"
stage --component learning_state_save --certifies -- bash tools/persist_learning_state.sh save || exit 7
stage --component sim_engine_tests --certifies -- python -m pytest -q engines/sim_v7/tests || exit 2
stage --component calibration_replay --certifies -- python -m tools.recalibrate_archived research/book_test_2026-12-02/scored_props.csv || exit 4
SLATE=$(TZ=America/New_York date +%F)
python -m tools.refresh_fanduel_draftkings --slate "$SLATE" --out "$OUT/refresh.json" --fetch --fetch-timeout 420
refresh=$?
echo "REFRESH_EXIT=$refresh"
# Exit 3 = no dashboard board for today's slate. On a day with no NFL game (most Tuesdays/Wednesdays)
# that is expected, not a failure; on a game day it stays a failure.
if [ "$refresh" -eq 3 ]; then
  SLATE_GAMES=$(python - "$SLATE" <<'PY'
import sys
from ghost6.core import parse_ts
from ghost6.schedule import ET, catalog
print(sum(1 for g in catalog().values()
          if g.kickoff_utc and parse_ts(g.kickoff_utc).astimezone(ET).date().isoformat() == sys.argv[1]))
PY
  ) || SLATE_GAMES=unknown
  if [ "$SLATE_GAMES" = "0" ]; then echo "REFRESH_NO_GAMES_TODAY slate=$SLATE"; refresh=0; fi
fi
if test -f "$OUT/refresh.json"; then cat "$OUT/refresh.json"; fi
# The mandatory dual-board path preserves partial research and refuses unready native runs.
# Report the gate separately so an incomplete matchup cannot erase successful learning-state persistence.
if [ "$refresh" -eq 0 ]; then
  bash tools/run_dual_board_slate.sh "$SLATE" "${GHOST6_DUAL_BOARD_OUT:-$OUT/dual_boards}"
  board_exit=$?
  echo "DUAL_BOARD_STAGE_EXIT=$board_exit"
  if [ "$board_exit" -ne 0 ] && [ "$board_exit" -ne 3 ]; then echo "DUAL_BOARD_RESEARCH_ONLY_NOT_CERTIFIED"; fi
fi
# Durable game bundles: both boards first, saved before any simulation starts (a simulation needs about 1.8 GB, and a
# memory kill must not lose them), then the three 100,000-game methods one game at a time. An incomplete breakdown
# exits 4 and blocks certification; it is not an operational failure.
# On a day without games the next slate is prepared early when it is at most two days away.
BUNDLE_SLATE=$(python -m tools.ghost6_game_bundle next-slate --date "$SLATE" --days 2) || BUNDLE_SLATE=""
echo "BUNDLE_SLATE=${BUNDLE_SLATE:-none}"
if [ -z "$BUNDLE_SLATE" ]; then
  python -m tools.execution_receipts skip --component game_bundles --reason "no unplayed game with a board within two days of $SLATE"
else
  stage --component game_boards --output game_artifacts -- python -m tools.ghost6_game_bundle build --date "$BUNDLE_SLATE" --sims skip
  publish game_boards || OPERATIONAL_FAILURE=1
  stage --component game_bundles --certifies --output game_artifacts \
    --exit-meaning "4=saved, but the breakdown is incomplete; each manifest lists what is missing" -- python -m tools.ghost6_game_bundle build --date "$BUNDLE_SLATE" --sims "${GHOST6_BUNDLE_SIMS:-run}" --full-intelligence --validate
  bundle_exit=$?
  if [ "$bundle_exit" -ne 0 ] && [ "$bundle_exit" -ne 4 ]; then OPERATIONAL_FAILURE=1; fi
fi
mkdir -p "$OUT/sim"
stage --component engine_audit --certifies -- python -m tools.autonomous_engine_adapters --slate "$SLATE" --sim-dir "$OUT/sim" --out "$OUT/audit.json" || exit 3
python - "$OUT/audit.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print(json.dumps({"market_games":len(d["markets"]),"books":sorted({b for g in d["markets"] for b in g.get("books_seen",[])}),"football":d["football"],"projection_ready":False}))
PY
if [ "$refresh" -ne 0 ]; then exit "$refresh"; fi
if [ "$OPERATIONAL_FAILURE" -ne 0 ]; then echo "OPERATIONAL_FAILURE: see the run receipt"; exit 8; fi
exit 0
