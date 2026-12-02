#!/usr/bin/env bash
# Re-run PR #191's five Week-13 QB configurations (its exact inputs and commands) on a tree that contains #191 and the
# personnel hook, then build one engine feed per configuration. Branches are independent and NOT weighted.
#   bash run_qb_conditionals.sh <tree_with_pr191> <work_dir> <feed_out_dir> [as_of]
set -euo pipefail
TREE=${1:?}; WORK=${2:?}; OUT=${3:?}; ASOF=${4:-$(date -u +%Y-%m-%dT%H:%M:%SZ)}; N=${N:-100000}; CUT=2026-12-06
declare -A G=([buf_ne_confirmed]=2026_13_BUF_NE [sf_nyg_purdy_conditional]=2026_13_SF_NYG [sf_nyg_mac_conditional]=2026_13_SF_NYG
             [phi_ari_beck_conditional]=2026_13_PHI_ARI [phi_ari_slovis_conditional]=2026_13_PHI_ARI)
cd "$TREE"
for S in buf_ne_confirmed sf_nyg_purdy_conditional sf_nyg_mac_conditional phi_ari_beck_conditional phi_ari_slovis_conditional; do
  g=${G[$S]}; D=$WORK/$S; mkdir -p $D/sim_v7 $D/sp $D/dooe $OUT/$S
  python3 -m engines.sim_v7.cli run --game $g --n $N --seed 20261202 --out $D/sim_v7 --cutoff $CUT --as-of $ASOF \
      --qb-scenario-file runs/sunday_qb_scenarios_w13_2026-12-02/inputs/$S.json > $D/sim_v7.log 2>&1
  python3 -m engines.spatial.slate --frozen $D/sim_v7 --games $g --cutoff $CUT --n $N --seed 20261202 --out $D/sp > $D/sp.log 2>&1
  python3 -m engines.dooe.slate --frozen $D/sim_v7 --games $g --cutoff $CUT --n $N --seed 20261202 --out $D/dooe > $D/dooe.log 2>&1
  python3 -m engines.board_feed build --sim-v7 $D/sim_v7 --sp $D/sp --dooe $D/dooe --games $g --out $OUT/$S > $D/feed.log 2>&1
  echo "$S done $(date -u +%H:%M:%S)"
done
