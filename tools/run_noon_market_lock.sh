#!/usr/bin/env bash
# Fail-closed sportsbook capture for explicit slate, preserving frozen Sunday behavior.
# Render uses UTC. Set NOON_MARKET_SLATE for alternate dates; preserve provider gaps.
set -euo pipefail
cd "$(dirname "$0")/.."
SLATE="${NOON_MARKET_SLATE:-2026-11-29}"
EXPECTED_GAMES="${NOON_MARKET_EXPECTED_GAMES:-1}"
if [[ "$SLATE" == "2026-11-29" && -z "${NOON_MARKET_EXPECTED_GAMES:-}" ]]; then EXPECTED_GAMES=10; fi
NOW_ET="$(TZ=America/New_York date +%F)"
if [[ "${NOON_MARKET_FORCE:-0}" != "1" && "$NOW_ET" != "$SLATE" ]]; then
  echo "NOT_DUE: market price lock scheduled for $SLATE"
  exit 0
fi
OUT="${NOON_MARKET_OUT:-runs/market_lock_${SLATE//-/_}}"
mkdir -p "$OUT"
echo "PRICE_REFRESH_START_UTC=$(date -u +%FT%TZ)"
# A direct sportsbook refusal or timeout must remain an explicit source gap.
if python -m tools.refresh_fanduel_draftkings --slate "$SLATE" \
      --out "$OUT/price_refresh.json" --fetch --fetch-timeout 35; then
  echo "PRICE_REFRESH_ATTEMPT_COMPLETE"
else
  echo "WARNING: sportsbook refresh failed; do not fabricate fresh lines"
fi
echo "PRICE_LOCK_ATTEMPT_UTC=$(date -u +%FT%TZ)"
if ! python -m tools.lock_noon_sportsbook_quotes --boards dashboard/data \
        --slate "$SLATE" --expected-games "$EXPECTED_GAMES" \
        --out "$OUT/noon_market_lock.json"; then
  echo "INCOMPLETE_NOON_LOCK: freshness or game coverage gap; see lock file"
  # Preserve as much evidence as possible in Render run logs.
  test -f "$OUT/noon_market_lock.json" && sha256sum "$OUT/noon_market_lock.json"
  exit 2
fi
sha256sum "$OUT/noon_market_lock.json"
# Optional durable source. The output explicitly says NOT_CONFIGURED when
# the worker has no market-history database connection.
python -m tools.capture_market_books --slate 2026-11-29 \
       --out "$OUT/market_snapshot.json"
if ! python -m tools.persist_market_quotes --input "$OUT/market_snapshot.json" \
        --out "$OUT/market_storage.json" --sport NFL; then
  echo "WARNING: database persistence not confirmed"
fi
echo "NOON_LOCK_COMPLETE_BUT_NO_CALIBRATION_PROMOTION"
