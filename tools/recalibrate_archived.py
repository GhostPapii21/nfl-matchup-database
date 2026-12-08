"""Exploratory week-forward recalibration of archived predictions, not a fresh simulation."""
import csv,json,math,sys
from collections import defaultdict
def run(rows):
    rows=[r for r in rows if float(r["actual"])!=float(r["line"])]
    def y(r): return int(float(r["actual"])>float(r["line"]))
    def base(r): return (float(r["p_mc"])+float(r["p_eq"]))/2
    def pred(r,prior):
        pool=[q for q in prior if q["market"]==r["market"]]
        bias=sum(y(q)-base(q) for q in pool)/(len(pool)+50)
        return min(.99,max(.01,.5+.5*(base(r)-.5)+bias))
    out=[]
    for w in sorted({int(r["week"]) for r in rows}):
        prior=[r for r in rows if int(r["week"])<w]
        if not prior: continue
        for r in rows:
            if int(r["week"])==w:
                out.append(dict(r, candidate=pred(r,prior),blend=base(r),outcome=y(r)))
    def metrics(rs,k):
        p=[float(r[k]) for r in rs]; ys=[r["outcome"] for r in rs]
        return dict(n=len(rs),games=len({r["game_id"] for r in rs}),accuracy=sum((v>=.5)==bool(y) for v,y in zip(p,ys))/len(rs),brier=sum((v-y)**2 for v,y in zip(p,ys))/len(rs),logloss=-sum(math.log(max(1e-12,v if y else 1-v)) for v,y in zip(p,ys))/len(rs))
    return {m:{k:metrics(rs,k) for k in ("p_mc","p_eq","fair_over","blend","candidate")} for m,rs in [("all",out)]+[(m,[r for r in out if r["market"]==m]) for m in sorted({r["market"] for r in out})]}
if __name__=="__main__":
    with open(sys.argv[1]) as f: print(json.dumps(run(list(csv.DictReader(f))),indent=2))
