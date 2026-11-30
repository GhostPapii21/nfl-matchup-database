"""Research-only spatial kernel; pregame inputs fitted externally.

Superseded for real-data work by engines/spatial (vectorised, CRN, fitted parameters; see engines/spatial/REVIEW.md).
Review fixes applied here (2026-11-30):
  * player role shock is now ONE game-level draw shared across zones (was independent per zone, which made a
    player's deep and short usage uncorrelated within a game and shrank his total-target variance);
  * completion variation now has a shared QB-game logit shock `qb_sigma` (was independent Beta per zone/player,
    i.e. no common accuracy effect between teammates). Defaults keep the old marginal means.
"""
import math
import random

def normalize(xs):
    if not xs or any(not math.isfinite(x) or x < 0 for x in xs) or sum(xs)<=0:
        raise ValueError("invalid weights")
    return [x/sum(xs) for x in xs]

def directional(counts, prior, strength):
    if len(counts)!=len(prior) or strength<=0 or any(x<0 for x in counts):
        raise ValueError("invalid counts/prior")
    return normalize([n+strength*p for n,p in zip(counts,normalize(prior))])

def adjusted(probs, offsets):
    if len(probs)!=len(offsets): raise ValueError("zone mismatch")
    m=max(offsets)
    return normalize([p*math.exp(o-m) for p,o in zip(probs,offsets)])

def conversion(catches, targets, prior, strength):
    if not 0<=catches<=targets or not 0<prior<1 or strength<=0:
        raise ValueError("invalid conversion inputs")
    return (catches+strength*prior)/(targets+strength)

def census(active, profiles, excluded):
    active=set(active)
    if set(profiles)&set(excluded) or set(profiles)|set(excluded)!=active or any(not v for v in excluded.values()):
        raise ValueError("unaccounted or conflicting player")
    return sorted(profiles)

def simulate(n, zone_probs, shares, catch_probs, yards, concentration, catch_strength, rng, qb_sigma=0.0):
    """One conditional game. n is targetable passes, not dropbacks.
    shares[z][i], catch_probs[z][i], yards[z][i] empirical samples."""
    if n<0 or int(n)!=n or concentration<=0 or catch_strength<=0: raise ValueError("invalid game inputs")
    p=normalize(zone_probs)
    if not len(p)==len(shares)==len(catch_probs)==len(yards): raise ValueError("zone mismatch")
    k=len(shares[0]); out=[[0,0,0] for _ in range(k)]
    def draw(ps): return normalize([rng.gammavariate(x*concentration,1) if x else 0 for x in normalize(ps)])
    zp=draw(p); sp=[]; cp=[]
    mean_share=[sum(p[z]*shares[z][i] for z in range(len(p))) for i in range(k)]
    g=draw(mean_share) if sum(mean_share)>0 else [0]*k
    mult=[g[i]/mean_share[i] if mean_share[i]>0 else 0 for i in range(k)]
    e=rng.gauss(0,qb_sigma) if qb_sigma>0 else 0.0
    for s,c,y in zip(shares,catch_probs,yards):
        if not len(s)==len(c)==len(y)==k or any(not 0<=x<=1 for x in c) or any(not a for a in y): raise ValueError("player mismatch")
        w=[a*b for a,b in zip(s,mult)]
        sp.append(normalize(w) if sum(w)>0 else normalize(s))
        cc=[]
        for x in c:
            q=rng.betavariate(x*catch_strength,(1-x)*catch_strength) if 0<x<1 else x
            if e and 0<q<1: q=1/(1+math.exp(-(math.log(q/(1-q))+e)))
            cc.append(q)
        cp.append(cc)
    for _ in range(n):
        z=rng.choices(range(len(p)),zp)[0]; i=rng.choices(range(k),sp[z])[0]; out[i][0]+=1
        if rng.random()<cp[z][i]:
            out[i][1]+=1; out[i][2]+=rng.choice(yards[z][i])
    return out

def self_test():
    assert directional([0,0],[.6,.4],10)==[.6,.4]
    assert abs(conversion(6,8,.5,2)-.7)<1e-12
    assert census(["a","b"],{"a":1},{"b":"inactive"})==["a"]
    try: census(["a","b"],{"a":1},{})
    except ValueError: pass
    else: raise AssertionError("missing player accepted")
    rng=random.Random(42); totals=[0,0]
    for _ in range(5000):
        o=simulate(30,[.6,.4],[[.7,.3],[.2,.8]],[[.8,.5],[.6,.7]],[[[10],[5]],[[15],[8]]],30,30,rng)
        assert sum(x[0] for x in o)==30 and all(x[1]<=x[0] for x in o)
        totals[0]+=o[0][0]; totals[1]+=o[0][1]
    assert abs(totals[0]/5000-15)<.2
    assert abs(totals[1]/5000-11.52)<.2
    print("PASS: census, shrinkage, conservation, simulated target and catch means (5000 synthetic games)")

if __name__=="__main__": self_test()
