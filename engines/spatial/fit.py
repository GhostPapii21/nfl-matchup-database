"""Parameter fitting for the spatial engine. Everything is as-of a strict cutoff (game_date < cutoff).

Equation A  QB directional tendency      -> qb_direction()
Equation B  defensive target-allowance   -> defense_profiles()   (opportunity only; efficiency kept separate)
Equation C  joint player x zone allocation -> allocation()
Equation D  completion (hierarchical logit, ridge-shrunk random effects) -> CompletionModel
Equation E  game-level directional overdispersion (Dirichlet-multinomial phi, per QB, shrunk) -> fit_phi()
Equation G/H/L  conditional yardage / explosive / TD by resampling whole real plays -> PlayPools

See engines/spatial/REVIEW.md for the derivations and why each choice was made.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln

from .zones import NZ, UNK

EPS = 1e-12


# ----------------------------------------------------------------------------------------------- helpers
def _norm(v):
    v = np.asarray(v, dtype=float)
    s = v.sum()
    if not np.isfinite(s) or s <= 0:
        raise ValueError("cannot normalise")
    return v / s


def zone_counts(df: pd.DataFrame, keys) -> pd.DataFrame:
    """Rows keyed by `keys`, 13 zone-count columns 0..12."""
    c = df.groupby(list(keys) + ["zone"]).size().unstack("zone", fill_value=0)
    for z in range(NZ):
        if z not in c.columns:
            c[z] = 0
    return c[list(range(NZ))]


def league_prior(hist: pd.DataFrame, cutoff: str, days: int = 400) -> np.ndarray:
    lo = (pd.Timestamp(cutoff) - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    h = hist[hist.game_date >= lo]
    if h.empty:
        h = hist
    return _norm(np.bincount(h.zone.values, minlength=NZ) + 1.0)


# ----------------------------------------------------------------------------------------------- Equation A
@dataclass
class DirParams:
    lam: float = 0.10        # per-game exponential decay (games the QB played, not calendar days)
    kappa: float = 20.0      # prior concentration (pseudo-targets)
    team_kappa: float = 60.0  # concentration of team prior toward league
    rho_team: float = 0.5    # weight on games the QB played for a different team (regime change)
    sigma_season: float = 0.7  # weight multiplier on prior-season games (coaching/personnel turnover)
    prior: str = "team"      # "league" | "team"


class QBGames:
    """Per-QB and per-team game-level zone counts (precomputed once, sliced by date)."""

    def __init__(self, tg: pd.DataFrame):
        primary = tg.groupby(["game_id", "posteam", "passer_player_id"]).size().rename("n").reset_index()
        primary = primary.sort_values("n", ascending=False).drop_duplicates(["game_id", "posteam"])
        self.primary = primary  # primary passer per team-game
        c = zone_counts(tg, ["game_id", "posteam", "passer_player_id"])
        meta = tg.groupby(["game_id", "posteam", "passer_player_id"]).agg(
            game_date=("game_date", "first"), season=("season", "first"), defteam=("defteam", "first"))
        self.qb = meta.join(c).reset_index().sort_values("game_date")
        ct = zone_counts(tg, ["game_id", "posteam"])
        mt = tg.groupby(["game_id", "posteam"]).agg(game_date=("game_date", "first"), season=("season", "first"),
                                                     defteam=("defteam", "first"))
        self.team = mt.join(ct).reset_index().sort_values("game_date")
        self._qb_idx = {q: g for q, g in self.qb.groupby("passer_player_id")}
        self._tm_idx = {t: g for t, g in self.team.groupby("posteam")}

    def qb_rows(self, qb, before):
        g = self._qb_idx.get(qb)
        return g[g.game_date < before] if g is not None else self.qb.iloc[:0]

    def team_rows(self, team, before):
        g = self._tm_idx.get(team)
        return g[g.game_date < before] if g is not None else self.team.iloc[:0]


def _weighted(rows, team, season, p: DirParams):
    if rows.empty:
        return np.zeros(NZ), 0.0
    k = len(rows)
    dg = np.arange(k)[::-1]                      # 0 = most recent game
    w = np.exp(-p.lam * dg)
    w = w * np.where(rows.posteam.values == team, 1.0, p.rho_team)
    w = w * np.where(rows.season.values == season, 1.0, p.sigma_season)
    cnt = rows[list(range(NZ))].values.astype(float)
    return (w[:, None] * cnt).sum(0), float((w * cnt.sum(1)).sum())


def team_prior(qg: QBGames, team, season, before, league, p: DirParams):
    a, n = _weighted(qg.team_rows(team, before), team, season, p)
    return (a + p.team_kappa * league) / (n + p.team_kappa)


def qb_direction(qg: QBGames, qb, team, season, before, league, p: DirParams):
    """Equation A (corrected): recency/regime-weighted Dirichlet posterior mean with a hierarchical prior.
    Returns (P[13], effective_n)."""
    prior = team_prior(qg, team, season, before, league, p) if p.prior == "team" else league
    a, n = _weighted(qg.qb_rows(qb, before), team, season, p)
    return (a + p.kappa * prior) / (n + p.kappa), n


def multinomial_logloss(counts, P):
    counts = np.asarray(counts, float)
    return -(counts * np.log(np.clip(P, EPS, 1))).sum(), counts.sum()


def dm_loglik(counts, P, phi):
    """Dirichlet-multinomial log likelihood (up to the multinomial coefficient, which is phi-free)."""
    a = phi * np.clip(P, 1e-9, 1)
    n = counts.sum()
    return gammaln(phi) - gammaln(n + phi) + (gammaln(counts + a) - gammaln(a)).sum()


# ----------------------------------------------------------------------------------------------- Equation E
def fit_phi(rows, grid=np.exp(np.linspace(np.log(5), np.log(2000), 40)), tau=1.0, league_logphi=None):
    """rows: list of (counts[13], P[13]) pregame predictions with realised counts. Per-QB phi gets a normal
    prior on log phi around the league estimate (sd tau): penalised ML on a grid."""
    ll = np.array([sum(dm_loglik(c, P, f) for c, P in rows) for f in grid])
    if league_logphi is not None:
        ll = ll - 0.5 * ((np.log(grid) - league_logphi) / tau) ** 2
    return float(grid[int(np.argmax(ll))])


# ----------------------------------------------------------------------------------------------- Equation B
@dataclass
class DefParams:
    lam_days: float = 120.0   # recency in days for defensive games
    m: float = 15.0           # pseudo-count shrinkage of the observed/expected ratio
    beta: float = 0.5         # tilt strength (fitted chronologically; 0 = no defensive effect)
    eff_m: float = 40.0       # pseudo-completions for efficiency residual shrinkage
    gamma: float = 0.0        # yards-efficiency tilt (fitted; 0 = off)


def defense_profiles(pre: pd.DataFrame, cutoff: str, dp: DefParams) -> dict:
    """pre: rows (defteam, game_date, obs[13], exp[13]) where exp = N x pregame P of the opposing QB.
    Returns {def: log ratio X[13]}: log[(sum w*O + m*q) / (sum w*E + m*q)], q = league share per zone.
    Opponent-adjusted because E already contains the opposing QB's own tendency."""
    h = pre[pre.game_date < cutoff]
    if h.empty:
        return {}
    age = (pd.Timestamp(cutoff) - pd.to_datetime(h.game_date)).dt.days.values
    w = np.exp(-age / dp.lam_days)
    O = np.vstack(h.obs.values) * w[:, None]
    E = np.vstack(h.exp.values) * w[:, None]
    q = _norm(E.sum(0) + 1.0)
    out = {}
    for d, idx in h.groupby("defteam").indices.items():
        o, e = O[idx].sum(0), E[idx].sum(0)
        tot = e.sum()
        prior = dp.m * q * (tot / max(tot, 1.0)) * NZ  # m pseudo-targets per zone, scaled by league share
        out[d] = np.log((o + prior) / (e + prior))
    return out


def tilt(P, X, beta):
    """Equation B: P*(z) = P(z) exp(beta X(z)) / sum_j P(j) exp(beta X(j)). Stable (max-shift)."""
    s = beta * np.asarray(X)
    s = s - s.max()
    return _norm(np.asarray(P) * np.exp(s))


def defense_efficiency(tg: pd.DataFrame, comp_pred: np.ndarray, cutoff: str, dp: DefParams) -> dict:
    """Efficiency residual, separated from opportunity: per defense x depth band, shrunk log ratio of yards per
    target allowed vs a league expectation by zone. Used only in the yardage step (never in direction)."""
    h = tg[tg.game_date < cutoff]
    if h.empty:
        return {}
    age = (pd.Timestamp(cutoff) - pd.to_datetime(h.game_date)).dt.days.values
    w = np.exp(-age / dp.lam_days)
    zmean = h.groupby("zone").yds.mean()
    exp_y = h.zone.map(zmean).values
    band = np.where(h.zone.values == UNK, 4, h.zone.values // 3)
    df = pd.DataFrame({"d": h.defteam.values, "b": band, "w": w, "y": h.yds.values * w, "e": exp_y * w})
    g = df.groupby(["d", "b"]).agg(w=("w", "sum"), y=("y", "sum"), e=("e", "sum"))
    out = {}
    for (d, b), r in g.iterrows():
        prior_y = dp.eff_m * (r.e / max(r.w, EPS))
        out.setdefault(d, np.zeros(5))[b] = float(np.log((r.y + prior_y + 1e-9) / (r.e + prior_y + 1e-9)))
    return out


# ----------------------------------------------------------------------------------------------- Equation C
@dataclass
class AllocParams:
    lam: float = 0.12          # per team-game decay
    share_m: float = 8.0       # pseudo-targets toward position prior share
    zone_m: float = 12.0       # pseudo-targets toward position zone profile
    eta: float = 0.0           # role exponent on (recent snap share / historical snap share); 0 = off
    other_floor: float = 0.02  # minimum mass of the explicit OTHER bucket


POS_GROUP = {"WR": "WR", "TE": "TE", "RB": "RB", "FB": "RB", "QB": "QB"}
# team-target share per unit of offensive snap share, by position (2024-26 league averages, rounded)
POS_TARGET_RATE = {"WR": 0.237, "TE": 0.168, "RB": 0.171, "QB": 0.0}  # measured, engines/spatial/REVIEW.md


def position_zone_profiles(tg: pd.DataFrame, pos: dict) -> dict:
    g = tg.assign(pg=tg.receiver_player_id.map(pos).map(POS_GROUP).fillna("WR"))
    return {k: _norm(np.bincount(v.zone.values, minlength=NZ) + 1.0) for k, v in g.groupby("pg")}


def allocation(tg_team: pd.DataFrame, team: str, before: str, active: list, pos: dict, pos_prof: dict,
               ap: AllocParams, snap_ratio: dict | None = None, team_games: list | None = None,
               unmodeled: list | None = None, games_on: dict | None = None, snap_prior: dict | None = None):
    """Equation C (corrected): joint P(player, zone | team) = share_i * aff_i(z); then P(i | z) by Bayes across
    the ACTIVE set plus an explicit OTHER bucket. Neutral-matchup expectation reproduces share_i exactly, so
    route exposure and target share are not double counted (one share, one zone affinity).

    tg_team: team's historical targets (game_date < before). active: modeled player ids.
    Returns players (list incl. 'OTHER'), share[k], joint[k,13], cond[13,k] (P(i|z)), info dict."""
    h = tg_team[tg_team.game_date < before]
    gids = list(dict.fromkeys(h.sort_values("game_date").game_id)) if team_games is None else team_games
    k = len(gids)
    gw = {g: np.exp(-ap.lam * (k - 1 - j)) for j, g in enumerate(gids)}
    h = h.assign(w=h.game_id.map(gw).fillna(0.0))
    team_w_by_game = h.groupby("game_id").w.sum()  # weighted targets per game (w * count)
    played = h.groupby("receiver_player_id").game_id.unique()
    tot_w = float(h.w.sum())
    shares, joint, info = [], [], {}
    for pid in active:
        hp = h[h.receiver_player_id == pid]
        # denominator: team weighted targets in games the player was ON THE FIELD (snap counts), so games with
        # snaps but no target count against him; falls back to games with a target when snaps are unavailable.
        g_on = set(played.get(pid, []))
        if games_on and pid in games_on:
            g_on |= set(games_on[pid])
        g_on = [g for g in g_on if g in team_w_by_game.index]
        den = float(team_w_by_game.reindex(g_on).fillna(0).sum())
        num = float(hp.w.sum())
        pgp = POS_GROUP.get(pos.get(pid, "WR"), "WR")
        # prior share scales with recent snap share (route-participation proxy), never a flat positional floor
        sp_ = (snap_prior or {}).get(pid, 0.15)
        s = (num + ap.share_m * POS_TARGET_RATE.get(pgp, 0.15) * sp_) / (den + ap.share_m)
        if snap_ratio and ap.eta and pid in snap_ratio and np.isfinite(snap_ratio[pid]):
            s *= float(np.clip(snap_ratio[pid], 0.05, 4.0)) ** ap.eta
        zc = np.bincount(hp.zone.values, weights=hp.w.values, minlength=NZ) if len(hp) else np.zeros(NZ)
        aff = (zc + ap.zone_m * pos_prof.get(pgp, pos_prof.get("WR"))) / (zc.sum() + ap.zone_m)
        shares.append(s)
        joint.append(s * aff)
        info[pid] = dict(raw_share=num / den if den > 0 else 0.0, games_on=len(g_on), weighted_targets=num, pos=pgp)
    share = np.array(shares, dtype=float)
    # OTHER bucket = active-but-unmodeled players only (fringe call-ups, unknown ids). Inactive or departed
    # players do NOT keep their mass: it is redistributed to the active set zone by zone (role-dependent), because
    # cond = P(i | z) is renormalised over actives within each zone. `unmodeled` lists ids known to be active.
    act = set(active)
    unm = set(unmodeled or [])
    other_hist = float(h.loc[h.receiver_player_id.isin(unm), "w"].sum()) / max(tot_w, EPS)
    other = max(ap.other_floor, min(other_hist, 0.6))
    if share.sum() > 0:
        share = share / share.sum() * (1 - other)
        joint = np.vstack(joint)
        joint = joint / joint.sum(1, keepdims=True) * share[:, None]
    else:
        share = np.zeros(0)
        joint = np.zeros((0, NZ))
        other = 1.0
    oz = h.loc[~h.receiver_player_id.isin(act)]
    oprof = _norm(np.bincount(oz.zone.values, weights=oz.w.values, minlength=NZ) + 5 * pos_prof.get("WR"))
    joint = np.vstack([joint, other * oprof[None, :]]) if len(joint) else (other * oprof)[None, :]
    share = np.append(share, other)
    cond = (joint / np.clip(joint.sum(0, keepdims=True), EPS, None)).T  # [13, k]
    return list(active) + ["OTHER"], share, joint, cond, info


# ----------------------------------------------------------------------------------------------- Equation D
class CompletionModel:
    """logit P(cmp) = a_zone + u_qb + v_rec + d_def,band ; random effects ridge-penalised (Gaussian prior)
    = MAP of a hierarchical logit. Unseen QB/receiver/defense -> effect 0 (falls back to zone baseline).
    Recency: observations weighted exp(-age/tau_days)."""

    def __init__(self, tau_days=365.0, s_qb=0.25, s_rec=0.30, s_def=0.15):
        self.tau, self.s = tau_days, dict(qb=s_qb, rec=s_rec, d=s_def)

    def fit(self, tg: pd.DataFrame, cutoff: str):
        h = tg[(tg.game_date < cutoff)]
        age = (pd.Timestamp(cutoff) - pd.to_datetime(h.game_date)).dt.days.values
        w = np.exp(-age / self.tau)
        y = h.cmp.values.astype(float)
        z = h.zone.values
        qb_ix, qbs = pd.factorize(h.passer_player_id)
        rc_ix, rcs = pd.factorize(h.receiver_player_id)
        band = np.where(z == UNK, 4, z // 3)
        dkey = h.defteam.values.astype(object) + ":" + band.astype(str)
        d_ix, ds = pd.factorize(dkey)
        nq, nr, nd = len(qbs), len(rcs), len(ds)
        off = [0, NZ, NZ + nq, NZ + nq + nr, NZ + nq + nr + nd]
        lam = np.zeros(off[-1])
        lam[off[1]:off[2]] = 1 / self.s["qb"] ** 2
        lam[off[2]:off[3]] = 1 / self.s["rec"] ** 2
        lam[off[3]:off[4]] = 1 / self.s["d"] ** 2
        lam[:NZ] = 1e-4
        cols = [z, off[1] + qb_ix, off[2] + rc_ix, off[3] + d_ix]

        def f(theta):
            eta = sum(theta[c] for c in cols)
            p = 1 / (1 + np.exp(-eta))
            ll = (w * (y * np.log(p + EPS) + (1 - y) * np.log(1 - p + EPS))).sum()
            r = w * (y - p)
            g = np.zeros_like(theta)
            for c in cols:
                g += np.bincount(c, weights=r, minlength=len(theta))
            return -(ll - 0.5 * (lam * theta ** 2).sum()), -(g - lam * theta)

        base = np.log((np.bincount(z, weights=y, minlength=NZ) + 1) / (np.bincount(z, weights=1 - y, minlength=NZ) + 1))
        th0 = np.zeros(off[-1])
        th0[:NZ] = base
        res = minimize(f, th0, jac=True, method="L-BFGS-B", options=dict(maxiter=400))
        th = res.x
        self.a = th[:NZ]
        self.u = dict(zip(qbs, th[off[1]:off[2]]))
        self.v = dict(zip(rcs, th[off[2]:off[3]]))
        self.d = dict(zip(ds, th[off[3]:off[4]]))
        self.converged = bool(res.success)
        # game-level latent sd (QB-game) from residual overdispersion, method of moments
        p = 1 / (1 + np.exp(-sum(th[c] for c in cols)))
        g = pd.DataFrame({"g": h.game_id.values + h.passer_player_id.values, "y": y, "p": p})
        a = g.groupby("g").agg(n=("y", "size"), y=("y", "sum"), p=("p", "sum"), v=("p", lambda s: (s * (1 - s)).sum()))
        a = a[a.n >= 10]
        # logit-normal delta method: Var(sum y) ~ sum p(1-p) + sigma^2 (sum p(1-p))^2
        excess = ((a.y - a.p) ** 2 - a.v).sum() / max((a.v ** 2).sum(), EPS)
        self.game_dispersion_ratio = float(((a.y - a.p) ** 2).sum() / a.v.sum())
        self.sigma_game = float(np.sqrt(max(excess, 0.0)))
        return self

    def logit(self, qb, rec, defteam, zones=np.arange(NZ), use_def=True):
        band = np.where(zones == UNK, 4, zones // 3)
        d = np.array([self.d.get(f"{defteam}:{b}", 0.0) for b in band]) if use_def else 0.0
        return self.a[zones] + self.u.get(qb, 0.0) + self.v.get(rec, 0.0) + d


# ----------------------------------------------------------------------------------------------- Equations G/H/L
class PlayPools:
    """Empirical pools of WHOLE real completed plays (yards, air, yac, td, yardline) per player x depth band and
    per position x zone. A draw takes one real play, so yardage, explosive flag, YAC split and goal-line TD
    truncation are mutually consistent (no independent explosive event). Mixing weight n/(n+m) on the player's
    own plays (hierarchical shrinkage of the conditional distribution)."""

    def __init__(self, tg: pd.DataFrame, cutoff: str, pos: dict, m: float = 25.0, days: int = 730):
        lo = (pd.Timestamp(cutoff) - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
        c = tg[(tg.game_date < cutoff) & (tg.game_date >= lo) & (tg.cmp == 1)]
        c = c.assign(pg=c.receiver_player_id.map(pos).map(POS_GROUP).fillna("WR"))
        self.m = m
        self.pool = {}
        for (pg, z), g in c.groupby(["pg", "zone"]):
            self.pool[(pg, z)] = np.column_stack([g.yds.values, g.td.values])
        self.allz = {pg: np.column_stack([g.yds.values, g.td.values]) for pg, g in c.groupby("pg")}
        band = np.where(c.zone.values == UNK, 4, c.zone.values // 3)
        c = c.assign(band=band)
        self.own = {(r, b): np.column_stack([g.yds.values, g.td.values]) for (r, b), g in c.groupby(["receiver_player_id", "band"])}

    def sampler(self, pid, pg, z):
        """Return (own_array or None, pool_array, mix_weight_own)."""
        b = 4 if z == UNK else z // 3
        own = self.own.get((pid, b))
        pool = self.pool.get((pg, z))
        if pool is None or len(pool) < 5:
            pool = self.allz.get(pg, self.allz.get("WR"))
        n = 0 if own is None else len(own)
        return own, pool, n / (n + self.m)


class RushPools:
    def __init__(self, rs: pd.DataFrame, cutoff: str, pos: dict, m: float = 40.0, days: int = 730):
        lo = (pd.Timestamp(cutoff) - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
        c = rs[(rs.game_date < cutoff) & (rs.game_date >= lo)]
        c = c.assign(pg=c.rusher_player_id.map(pos).map(POS_GROUP).fillna("RB"))
        self.m = m
        self.pool = {pg: np.column_stack([g.yds.values, g.td.values]) for pg, g in c.groupby("pg")}
        self.own = {r: np.column_stack([g.yds.values, g.td.values]) for r, g in c.groupby("rusher_player_id")}

    def sampler(self, pid, pg):
        own = self.own.get(pid)
        pool = self.pool.get(pg, self.pool.get("RB"))
        n = 0 if own is None else len(own)
        return own, pool, n / (n + self.m)


# ----------------------------------------------------------------------------------------------- volume (Eq J inputs)
@dataclass
class VolumeModel:
    """log E[N] = log(off_rate) + alpha*log(def_allowed/league) + b*margin  (separately for targetable passes,
    designed rushes and scrambles); residual dispersion as negative-binomial size. Fitted by OLS on team-games with
    as-of (expanding, strictly earlier) rates. Margin = final offense-team margin, so the script mixture integrates
    over margin ~ Normal(-spread, sd)."""
    coef: dict = field(default_factory=dict)
    off: dict = field(default_factory=dict)
    dfa: dict = field(default_factory=dict)
    league: dict = field(default_factory=dict)
    size: dict = field(default_factory=dict)
    margin_sd: float = 13.5
    slope: dict = field(default_factory=dict)   # col -> team -> extra margin slope (team-specific game script), shrunk
    form: str = "linear"


# Team-specific game-script slope (run-when-ahead / pass-when-behind beyond the league slope), ridge-shrunk:
#   u_team = sum(w * m * r) / (sum(w * m^2) + k),  r = log-volume residual of the league model, m = final margin,
#   w = exp(-age_days / half_life). Tested in research/script_slope_2026-11-30 at k = 1.5k-24k: no out-of-sample
#   gain on either block (CIs include 0), so it is OFF by default. TB has the most negative pass slope in the league,
#   but the bent league curve below already captures most of the run-when-ahead effect.
SCRIPT_K: dict = {}
# League script shape. "linear": b*margin. "hinge": b*margin + c_lead*max(margin-7,0) + c_trail*min(margin+7,0), so
# a two-score lead can bend volume harder than a one-score game (the linear fit over-projected passes by ~1.6 when
# leading by 8+ on both 2025 and 2026 blocks).
SCRIPT_FORM = "hinge"   # beat linear on 2025 dev and 2026 eval (pass and rush log score, MAE)


def _script_cols(margin, form):
    m = np.asarray(margin, dtype=float)
    if form == "hinge":
        return [m, np.maximum(m - 7, 0), np.minimum(m + 7, 0)]
    return [m]
SCRIPT_HALF_LIFE = 300.0
SCRIPT_WINDOW_DAYS = 800


def script_slopes(x: pd.DataFrame, resid: np.ndarray, cutoff: str, k: float, half_life: float = SCRIPT_HALF_LIFE,
                  window_days: int = SCRIPT_WINDOW_DAYS) -> dict:
    """x: team-games strictly before cutoff (posteam, margin, game_date); resid: league-model log residuals."""
    age = (pd.Timestamp(cutoff) - pd.to_datetime(x.game_date)).dt.days.values.astype(float)
    ok = age <= window_days
    w = np.exp(-age / half_life) * ok
    d = pd.DataFrame({"t": x.posteam.values, "num": w * x.margin.values * resid, "den": w * x.margin.values ** 2})
    g = d.groupby("t")[["num", "den"]].sum()
    return (g.num / (g.den + k)).to_dict()


def team_game_volumes(cutoff: str) -> pd.DataFrame:
    from . import data as D
    p = D.pbp()
    p = p[p.game_date < cutoff]
    tg = D.targets(cutoff)
    rs = D.rushes(cutoff)
    sc = D.scrambles(cutoff)
    v = pd.DataFrame({"pass": tg.groupby(["game_id", "posteam"]).size(),
                      "rush": rs.groupby(["game_id", "posteam"]).size(),
                      "scr": sc.groupby(["game_id", "posteam"]).size()}).fillna(0)
    last = p.groupby(["game_id"]).agg(home=("home_team", "first"), away=("away_team", "first"),
                                     hs=("total_home_score", "max"), as_=("total_away_score", "max"),
                                     game_date=("game_date", "first"))
    v = v.reset_index()
    v = v.merge(last, left_on="game_id", right_index=True)
    v["defteam"] = np.where(v.posteam == v.home, v.away, v.home)
    v["margin"] = np.where(v.posteam == v.home, v.hs - v.as_, v.as_ - v.hs)
    return v.sort_values("game_date").reset_index(drop=True)


def fit_volume(cutoff: str, lam: float = 0.15, script_k: dict | None = None, script_form: str | None = None) -> VolumeModel:
    """script_k: {"pass": k, "rush": k}; default SCRIPT_K. Pass {} to switch team script slopes off.
    script_form: "linear" | "hinge" (default SCRIPT_FORM)."""
    script_k = SCRIPT_K if script_k is None else script_k
    form = SCRIPT_FORM if script_form is None else script_form
    v = team_game_volumes(cutoff)
    vm = VolumeModel(form=form)
    for col in ("pass", "rush", "scr"):
        vm.league[col] = float(v[v.game_date >= (pd.Timestamp(cutoff) - pd.Timedelta(days=400)).strftime("%Y-%m-%d")][col].mean())
        # as-of expanding exponentially weighted rates, shifted so the current game is excluded
        v[f"off_{col}"] = v.groupby("posteam")[col].transform(lambda s: s.shift().ewm(alpha=lam).mean())
        v[f"def_{col}"] = v.groupby("defteam")[col].transform(lambda s: s.shift().ewm(alpha=lam).mean())
        m = v[[f"off_{col}", f"def_{col}"]].notna().all(1) & (v[col] > 0)
        x = v[m]
        y = np.log(x[col].values) - np.log(np.clip(x[f"off_{col}"].values, 0.5, None))
        X = np.column_stack([np.ones(len(x)), np.log(np.clip(x[f"def_{col}"].values, .5, None) / vm.league[col]),
                             *_script_cols(x.margin.values, form)])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        vm.coef[col] = beta.tolist()
        mu = np.exp(X @ beta) * np.clip(x[f"off_{col}"].values, .5, None)
        var = float(np.mean((x[col].values - mu) ** 2))
        mm = float(np.mean(mu))
        vm.size[col] = float(mm ** 2 / max(var - mm, 1e-3)) if var > mm else 1e4
        if script_k.get(col):
            vm.slope[col] = script_slopes(x, y - X @ beta, cutoff, script_k[col])
        last = v.groupby("posteam")[col].apply(lambda s: s.ewm(alpha=lam).mean().iloc[-1])
        lastd = v.groupby("defteam")[col].apply(lambda s: s.ewm(alpha=lam).mean().iloc[-1])
        vm.off[col] = last.to_dict()
        vm.dfa[col] = lastd.to_dict()
    return vm


def volume_mean(vm: VolumeModel, col, team, opp, margin):
    b = vm.coef[col]
    off = vm.off[col].get(team, vm.league[col])
    dfa = vm.dfa[col].get(opp, vm.league[col])
    u = vm.slope.get(col, {}).get(team, 0.0)
    m = np.asarray(margin, dtype=float)
    script = sum(bi * c for bi, c in zip(b[2:], _script_cols(m, vm.form)))
    return off * np.exp(b[0] + b[1] * np.log(max(dfa, .5) / vm.league[col]) + script + u * m)


# ----------------------------------------------------------------------------------------------- role overdispersion
def role_concentration(obs_targets: np.ndarray, pred_share: np.ndarray, team_n: np.ndarray) -> float:
    """Method-of-moments Dirichlet concentration for game-to-game player target-share variation beyond the
    multinomial: Var(T) = N s(1-s) [1 + (N-1)/(a+1)]."""
    ok = (pred_share > 0.02) & (team_n > 10)
    T, s, N = obs_targets[ok], pred_share[ok], team_n[ok]
    r = ((T - N * s) ** 2).sum() / (N * s * (1 - s)).sum()
    mN = float(np.mean(N))
    if r <= 1:
        return 1e4
    return float(max((mN - r) / (r - 1), 1.0))
