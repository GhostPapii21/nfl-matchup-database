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
# The mandatory dual-board path preserves partial research and refuses unready native runs.
# Report the gate separately so an incomplete matchup cannot erase successful learning-state persistence.
if [ "$refresh" -eq 0 ]; then
  bash tools/run_dual_board_slate.sh "$SLATE" "${GHOST6_DUAL_BOARD_OUT:-$OUT/dual_boards}"
  board_exit=$?
  echo "DUAL_BOARD_STAGE_EXIT=$board_exit"
  if [ "$board_exit" -ne 0 ] && [ "$board_exit" -ne 3 ]; then echo "DUAL_BOARD_RESEARCH_ONLY_NOT_CERTIFIED"; fi
fi
mkdir -p "$OUT/sim"
python -m tools.autonomous_engine_adapters --slate "$SLATE" --sim-dir "$OUT/sim" --out "$OUT/audit.json" || exit 3
python - "$OUT/audit.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print(json.dumps({"market_games":len(d["markets"]),"books":sorted({b for g in d["markets"] for b in g.get("books_seen",[])}),"football":d["football"],"projection_ready":False}))
PY
exit "$refresh"
