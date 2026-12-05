"""Vectorised spatial play-level simulator with common random numbers (CRN).

One game = two TeamSpecs sharing one final-margin draw per trial (home margin m, away -m), so game script,
pass volume, rush volume and every player's line are drawn jointly. Neutral and matchup-adjusted runs reuse the
SAME uniforms (CRN), so  Q90[actual] - Q90[neutral]  isolates the matchup effect instead of Monte Carlo noise.

Per trial t for a team:
  margin_t ~ Normal(mu, sd);  script = lead(>=8) / close(|m|<=7) / trail(<=-8)   (disjoint bands of one latent)
  N_t ~ NegBin(mean = volume(margin_t), size)          targetable passes
  theta_t ~ Dirichlet(phi_q * P*)                       QB-specific directional overdispersion (Eq E)
  pi_t ~ Dirichlet(a_role * share)                      game-level player role shock, shared across zones
  for each pass: zone ~ theta_t; player ~ P(i | zone) * pi_t,i / share_i   (eligible active set + OTHER)
  completion ~ Bernoulli(sigmoid(logit[z,i] + e_t)), e_t ~ N(0, sigma_game) shared by all of that QB's throws
  yards, TD  = one WHOLE real completed play drawn from the player's own pool (weight n/(n+m)) or the
               position x zone pool -> explosive flag and goal-line truncation are consistent by construction
  carries ~ NegBin(volume(margin)); rusher ~ Dirichlet-multinomial; yards/TD from whole real rushes; scrambles
  separately from the QB's scramble pool.
Players outside the active set can never be drawn (their mass sits in OTHER, which is not reported as a player).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.special import expit
from scipy.stats import gamma as G

from .zones import NZ, UNK

QS = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)


@dataclass
class TeamSpec:
    team: str
    opp: str
    qb: str
    players: list                 # receivers incl. "OTHER" last
    pos: list
    share: np.ndarray             # [k]
    cond: np.ndarray              # [13, k]  P(i | z)
    P: dict                       # {"neutral": [13], "matchup": [13]}
    phi: float
    role_a: float
    logit: dict                   # {"neutral": [13,k], "matchup": [13,k]}
    sigma_game: float
    ysamp: dict                   # {(i,z): (own[n,2] or None, pool[m,2], w_own)}
    yfac: dict                    # {"neutral": [13], "matchup": [13]} yards multipliers (1 = off)
    rushers: list = field(default_factory=list)
    rpos: list = field(default_factory=list)
    rshare: np.ndarray = field(default_factory=lambda: np.zeros(0))
    rsamp: dict = field(default_factory=dict)     # {j: (own, pool, w)}
    rush_a: float = 30.0
    scr_samp: tuple | None = None
    vol: dict = field(default_factory=dict)       # {"pass": (fn(margin)->mean, size), "rush": ..., "scr": ...}
    canonical_workload: dict = field(default_factory=dict)


def _flat(samplers: dict, keys):
    """Pack (own, pool, w) samplers into flat arrays for vectorised gathering."""
    own_y, own_t, pool_y, pool_t = [], [], [], []
    meta = {}
    oo = po = 0
    for key in keys:
        own, pool, w = samplers[key]
        on = 0 if own is None else len(own)
        if on:
            own_y.append(own[:, 0]); own_t.append(own[:, 1])
        pool_y.append(pool[:, 0]); pool_t.append(pool[:, 1])
        meta[key] = (oo, on, po, len(pool), w if on else 0.0)
        oo += on
        po += len(pool)
    cat = lambda xs: np.concatenate(xs) if xs else np.zeros(1)
    return cat(own_y), cat(own_t), cat(pool_y), cat(pool_t), meta


def _gather(flat, meta_arr, idx, u_mix, u_idx):
    oy, ot, py, pt = flat
    oo, on, po, pn, w = (meta_arr[c][idx] for c in range(5))
    use_own = (u_mix < w) & (on > 0)
    j_own = oo + np.minimum((u_idx * np.maximum(on, 1)).astype(np.int64), np.maximum(on - 1, 0))
    j_pool = po + np.minimum((u_idx * pn).astype(np.int64), pn - 1)
    y = np.where(use_own, oy[np.minimum(j_own, len(oy) - 1)], py[j_pool])
    t = np.where(use_own, ot[np.minimum(j_own, len(ot) - 1)], pt[j_pool])
    return y, t


def _negbin(u, mean, size):
    """Inverse-CDF NegBin via gamma-Poisson with CRN uniforms u[...,2]."""
    lam = G.ppf(np.clip(u[..., 0], 1e-9, 1 - 1e-9), a=size, scale=np.maximum(mean, 1e-6) / size)
    from scipy.stats import poisson
    return poisson.ppf(np.clip(u[..., 1], 1e-9, 1 - 1e-9), lam).astype(np.int64)


def _dirichlet(u, alpha):
    g = G.ppf(np.clip(u, 1e-9, 1 - 1e-9), a=np.maximum(alpha, 1e-6))
    g = np.where(alpha[None, :] > 0, g, 0.0)
    return g / np.clip(g.sum(1, keepdims=True), 1e-300, None)


def simulate_team(spec: TeamSpec, margin: np.ndarray, rng_seed: int, mode: str = "matchup",
                  expl_rec: float = 20.0, expl_rush: float = 10.0, chunk: int = 25_000) -> dict:
    """Simulate one team's opportunity/production for len(margin) trials. Same rng_seed => same uniforms (CRN)."""
    n = len(margin)
    k = len(spec.players)
    out = {m: np.zeros((n, k), np.int32) for m in ("targets", "rec", "rec_td", "rec_expl")}
    out["rec_yds"] = np.zeros((n, k), np.float32)
    zone_t = np.zeros((k, NZ))
    r = len(spec.rushers)
    for m in ("carries", "rush_td", "rush_expl"):
        out[m] = np.zeros((n, r), np.int32)
    out["rush_yds"] = np.zeros((n, r), np.float32)
    out["scr"] = np.zeros(n, np.int32)
    out["scr_yds"] = np.zeros(n, np.float32)
    out["N_pass"] = np.zeros(n, np.int32)
    out["N_rush"] = np.zeros(n, np.int32)
    P = np.asarray(spec.P[mode])
    lg = np.asarray(spec.logit[mode])
    yf = np.asarray(spec.yfac[mode])
    keys = [(i, z) for i in range(k) for z in range(NZ)]
    flat = _flat(spec.ysamp, keys)
    meta = flat[4]
    meta_arr = [np.array([meta[(i, z)][c] for i in range(k) for z in range(NZ)]) for c in range(5)]
    flat = flat[:4]
    if r:
        rflat = _flat(spec.rsamp, list(range(r)))
        rmeta = rflat[4]
        rmeta_arr = [np.array([rmeta[j][c] for j in range(r)]) for c in range(5)]
        rflat = rflat[:4]
    rng = np.random.default_rng(rng_seed)
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        c = e - s
        mg = margin[s:e]
        # volumes
        fn, size = spec.vol["pass"]
        Np = _negbin(rng.random((c, 2)), fn(mg), size)
        fn, size = spec.vol["rush"]
        Nr = _negbin(rng.random((c, 2)), fn(mg), size)
        fn, size = spec.vol["scr"]
        Ns = _negbin(rng.random((c, 2)), fn(mg), size)
        out["N_pass"][s:e], out["N_rush"][s:e], out["scr"][s:e] = Np, Nr, Ns
        theta = _dirichlet(rng.random((c, NZ)), spec.phi * P)
        pi = _dirichlet(rng.random((c, k)), spec.role_a * spec.share)
        mult = pi / np.clip(spec.share[None, :], 1e-12, None)
        eps = rng.standard_normal(c) * spec.sigma_game
        Nmax = int(max(Np.max(), 1))
        uz, ui, uc, um, uy = (rng.random((c, Nmax)) for _ in range(5))
        live = np.arange(Nmax)[None, :] < Np[:, None]
        zc = np.cumsum(theta, 1)
        zc[:, -1] = 1.0 + 1e-9
        zone = (uz[:, :, None] > zc[:, None, :]).sum(2)                     # [c, Nmax]
        zone = np.minimum(zone, NZ - 1)
        w = spec.cond[None, :, :] * mult[:, None, :]                       # [c, 13, k]
        w = w / np.clip(w.sum(2, keepdims=True), 1e-300, None)
        if spec.canonical_workload:
            from personnel.workload import probabilities
            w = probabilities(w, spec.players, spec.canonical_workload, "target")
        wc = np.cumsum(w, 2)
        wc[:, :, -1] = 1.0 + 1e-9
        rows = np.arange(c)[:, None]
        pc = wc[rows, zone]                                                # [c, Nmax, k]
        who = np.minimum((ui[:, :, None] > pc).sum(2), k - 1)
        p = expit(lg[zone, who] + eps[:, None])
        comp = (uc < p) & live
        tl, ti = np.nonzero(live)
        np.add.at(out["targets"][s:e], (tl, who[tl, ti]), 1)
        np.add.at(zone_t, (who[tl, ti], zone[tl, ti]), 1)
        cl, ci = np.nonzero(comp)
        wi, zi = who[cl, ci], zone[cl, ci]
        key = wi * NZ + zi
        y, td = _gather(flat, meta_arr, key, um[cl, ci], uy[cl, ci])
        f = yf[zi]
        y = np.where((td > 0) | (f == 1.0), y, y * f)
        np.add.at(out["rec"][s:e], (cl, wi), 1)
        np.add.at(out["rec_yds"][s:e], (cl, wi), y.astype(np.float32))
        np.add.at(out["rec_td"][s:e], (cl, wi), td.astype(np.int32))
        np.add.at(out["rec_expl"][s:e], (cl, wi), (y >= expl_rec).astype(np.int32))
        # rushing
        if r:
            rp = _dirichlet(rng.random((c, r)), spec.rush_a * spec.rshare)
            if spec.canonical_workload:
                from personnel.workload import probabilities
                rp = probabilities(rp, spec.rushers, spec.canonical_workload, "carry", qb=spec.qb)
            Rmax = int(max(Nr.max(), 1))
            ur, um2, uy2 = (rng.random((c, Rmax)) for _ in range(3))
            rl = np.arange(Rmax)[None, :] < Nr[:, None]
            rc = np.cumsum(rp, 1)
            rc[:, -1] = 1.0 + 1e-9
            rw = np.minimum((ur[:, :, None] > rc[:, None, :]).sum(2), r - 1)
            tl, ti = np.nonzero(rl)
            j = rw[tl, ti]
            y, td = _gather(rflat, rmeta_arr, j, um2[tl, ti], uy2[tl, ti])
            np.add.at(out["carries"][s:e], (tl, j), 1)
            np.add.at(out["rush_yds"][s:e], (tl, j), y.astype(np.float32))
            np.add.at(out["rush_td"][s:e], (tl, j), td.astype(np.int32))
            np.add.at(out["rush_expl"][s:e], (tl, j), (y >= expl_rush).astype(np.int32))
        if spec.scr_samp is not None:
            Smax = int(max(Ns.max(), 1))
            us = rng.random((c, Smax))
            sl = np.arange(Smax)[None, :] < Ns[:, None]
            arr = spec.scr_samp
            ys = arr[np.minimum((us * len(arr)).astype(int), len(arr) - 1), 0] * sl
            out["scr_yds"][s:e] = ys.sum(1)
        else:
            rng.random((c, int(max(Ns.max(), 1))))  # keep the stream aligned
    out["zone_targets_mean"] = zone_t / n
    return out


def simulate_game(home: TeamSpec, away: TeamSpec, margin_mu: float, margin_sd: float, n: int, seed: int,
                  mode: str = "matchup") -> dict:
    """margin_mu: expected HOME final margin (from the pregame spread, i.e. -home_spread)."""
    rng = np.random.default_rng(seed)
    m = margin_mu + margin_sd * rng.standard_normal(n)
    h = simulate_team(home, m, seed + 1, mode)
    a = simulate_team(away, -m, seed + 2, mode)
    return {"margin_home": m, home.team: h, away.team: a}


def script_of(margin_team: np.ndarray) -> np.ndarray:
    """0 = trailing by 8+, 1 = within 7, 2 = leading by 8+ (offense-team perspective). Disjoint and exhaustive."""
    return np.where(margin_team <= -8, 0, np.where(margin_team >= 8, 2, 1))


SCRIPTS = ("trailing_8plus", "within_7", "leading_8plus")


def summarize(x: np.ndarray, thresholds=()) -> dict:
    x = np.asarray(x, dtype=float)
    q = np.quantile(x, QS)
    d = {"mean": float(x.mean()), "sd": float(x.std()), **{f"p{int(round(p * 100)):02d}": float(v) for p, v in zip(QS, q)},
         "trials": int(len(x))}
    if thresholds:
        d["p_over"] = {str(t): float((x > t).mean()) for t in thresholds}
    return d
