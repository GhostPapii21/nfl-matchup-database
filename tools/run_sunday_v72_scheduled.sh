#!/usr/bin/env bash
# Research-only scheduled Sunday V7.2 runner (no GitHub Actions).
set -Eeuo pipefail
cd "$(dirname "$0")/.."
SLATE="2026-11-29"
if [[ "${V72_FORCE:-0}" != "1" && "$(date -u +%F)" != "$SLATE" ]]; then
  echo "NOT_DUE: scheduled one-day research run for $SLATE only"
  exit 0
fi
OUT="${V72_OUT:-/tmp/sim-v72-sunday-2026-11-29}"
N="${V72_N:-100000}"
mkdir -p "$OUT/out"
echo "START repo=$(git rev-parse HEAD) utc=$(date -u +%FT%TZ) n=$N"
python -m pytest -q engines/sim_v7/tests sunday/tests/test_v7_schedule_ngs_acceptance.py
python tools/refresh_game_weather.py --slate "$SLATE" --out "$OUT/weather_refresh.json"
if python tools/refresh_sharp_public_2026.py --out data/coverage/sharp_public_team_scouting_2026.json; then
  echo "SHARP_PUBLIC_2026=CAPTURED"
else
  echo "WARNING: SHARP_PUBLIC_2026=UNAVAILABLE; source gate will remain MISSING"
fi
# Free public sportsbook retrieval is best-effort: provider blocks, missing props,
# and stale quotes are captured as gaps, not silently treated as a successful refresh.
python tools/refresh_fanduel_draftkings.py --slate "$SLATE" --fetch --fetch-timeout "${V72_PRICE_FETCH_TIMEOUT:-210}" --out "$OUT/book_refresh.json"
python -m tools.capture_market_books --slate "$SLATE" --out "$OUT/market_snapshot.json"
# Durable bookmaker history is optional until a database connection and
# the psycopg driver are installed. Never claim CLV has been captured when
# the worker's temporary disk is the only copy.
if ! python -m tools.persist_market_quotes --input "$OUT/market_snapshot.json" --out "$OUT/market_storage.json" --sport NFL; then
  echo "WARNING: MARKET_HISTORY_DB_WRITE_FAILED; market_storage.json records the gap"
fi
python -m engines.sim_v7.cli smoke --game 2026_12_NO_CIN
python -m engines.sim_v7.cli run --slate "$SLATE" --n "$N" --out "$OUT/out"
mapfile -t GAMES < <(python - <<'PY'
import glob,json,os
out=[]
for p in glob.glob("dashboard/data/2026_*.json"):
    try:
        if json.load(open(p))["game"]["date"] == "2026-11-29":
            out.append(os.path.basename(p)[:-5])
    except (ValueError,KeyError,OSError):
        pass
print(*sorted(set(out)),sep="\n")
PY
)
if [[ "${#GAMES[@]}" -ne 10 ]]; then
  echo "REFUSED: expected ten Sunday game boards, found ${#GAMES[@]}" >&2
  exit 3
fi
python tools/verify_v72_slate.py --dir "$OUT/out" --games "${GAMES[@]}" --n "$N" --summary "$OUT/verification.json"
python tools/audit_missing_feeds.py --dir "$OUT/out" --games "${GAMES[@]}" --weather-audit "$OUT/weather_refresh.json" --out "$OUT/missing_feeds.json"
echo "RESEARCH_ONLY_NOT_PROJECTION_READY; WEATHER_REFRESH_AUDIT=$OUT/weather_refresh.json"
cat "$OUT/verification.json"
