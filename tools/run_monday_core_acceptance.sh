#!/usr/bin/env bash
# Data-backed Monday core acceptance, independent of public sportsbook fetches.
# Research-only; no implicit projection promotion or bookmaker freshness claim.
set -Eeuo pipefail
trap 'rc=$?; echo "CORE_ACCEPTANCE_FAILURE line=$LINENO rc=$rc cmd=$BASH_COMMAND" >&2' ERR
cd "$(dirname "$0")/.."
SLATE="${MONDAY_SLATE:-2026-11-30}"
GAME="${MONDAY_GAME:-2026_12_CAR_TB}"
N="${MONDAY_N:-100000}"
OUT="${MONDAY_OUT:-/tmp/dooe-monday-core-${SLATE}}"
if [[ "$N" -lt 100000 ]]; then echo "REFUSED_FEWER_THAN_100K"; exit 3; fi
mkdir -p "$OUT/out"
echo "CORE_START sha=$(git rev-parse HEAD) slate=$SLATE game=$GAME n=$N"
python -m tools.research_probability_audit --lock research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json --calibration engines/sim_v7/calibration_v7.json --out "$OUT/probability_calibration_evidence.json"
python -m engines.spatial.export_defenses --cutoff "$SLATE" --out "$OUT/defenses.json"
python - "$OUT/defenses.json" <<'PY'
import json,sys,hashlib
p=sys.argv[1];d=json.load(open(p))
assert len(d["rows"])==1248 and len({r["team"] for r in d["rows"]})==32
print("CORE_DEFENSE_EXPORT sha256="+hashlib.sha256(open(p,"rb").read()).hexdigest(),flush=True)
PY
python -m engines.sim_v7.cli run --game "$GAME" --cutoff "$SLATE" --n "$N" --out "$OUT/out"
python -m tools.audit_probability_certification --model "$OUT/out/$GAME.sim_v7.json" \
  --market-lock "research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json" \
  --out "$OUT/calibration_audit.json"
python -m engines.spatial.slate --frozen "$OUT/out" --games "$GAME" --cutoff "$SLATE" --n "$N" --out "$OUT/sp"
python -m engines.spatial.report --sp "$OUT/sp" --out "$OUT/sp/heatmaps.html"
python -m pipeline.dooe_game --game "$GAME" --input "$OUT/out/$GAME.sim_v7.json" --cutoff "$SLATE" --n "$N" --out "$OUT/dooe"
python -m pipeline.execution_evidence --game "$GAME" --sim-dir "$OUT/out" --sp-dir "$OUT/sp" --dooe-dir "$OUT/dooe" | tee "$OUT/evidence.json"
python -m tools.emit_monday_research_summary --game "$GAME" --sim-dir "$OUT/out" --sp-dir "$OUT/sp" --dooe-dir "$OUT/dooe" --out "$OUT/research_summary.json"
python -m tools.compare_monday_market_snapshot --snapshot research/market_snapshots/2026-11-30_CAR_TB_fd_dk_observed_1034ET.json --summary "$OUT/research_summary.json" --out "$OUT/market_vs_projection.json"
python -m tools.exact_line_probability_board \
  --sim "$OUT/out/$GAME.sim_v7.json" \
  --sp "$OUT/sp/$GAME.sp.json" \
  --dooe "$OUT/dooe/$GAME.dooe.json" \
  --market-lock "research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json" \
  --direct-public "research/market_locks/2026-11-30_CAR_TB_direct_public_offers_1752ET.json" \
  --out "$OUT/exact_line_probs.json"
echo "CORE_RESEARCH_ACCEPTED projection_ready=false book_prices_fresh=false"
