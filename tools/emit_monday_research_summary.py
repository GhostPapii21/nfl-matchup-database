"""Print auditable experimental player projections to Render logs.

Cron local disks are ephemeral. This does not claim validated betting edges or
persistent archive storage. Each result contains method and source hashes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

MARKETS={"targets","receptions","rec_yds","rush_att","rush_yds","rush_rec_yds","pass_yds","anytime_td","rec_td","rush_td"}
MAX_ROWS=150

def _sha(path:Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def generate(game:str, sim_dir:Path,sp_dir:Path,dooe_dir:Path):
    paths={
       "sim_v7":sim_dir/f"{game}.sim_v7.json",
       "sp":sp_dir/f"{game}.sp.json",
       "dooe":dooe_dir/f"{game}.dooe.json"}
    source=[];rows=[]
    for name,path in paths.items():
        if not path.exists():
            raise FileNotFoundError(f"research model artifact missing: {path}")
        doc=json.loads(path.read_text())
        meta=doc.get("meta") or {}
        source.append({"engine":name,"file":path.name,"sha256":_sha(path),
                       "records":len(doc.get("records") or []),
                       "unconditional_records":len(doc.get("unconditional_records") or []),
                       "projection_ready":False})
        for rec in ((doc.get("unconditional_records") or []) if name=="sim_v7" else (doc.get("records") or [])):
            if rec.get("scenario")!="unconditional" or not rec.get("player_id"):
                continue
            market=rec.get("market")
            if market not in MARKETS:
                continue
            if name=="sp" and rec.get("mode")!="matchup":
                continue
            d=rec.get("distribution")
            if not isinstance(d,dict) or not d:
                continue
            # Anytime-TD distributions are binary; mean is the share of trials with >=1 TD.
            prob = float(d["mean"]) if market=="anytime_td" and isinstance(d.get("mean"),(float,int)) else None
            if prob is not None and not (0 <= prob <= 1):
                raise ValueError(f"invalid anytime TD probability for {rec.get('player_name')}")
            rows.append({"engine":name,"method":rec.get("method"),
                         "player":rec.get("player_name"),"team":rec.get("team"),
                         "market":market,
                         "mean":d.get("mean"),"td_probability":prob,"p_over":d.get("p_over"),
                         "line_probabilities":rec.get("line_probabilities"),"p50":d.get("p50"),
                         "p90":d.get("p90"),"trials":rec.get("trial_count"),
                         "calibration":rec.get("calibration_status","NOT_VALIDATED")})
    got={x["engine"] for x in rows}
    if got!=set(paths):
        raise ValueError(f"player distribution outputs missing for engines {sorted(set(paths)-got)}")
    if not any(x["market"]=="anytime_td" for x in rows):
        raise ValueError("no simulated anytime TD distributions in research summary")
    rows.sort(key=lambda x:(str(x["team"]),str(x["player"]),str(x["market"]),str(x["engine"]),str(x["method"])))
    return {"schema":"experimental-monday-model-receipts/1","game_id":game,
            "projection_ready":False,"pricing_freshness_certified":False,
            "research_only":True,"artifact_sources":source,
            "n_player_markets":len(rows),"rows":rows}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--game",required=True)
    p.add_argument("--sim-dir",type=Path,required=True)
    p.add_argument("--sp-dir",type=Path,required=True)
    p.add_argument("--dooe-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(argv)
    result=generate(a.game,a.sim_dir,a.sp_dir,a.dooe_dir)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,default=str)+"\n")
    print("RESEARCH_OUTPUT_MANIFEST "+json.dumps({"game_id":a.game,"sources":result["artifact_sources"],
           "total_player_market_rows":result["n_player_markets"],"summary_sha256":_sha(a.out),
           "projection_ready":False}))
    for row in result["rows"][:MAX_ROWS]:
        print("EXPERIMENTAL_PLAYER_PROJECTION "+json.dumps(row,separators=(",",":"),default=str))
    # Log EVERY modeled anytime-touchdown probability, even beyond the row cap.
    td=[row for row in result["rows"] if row["market"]=="anytime_td"]
    for row in td:
        print("SIMULATED_ANYTIME_TD "+json.dumps({
            k:row.get(k) for k in ("player","team","engine","method","td_probability","trials","calibration")
        },separators=(",",":"),default=str))
    print("TOUCHDOWN_BOARD_RECEIPT "+json.dumps({"players":len({(x["player"],x["team"]) for x in td}),
        "method_player_rows":len(td),"probabilities_are_calibrated":False},separators=(",",":")))
    if len(result["rows"])>MAX_ROWS:
        print("RESEARCH_LOG_ROWS_TRUNCATED "+str(len(result["rows"])-MAX_ROWS))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
