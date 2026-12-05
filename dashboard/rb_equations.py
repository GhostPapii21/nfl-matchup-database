"""Research-only rushing equations; no production weights changed."""
from math import exp, isfinite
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
    """D4: residual interaction only; coefficient must be fitted out of sample."""
    if any(v is None for v in (player_yac,def_yac,league_yac,coefficient)): return None
    if league_yac<=0: raise ValueError("invalid contact prior")
    return carries*coefficient*(player_yac-league_yac)*(def_yac-league_yac)/league_yac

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
