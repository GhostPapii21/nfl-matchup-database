"""Build append-only, zero-weight Week 14 context from final gamebooks and ESPN finals."""
import csv
import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "research/learning_memory/research_intake/week14_verified_game_context_20261216.json"
BASE = "4d35912755aa17120dbea18e4cd7358423204ce1"
ALIASES={"ARZ":"ARI","BLT":"BAL","CLV":"CLE","HST":"HOU","JAC":"JAX","LAR":"LA","WSH":"WAS"}

def build(now):
    def read(path):
        with path.open(newline="") as f: return list(csv.DictReader(f))
    def evidence(path):
        return {"path":str(path.relative_to(ROOT)),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"ref":BASE}
    def team(code): return ALIASES.get(code,code)
    notes=[]
    for src in sorted(ROOT.glob("data/historical/pbp_log/2026/wk14/*.espn.json.gz")):
        gid=src.name.split(".")[0]
        away,home=gid.split("_")[-2:]
        with gzip.open(src,"rt") as f: game=json.load(f)["header"]["competitions"][0]
        scores={team(x["team"]["abbreviation"]):int(x["score"]) for x in game["competitors"]}
        assert game["status"]["type"]["name"]=="STATUS_FINAL" and {away,home}==scores.keys()
        assert datetime.fromisoformat(game["date"]) < datetime.fromisoformat(now)
        folder=ROOT/f"data/gamebooks/2026/wk14/{gid}/parsed"
        files={k:folder/f"{k}.csv" for k in ("game_meta","team_stats","receiving","rushing","passing")}
        meta,=read(files["game_meta"])
        assert meta["nflverse_game_id"]==gid and (team(meta["visitor_abbr"]),team(meta["home_abbr"]))==(away,home)
        assert (int(meta["visitor_final"]),int(meta["home_final"]))==(scores[away],scores[home])
        facts={t:{} for t in (away,home)}
        for key in ("receiving","rushing","passing"):
            entries=[x for x in read(files[key]) if x["scope"]=="final" and x["is_total"].lower()=="false" and x["yds"]]
            for t in facts:
                candidates=[x for x in entries if team(x["team_abbr"])==t]
                if not candidates: continue
                best=max(candidates,key=lambda x:(int(x["yds"]),x["player"]))
                metric={"receiving":("tar","rec","yds","lg"),"rushing":("att","yds","lg"),"passing":("att","cmp","yds","int")}[key]
                facts[t][key]={k:int(best[k]) for k in metric if best[k].lstrip("-").isdigit()}|{"player":best["player"]}
        allowed={"total offensive plays (inc. times thrown passing)":"offensive_plays","third down efficiency":"third_down","total net yards":"net_yards"}
        for row in read(files["team_stats"]):
            key=allowed.get(row["stat"].strip().lower())
            if key and row["scope"]=="final":
                facts[away][key]=row["visitor"];facts[home][key]=row["home"]
        parts=[]
        for t, v in facts.items():
            if "receiving" in v:
                x=v["receiving"];parts.append(f"{t} {x['player']} caught {x.get('rec','?')} of {x.get('tar','?')} targets for {x['yds']} receiving yards")
            if "rushing" in v:
                x=v["rushing"];parts.append(f"{t} {x['player']} rushed for {x['yds']} on {x.get('att','?')} carries (long {x.get('lg','?')})")
            if "third_down" in v: parts.append(f"{t} third down {v['third_down']}")
        data={"game_id":gid,"scores":scores,"teams":facts,"sources":[evidence(src),*[evidence(p) for p in files.values()]]}
        notes.append({"id":f"w14-postgame-{away.lower()}-{home.lower()}","teams":[away,home],"status":"research_only",
                     "available_at":now,"claim":"Compare prior role and opportunity with realized volume before attributing a yardage surprise to efficiency or scheme.",
                     "verified_finding":f"{gid}: {away} {scores[away]}, {home} {scores[home]}. " + "; ".join(parts)+".",
                     "caveats":"One game. Receiving and rushing leaders are selected by observed yards. This is not an original forecast, film observation, validated repeatable mechanism, or market settlement. For a comparable future matchup, check prior target/carry share, third-down efficiency, and yards excluding longest gain before assigning a matchup explanation.",
                     "evidence":data})
    assert len(notes)==len({n["id"] for n in notes})==15
    return {"schema_version":"research_intake_reconciled_v1","created_at_utc":now,"source_cutoff_utc":now,
            "forecast_status":"research_only","numerical_weight":0,"notes":notes}

if __name__=="__main__":
    from argparse import ArgumentParser
    p=ArgumentParser();p.add_argument("--at",required=True,help="Actual UTC evidence intake time; never a week-14 forecast time.")
    a=p.parse_args()
    t=datetime.fromisoformat(a.at)
    if t.utcoffset() is None or t.astimezone(timezone.utc).date()<datetime(2026,12,16).date():
        p.error("Expected the actual, timezone-aware postgame intake time")
    DEST.write_text(json.dumps(build(a.at),indent=2)+"\n")
