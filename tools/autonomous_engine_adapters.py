"""Read-only football receipt adapter and exact-line four-book research audit."""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from engines.autonomous_learning import stamp, decimal_price, devig, digest

BOOKS=("pinnacle","draftkings","fanduel","betmgm")

def market_audit(board, cutoff, max_age=21600):
    groups={}
    rejected=[]
    for market, section in board.get("books",{}).get("markets",{}).items():
        sides=section.get("sides",[])
        if len(sides)!=2 or len(set(sides))!=2:
            continue
        for book,q in section.get("books",{}).items():
            if book not in BOOKS:
                continue
            try:
                t=stamp(q["last_update"])
                age=(cutoff-t).total_seconds()
                if not 0<=age<=max_age: raise ValueError("stale or future")
                line=q.get("line")
                if line is None and market!="moneyline": raise ValueError("missing line")
                if line is not None and not math.isfinite(float(line)): raise ValueError("invalid line")
                a,b=(q["prices"][s] for s in sides)
                hold=1/decimal_price(a)+1/decimal_price(b)-1
                if not 0<=hold<=.15: raise ValueError("invalid hold")
                key=(market,line,tuple(sides))
                groups.setdefault(key,{})[book]={"prices":q["prices"],"fair_a":devig(a,b),"observed_at":q["last_update"],"source":q.get("source")}
            except (ValueError,TypeError,KeyError) as e:
                rejected.append({"market":market,"book":book,"reason":str(e)})
    rows=[]
    for (market,line,sides),quotes in groups.items():
        rows.append({"market":market,"line":line,"sides":sides,"books":quotes,
                     "missing_books":[b for b in BOOKS if b not in quotes],
                     "reference_available":"pinnacle" in quotes})
    return {"groups":rows,"rejected":rejected,"books_seen":sorted({b for q in groups.values() for b in q}),"projection_ready":False}

def football_audit(doc, path):
    from tools.verify_game_orchestra import evaluate
    result=evaluate(doc,path.with_name(path.name.replace(".sim_v7.json",".matchup.md")),
                    path.with_name(path.name.replace(".sim_v7.json",".fanduel_draftkings_prices.json")))
    return {"game_id":result["game_id"],"artifact_hash":digest(doc),"receipts":result["module_receipts"],
            "gaps":[k for k,v in result["module_receipts"].items() if v["status"]!="EXECUTED"],
            "projection_ready":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--boards",type=Path,default=Path("dashboard/data"))
    p.add_argument("--sim-dir",type=Path,required=True)
    p.add_argument("--slate",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result={"football":[],"markets":[],"projection_ready":False}
    for path in sorted(a.boards.glob("*.json")):
        board=json.loads(path.read_text())
        game=board.get("game",{})
        if game.get("date")!=a.slate: continue
        gid=game.get("game_id") or path.stem
        kickoff=board.get("weather",{}).get("kickoff_utc")
        if kickoff:
            cutoff=min(datetime.now(timezone.utc),stamp(kickoff))
            result["markets"].append({"game_id":gid,**market_audit(board,cutoff)})
        else: result["markets"].append({"game_id":gid,"status":"MISSING_KICKOFF"})
        sim=a.sim_dir/(gid+".sim_v7.json")
        result["football"].append(football_audit(json.loads(sim.read_text()),sim) if sim.exists() else {"game_id":gid,"status":"MISSING_SIM"})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x") as f: json.dump(result,f,indent=2,allow_nan=False)
if __name__=="__main__": main()
