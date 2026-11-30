#!/usr/bin/env bash
# Single-trigger NFL research orchestra: all 10 games and every evidence module.\n# Fail-closed execution manifest, no GitHub Actions. Research only.
set -Eeuo pipefail
trap 'rc=$?; echo "SUNDAY_PIPELINE_ERROR line=$LINENO status=$rc command=$BASH_COMMAND" >&2' ERR
trap 'rc=$?; echo "SUNDAY_PIPELINE_EXIT_STATUS=$rc"' EXIT
cd "$(dirname "$0")/.."
SLATE="${V72_SLATE:-$(date -u +%F)}"
if [[ "${V72_FORCE:-0}" != "1" && "$(date -u +%F)" != "$SLATE" ]]; then
  echo "NOT_DUE: scheduled one-day research run for $SLATE only"
  exit 0
fi
OUT="${V72_OUT:-/tmp/sim-v72-$SLATE}"
N="${V72_N:-100000}"
mkdir -p "$OUT/out"
echo "START repo=$(git rev-parse HEAD) utc=$(date -u +%FT%TZ) n=$N"
python -m pytest -q engines/sim_v7/tests engines/spatial/tests engines/dooe/tests pipeline/tests evaluation/tests/test_readiness.py sunday/tests/test_v7_schedule_ngs_acceptance.py tools/tests/test_monday_market_capture.py tools/tests/test_monday_market_lock.py tools/tests/test_emit_monday_research_summary.py tools/tests/test_monday_weather_refresh.py tools/tests/test_monday_market_vs_model.py tools/tests/test_monday_market_player_aliases.py tools/tests/test_research_probability_audit.py tools/tests/test_compare_official_inactives_rerun.py tools/tests/test_research_line_thresholds.py tools/tests/test_exact_line_probability_board.py tools/tests/test_probability_certification_audit.py
# An actual 32-defense, 13-zone export is mandatory; never substitute fixture rows.
python -m tools.research_probability_audit --lock research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json --calibration engines/sim_v7/calibration_v7.json --out "$OUT/probability_calibration_evidence.json"
python -m engines.spatial.export_defenses --cutoff "$SLATE" --out "$OUT/defenses_32x13_3windows.json"
python - "$OUT/defenses_32x13_3windows.json" <<'PY'
import json,sys,hashlib
p=sys.argv[1]; d=json.load(open(p)); rows=d.get("rows",[])
if len(rows)!=1248 or len({r["team"] for r in rows})!=32 or len({r["zone"] for r in rows})!=13:
    raise SystemExit("REFUSED: incomplete historical defensive field-zone export")
print("HISTORICAL_DEFENSE_EXPORT_VALIDATED rows=1248 sha256="+hashlib.sha256(open(p,"rb").read()).hexdigest())
PY
# Freeze directional offense-vs-defense diagnostics before simulated forecasts.
# This records coverage destination and rushing lanes, but never invents pass-rush entry sides.
python -m tools.pregame_directional_defense --slate "$SLATE" --out "$OUT/pregame_directional_defense.json"
python -m tools.defender_prop_opportunity --slate "$SLATE" --out "$OUT/defensive_prop_candidates.json"
python -m tools.walkforward_breakout_research --out "$OUT/breakout_prior_game_backtest.json"
# Research-only breakout ceiling and route archetype watch, not a replacement
# for the SIM probability/market-price engine until out-of-time calibrated.
python -m tools.offensive_role_ceiling_research --slate "$SLATE" --out "$OUT/offensive_ceiling_opportunity.json"
python -m unittest -q tools.tests.test_pregame_directional_defense tools.tests.test_defensive_backtest tools.tests.test_offensive_role_ceiling_research
echo "PHASE_WEATHER_START"
python tools/refresh_game_weather.py --slate "$SLATE" --out "$OUT/weather_refresh.json"
echo "PHASE_WEATHER_END"
echo "PHASE_SHARP_PUBLIC_START"
if python tools/refresh_sharp_public_2026.py --out data/coverage/sharp_public_team_scouting_2026.json; then
  echo "SHARP_PUBLIC_2026=CAPTURED"
else
  echo "WARNING: SHARP_PUBLIC_2026=UNAVAILABLE; source gate will remain MISSING"
fi
echo "PHASE_SHARP_PUBLIC_END"
# Free public sportsbook retrieval is best-effort: provider blocks, missing props,
# and stale quotes are captured as gaps, not silently treated as a successful refresh.
echo "PHASE_BOOK_REFRESH_START"
if python tools/refresh_fanduel_draftkings.py --slate "$SLATE" --fetch --fetch-timeout "${V72_PRICE_FETCH_TIMEOUT:-210}" --out "$OUT/book_refresh.json"; then
  python -c 'import json,sys; v=json.load(open(sys.argv[1])); print("BOOK_REFRESH_PROVIDER_STATUS="+str((v.get("fetch") or {}).get("status","UNKNOWN")));print("BOOK_REFRESH_QUOTES_UPDATED="+str(v.get("quotes_updated",0)))' "$OUT/book_refresh.json"
else
  echo "WARNING: BOOK_REFRESH_ATTEMPT=FAILED; existing quotes remain timestamped and cannot be called current"
fi
echo "PHASE_BOOK_REFRESH_END"
python -m tools.capture_market_books --slate "$SLATE" --out "$OUT/market_snapshot.json"
# Durable bookmaker history is optional until a database connection and
# the psycopg driver are installed. Never claim CLV has been captured when
# the worker's temporary disk is the only copy.
if ! python -m tools.persist_market_quotes --input "$OUT/market_snapshot.json" --out "$OUT/market_storage.json" --sport NFL; then
  echo "WARNING: MARKET_HISTORY_DB_WRITE_FAILED; market_storage.json records the gap"
fi

# The sole research trigger invokes the full SIM V7.3 engine for every game.
# Engine internally invokes all sources: defense, offense, line/personnel,
# NGS routes, QB contact, FTN true blitz/checkdowns, weather, odds and
# calibration. Continue to receipts even when one game's execution fails.
ENGINE_EXIT=0
mapfile -t GAMES < <(python - "$SLATE" <<'PY'
import glob,json,os,sys
out=[]
for p in glob.glob("dashboard/data/2026_*.json"):
    try:
        if json.load(open(p))["game"]["date"] == sys.argv[1]:
            out.append(os.path.basename(p)[:-5])
    except (ValueError,KeyError,OSError):
        pass
print(*sorted(set(out)),sep="\n")
PY
)
if [[ "${#GAMES[@]}" -eq 0 ]]; then
  echo "REFUSED: expected nonempty slate;, found ${#GAMES[@]}" >&2
  exit 3
fi
# Run each game in a fresh process so allocator and cached data are released.
for gid in "${GAMES[@]}"; do
  echo "ISOLATED_GAME_START=$gid"
  if python -m engines.sim_v7.cli run --game "$gid" --cutoff "$SLATE" --n "$N" --out "$OUT/out" &&
     python -m tools.audit_probability_certification --model "$OUT/out/$gid.sim_v7.json" --market-lock "research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json" --out "$OUT/$gid.calibration_audit.json"; then
    if python -m engines.spatial.slate --frozen "$OUT/out" --games "$gid" --cutoff "$SLATE" --n "$N" --out "$OUT/sp/$gid" &&
       python -m engines.spatial.report --sp "$OUT/sp/$gid" --out "$OUT/sp/$gid/heatmaps.html" &&
       python -m pipeline.dooe_game --game "$gid" --input "$OUT/out/$gid.sim_v7.json" --cutoff "$SLATE" --n "$N" --out "$OUT/dooe/$gid" &&
       python -m pipeline.execution_evidence --game "$gid" --sim-dir "$OUT/out" --sp-dir "$OUT/sp/$gid" --dooe-dir "$OUT/dooe/$gid" | tee "$OUT/$gid.execution_evidence.json" &&
       python -m tools.emit_monday_research_summary --game "$gid" --sim-dir "$OUT/out" --sp-dir "$OUT/sp/$gid" --dooe-dir "$OUT/dooe/$gid" --out "$OUT/$gid.research_summary.json" &&
       python -m tools.compare_monday_market_snapshot --snapshot research/market_snapshots/2026-11-30_CAR_TB_fd_dk_observed_1034ET.json --summary "$OUT/$gid.research_summary.json" --out "$OUT/$gid.market_vs_model.json" &&
       python -m tools.exact_line_probability_board --sim "$OUT/out/$gid.sim_v7.json" --sp "$OUT/sp/$gid/$gid.sp.json" --dooe "$OUT/dooe/$gid/$gid.dooe.json" --market-lock "research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json" --direct-public "research/market_locks/2026-11-30_CAR_TB_direct_public_offers_1752ET.json" --out "$OUT/$gid.exact_line_probs.json"; then
      echo "ISOLATED_GAME_END=$gid status=0"
    else
      ENGINE_EXIT=5
      echo "ISOLATED_GAME_END=$gid extended_pipeline_failed"
    fi
  else
    rc=$?
    ENGINE_EXIT=$rc
    echo "ISOLATED_GAME_END=$gid status=$rc"
  fi
done
echo "ENGINE_EXIT=$ENGINE_EXIT"
# Fail if any of the required 14 modules was omitted from ANY game.
# Distinguish source unavailable (visible gap) from not attempted (failure).
ORCHESTRA_EXIT=0
python -m tools.finalize_sunday_orchestra --dir "$OUT/out" --games "${GAMES[@]}" \
  --out "$OUT/orchestra_manifest.json" || ORCHESTRA_EXIT=$?
echo "ORCHESTRA_EXIT=$ORCHESTRA_EXIT"
VERIFY_EXIT=0
python tools/verify_v72_slate.py --dir "$OUT/out" --games "${GAMES[@]}" \
  --n "$N" --summary "$OUT/verification.json" || VERIFY_EXIT=$?
echo "VERIFY_EXIT=$VERIFY_EXIT"
if [[ "$ENGINE_EXIT" != "0" || "$ORCHESTRA_EXIT" != "0" || "$VERIFY_EXIT" != "0" ]]; then
  echo "REFUSED_ORCHESTRA_COMPLETION engine=$ENGINE_EXIT manifest=$ORCHESTRA_EXIT verify=$VERIFY_EXIT"
  exit 5
fi
python tools/audit_missing_feeds.py --dir "$OUT/out" --games "${GAMES[@]}" --weather-audit "$OUT/weather_refresh.json" --out "$OUT/missing_feeds.json"
echo "RESEARCH_ONLY_NOT_PROJECTION_READY; WEATHER_REFRESH_AUDIT=$OUT/weather_refresh.json"
cat "$OUT/verification.json"
