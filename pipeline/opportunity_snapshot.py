"""Pure accounting helpers; inputs are paired simulated game draws, not fitted here."""
import math

def snapshot(draws, baseline):
    if not draws or not math.isfinite(baseline) or baseline <= 0:
        raise ValueError("invalid draws or baseline")
    targets = []
    for d in draws:
        p,l,b,t = (d[k] for k in ("possessions","plays","dropbacks","targets"))
        if any(type(x) is not int or x < 0 for x in (p,l,b,t)) or not t <= b <= l or (l and not p):
            raise ValueError("inconsistent opportunity counts")
        targets.append(t)
    n = len(targets)
    v = sorted(targets)
    q = lambda a: v[max(0, math.ceil(a*n)-1)]
    return {"trials":n,"baseline_targets":baseline,"mean_targets":sum(v)/n,
            "p10":q(.1),"p50":q(.5),"p90":q(.9),
            "suppression25":sum(t<=.75*baseline for t in v)/n,
            "suppression40":sum(t<=.60*baseline for t in v)/n,
            "expansion25":sum(t>=1.25*baseline for t in v)/n}

def factors(possessions, plays, dropbacks, targets):
    if any(type(x) is not int or x < 0 for x in (possessions,plays,dropbacks,targets)) or not targets<=dropbacks<=plays or (plays and not possessions):
        raise ValueError("inconsistent opportunity counts")
    return {"possessions":possessions,"plays_per_possession":plays/possessions if possessions else None,
            "dropback_rate":dropbacks/plays if plays else None,
            "target_conversion":targets/dropbacks if dropbacks else None,"targets":targets}

def spatial_opportunity(target_budget, zone_probs, conditional_shares):
    if not math.isfinite(target_budget) or target_budget<0 or not zone_probs or len(zone_probs)!=len(conditional_shares):
        raise ValueError("invalid budget or zones")
    def valid(a):
        return all(math.isfinite(x) and 0<=x<=1 for x in a) and abs(sum(a)-1)<1e-8
    k=len(conditional_shares[0])
    if not k or not valid(zone_probs) or any(len(s)!=k or not valid(s) for s in conditional_shares):
        raise ValueError("invalid allocation probabilities")
    return [target_budget*sum(p*s[i] for p,s in zip(zone_probs,conditional_shares)) for i in range(k)]
