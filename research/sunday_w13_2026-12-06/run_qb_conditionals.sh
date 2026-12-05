#!/usr/bin/env bash
# Week-13 QB conditional branches (same QBs/evidence as PR #191) on main's current boards, via the opt-in --personnel
# scenario (starter override + exclusion). Branches are independent and NOT weighted. One engine feed per branch.
#   bash research/sunday_w13_2026-12-06/run_qb_conditionals.sh <work_dir> <feed_out_dir>
set -euo pipefail
WORK=${1:?}; OUT=${2:?}; N=${N:-100000}; CUT=2026-12-06
SC=research/sunday_w13_2026-12-06/qb_conditionals.json
for S in buf_ne_confirmed sf_nyg_purdy_conditional sf_nyg_mac_conditional phi_ari_beck_conditional phi_ari_slovis_conditional; do
  D=$WORK/$S; mkdir -p $D/sim_v7 $D/sp $D/dooe $OUT/$S
  python3 -c "import json;json.dump(json.load(open('$SC'))['$S'],open('$D/personnel.json','w'),indent=1)"
  g=$(python3 -c "import json;print(next(iter(json.load(open('$D/personnel.json')))))")
  python3 -m engines.sim_v7.cli run --game $g --n $N --out $D/sim_v7 --cutoff $CUT --personnel $D/personnel.json > $D/sim_v7.log 2>&1
  grep -q FAILED $D/sim_v7.log && { echo "$S sim_v7 FAILED"; continue; }
  python3 -m engines.spatial.slate --frozen $D/sim_v7 --games $g --cutoff $CUT --n $N --out $D/sp > $D/sp.log 2>&1
  python3 -m engines.dooe.slate --frozen $D/sim_v7 --games $g --cutoff $CUT --n $N --out $D/dooe > $D/dooe.log 2>&1
  python3 -m engines.board_feed build --sim-v7 $D/sim_v7 --sp $D/sp --dooe $D/dooe --games $g --out $OUT/$S > $D/feed.log 2>&1
  echo "$S done $(date -u +%H:%M:%S)"
done
