#!/usr/bin/env bash
# Explicit operational full-breakdown trigger for the existing Render service.
# Without the trigger the daily research workflow remains a different job.
set -euo pipefail
if [[ "${GHOST6_FULL_BREAKDOWN:-0}" != 1 ]]; then
  echo "SPATIAL_FULL_BREAKDOWN=NOT_REQUESTED"
  exit 0
fi
: "${GHOST6_FULL_BREAKDOWN_DATE:?Set explicit ET slate date}"
: "${GHOST6_FULL_BREAKDOWN_AS_OF:?Set reviewed pregame UTC cutoff}"
: "${GHOST6_SPATIAL_INDEX:?Set reviewed evidence index path}"
: "${GHOST6_SPATIAL_INDEX_SHA256:?Set independent index SHA256}"
: "${GHOST6_FULL_BREAKDOWN_ROSTER:?Set evidence-pinned roster snapshot}"
: "${GHOST6_FULL_BREAKDOWN_OUTPUT:?Set immutable run output parent}"
if [[ ! "${GHOST6_SPATIAL_INDEX_SHA256}" =~ ^[0-9a-f]{64}$ ]]; then
  echo "SPATIAL_FULL_BREAKDOWN=INVALID_INDEX_DIGEST" >&2
  exit 4
fi
# The CLI handles candidate-specific official start, evidence clocks and receipt
# validation. A failed stage leaves a research report but must not exit green.
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}" OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
timeout 900 python -m tools.sunday_full_breakdown \
  --date "$GHOST6_FULL_BREAKDOWN_DATE" --as-of "$GHOST6_FULL_BREAKDOWN_AS_OF" \
  --spatial-index "$GHOST6_SPATIAL_INDEX" --spatial-index-sha256 "$GHOST6_SPATIAL_INDEX_SHA256" \
  --roster-snapshot "$GHOST6_FULL_BREAKDOWN_ROSTER" --out-root "$GHOST6_FULL_BREAKDOWN_OUTPUT" \
  --baseline run --n 100000 --no-repo-copy
