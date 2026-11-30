"""Compare pregame 100k independent player projections against official-inactives rerun.

This never fabricates a rerun: post must document both teams' verified
official inactive lists, the Render run ID, and successful method receipts.
"""
import argparse,json,math
from pathlib import Path

def key_td(x):
    return (x.get("player"),x.get("team"),x.get("engine"),x.get("method"))
def key_market(x):
    return (x.get("player"),x.get("team"),x.get("market"),x.get("book"))
def td_map(rows):
    out={}
    for x in rows:
        k=key_td(x);p=x.get("td_probability")
        if k in out:raise ValueError("duplicate TD key")
        if not isinstance(p,(int,float)) or not math.isfinite(p) or not 0<=p<=1:
            raise ValueError("invalid TD probability")
        out[k]=float(p)
    return out
def compare(pre,post):
    if pre.get("game_id")!="2026_12_CAR_TB" or post.get("game_id")!=pre.get("game_id"):
        raise ValueError("game identity mismatch")
    if pre.get("core_run_success_verified") is not True or post.get("core_run_success_verified") is not True:
        raise ValueError("only successful verified runs can be compared")
    if post.get("official_inactives_applied") is not True or post.get("official_inactives_verified") is not True:
        raise ValueError("post-inactives must use verified official roster lock")
    proof=post.get("official_inactives_source_urls") or {}
    if set(proof)!={"CAR","TB"} or not all(v.startswith("https://") for v in proof.values()):
        raise ValueError("missing official sources from both teams")
    if post.get("render_run_id")==pre.get("render_run_id") or not post.get("render_run_id"):
        raise ValueError("post model must be independently rerun")
    a=td_map(pre.get("simulated_td_probabilities") or [])
    b=td_map(post.get("simulated_td_probabilities") or [])
    keys=sorted(set(a)|set(b),key=lambda x:tuple(str(y) for y in x))
    diff=[{"player":k[0],"team":k[1],"engine":k[2],"method":k[3],
           "p_td_before":a.get(k),"p_td_after":b.get(k),
           "delta_percentage_points":round((b[k]-a[k])*100,2) if k in a and k in b else None,
           "status":"MATCHED" if k in a and k in b else "ROSTER_REMOVED" if k in a else "ROSTER_ADDED"} for k in keys]
    diff.sort(key=lambda x:(x["delta_percentage_points"] is None,-abs(x["delta_percentage_points"] or 0)))
    # Compare actual per-method player mean changes for the identical market and
    # book; do not misstate a changed sportsbook threshold as a model change.
    before_quotes={key_market(x):x for x in pre.get("market_vs_model") or []}
    after_quotes={key_market(x):x for x in post.get("market_vs_model") or []}
    market_changes=[]
    for key in sorted(set(before_quotes)|set(after_quotes),key=lambda v:tuple(str(x) for x in v)):
        x=before_quotes.get(key);y=after_quotes.get(key)
        bdist={str(v.get("engine"))+":"+str(v.get("method")):v.get("mean")
               for v in (x or {}).get("method_means") or []}
        adist={str(v.get("engine"))+":"+str(v.get("method")):v.get("mean")
               for v in (y or {}).get("method_means") or []}
        moved=[]
        for method in sorted(set(bdist)|set(adist)):
            v0,v1=bdist.get(method),adist.get(method)
            moved.append({"method":method,"before":v0,"after":v1,
                          "mean_delta":round(v1-v0,3) if isinstance(v0,(int,float)) and isinstance(v1,(int,float)) else None})
        market_changes.append({"player":key[0],"team":key[1],"market":key[2],
                               "book":key[3],"line_before":x.get("line") if x else None,
                               "line_after":y.get("line") if y else None,
                               "mean_deltas":moved,"note":"research only: mean shift does not prove a bet edge"})
    return {"schema":"CAR_TB_official_inactive_delta/1","game_id":pre["game_id"],
        "pre_run_id":pre["render_run_id"],"post_run_id":post["render_run_id"],
        "official_sources":proof,"p_td_changes":diff,"market_changes":market_changes,
        "calibration_validated":False,"prices_fresh_certified":False,
        "projection_ready":False}
def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--pre",type=Path,required=True)
    ap.add_argument("--post",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args(argv)
    x=compare(json.loads(a.pre.read_text()),json.loads(a.post.read_text()))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(x,indent=2)+"\n")
    print("VERIFIED_OFFICIAL_INACTIVE_DELTA "+json.dumps({"game_id":x["game_id"],
        "td_rows":len(x["p_td_changes"]),"changed":sum((r.get("delta_percentage_points") or 0)!=0 for r in x["p_td_changes"]),
        "projection_ready":False},separators=(",",":")))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
