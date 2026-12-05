"""Research-only rushing equations; no production weights changed."""
from math import exp, isfinite, log
from datetime import datetime
import numpy as np
from statistics import mean

def shrink(total,n,prior,k=25):
    if n<0 or k<=0: raise ValueError("invalid exposure")
    return (total+k*prior)/(n+k)

def lane_weights(counts,vulnerability,beta=0.0):
    if len(counts)!=len(vulnerability) or not counts or any(c<0 for c in counts):
        raise ValueError("invalid lanes")
    z=[beta*v for v in vulnerability]
    m=max(z)
    a=[(c+1)*exp(v-m) for c,v in zip(counts,z)]
    return [v/sum(a) for v in a]

def directional(carries,player_counts,player_yards,def_counts,def_yards,beta=0.0,k=25):
    """D1-D3: own lane skill and opponent residual; center relative to normal mix."""
    if carries<0 or sum(player_counts)<=0 or sum(def_counts)<=0: return None
    if len({len(x) for x in (player_counts,player_yards,def_counts,def_yards)})!=1: raise ValueError("lane mismatch")
    p0=sum(player_yards)/sum(player_counts); d0=sum(def_yards)/sum(def_counts)
    p=[shrink(y,n,p0,k) for n,y in zip(player_counts,player_yards)]
    v=[shrink(y,n,d0,k)-d0 for n,y in zip(def_counts,def_yards)]
    w=lane_weights(player_counts,v,beta); normal=lane_weights(player_counts,v,0)
    base=sum(a*b for a,b in zip(normal,p))
    delta=sum(a*(b+c) for a,b,c in zip(w,p,v))-base
    return {"weights":w,"baseline_ypc":base,"delta_ypc":delta,"yards_adjustment":carries*delta}

def contact_adjustment(carries,player_yac,def_yac,league_yac,coefficient):
    """Legacy API retired: requires component-specific calibrated parameters."""
    return None

def explosive_expectation(carries,rate,ordinary_mean,explosive_mean):
    """D5: mixture, not extra yards on top of already inclusive YPC."""
    if not 0<=rate<=1 or carries<0: raise ValueError("invalid mixture")
    return carries*((1-rate)*ordinary_mean+rate*explosive_mean)

def workload(plays,run_rates,shares):
    """D6: mutually exclusive score/quarter states; shares conditional on team rush."""
    if len({len(plays),len(run_rates),len(shares)})!=1: raise ValueError("state mismatch")
    if any(x<0 for x in plays) or any(not 0<=x<=1 for x in (*run_rates,*shares)): raise ValueError("invalid opportunity")
    return sum(n*r*s for n,r,s in zip(plays,run_rates,shares))

def early_response(remaining_plays,base_run_rate,early_residual,coefficient):
    """D7: bounded change in remaining run propensity, never retroactive."""
    if coefficient is None: return None
    if not 0<=base_run_rate<=1 or remaining_plays<0: raise ValueError("invalid state")
    if base_run_rate in (0,1): return remaining_plays*base_run_rate
    from math import log
    z=log(base_run_rate/(1-base_run_rate))+coefficient*early_residual
    p=1/(1+exp(-max(-60,min(60,z))))
    return remaining_plays*p

def combined_trials(rushing,receiving):
    """D8: require identical trial IDs and game/player/engine identity from caller."""
    if set(rushing)!=set(receiving) or not rushing: raise ValueError("unpaired trials")
    return {k:rushing[k]+receiving[k] for k in rushing}

# V2 contracts. Existing directional() is retained solely to reproduce the old ablation.
def timestamp(s):
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("timezone required")
    return d

def appearance_window(rows, player_id, cutoff):
    """Verified appearances, including zero-touch appearances, excluding DNP."""
    limit=timestamp(cutoff)
    eligible={}
    for r in rows:
        if r["player_id"]!=player_id: continue
        if r.get("appeared") is not True: continue
        if timestamp(r["game_end_utc"])>=limit or timestamp(r["available_utc"])>=limit: continue
        key=r["game_id"]
        if key in eligible and eligible[key]!=r: raise ValueError("conflicting appearance")
        eligible[key]=r
    return sorted(eligible.values(),key=lambda r:timestamp(r["game_end_utc"]))[-13:]

def residual_skill(yards, historical_ol, historical_def, n, k, current_ol):
    """D1: environmental components must be fitted jointly and PIT."""
    if any(x is None for x in (yards,historical_ol,historical_def,n,k,current_ol)): return None
    if n<0 or k<5: raise ValueError("invalid shrinkage")
    return current_ol+(yards-historical_ol-historical_def)/(n+k)

def defensive_residual(yards, expected_offense, n, k):
    """D2: expected_offense includes league lane mean; residual prior is zero."""
    if any(x is None for x in (yards,expected_offense,n,k)): return None
    if n<0 or k<=0: raise ValueError("invalid exposure")
    return (yards-expected_offense)/(n+k)

def coaching_shift(carries, baseline_weights, vulnerability, skill, beta, *, static_already_applied):
    """D3: if static applied, shift against full matched efficiency, not skill alone."""
    if not all(len(x)==7 for x in (baseline_weights,vulnerability,skill)): raise ValueError("seven lanes required")
    if carries<0 or any(w<0 for w in baseline_weights) or abs(sum(baseline_weights)-1)>1e-9: raise ValueError("invalid budget")
    if beta is None: return None
    z=[beta*v for v in vulnerability]; m=max(z)
    a=[w*exp(v-m) for w,v in zip(baseline_weights,z)]
    w=[x/sum(a) for x in a]
    matched=[p+v for p,v in zip(skill,vulnerability)]
    base=matched if static_already_applied else skill
    return {"weights":w,"yards_delta":carries*(sum(x*y for x,y in zip(w,matched))-sum(x*y for x,y in zip(baseline_weights,base)))}

def contact_yac(player, defense, league_player, league_defense, league_yac, lambda_rb, lambda_def, interaction):
    """D4: component replacement, no fabricated values; zero/negative ratios masked."""
    args=(player,defense,league_player,league_defense,league_yac,lambda_rb,lambda_def,interaction)
    if any(x is None or not isfinite(x) for x in args): return None
    if min(args[:5])<=0: return None
    if lambda_rb<0 or lambda_def<0 or interaction<0: raise ValueError("invalid coefficient")
    a=log(player/league_player); b=log(defense/league_defense)
    return league_yac*exp(lambda_rb*a+lambda_def*b+interaction*max(0,a)*max(0,b))

def explosive_buckets(exceedance):
    """D5: reject incoherent cumulative probabilities rather than distort tails."""
    if len(exceedance)!=4 or any(not 0<=x<=1 for x in exceedance) or any(a<b for a,b in zip(exceedance,exceedance[1:])): raise ValueError("nonmonotone exceedance")
    a,b,c,d=exceedance
    return [1-a,a-b,b-c,c-d,d]

def allocate_rb_budget(rng, budget, shares, active, concentration):
    """D6: budget is RB-only, after QB/WR attempts allocated by parent engine."""
    if not isinstance(budget,(int,np.integer)) or budget<0 or concentration<=0 or len(shares)!=len(active): raise ValueError("invalid budget")
    if any(not isfinite(x) or x<0 for x in shares): raise ValueError("invalid shares")
    idx=[i for i,(w,a) in enumerate(zip(shares,active)) if a and w>0]
    out=np.zeros(len(shares),dtype=int)
    if not idx:
        if budget: raise ValueError("unallocated RB budget")
        return out
    w=np.array([shares[i] for i in idx]); w=w/w.sum()
    out[idx]=rng.multinomial(budget,rng.dirichlet(concentration*w))
    return out

def triggered_response(base_rate, observed_yards, expected_yards, scale, coefficient, *, mode, origin, active, observed_utc=None, trigger_utc=None):
    """D7: explicit provenance guard; caller still responsible for trustworthy origin."""
    if mode=="pregame":
        if origin!="simulated": raise ValueError("pregame actual leakage")
    elif mode=="live":
        if origin!="observed" or not observed_utc or not trigger_utc or timestamp(observed_utc)>timestamp(trigger_utc): raise ValueError("future live state")
    else: raise ValueError("unknown trigger")
    if scale<=0 or not 0<=base_rate<=1: raise ValueError("invalid scale/rate")
    if not active or coefficient is None or base_rate in (0,1): return base_rate
    e=max(-2.5,min(2.5,(observed_yards-expected_yards)/scale))
    z=log(base_rate/(1-base_rate))+coefficient*e
    return 1/(1+exp(-max(-60,min(60,z))))

def joint_yards(rushing,receiving):
    """D8: keys are (player,game,scenario,engine,trial); reject cross-run joins."""
    if not rushing or set(rushing)!=set(receiving): raise ValueError("unpaired trials")
    if any(not isinstance(k,tuple) or len(k)!=6 or any(v is None for v in k) for k in rushing): raise ValueError("full identity including run ID required")
    if any(not isfinite(v) for d in (rushing,receiving) for v in d.values()): raise ValueError("nonfinite yards")
    return {k:rushing[k]+receiving[k] for k in rushing}
