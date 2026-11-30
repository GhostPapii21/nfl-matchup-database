"""Research-only empirical ceiling reports from spatial simulation draws."""
import math
import random
from spatial_opportunity import simulate

def summarize(values, thresholds):
    if not values or any(not math.isfinite(x) for x in values):
        raise ValueError("invalid samples")
    v=sorted(values); n=len(v)
    return {"mean":sum(v)/n, "quantiles":{str(p):v[max(0,math.ceil(p*n)-1)] for p in (.1,.25,.5,.75,.9,.95)}, "probabilities":{str(t):sum(x>=t for x in v)/n for t in thresholds}, "trials":n}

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
    assert summarize([0,1,2,3],[2])["probabilities"]["2"]==.5
    assert summarize([0,1,2,3],[])["quantiles"]["0.9"]==3
    print("PASS: empirical quantile and threshold checks")
