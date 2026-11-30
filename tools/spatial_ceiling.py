"""Research-only empirical ceiling reports from spatial simulation draws.
Superseded for real data by engines/spatial/report.py. Fixes 2026-11-30: P05 and SD added; threshold uses strict
">" (over), not ">=" (which counted exact-line pushes as overs)."""
import math
import random
from spatial_opportunity import simulate

def summarize(values, thresholds):
    if not values or any(not math.isfinite(x) for x in values):
        raise ValueError("invalid samples")
    v=sorted(values); n=len(v)
    m=sum(v)/n
    return {"mean":m, "sd":math.sqrt(sum((x-m)**2 for x in v)/n), "quantiles":{str(p):v[max(0,math.ceil(p*n)-1)] for p in (.05,.1,.25,.5,.75,.9,.95)}, "probabilities":{str(t):sum(x>t for x in v)/n for t in thresholds}, "trials":n}

def run(players, scenarios, thresholds, trials=100000, seed=42):
    """Scenario mixture; inputs externally fitted, no production readiness claim."""
    if trials<=0 or not players or len(set(players))!=len(players): raise ValueError("invalid configuration")
    rng=random.Random(seed)
    weights=[s["weight"] for s in scenarios]
    if any(not math.isfinite(w) or w<0 for w in weights) or sum(weights)<=0: raise ValueError("invalid scenario weights")
    samples=[[[],[],[]] for p in players]
    counts=[0]*len(scenarios)
    for _ in range(trials):
        j=rng.choices(range(len(scenarios)),weights)[0]; counts[j]+=1
        out=simulate(rng.choice(scenarios[j]["pass_samples"]), **scenarios[j]["kernel"],rng=rng)
        if len(out)!=len(players): raise ValueError("player count mismatch")
        for i,row in enumerate(out):
            for k,v in enumerate(row): samples[i][k].append(v)
    return {"research_only":True,"scenario_counts":counts,"players":{p:{m:summarize(samples[i][k],thresholds.get(m,[])) for k,m in enumerate(("targets","receptions","receiving_yards"))} for i,p in enumerate(players)}}

if __name__=="__main__":
    # strict ">" so a book line of 2.5 or a whole-number line pushes correctly (was ">=", which counted pushes as overs)
    assert summarize([0,1,2,3],[2])["probabilities"]["2"]==.25
    assert summarize([0,1,2,3],[1.5])["probabilities"]["1.5"]==.5
    assert summarize([0,1,2,3],[])["quantiles"]["0.9"]==3
    print("PASS: empirical quantile and threshold checks")
