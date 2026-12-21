#!/usr/bin/env bash
set -uo pipefail
export PYTHONPATH="$PWD"
python -m tools.phase1_film_gamebook_learning || exit 5
OUT=$(mktemp -d)
python -m pytest -q tests/test_autonomous_learning.py tests/test_autonomous_engine_adapters.py tests/test_learning_memory.py tests/test_qb_learning.py tests/test_gradient_adapt.py tests/test_gamebook_intelligence.py tests/test_big_game_study.py tests/test_player_tier_study.py tests/test_target_share_study.py tests/test_throw_location_study.py tests/test_defense_side_study.py tests/test_pregame_board.py tests/test_player_allowed.py tests/test_team_identity.py tests/test_clearance_study.py tests/test_defense_rankings.py tests/test_forecast_accuracy.py tests/test_positional_memory.py || exit 1
bash tools/persist_learning_state.sh restore || exit 7
python -m tools.verify_durable_store check --env render
python -m tools.verify_durable_store stalled
python -m tools.run_learning_cycle --ledger research/learning_memory/ledger.json || exit 6
python -m learning.build_lessons_store --repo-only || echo "LESSON_STORE_BUILD_FAILED"
python -m tools.verify_durable_store mark --env render
# Ghost6 continuity marker (writer "render" via RENDER_SERVICE_ID); saved to data/learning-state with the journal.
python -m ghost6 continuity-marker || echo "GHOST6_MARKER_FAILED"
python -m ghost6 health >/dev/null 2>&1 || echo "GHOST6_HEALTH_FAILED"
bash tools/persist_learning_state.sh save || exit 7
python -m pytest -q engines/sim_v7/tests || exit 2
python -m tools.recalibrate_archived research/book_test_2026-12-02/scored_props.csv || exit 4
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
native=0
audit_root="$OUT/no-native-execution"
if [ -n "${GHOST6_NATIVE_PLAN:-}" ]; then
  if [ -z "${GHOST6_NATIVE_PLAN_SHA256:-}" ] || [ -z "${GHOST6_NATIVE_OUT:-}" ] || [ -e "$GHOST6_NATIVE_OUT" ]; then
    echo "NATIVE_STATUS=REFUSED_MISSING_PIN_OR_RETAINED_OUTPUT"
    native=8
  else
    python -m tools.run_week15_native_plan --plan "$GHOST6_NATIVE_PLAN" \
      --plan-sha256 "$GHOST6_NATIVE_PLAN_SHA256" --out "$GHOST6_NATIVE_OUT"
    native=$?
    if [ -f "$GHOST6_NATIVE_OUT/native_plan_receipt.json" ]; then
      audit_root="$GHOST6_NATIVE_OUT"
      export GHOST6_OPERATIONAL_EVIDENCE_DIR="$GHOST6_NATIVE_OUT"
    fi
    echo "NATIVE_EXIT=$native"
  fi
else
  echo "NATIVE_STATUS=NOT_CONFIGURED"
fi
python -m tools.autonomous_engine_adapters --slate "$SLATE" --native-root "$audit_root" --out "$OUT/audit.json" || exit 3
python - "$OUT/audit.json" <<'PY'
import json,sys
from dashboard.operational_status import load
d=json.load(open(sys.argv[1]))
ops = {}
for item in d["football"]:
    try:
        board = load(item["game_id"])
    except (ValueError, KeyError, TypeError):
        continue
    ops[item["game_id"]] = board["statuses"]
print(json.dumps({"market_games":len(d["markets"]),"books":sorted({b for g in d["markets"] for b in g.get("books_seen",[])}),"football":d["football"],"operational_statuses":ops,"projection_ready":False}))
PY
if [ "$native" -ne 0 ]; then exit "$native"; fi
exit "$refresh"
