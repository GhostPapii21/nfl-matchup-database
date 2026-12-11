#!/usr/bin/env bash
set -uo pipefail
export PYTHONPATH="$PWD"
python -m tools.phase1_film_gamebook_learning || exit 5
OUT=$(mktemp -d)
python -m pytest -q tests/test_autonomous_learning.py tests/test_autonomous_engine_adapters.py tests/test_learning_memory.py tests/test_qb_learning.py tests/test_gradient_adapt.py tests/test_gamebook_intelligence.py tests/test_big_game_study.py tests/test_player_tier_study.py tests/test_target_share_study.py tests/test_throw_location_study.py tests/test_defense_side_study.py tests/test_pregame_board.py tests/test_player_allowed.py tests/test_team_identity.py tests/test_clearance_study.py tests/test_defense_rankings.py tests/test_forecast_accuracy.py || exit 1
# Optional operator-provisioned, already mounted directory. Never advertise persistence
# when running on ephemeral cron storage; always emit the receipt before later tests.
if [[ -n "${LEARNING_STATE_DIR:-}" ]]; then
    [[ -d "$LEARNING_STATE_DIR" && -w "$LEARNING_STATE_DIR" && "$LEARNING_STATE_DIR" = /* ]] || exit 6
    mountpoint -q "$LEARNING_STATE_DIR" || exit 6
    (
        flock -w 30 9 || exit 6
        [[ -f "$LEARNING_STATE_DIR/ledger.json" ]] || cp research/learning_memory/ledger.json "$LEARNING_STATE_DIR/ledger.json" || exit 6
        python -m tools.run_learning_cycle --ledger "$LEARNING_STATE_DIR/ledger.json" --receipt "$OUT/learning-receipt.json"
    ) 9>"$LEARNING_STATE_DIR/.lock"
    cycle=$?
else
    python -m tools.run_learning_cycle --ledger research/learning_memory/ledger.json --receipt "$OUT/learning-receipt.json"
    cycle=$?
fi
if [[ -f "$OUT/learning-receipt.json" ]]; then cat "$OUT/learning-receipt.json"; fi
(( cycle == 0 )) || exit 6
python -m pytest -q engines/sim_v7/tests || exit 2
python -m tools.recalibrate_archived research/book_test_2026-12-02/scored_props.csv || exit 4
SLATE=$(TZ=America/New_York date +%F)
python -m tools.refresh_fanduel_draftkings --slate "$SLATE" --out "$OUT/refresh.json" --fetch --fetch-timeout 420
refresh=$?
echo "REFRESH_EXIT=$refresh"
if test -f "$OUT/refresh.json"; then cat "$OUT/refresh.json"; fi
mkdir -p "$OUT/sim"
python -m tools.autonomous_engine_adapters --slate "$SLATE" --sim-dir "$OUT/sim" --out "$OUT/audit.json" || exit 3
python - "$OUT/audit.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print(json.dumps({"market_games":len(d["markets"]),"books":sorted({b for g in d["markets"] for b in g.get("books_seen",[])}),"football":d["football"],"projection_ready":False}))
PY
exit "$refresh"
