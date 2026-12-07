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


# =====================================================================================================================
# V3 (2026-12-05 independent audit, research/rb_audit_2026-12-05/AUDIT.md). Research only: nothing below is imported by
# a production path, and importing this module changes no forecast. Coefficients are the values SELECTED ON 2025
# wk10-18 and scored once on 2026 wk4-12; see FITTED for provenance. PROJECTION_READY stays False.
# =====================================================================================================================
PROJECTION_READY = False
FITTED = {
    "source": "research/rb_audit_2026-12-05 (dev 2025 wk10-18, frozen eval 2026 wk4-12)",
    "k_player_ypc": 300,        # pseudo-carries; player W13 overall residual (lane-specific skill rejected, split-half r~0)
    "k_defense_ypc": 1000,      # pseudo-carries; defence last-13 overall residual (lane-specific vulnerability rejected)
    "k_explosive": 300,         # pseudo-carries for player / defence 10+ and stuff-rate offsets in the bucket model
    "lane_alpha": 50,           # prior strength of the offence lane mix in a player's lane distribution (descriptive only)
    "beta_vulnerability": 0.0,  # D3 coordinator adaptation to defensive lane residual: selected 0 by lane-choice likelihood
    "theta_early": 0.0,         # D7 early-success response after score/time/down control: ~0 (CI -0.02..0.04)
    "kappa_rb_share": 7.0,      # Dirichlet concentration of active-RB carry shares (dispersion 3.9x multinomial)
    "kappa_rb_target_share": 7.0,
    "team_rb_carry_var_over_mean": 1.9,
    "sigma_game_efficiency": 0.25,  # optional game latent on bucket logits; CRPS gain not significant (kept off by default)
    "rho_role_latent": 0.0,     # D8 carry-share/target-share copula; residual corr 0.2-0.37 but no CRPS gain
}
BUCKET_EDGES = (-99, 0, 1, 4, 7, 10, 15, 20, 40)  # neg, 0, 1-3, 4-6, 7-9, 10-14, 15-19, 20-39, 40+


def _finite(*xs):
    for x in xs:
        if x is None or not isfinite(float(x)): raise ValueError("nonfinite input")


def eb_effect(resid_sum, n, k):
    """Empirical-Bayes shrunk residual: sum(y - expected) / (n + k). Prior mean 0 because expected already holds the
    league baseline (never subtract the baseline twice)."""
    _finite(resid_sum, n, k)
    if n < 0 or k <= 0: raise ValueError("invalid exposure")
    return resid_sum / (n + k)


def matchup_ypc(league_lane_mean, lane_weights_, player_resid_sum, player_n, def_resid_sum, def_n, k_player=None, k_def=None):
    """D1+D2 collapsed (V3): expected YPC = sum_l w_l * league_l + player overall effect + defence overall effect.
    Lane enters only through the league lane baseline and the lane MIX; lane-specific player or defence deviations are
    NOT used (out of sample they made carry error worse, CI excluding 0). Defence residuals must be computed against
    league + opposing-rusher expectations (schedule-adjusted) before being passed in."""
    k_player = FITTED["k_player_ypc"] if k_player is None else k_player
    k_def = FITTED["k_defense_ypc"] if k_def is None else k_def
    if len(league_lane_mean) != len(lane_weights_): raise ValueError("lane mismatch")
    if any(w < 0 for w in lane_weights_) or abs(sum(lane_weights_) - 1) > 1e-9: raise ValueError("lane weights must sum to 1")
    base = sum(w * m for w, m in zip(lane_weights_, league_lane_mean))
    return base + eb_effect(player_resid_sum, player_n, k_player) + eb_effect(def_resid_sum, def_n, k_def)


def lane_mix(player_counts, offense_counts, league_share, alpha=None, gamma=0.0, defense_faced_share=None):
    """Descriptive lane distribution (where he runs). Player W13 counts smoothed toward the offence's lane mix.
    gamma tilts toward lanes opponents have run at against this defence (gamma 0.25 gave +0.005 nats/carry, no yardage
    value because lane efficiency is not predictive). Coordinator 'vulnerability' adaptation (beta) is deliberately absent."""
    alpha = FITTED["lane_alpha"] if alpha is None else alpha
    if not (len(player_counts) == len(offense_counts) == len(league_share)): raise ValueError("lane mismatch")
    if any(x < 0 for x in (*player_counts, *offense_counts)) or alpha < 0: raise ValueError("invalid counts")
    so = sum(offense_counts)
    osh = [(o + 5 * l) / (so + 5) for o, l in zip(offense_counts, league_share)]
    sp = sum(player_counts)
    w = [(p + alpha * o) / (sp + alpha) for p, o in zip(player_counts, osh)]
    if gamma and defense_faced_share is not None:
        w = [x * (d / l) ** gamma for x, d, l in zip(w, defense_faced_share, league_share)]
    s = sum(w)
    return [x / s for x in w]


def bucket_probs_from_logits(logits):
    """Softmax over the 9 carry buckets (one multinomial: monotone exceedance by construction, no threshold crossing)."""
    if len(logits) != len(BUCKET_EDGES): raise ValueError("nine buckets required")
    _finite(*logits)
    m = max(logits); e = [exp(z - m) for z in logits]; s = sum(e)
    return [x / s for x in e]


def exceedance(probs):
    """P(Y>=10), P(Y>=15), P(Y>=20), P(Y>=40) from bucket probabilities; validates the distribution."""
    if len(probs) != 9 or any(p < 0 for p in probs) or abs(sum(probs) - 1) > 1e-9: raise ValueError("invalid bucket distribution")
    return [sum(probs[5:]), sum(probs[6:]), sum(probs[7:]), probs[8]]


def sample_carry_yards(rng, probs, bucket_values, yards_to_goal, n=1):
    """Draw carry yards: bucket from probs, then an empirical within-bucket value; never beyond the goal line.
    bucket_values: 9 non-empty arrays of historical yards per bucket (the 40+ bucket keeps its real heavy tail)."""
    if len(bucket_values) != 9 or any(len(v) == 0 for v in bucket_values): raise ValueError("empty bucket")
    exceedance(probs)
    if not 0 < yards_to_goal <= 99: raise ValueError("invalid field position")
    b = rng.choice(9, size=n, p=np.asarray(probs, float))
    y = np.array([rng.choice(bucket_values[k]) for k in b], dtype=float)
    return np.minimum(y, yards_to_goal)


def active_shares(shares, active):
    """D6 V3: renormalise recency-weighted shares over the ACTIVE RB set (inactives known ~90 min pre-kickoff).
    This single step removed the -3.6 carry bias in role-change games and cut carry MAE 0.45 (eval, CI excl 0)."""
    if len(shares) != len(active) or any((not isfinite(s)) or s < 0 for s in shares): raise ValueError("invalid shares")
    w = [s if a else 0.0 for s, a in zip(shares, active)]
    t = sum(w)
    if t <= 0: raise ValueError("no active RB with positive share")
    return [x / t for x in w]


def recency_share(shares_oldest_first, half_life=3.0):
    """Exponentially weighted carry share over the W13 appearance window (zero-carry appearances included)."""
    if not shares_oldest_first: return None
    if half_life <= 0: raise ValueError("invalid half-life")
    n = len(shares_oldest_first)
    w = [0.5 ** ((n - 1 - i) / half_life) for i in range(n)]
    return sum(a * b for a, b in zip(w, shares_oldest_first)) / sum(w)


def simulate_rb_game(rng, ids, team_rb_carry_mean, team_rb_target_mean, carry_shares, target_shares, active, bucket_probs,
                     bucket_values, rec_yards_per_target, yards_to_goal=75, n_trials=2000, kappa=None, kappa_t=None,
                     team_var_over_mean=None):
    """RB-G (V3 master model, compact form). One trial = one team game: team RB carry budget (NB), active-set Dirichlet
    shares, multinomial carries (exact conservation), per-carry bucket draws, team RB target budget split by Dirichlet
    target shares, receiving yards per target. Rushing and receiving for a player come from the SAME trial index.
    ids: list of (player_id, game_id, scenario_id, engine_id, run_id) per RB; output keyed by ids + (trial,)."""
    kappa = FITTED["kappa_rb_share"] if kappa is None else kappa
    kappa_t = FITTED["kappa_rb_target_share"] if kappa_t is None else kappa_t
    vm = FITTED["team_rb_carry_var_over_mean"] if team_var_over_mean is None else team_var_over_mean
    k = len(ids)
    if not (len(carry_shares) == len(target_shares) == len(active) == len(bucket_probs) == k): raise ValueError("roster mismatch")
    if len({i[1] for i in ids}) != 1: raise ValueError("mixed game identities")
    if any(len(i) != 5 or any(v is None for v in i) for i in ids): raise ValueError("incomplete identity")
    _finite(team_rb_carry_mean, team_rb_target_mean)
    if team_rb_carry_mean <= 0 or team_rb_target_mean < 0 or vm <= 1: raise ValueError("invalid team budget")
    cs, ts = np.array(active_shares(carry_shares, active)), np.array(active_shares(target_shares, active))
    act = np.array(active, bool)
    rush = np.zeros((k, n_trials)); rec = np.zeros((k, n_trials)); car = np.zeros((k, n_trials), int); tgt = np.zeros((k, n_trials), int)
    r_nb = team_rb_carry_mean / (vm - 1)
    budget = rng.negative_binomial(r_nb, 1 / vm, n_trials)
    tbud = rng.poisson(team_rb_target_mean, n_trials) if team_rb_target_mean > 0 else np.zeros(n_trials, int)
    for m in range(n_trials):
        car[act, m] = rng.multinomial(budget[m], rng.dirichlet(kappa * cs[act]))
        tgt[act, m] = rng.multinomial(tbud[m], rng.dirichlet(kappa_t * ts[act]))
    for i in range(k):
        if not act[i]: continue
        tot = int(car[i].sum())
        if tot:
            draws = sample_carry_yards(rng, bucket_probs[i], bucket_values, yards_to_goal, tot)
            idx = np.repeat(np.arange(n_trials), car[i]); rush[i] = np.bincount(idx, weights=draws, minlength=n_trials)
        tt = int(tgt[i].sum())
        if tt:
            d = rng.choice(np.asarray(rec_yards_per_target, float), tt)
            idx = np.repeat(np.arange(n_trials), tgt[i]); rec[i] = np.bincount(idx, weights=d, minlength=n_trials)
    assert (car.sum(0) == budget).all() and (tgt.sum(0) == tbud).all() and not car[~act].any() and not tgt[~act].any()
    return {"carries": car, "rush_yards": rush, "targets": tgt, "rec_yards": rec, "combined": rush + rec,
            "carry_budget": budget, "target_budget": tbud, "ids": [tuple(i) for i in ids]}


def threshold_probs(samples, line=None, thresholds=(60, 80, 100, 125, 150), offsets=(10, 20, 30)):
    """P(Y >= t) for fixed thresholds and P(Y > line + d). Whole-number lines report push probability separately and
    over/under exclude pushes (pushes are never graded as unders)."""
    y = np.asarray(samples, float)
    if y.size == 0 or not np.isfinite(y).all(): raise ValueError("invalid samples")
    out = {f"p_ge_{t}": float((y >= t).mean()) for t in thresholds}
    if line is not None:
        _finite(line)
        push = float((y == line).mean()) if float(line).is_integer() else 0.0
        out.update({"p_over": float((y > line).mean()), "p_under": float((y < line).mean()), "p_push": push})
        out.update({f"p_over_line_plus_{d}": float((y > line + d).mean()) for d in offsets})
    return out


def market_flags(w13_avg, line, share_ew, share_active, team_rb_carry_change=0.0):
    """Market-board situation labels; descriptive, never a bet signal by themselves (avg >= line+15% hit 45% of overs on
    2026 wk8-12 FanDuel rushing mains, n=83)."""
    _finite(w13_avg, line, share_ew, share_active)
    flags = []
    gap = (w13_avg - line) / max(line, 10)
    if share_active / max(share_ew, 0.02) >= 1.3: flags.append("ROLE_PROMOTION")
    if share_active / max(share_ew, 0.02) <= 0.77: flags.append("ROLE_DEMOTION")
    if gap >= 0.15: flags.append("AVG_ABOVE_LINE_CHECK_SUPPRESSION")
    if gap <= -0.15: flags.append("LINE_ABOVE_AVG_CHECK_ROLE")
    if abs(team_rb_carry_change) >= 3: flags.append("TEAM_VOLUME_SHIFT")
    return flags
