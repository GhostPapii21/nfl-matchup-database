#!/usr/bin/env bash
# SF@LAC Thursday: every personnel scenario through sim_v7 (mc, gr; bias = mc recalibration), spatial sp and DOOE, 100k each.
#   bash research/receiver_seesaw_2026-12-15/run_scenarios.sh runs/sf_lac_seesaw_<stamp>
# Set GHOST6_STATE_DIR to a store that has run `python -m ghost6 ingest` so the SF/LAC research lessons are recalled.
set -euo pipefail
ROOT=${1:?run root}; N=${N:-100000}; CUT=${CUT:-2026-12-15}; G=2026_15_SF_LAC
SC=research/receiver_seesaw_2026-12-15/personnel_scenarios.json
for S in $(python3 -c "import json;print(' '.join(k for k in json.load(open('$SC')) if not k.startswith('_')))"); do
  D=$ROOT/$S; mkdir -p $D/sim_v7 $D/sp $D/dooe
  python3 -c "import json;d=json.load(open('$SC'));json.dump(d['$S'],open('$D/personnel.json','w'),indent=1)"
  python3 -m engines.sim_v7.cli run --game $G --n $N --out $D/sim_v7 --cutoff $CUT --personnel $D/personnel.json > $D/sim_v7.log 2>&1
  # downstream engines must use the frozen sim's own forecast clock (engines/sim_v7/frozen_recall.py)
  FAT=$(python3 -c "import json;print(json.load(open('$D/sim_v7/$G.sim_v7.json'))['meta']['lesson_recall']['forecast_at'])")
  python3 -m engines.spatial.slate --frozen $D/sim_v7 --cutoff $CUT --n $N --out $D/sp --games $G --forecast-at $FAT > $D/sp.log 2>&1
  python3 -m engines.dooe.slate --frozen $D/sim_v7 --cutoff $CUT --n $N --out $D/dooe --games $G --forecast-at $FAT > $D/dooe.log 2>&1
  echo "$S done $(date -u +%H:%M:%S)"
done
