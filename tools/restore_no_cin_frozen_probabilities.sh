#!/usr/bin/env bash
# Reconstruct the immutable pregame freeze committed before kickoff.
set -euo pipefail
cd "$(dirname "$0")/.."
src="runs/prospective/2026_12_NO_CIN/frozen"
dest="${1:-/tmp/2026_12_NO_CIN.prospective.lock.json}"
tmp="${dest}.gz"
mkdir -p "$(dirname "$dest")"
count=$(find "$src" -maxdepth 1 -name 'part_*.b64' | wc -l)
[[ "$count" == "16" ]] || { echo "REFUSED: expected 16 frozen chunks, got $count" >&2; exit 2; }
: > "$tmp"
for chunk in "$src"/part_*.b64; do
  base64 -d "$chunk" >> "$tmp"
done
echo "b741c1ea4eb82dba2b444a16d3c00769eb3888665bf254f81f063aa002155f2e  $tmp" | sha256sum -c -
gzip -dc "$tmp" > "$dest"
echo "2bc04398e5ff748910e48c8234d7b541e9f0d7732b8579b18c1754f97c6ce367  $dest" | sha256sum -c -
python - "$dest" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
assert d["game_id"]=="2026_12_NO_CIN"
assert len(d["forecast_rows"])==2130
assert d["locked_at_utc"] < d["official_kickoff_utc"]
print("PASS: sealed, preregistered 2130 NO-CIN forecasts")
PY
echo "LOCK_FILE=$dest"
