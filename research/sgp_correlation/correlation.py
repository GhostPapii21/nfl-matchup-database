"""SGP correlation helpers (research only, shadow). NOT wired into any production path; no model weights or formulas here.

Pure functions, numpy/scipy only, so the slip generator worker can import them or copy the logic:
  event_lift / phi            lift = P(AB)/(P(A)P(B)) from 0/1 arrays
  game_log_corr_matrix        pairwise Spearman matrix of leg stats from a game-log frame (ratio to each player's trailing mean)
  tetrachoric_rho             latent normal correlation that reproduces an observed P(AB) given P(A), P(B)
  gaussian_copula_joint       joint hit probability for n legs from marginals + latent correlation matrix
  joint_from_draws            exact empirical joint from per-trial shared draws (only valid if legs share ONE simulated game state)
  sgp_edge                    true joint probability vs a book's SGP price, after a required margin for estimation error
  screen_legs                 conflicting-leg / banned-leg screen driven by generator_rules.json
Marginal probabilities must come from the existing model; nothing here re-estimates them.
"""
from __future__ import annotations
import json
from itertools import combinations
from pathlib import Path
import numpy as np
from scipy import stats
from scipy.optimize import brentq

RULES_PATH = Path(__file__).with_name("generator_rules.json")


def event_lift(a, b) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float)
    pa, pb = a.mean(), b.mean()
    if pa == 0 or pb == 0: return float("nan")
    return float((a * b).mean() / (pa * pb))


def phi(a, b) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float)
    if a.std() == 0 or b.std() == 0: return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def game_log_corr_matrix(df, stat_cols, trailing_mean_cols=None):
    """Spearman correlation matrix over legs' stats. If trailing_mean_cols (dict stat->col) is given, each stat is first
    divided by that column (a player's trailing mean) so the matrix measures co-movement relative to expectation, not size."""
    d = df[list(stat_cols)].astype(float).copy()
    if trailing_mean_cols:
        for s, m in trailing_mean_cols.items():
            d[s] = d[s] / df[m].replace(0, np.nan)
    d = d.dropna()
    rho, _ = stats.spearmanr(d.to_numpy())
    rho = np.atleast_2d(rho)
    return list(stat_cols), rho, len(d)


def _bvn_both_above(ta, tb, rho):
    # P(Za>ta, Zb>tb) via bivariate normal CDF with inclusion-exclusion
    mv = stats.multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]], allow_singular=True)
    return 1 - stats.norm.cdf(ta) - stats.norm.cdf(tb) + mv.cdf([ta, tb])


def tetrachoric_rho(pa: float, pb: float, pab: float) -> float:
    """Latent correlation rho so that P(both) = pab when each leg's marginal hit probability is pa, pb."""
    if not (0 < pa < 1 and 0 < pb < 1): raise ValueError("marginals must be in (0,1)")
    lo, hi = max(0.0, pa + pb - 1), min(pa, pb)
    if not (lo < pab < hi): return 1.0 if pab >= hi else -1.0
    ta, tb = stats.norm.ppf(1 - pa), stats.norm.ppf(1 - pb)
    return float(brentq(lambda r: _bvn_both_above(ta, tb, r) - pab, -0.999, 0.999))


def nearest_psd_corr(R, eps=1e-8):
    R = np.array(R, float); R = (R + R.T) / 2
    w, v = np.linalg.eigh(R); w = np.clip(w, eps, None)
    R2 = v @ np.diag(w) @ v.T; d = np.sqrt(np.diag(R2))
    return R2 / np.outer(d, d)


def gaussian_copula_joint(p, R, n=400_000, seed=20261211) -> dict:
    """P(all legs hit) for marginal hit probabilities p with latent correlation matrix R. Seeded Monte Carlo, with a standard error."""
    p = np.asarray(p, float); R = nearest_psd_corr(R)
    z = np.random.default_rng(seed).multivariate_normal(np.zeros(len(p)), R, size=n)
    hit = (z > stats.norm.ppf(1 - p)).all(axis=1)
    pj = float(hit.mean()); se = float(np.sqrt(max(pj * (1 - pj), 1e-12) / n))
    pi = float(np.prod(p))
    return {"p_joint": pj, "se": se, "p_independent": pi, "lift": pj / pi if pi > 0 else float("nan")}


def joint_from_draws(draws: dict, legs: list) -> dict:
    """draws: name -> array over trials, ALL from the same simulated game state per trial index. legs: (name, op, threshold).
    If the legs were simulated independently (e.g. separate seeds per leg), this equals the independent product: do not use it."""
    ops = {">": np.greater, ">=": np.greater_equal, "<": np.less, "<=": np.less_equal}
    hits = [ops[op](np.asarray(draws[name]), thr) for name, op, thr in legs]
    n = len(hits[0])
    if any(len(h) != n for h in hits): raise ValueError("draw arrays differ in length")
    allh = np.logical_and.reduce(hits); pj = float(allh.mean())
    pi = float(np.prod([h.mean() for h in hits]))
    return {"p_joint": pj, "p_independent": pi, "lift": pj / pi if pi > 0 else float("nan"), "n_trials": n}


def american_to_decimal(o: float) -> float:
    return 1 + o / 100 if o > 0 else 1 + 100 / abs(o)


def sgp_edge(p_joint: float, offered_decimal: float, p_joint_se: float = 0.0, min_edge: float = 0.03, z: float = 1.0) -> dict:
    """EV per unit = p*dec - 1. 'Conservative' EV uses p - z*se (estimation error counts against us). qualifies only if the
    conservative EV clears min_edge. All inputs must be pre-game and from the same pull time as the price."""
    ev = p_joint * offered_decimal - 1
    p_cons = max(0.0, p_joint - z * p_joint_se)
    ev_c = p_cons * offered_decimal - 1
    return {"fair_decimal": 1 / p_joint if p_joint > 0 else float("inf"), "offered_decimal": offered_decimal, "ev": ev, "ev_conservative": ev_c,
            "implied_p_offered": 1 / offered_decimal, "edge_pp": p_joint - 1 / offered_decimal, "qualifies": bool(ev_c >= min_edge)}


def load_rules(path=RULES_PATH):
    return json.loads(Path(path).read_text())


def screen_legs(legs: list, rules: dict | None = None) -> list:
    """legs: dicts with team, player, role (QB1/R1/R2/RB1/TEAM/GAME), market, side ('over'/'under'/'yes'), tier ('floor'/'median'/'ceiling').
    Returns a list of violation strings; empty = passes. Same-game legs only."""
    rules = rules or load_rules(); v = []
    for L in legs:
        if L["market"] in rules["banned_markets"]: v.append(f"banned market: {L['market']} ({L.get('player')})")
    for a, b in combinations(legs, 2):
        key = {a["market"], b["market"]}
        if a.get("player") and a.get("player") == b.get("player"):
            if {a["market"], b["market"]} <= set(rules["same_player_redundant_markets"]):
                v.append(f"redundant same-player stack: {a['player']} {a['market']} + {b['market']}")
        same_team = a.get("team") == b.get("team")
        for rule in rules["conflict_pairs"]:
            ra, rb = rule["a"], rule["b"]
            def m(L, r):
                return (L.get("role") == r["role"] and L.get("market") == r["market"] and L.get("side", "over") == r.get("side", "over"))
            for x, y in ((a, b), (b, a)):
                if m(x, ra) and m(y, rb) and (same_team == (rule["scope"] == "same_team")):
                    v.append(f"{rule['id']}: {x.get('player')} {x['market']} {x.get('side')} vs {y.get('player')} {y['market']} {y.get('side')} ({rule['why']})")
    return v
