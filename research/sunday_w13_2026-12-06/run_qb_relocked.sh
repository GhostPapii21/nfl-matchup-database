#!/usr/bin/env bash
set -euo pipefail
# Requires the combined #201/#202 source and roster relocks. Use an isolated
# destination, never an existing forecast directory.
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
R="$(realpath -m "${1:?usage: run_qb_relocked.sh <isolated workspace>}")"
PYTHON="${PYTHON:-python3}"
mkdir -p "$R"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
exec 9>"$R/serial.lock"
flock -n 9
for case in buf_ne_confirmed sf_nyg_purdy_conditional sf_nyg_mac_conditional phi_ari_beck_conditional phi_ari_slovis_conditional; do
 f="runs/sunday_qb_scenarios_w13_2026-12-02/inputs/$case.json"
 S="$(basename "$f" .json)"; D="$R/results/$S"
 mkdir -p "$D"/{sim,sp,dooe,feed}
 read -r G CUT ASOF < <("$PYTHON" - "$f" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]));print(m['game_id'],m['source_cutoff'],m['as_of'])
PY
)
 "$PYTHON" - "$f" "$D/personnel.json" <<'PY'
import json,sys
from pathlib import Path
m=json.load(open(sys.argv[1])); src=json.load(open('research/sunday_w13_2026-12-06/qb_conditionals.json'))[m['scenario_id']][m['game_id']]
# Accept only scenario exclusions and descriptions, never exercise the starter override:
# verified identities must come from the point-in-time roster and the explicit QB lock.
spec={'label':src['label'],'exclude_add':src.get('exclude_add',[]),'evidence':src.get('evidence',[])}
p=Path(sys.argv[2]); v=json.dumps({m['game_id']:spec},sort_keys=True,indent=2)+'\n'
if p.exists(): assert p.read_text()==v
else: p.write_text(v)
PY
 if ! test -s "$D/sim/$G.sim_v7.json" || ! test -f "$D/sim.ok"; then
  "$PYTHON" -m engines.sim_v7.cli run --game "$G" --n 100000 --out "$D/sim" --cutoff "$CUT" --as-of "$ASOF" --qb-scenario-file "$f" --personnel "$D/personnel.json" >"$D/sim.log" 2>&1
  test -s "$D/sim/$G.sim_v7.json"; touch "$D/sim.ok"
 fi
 if ! test -s "$D/sp/$G.sp.json" || ! test -f "$D/sp.ok"; then
  "$PYTHON" -m engines.spatial.slate --frozen "$D/sim" --n 100000 --games "$G" --cutoff "$CUT" --out "$D/sp" >"$D/sp.log" 2>&1
  test -s "$D/sp/$G.sp.json"; touch "$D/sp.ok"
 fi
 if ! test -s "$D/dooe/$G.dooe.json" || ! test -f "$D/dooe.ok"; then
  "$PYTHON" -m engines.dooe.slate --keep '' --frozen "$D/sim" --n 100000 --games "$G" --cutoff "$CUT" --out "$D/dooe" >"$D/dooe.log" 2>&1
  test -s "$D/dooe/$G.dooe.json"; touch "$D/dooe.ok"
 fi
 if ! test -s "$D/feed/$G.json" || ! test -f "$D/feed.ok"; then
  "$PYTHON" -m engines.board_feed build --sim-v7 "$D/sim" --sp "$D/sp" --dooe "$D/dooe" --games "$G" --out "$D/feed" >"$D/feed.log" 2>&1
  test -s "$D/feed/$G.json"; touch "$D/feed.ok"
 fi
 date -u +%FT%TZ > "$D/complete"
done
