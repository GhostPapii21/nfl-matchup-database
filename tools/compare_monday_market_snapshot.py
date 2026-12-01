"""Join experimental player projections to a timestamped public odds snapshot.

The result is *not* a sportsbook-confirmed live lock, calibrated hit rate,
or an executable bet. A market may be absent from a model, and that gap is shown.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

NAMES = {"mitchell evans","darren waller","tommy tremble","jalen coker",
         "bucky irving","kenneth gainwell","chuba hubbard","ted hurst iii"}
MARKETS = {
    "receptions": "receptions",
    "receiving_yards":"rec_yds",
    "rushing_yards":"rush_yds",
    "rush_rec_yards":"rush_rec_yds",
    "anytime_td":"anytime_td",
}
def norm(x):
    name=" ".join(str(x or "").casefold().split())
    return {"kenny gainwell":"kenneth gainwell","thomas tremble":"tommy tremble"}.get(name,name)

def _research_over(z,line):
    # Hit fractions are derived directly from simulation draws; these are
    # UNCALIBRATED empirical probabilities, not fair prices or EV edges.
    if z.get("market")=="anytime_td" and line==0.5:
        p=z.get("td_probability")
        return float(p) if isinstance(p,(float,int)) else None
    d=z.get("p_over") or {}
    p=d.get(str(float(line)),d.get(str(line)))
    if p is None:
        for x in z.get("line_probabilities") or []:
            if x.get("line")==line:
                p=x.get("p_over")
                break
    return float(p) if isinstance(p,(float,int)) and 0<=p<=1 else None

def compare(source: dict, model: dict):
    if source.get("game_id") != model.get("game_id"):
        raise ValueError("game mismatch")
    if source.get("book_direct_authenticated") is not False or source.get("is_official_book_lock") is not False:
        raise ValueError("snapshot provenance contract unexpected")
    observed = source.get("observed_at")
    if not observed:
        raise ValueError("market source observation time missing")
    keyed = {}
    for row in model.get("rows") or []:
        k=(norm(row.get("player")), str(row.get("market")))
        if k[0] in NAMES:
            keyed.setdefault(k,[]).append(row)
    result=[]
    seen=set()
    for q in source.get("quotes") or []:
        player,market,book=norm(q.get("player")),q.get("market"),q.get("book")
        if player not in NAMES:continue
        if market not in MARKETS or book not in ("fanduel","draftkings"):
            raise ValueError("invalid book or market")
        key=(player,market,book)
        if key in seen:raise ValueError("duplicate book market")
        seen.add(key)
        line=q.get("line")
        if not isinstance(line,(int,float)) or line<0:
            raise ValueError("invalid quote threshold")
        estimates=keyed.get((player,MARKETS[market]),[])
        raw_probs={str(z.get("engine"))+":"+str(z.get("method")):_research_over(z,line)
                   for z in estimates}
        result.append({"player":q["player"],"team":q["team"],"market":market,"book":book,
                       "line":line,"over_american":q.get("over_american"),
                       "under_american":q.get("under_american"),
                       "yes_american":q.get("yes_american"),
                       "model_td_probability":{str(z.get("engine"))+":"+str(z.get("method")):z.get("td_probability") for z in estimates} if market=="anytime_td" else None,
                       "model_estimates":estimates,
                       "uncalibrated_model_p_over_exact_line":raw_probs,
                       "source_is_current_book_verified":False,
                       "model_coverage":"COVERED_EXPERIMENTAL" if estimates else "MISSING_MODEL_MARKET"})
    if len(result)!=len(source.get("quotes") or []):
        raise ValueError("quotes missing player identity")
    return {"schema":"third-party-line-vs-model-research/1","game_id":source["game_id"],
            "observed_at":observed,"source_url":source["source_url"],
            "book_last_update_verified":False,"bettable_edge_certified":False,
            "projection_ready":False,
            "market_count":len(result),
            "markets_missing_model_estimate":sum(x["model_coverage"]!="COVERED_EXPERIMENTAL" for x in result),
            "rows":result}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--summary",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(argv)
    result=compare(json.loads(a.snapshot.read_text()),json.loads(a.summary.read_text()))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("EXPERIMENTAL_MARKET_SNAPSHOT_COMPARISON "+json.dumps(
        {"markets":result["market_count"],"missing_model":result["markets_missing_model_estimate"],
         "book_last_update_verified":False,"bettable_edge_certified":False},separators=(",",":")))
    for row in result["rows"]:
        out={k:row[k] for k in ("player","market","book","line","over_american","under_american","yes_american","model_td_probability","uncalibrated_model_p_over_exact_line","model_coverage")}
        out["method_means"]=[{"engine":r["engine"],"method":r["method"],
                             "mean":r.get("mean"),"p50":r.get("p50"),"p90":r.get("p90")}
                             for r in row["model_estimates"]]
        print("EXPERIMENTAL_MARKET_VS_PROJECTION "+json.dumps(out,separators=(",",":"),default=str))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
