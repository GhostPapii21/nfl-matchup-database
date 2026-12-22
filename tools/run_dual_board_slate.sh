#!/usr/bin/env bash
# Common full-breakdown launcher: always generate both boards; never claim partial as complete.
set -uo pipefail
cd "$(dirname "$0")/.."
SLATE=${1:-$(TZ=America/New_York date +%F)}
OUT=${2:-${GHOST6_DUAL_BOARD_OUT:-/tmp/ghost6-dual-board-runs}}
RUN_ID=${GHOST6_DUAL_BOARD_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)}
[[ "$RUN_ID" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 2
OUT="$OUT/$RUN_ID"
mkdir -p "$OUT"
ARGS=(--date "$SLATE" --baseline run --n 100000 --out-root "$OUT" --no-repo-copy)
if [[ -n ${GHOST6_SPATIAL_INDEX:-} && -n ${GHOST6_SPATIAL_INDEX_SHA256:-} ]]; then
 ARGS+=(--spatial-index "$GHOST6_SPATIAL_INDEX" --spatial-index-sha "$GHOST6_SPATIAL_INDEX_SHA256")
fi
if [[ -n ${GHOST6_OPPORTUNITY_INDEX:-} && -n ${GHOST6_OPPORTUNITY_INDEX_SHA256:-} ]]; then
 ARGS+=(--opportunity-index "$GHOST6_OPPORTUNITY_INDEX" --opportunity-index-sha "$GHOST6_OPPORTUNITY_INDEX_SHA256")
fi
[[ -z ${GHOST6_DUAL_BOARD_AS_OF:-} ]] || ARGS+=(--as-of "$GHOST6_DUAL_BOARD_AS_OF")
if ! python - "$SLATE" <<'PY'
import sys
from tools.sunday_full_breakdown import find_slate
raise SystemExit(0 if find_slate(sys.argv[1]) else 1)
PY
then echo "DUAL_BOARD_NO_SLATE=$SLATE"; exit 3; fi
# Limit runtime per existing job. A timeout is explicitly a failed execution.
timeout "${GHOST6_DUAL_BOARD_TIMEOUT:-900}" python -m tools.sunday_full_breakdown "${ARGS[@]}"
result=$?
echo "DUAL_BOARD_EXIT=$result output=$OUT"
exit "$result"
