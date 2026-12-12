#!/usr/bin/env bash
# KC@LA Thursday: every personnel scenario through sim_v7 (mc, gr; bias = mc recalibration), spatial sp and DOOE, 100k each.
#   bash research/thursday_kc_la_2026-12-03/run_thursday.sh runs/thursday_kc_la_<stamp>
set -euo pipefail
ROOT=${1:?run root}; N=${N:-100000}; CUT=2026-12-03; G=2026_13_KC_LA
SC=research/thursday_kc_la_2026-12-03/personnel_scenarios.json
for S in $(python3 -c "import json;print(' '.join(k for k in json.load(open('$SC')) if not k.startswith('_')))"); do
  D=$ROOT/$S; mkdir -p $D/sim_v7 $D/sp $D/dooe
  python3 -c "import json;d=json.load(open('$SC'));json.dump(d['$S'],open('$D/personnel.json','w'),indent=1)"
  python3 -m engines.sim_v7.cli run --game $G --n $N --out $D/sim_v7 --cutoff $CUT --personnel $D/personnel.json > $D/sim_v7.log 2>&1
  python3 -m engines.spatial.slate --frozen $D/sim_v7 --cutoff $CUT --n $N --out $D/sp --games $G > $D/sp.log 2>&1
  python3 -m engines.dooe.slate --frozen $D/sim_v7 --cutoff $CUT --n $N --out $D/dooe --games $G > $D/dooe.log 2>&1
  echo "$S done $(date -u +%H:%M:%S)"
done
