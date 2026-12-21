import hashlib
import json
from pathlib import Path

from engines.sim_v7.cli import acceptance_receipt

name="2026_15_NE_KC.sim_v7.json"
a=Path("/tmp/spv4-run/native-research-100k")/name
folder=Path("/tmp/spv4-roster-100k-a1be61c8")
b=folder/name
def read(p): return json.loads(p.read_bytes())
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
x,y=read(a),read(b)
assert x["meta"]["game"]["board_sha256"] == y["meta"]["game"]["board_sha256"]
assert x["meta"]["lesson_recall"]["recall_id"] == y["meta"]["lesson_recall"]["recall_id"]
assert x["meta"]["game"]["starter_qb_ids"] == y["meta"]["game"]["starter_qb_ids"]
assert x["meta"]["game"]["cutoff"] == y["meta"]["game"]["cutoff"]
assert x["meta"]["game"]["exclude"] != y["meta"]["game"]["exclude"]
assert "00-0037816" in x["meta"]["game"]["exclude"] and "00-0037816" not in y["meta"]["game"]["exclude"]
assert not y["meta"]["projection_ready"]
first,second=acceptance_receipt(x),acceptance_receipt(y)
assert second["status"] == "PARTIAL"
assert len([p for p in second["primary_cells"] if p["trial_count"]==100000 and p["status"]=="OK"])==6
assert len([p for p in second["residual_cells"] if p["trial_count"]==100000 and p["status"]=="OK"])==2
def sums(doc):
 r={}
 for row in doc["unconditional_records"]:
  m,market = row["method"],row["market"]
  if not row.get("player_id") and market in {"KC_points","NE_points","home_margin","total_points"} or row.get("player_id")=="00-0037816" and market in {"targets","receptions","rec_yds"}:
   dist=row.get("distribution") or {}
   r[f"{m}|{market}"]={q:dist.get(q) for q in ("p10","median","p90","mean")}
 return r
xx,yy=sums(x),sums(y)
rows=[]
for k in sorted(set(xx)|set(yy)):
 before,after=xx.get(k),yy.get(k)
 rows.append({"comparison":k,"legacy":before,"updated":after,
              "change_in_mean":round(after["mean"]-before["mean"],6) if before and after else None})
xne={p["gsis"]:p["name"] for p in x["meta"]["players"]["NE"]}
yne={p["gsis"]:p["name"] for p in y["meta"]["players"]["NE"]}
d={
 "schema":"nfl-week15-ne-kc-roster-native-replay-audit/1",
 "commit":"a1be61c8d6a8ee6c040a249920ee333b73759541",
 "before_commit":"d4df00e3f331e3adf072a51d3d82701ebe981d74",
 "actual_run_command":"python -m engines.sim_v7.cli run --game 2026_15_NE_KC --n 100000 --seed 20261129 --as-of 2026-12-21T15:08:30Z --cutoff 2026-12-21 --roster-snapshot data/historical/nflverse/roster_weekly_2026_pulled_20261221T1109Z.parquet --out <append-only-run-dir>",
 "classification":"RESEARCH_ONLY",
 "projection_ready":False,
 "roster_receipt":y["meta"]["game"]["roster_input"],
 "players_ne":{"new":{k:v for k,v in yne.items() if k not in xne},"removed":{k:v for k,v in xne.items() if k not in yne}},
 "doubs_primary_records":{"old":sum(r.get("player_id")=="00-0037816" for r in x["records"]),"new":sum(r.get("player_id")=="00-0037816" for r in y["records"])},
 "comparison_unconditional": rows,
 "acceptance":second,
 "bias_refusal_reasons":y["meta"]["probability_calibration_gate"]["reasons"],
 "source_roles":"Both runs use matching frozen board, same recall ID and seed. The exact roster snapshot is the changed research input; PBP remains W13-pinned. Weekly roster membership only, not team club gameday active attestation.",
 "baseline_probability_artifact_sha256":digest(a),
 "files":[{"path":p.relative_to(folder).as_posix(),"bytes":p.stat().st_size,"sha256":digest(p)} for p in sorted(folder.rglob("*")) if p.is_file()],
 "stdout_sha256":digest(folder.with_suffix(".log")),
}
out=folder.with_suffix(".comparison.json")
out.write_text(json.dumps(d,indent=2)+"\n")
for r in rows: print(r)
print("Roster",d["players_ne"],"Doubs primary records",d["doubs_primary_records"])
print("Audit",out,digest(out),"Full-draw document digest",digest(b))
