"""DOOE mechanistic engine: both offenses simulated together, snap by snap, vectorised over trials.

State per trial: offense, down, distance, yardline_100, game clock, quarter/half, score, OT bookkeeping,
possession/red-zone flags. Every snap:
  1. accepted no-play penalty?           (fitted rate, offense+defense effects; whole real penalty drawn)
  2. play class                           Eq C multinomial {run, pass, punt, fg, kneel, spike} | state, coach,
                                          defense, vacated personnel, latent pass tendency
  3. outcome                              pass -> Eq D {target, untargeted, sack, scramble}; target -> zone, receiver,
                                          completion, INT, yards (spatial Eq A-E pools: P(zone), P(i|zone), role
                                          shock, completion logit + shared accuracy shock, whole real completions);
                                          run -> rusher (Dirichlet role shock) and whole real designed run x defensive
                                          run factor x latent rush efficiency; punt/FG/turnover -> fitted pools/curves
  4. state transition                     first down / next down / turnover on downs / TD (yards >= yardline) /
                                          safety / FG / punt / return TD; conversions come FROM the yards drawn,
                                          never sampled separately (Eq B)
  5. clock                                elapsed drawn from the real-play pool of the same outcome kind and clock
                                          regime (Eq A), scaled by coach tempo and the latent pace shock in
                                          regime 0; half and game boundaries end possessions; regular-season OT
Possessions, plays, dropbacks, targets, carries and team TDs therefore all EMERGE from one simulated clock: no
independent possession or volume count is imposed anywhere (Eq A requirement). Player totals equal team totals by
construction (every target/carry is credited to exactly one active player or the OTHER bucket).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from scipy.special import expit

from engines.spatial.sim import TeamSpec, _flat, _gather, _dirichlet
from engines.spatial.zones import NZ

from . import data as D
from .models import Params, KIND, feat_select, feat_db, feat_int, _group_labels, LATENT

CL = {c: i for i, c in enumerate(D.CLASSES)}
TEAM_STATS = ("possessions", "plays", "dropbacks", "targets", "pass_att", "untargeted", "sacks", "scrambles",
              "designed", "kneels", "spikes", "third_att", "third_conv", "rz_poss", "off_td", "top_sec", "ints",
              "fumbles", "punts", "fg_att", "fg_made", "points", "pass_td", "rush_td", "rec", "rec_yds", "rush_yds",
              "scr_yds", "penalties", "first_downs")


@dataclass
class TeamIn:
    team: str
    opp: str
    season: int
    coach: str
    qb: str
    spec: TeamSpec
    vac_rush: float = 0.0
    vac_tgt: float = 0.0
    mode: str = "matchup"


@dataclass
class Variant:
    name: str = "V4"
    latent: str = "corr"          # corr | indep | none
    personnel: bool = True        # vacated-share features in play selection
    use_def: bool = True          # defensive effects (selection, dropback outcomes, INT, penalties, run factor)
    tempo: bool = True
    acc_sd: float | None = None   # accuracy shock sd override (None: spatial OOS sigma_game)
    role_shocks: bool = True


def _offsets(model, gidx: dict):
    """Group-effect contributions for one (offense, defense) pairing as a [K] vector."""
    X = np.zeros((1, model.W.shape[1]))
    return model.eta(X, {k: np.asarray([v]) for k, v in gidx.items()})[0]


class Prepared:
    def __init__(self, P: Params, tin: TeamIn, var: Variant):
        s = tin.spec
        self.tin = tin
        lab_sel = {"coach": tin.coach, "team": f"{tin.team}_{tin.season}"}.get(P.coach_mode)
        g = {}
        if "off_pass" in P.select.groups_meta and lab_sel is not None:
            i = P.select.level_index("off_pass", [lab_sel])[0]
            g["off_pass"] = i
            g["off_4th"] = P.select.level_index("off_4th", [lab_sel])[0]
        if var.use_def and "def_pass" in P.select.groups_meta:
            g["def_pass"] = P.select.level_index("def_pass", [f"{tin.opp}_{tin.season}"])[0]
        self.sel_off = _offsets(P.select, g)
        gb = {"qb": P.dbout.level_index("qb", [tin.qb])[0], "off": P.dbout.level_index("off", [f"{tin.team}_{tin.season}"])[0]}
        if var.use_def and "def" in P.dbout.groups_meta:
            gb["def"] = P.dbout.level_index("def", [f"{tin.opp}_{tin.season}"])[0]
        self.db_off = _offsets(P.dbout, gb)
        gi = {"qb": P.intm.level_index("qb", [tin.qb])[0]}
        if var.use_def and "def" in P.intm.groups_meta:
            gi["def"] = P.intm.level_index("def", [f"{tin.opp}_{tin.season}"])[0]
        self.int_off = _offsets(P.intm, gi)[1]
        gp = {"off": P.pen.level_index("off", [f"{tin.team}_{tin.season}"])[0]}
        if var.use_def and "def" in P.pen.groups_meta:
            gp["def"] = P.pen.level_index("def", [f"{tin.opp}_{tin.season}"])[0]
        self.pen_logit = float(P.pen.W[1, 0] + _offsets(P.pen, gp)[1])
        self.fum_logit = float(P.fum.W[1, 0] + _offsets(P.fum, {"off": P.fum.level_index("off", [f"{tin.team}_{tin.season}"])[0]})[1])
        self.run_fac = float(P.run_def.get(f"{tin.opp}_{tin.season}", 1.0)) if var.use_def else 1.0
        tl = tin.coach if P.tempo_mode == "coach" else f"{tin.team}_{tin.season}"
        self.tempo = float(np.exp(P.tempo.get(tl, 0.0))) if var.tempo else 1.0
        # spatial allocation structures
        k = len(s.players)
        self.k = k
        self.P_zone = np.asarray(s.P[tin.mode])
        self.logit = np.asarray(s.logit[tin.mode])
        self.yfac = np.asarray(s.yfac[tin.mode])
        keys = [(i, z) for i in range(k) for z in range(NZ)]
        fl = _flat(s.ysamp, keys)
        self.rflat = fl[:4]
        meta = fl[4]
        self.rmeta = [np.array([meta[(i, z)][c] for i, z in keys]) for c in range(5)]
        r = len(s.rushers)
        self.r = r
        if r:
            fl = _flat(s.rsamp, list(range(r)))
            self.uflat = fl[:4]
            self.umeta = [np.array([fl[4][j][c] for j in range(r)]) for c in range(5)]
        self.qb_rush_j = s.rushers.index(tin.qb) if tin.qb in s.rushers else None
        self.scr = s.scr_samp[:, 0] if s.scr_samp is not None else np.array([5.0])
        self.vac = (tin.vac_rush if var.personnel else 0.0, tin.vac_tgt if var.personnel else 0.0)


def _draw(pool, u):
    return pool[np.minimum((u * len(pool)).astype(np.int64), len(pool) - 1)]


DISR_CENTER = [0.0]   # set per run: sigma^2/2 * (1 - 2 p_sack) keeps E[P(sack)] unchanged by the shock


def latent_draws(rng, n, lat: dict, var: Variant, acc_sd: float):
    """[n, 2, 5] team latent effects. corr: MVN(0, Sigma) with accuracy sd replaced by the spatial OOS sigma
    (one accuracy shock shared by targets AND drive success, so the spatial QB-game shock is not counted twice)."""
    names = lat["names"]
    Sig = np.array(lat["Sigma"], float)
    sd = np.sqrt(np.diag(Sig))
    ai = names.index("accuracy")
    scale = np.ones(len(names))
    scale[ai] = acc_sd / max(sd[ai], 1e-9)
    Sig = Sig * np.outer(scale, scale)
    if var.latent == "none":
        return np.zeros((n, 2, len(names)))
    if var.latent == "indep":
        Sig = np.diag(np.diag(Sig))
    L = np.linalg.cholesky(Sig + 1e-12 * np.eye(len(names)))
    z = rng.standard_normal((n, 2, len(names)))
    return z @ L.T


def simulate(P: Params, lat: dict, home: TeamIn, away: TeamIn, n: int, seed: int, var: Variant | None = None,
             chunk: int = 25_000, max_steps: int = 600, keep_trials: bool = True) -> dict:
    var = var or Variant()
    preps = [Prepared(P, home, var), Prepared(P, away, var)]
    acc_sd = var.acc_sd if var.acc_sd is not None else float(home.spec.sigma_game or 0.175)
    sd_d = 0.0 if var.latent == "none" else float(np.sqrt(np.array(lat["Sigma"])[lat["names"].index("disruption")][lat["names"].index("disruption")]))
    DISR_CENTER[0] = 0.5 * sd_d ** 2 * (1 - 2 * 0.07)
    out = {t: {s: np.zeros(n, np.float32) for s in TEAM_STATS} for t in (0, 1)}
    for t in (0, 1):
        out[t]["p_targets"] = np.zeros((n, preps[t].k), np.int16)
        out[t]["p_rec"] = np.zeros((n, preps[t].k), np.int16)
        out[t]["p_rec_yds"] = np.zeros((n, preps[t].k), np.float32)
        out[t]["p_rec_td"] = np.zeros((n, preps[t].k), np.int8)
        out[t]["p_carries"] = np.zeros((n, max(preps[t].r, 1)), np.int16)
        out[t]["p_rush_yds"] = np.zeros((n, max(preps[t].r, 1)), np.float32)
        out[t]["p_rush_td"] = np.zeros((n, max(preps[t].r, 1)), np.int8)
        out[t]["scr_td"] = np.zeros(n, np.int8)
    half_margin = np.zeros(n, np.float32)
    steps_used = 0
    rng = np.random.default_rng(seed)
    t0 = time.time()
    for s0 in range(0, n, chunk):
        e0 = min(n, s0 + chunk)
        steps_used = max(steps_used, _run_chunk(P, lat, preps, var, acc_sd, rng, out, half_margin, s0, e0, max_steps))
    res = {"home": home.team, "away": away.team, "n": n, "seed": seed, "variant": var.name, "steps_max": steps_used,
           "seconds": round(time.time() - t0, 2), "half_margin_home": half_margin}
    for t, tin in ((0, home), (1, away)):
        o = out[t]
        o["players"] = list(tin.spec.players)
        o["rushers"] = list(tin.spec.rushers)
        res[tin.team] = o
    return res


def _run_chunk(P, lat, preps, var, acc_sd, rng, out, half_margin, s0, e0, max_steps):
    c = e0 - s0
    sl = slice(s0, e0)
    Z = latent_draws(rng, c, lat, var, acc_sd)          # [c, 2, 5]
    zi = {nm: i for i, nm in enumerate(lat["names"])}
    theta, mult, rp = [], [], []
    for t in (0, 1):
        sp = preps[t].tin.spec
        theta.append(_dirichlet(rng.random((c, NZ)), sp.phi * preps[t].P_zone) if var.role_shocks
                     else np.repeat(preps[t].P_zone[None], c, 0))
        if var.role_shocks:
            pi = _dirichlet(rng.random((c, preps[t].k)), sp.role_a * sp.share)
            mult.append(pi / np.clip(sp.share[None, :], 1e-12, None))
        else:
            mult.append(np.ones((c, preps[t].k)))
        if preps[t].r:
            rp.append(_dirichlet(rng.random((c, preps[t].r)), sp.rush_a * sp.rshare) if var.role_shocks
                      else np.repeat(sp.rshare[None], c, 0))
            if sp.canonical_workload:
                from personnel.workload import probabilities
                rp[-1] = probabilities(rp[-1], sp.rushers, sp.canonical_workload, "carry", qb=sp.qb)
        else:
            rp.append(None)
    cond = [np.asarray(preps[t].tin.spec.cond) for t in (0, 1)]
    canonical_target = [None, None]
    for t in (0, 1):
        spec = preps[t].tin.spec
        if spec.canonical_workload:
            from personnel.workload import has_override, probabilities
            if has_override(spec.players, spec.canonical_workload, "target"):
                w = cond[t][None, :, :] * mult[t][:, None, :]
                w /= np.clip(w.sum(axis=-1, keepdims=True), 1e-300, None)
                canonical_target[t] = probabilities(w, spec.players, spec.canonical_workload, "target")

    # ---- state
    off = rng.integers(0, 2, c).astype(np.int8)
    r0 = off.copy()                                    # opening receiver
    yl = _draw(P.ko_start, rng.random(c)).astype(np.float32)
    down = np.ones(c, np.int8)
    togo = np.minimum(10, yl).astype(np.float32)
    g = np.full(c, 3600.0, np.float32)                 # game seconds remaining (regulation), OT: own clock
    ot = np.zeros(c, bool)
    ot_npos = np.zeros(c, np.int8)
    score = np.zeros((c, 2), np.float32)
    done = np.zeros(c, bool)
    fresh = np.ones(c, bool)
    rzf = np.zeros(c, bool)
    half_done = np.zeros(c, bool)
    O = out
    steps = 0
    ar = np.arange(c)

    def acc(t_arr, idx, stat, val):
        for t in (0, 1):
            m = t_arr == t
            if m.any():
                np.add.at(O[t][stat], s0 + idx[m], val[m] if np.ndim(val) else val)

    def new_poss(idx, new_off, new_yl):
        off[idx] = new_off
        yl[idx] = np.clip(new_yl, 1, 99)
        down[idx] = 1
        togo[idx] = np.minimum(10, yl[idx])
        fresh[idx] = True
        rzf[idx] = False
        ot_npos[idx] += ot[idx].astype(np.int8)

    def kickoff_to(idx, recv):
        if len(idx):
            new_poss(idx, recv, _draw(P.ko_start, rng.random(len(idx))))

    def try_after(idx, team):
        """PAT / two-point decision from the fitted margin-bucket rate, then outcome."""
        if not len(idx):
            return
        mg = score[idx, team] - score[idx, 1 - team]
        b = np.clip(mg, -21, 21).astype(int)
        p2 = np.array([P.two_rate.get(int(x), P.two_rate["_league"]) for x in b])
        go2 = rng.random(len(idx)) < p2
        pts = np.where(go2, 2.0 * (rng.random(len(idx)) < P.two_succ), 1.0 * (rng.random(len(idx)) < P.xp_make))
        score[idx, team] += pts

    while steps < max_steps:
        a = np.flatnonzero(~done)
        if not len(a):
            break
        steps += 1
        sc_before = score[a].copy()
        npos_before = ot_npos[a].copy()
        of = off[a]
        de = 1 - of
        gg = g[a]
        qtr = np.where(ot[a], 5, np.minimum(1 + ((3600 - gg) // 900).astype(int), 4))
        hsr = np.where(ot[a], gg, np.where(gg > 1800, gg - 1800, gg))
        gsr = np.where(ot[a], gg, gg)
        margin = score[a, of] - score[a, de]
        reg = D.regime(qtr, gsr, hsr, margin)
        elapsed = np.zeros(len(a), np.float32)
        kind = np.full(len(a), -1, np.int64)
        # ------------- 1. accepted no-play penalty
        pl = np.array([preps[0].pen_logit, preps[1].pen_logit])[of]
        isp = rng.random(len(a)) < expit(pl)
        if isp.any():
            j = np.flatnonzero(isp)
            ii = a[j]
            pp = P.pen_pool[np.minimum((rng.random(len(j)) * len(P.pen_pool)).astype(int), len(P.pen_pool) - 1)]
            gain = np.clip(pp[:, 0], -(100 - yl[ii]) / 2.0, yl[ii] - 1)
            yl[ii] -= gain
            fd = (pp[:, 1] > 0) | ((pp[:, 2] == 0) & (gain >= togo[ii]))
            togo[ii] = np.where(fd, np.minimum(10, yl[ii]), np.maximum(togo[ii] - gain, 1))
            down[ii] = np.where(fd, 1, down[ii])
            kind[j] = KIND["nplay"]
            acc(of[j], ii, "penalties", 1.0)
        # ------------- 2. play class
        q = np.flatnonzero(~isp)
        cls = np.full(len(a), -1, np.int64)
        if len(q):
            ii = a[q]
            vr = np.array([preps[0].vac[0], preps[1].vac[0]])[of[q]]
            vt = np.array([preps[0].vac[1], preps[1].vac[1]])[of[q]]
            X = feat_select(down[ii], togo[ii], yl[ii], margin[q], gsr[q], hsr[q], qtr[q], vr, vt)
            eta = X @ P.select.W.T + np.vstack([preps[0].sel_off, preps[1].sel_off])[of[q]]
            eta[:, CL["pass"]] += Z[ii, of[q], zi["pass"]]
            eta -= eta.max(1, keepdims=True)
            pr = np.exp(eta)
            pr /= pr.sum(1, keepdims=True)
            cls[q] = (rng.random(len(q))[:, None] > np.cumsum(pr, 1)).sum(1).clip(0, len(D.CLASSES) - 1)
            # possession counted at its first real snap (same definition as data.team_games)
            nf = fresh[ii]
            if nf.any():
                acc(of[q][nf], ii[nf], "possessions", 1.0)
                fresh[ii[nf]] = False
        # outcome containers (local index into a)
        yards = np.zeros(len(a), np.float32)
        td = np.zeros(len(a), bool)
        tov = np.zeros(len(a), np.int8)          # 1 int, 2 fumble
        offp = np.isin(cls, [CL["run"], CL["pass"], CL["kneel"], CL["spike"]])
        # third downs / red zone at the snap
        if offp.any():
            j = np.flatnonzero(offp)
            ii = a[j]
            acc(of[j], ii, "plays", 1.0)
            t3 = down[ii] == 3
            acc(of[j][t3], ii[t3], "third_att", 1.0)
            rzn = (yl[ii] <= 20) & ~rzf[ii]
            acc(of[j][rzn], ii[rzn], "rz_poss", 1.0)
            rzf[ii[rzn]] = True
        # ---- run
        j = np.flatnonzero(cls == CL["run"])
        if len(j):
            ii = a[j]
            acc(of[j], ii, "designed", 1.0)
            for t in (0, 1):
                m = of[j] == t
                if not m.any() or not preps[t].r:
                    continue
                jj, iii = j[m], ii[m]
                pr_ = preps[t]
                rc = np.cumsum(rp[t][iii], 1)
                who = np.minimum((rng.random(len(jj))[:, None] > rc).sum(1), pr_.r - 1)
                y, _ = _gather(pr_.uflat, pr_.umeta, who, rng.random(len(jj)), rng.random(len(jj)))
                f = pr_.run_fac * np.exp(Z[iii, t, zi["rush_eff"]])
                y = np.where(y > 0, y * f, y)
                yards[jj] = y
                np.add.at(O[t]["p_carries"], (s0 + iii, who), 1)
                kind[jj] = KIND["run"]
                fum = rng.random(len(jj)) < expit(pr_.fum_logit)
                tov[jj[fum]] = 2
                # remember rusher for crediting yards / TD after the transition
                _RUSH[t] = (jj, iii, who)
        # ---- dropbacks
        j = np.flatnonzero(cls == CL["pass"])
        if len(j):
            ii = a[j]
            acc(of[j], ii, "dropbacks", 1.0)
            Xb = feat_db(down[ii], togo[ii], yl[ii], margin[j], gsr[j], hsr[j], qtr[j])
            eb = Xb @ P.dbout.W.T + np.vstack([preps[0].db_off, preps[1].db_off])[of[j]]
            eb[:, 2] += Z[ii, of[j], zi["disruption"]] - DISR_CENTER[0]
            eb -= eb.max(1, keepdims=True)
            pb = np.exp(eb)
            pb /= pb.sum(1, keepdims=True)
            k_ = (rng.random(len(j))[:, None] > np.cumsum(pb, 1)).sum(1).clip(0, 3)
            Xi = feat_int(down[ii], yl[ii], margin[j], gsr[j], qtr[j])
            pint = expit(Xi @ P.intm.W[1] + np.array([preps[0].int_off, preps[1].int_off])[of[j]])
            # sacks
            m = k_ == 2
            if m.any():
                jj = j[m]
                yards[jj] = _draw(P.sack_yds, rng.random(len(jj)))
                kind[jj] = KIND["sack"]
                acc(of[jj], a[jj], "sacks", 1.0)
                fum = rng.random(len(jj)) < expit(np.array([preps[0].fum_logit, preps[1].fum_logit])[of[jj]])
                tov[jj[fum]] = 2
            # scrambles
            m = k_ == 3
            if m.any():
                jj = j[m]
                for t in (0, 1):
                    mm = of[jj] == t
                    if mm.any():
                        yards[jj[mm]] = _draw(preps[t].scr, rng.random(int(mm.sum())))
                kind[jj] = KIND["scramble"]
                acc(of[jj], a[jj], "scrambles", 1.0)
                fum = rng.random(len(jj)) < expit(np.array([preps[0].fum_logit, preps[1].fum_logit])[of[jj]])
                tov[jj[fum]] = 2
            # untargeted attempts
            m = k_ == 1
            if m.any():
                jj = j[m]
                kind[jj] = KIND["incomplete"]
                acc(of[jj], a[jj], "untargeted", 1.0)
                acc(of[jj], a[jj], "pass_att", 1.0)
                it = rng.random(len(jj)) < pint[m]
                tov[jj[it]] = 1
            # targets
            m = k_ == 0
            if m.any():
                jj = j[m]
                acc(of[jj], a[jj], "targets", 1.0)
                acc(of[jj], a[jj], "pass_att", 1.0)
                for t in (0, 1):
                    mm = of[jj] == t
                    if not mm.any():
                        continue
                    j2, i2 = jj[mm], a[jj[mm]]
                    pr_ = preps[t]
                    zc = np.cumsum(theta[t][i2], 1)
                    zone = np.minimum((rng.random(len(j2))[:, None] > zc).sum(1), NZ - 1)
                    if canonical_target[t] is not None:
                        w = canonical_target[t][i2, zone]
                    else:
                        w = cond[t][zone] * mult[t][i2]
                        w /= np.clip(w.sum(1, keepdims=True), 1e-300, None)
                    who = np.minimum((rng.random(len(j2))[:, None] > np.cumsum(w, 1)).sum(1), pr_.k - 1)
                    pc = expit(pr_.logit[zone, who] + Z[i2, t, zi["accuracy"]])
                    pi_ = np.minimum(pint[m][mm], 1 - pc)
                    u = rng.random(len(j2))
                    isint = u < pi_
                    comp = (~isint) & (u < pi_ + pc)
                    y, _ = _gather(pr_.rflat, pr_.rmeta, who * NZ + zone, rng.random(len(j2)), rng.random(len(j2)))
                    f = pr_.yfac[zone]
                    y = np.where(comp, np.where(f == 1.0, y, y * f), 0.0)
                    yards[j2] = y
                    kind[j2] = np.where(comp, KIND["complete"], KIND["incomplete"])
                    tov[j2[isint]] = 1
                    np.add.at(O[t]["p_targets"], (s0 + i2, who), 1)
                    np.add.at(O[t]["p_rec"], (s0 + i2[comp], who[comp]), 1)
                    _PASS[t] = (j2, i2, who, comp)
        # ---- kneel / spike
        j = np.flatnonzero(cls == CL["kneel"])
        if len(j):
            yards[j] = _draw(P.kneel_yds, rng.random(len(j)))
            kind[j] = KIND["kneel"]
            acc(of[j], a[j], "kneels", 1.0)
        j = np.flatnonzero(cls == CL["spike"])
        if len(j):
            kind[j] = KIND["spike"]
            acc(of[j], a[j], "spikes", 1.0)
            acc(of[j], a[j], "pass_att", 1.0)
        # ---------------- 4. transitions for offensive plays
        j = np.flatnonzero(offp)
        ii = a[j]
        nyl = yl[ii] - yards[j]
        is_td = (nyl <= 0) & (tov[j] == 0)
        is_sf = (nyl >= 100) & (tov[j] == 0)
        td[j] = is_td
        # credit player yards / TDs (yards beyond the goal line are truncated: TD at the goal line)
        ycred = np.where(is_td, yl[ii], np.where(is_sf, yards[j], yards[j]))
        yfull = np.zeros(len(a), np.float32)
        yfull[j] = ycred
        for t in (0, 1):
            if t in _RUSH:
                jj, iii, who = _RUSH.pop(t)
                np.add.at(O[t]["p_rush_yds"], (s0 + iii, who), yfull[jj])
                np.add.at(O[t]["p_rush_td"], (s0 + iii, who), td[jj].astype(np.int8))
                O[t]["rush_yds"][s0 + iii] += yfull[jj]
                O[t]["rush_td"][s0 + iii] += td[jj]
            if t in _PASS:
                j2, i2, who, comp = _PASS.pop(t)
                yy = yfull[j2] * comp
                np.add.at(O[t]["p_rec_yds"], (s0 + i2, who), yy)
                np.add.at(O[t]["p_rec_td"], (s0 + i2, who), (td[j2] & comp).astype(np.int8))
                O[t]["rec"][s0 + i2] += comp
                O[t]["rec_yds"][s0 + i2] += yy
                O[t]["pass_td"][s0 + i2] += td[j2] & comp
        sc = np.flatnonzero(kind[j] == KIND["scramble"])
        if len(sc):
            js = j[sc]
            for t in (0, 1):
                mm = of[js] == t
                if mm.any():
                    O[t]["scr_yds"][s0 + a[js[mm]]] += yfull[js[mm]]
                    O[t]["scr_td"][s0 + a[js[mm]]] += td[js[mm]]
                    O[t]["rush_td"][s0 + a[js[mm]]] += td[js[mm]]
        # first downs / downs
        conv = (~is_td) & (~is_sf) & (tov[j] == 0) & (yards[j] >= togo[ii])
        t3 = (down[ii] == 3) & (conv | is_td)
        acc(of[j][t3], ii[t3], "third_conv", 1.0)
        fdn = conv | is_td
        acc(of[j][fdn], ii[fdn], "first_downs", 1.0)
        acc(of[j][is_td], ii[is_td], "off_td", 1.0)
        live = (~is_td) & (~is_sf) & (tov[j] == 0)
        yl[ii[live]] = nyl[live]
        down[ii[live & conv]] = 1
        togo[ii[live & conv]] = np.minimum(10, yl[ii[live & conv]])
        nc = live & ~conv
        down[ii[nc]] += 1
        togo[ii[nc]] = np.maximum(togo[ii[nc]] - yards[j][nc], 1)
        # touchdowns
        if is_td.any():
            tdi = ii[is_td]
            tt = of[j][is_td]
            score[tdi, tt] += 6
            for t in (0, 1):
                m = tt == t
                try_after(tdi[m], t)
            kind[j[is_td]] = KIND["score"]
        # safeties
        if is_sf.any():
            sfi = ii[is_sf]
            tt = of[j][is_sf]
            score[sfi, 1 - tt] += 2
        # turnovers (INT / lost fumble), incl. return TDs
        tv = tov[j] > 0
        if tv.any():
            ti = ii[tv]
            tt = of[j][tv]
            acc(tt[tov[j][tv] == 1], ti[tov[j][tv] == 1], "ints", 1.0)
            acc(tt[tov[j][tv] == 2], ti[tov[j][tv] == 2], "fumbles", 1.0)
            spot = np.clip(yl[ti], 1, 99)          # line of scrimmage (pools are relative to the LOS)
            nm = np.where(tov[j][tv] == 1, "int", "fum")
            new_yl = np.zeros(len(ti), np.float32)
            rtd = np.zeros(len(ti), bool)
            for kname in ("int", "fum"):
                for b in range(10):
                    m = (nm == kname) & (np.minimum(spot // 10, 9) == b)
                    if m.any():
                        pool = P.to_pool[(kname, b)]
                        dd = pool[np.minimum((rng.random(int(m.sum())) * len(pool)).astype(int), len(pool) - 1)]
                        new_yl[m] = (100 - spot[m]) + dd[:, 0]
                        rtd[m] = dd[:, 1] > 0
            kind[j[tv]] = KIND["turnover"]
        # ---------------- punts / field goals
        jp = np.flatnonzero(cls == CL["punt"])
        jf = np.flatnonzero(cls == CL["fg"])
        for jj, nmk in ((jp, "punts"), (jf, "fg_att")):
            if len(jj):
                acc(of[jj], a[jj], nmk, 1.0)
        if len(jp):
            kind[jp] = KIND["punt"]
        if len(jf):
            dist = yl[a[jf]] + 18
            xf = np.column_stack([np.ones(len(jf)), dist / 10, (dist / 10) ** 2])
            made = rng.random(len(jf)) < expit(xf @ P.fg_coef)
            acc(of[jf][made], a[jf][made], "fg_made", 1.0)
            kind[jf] = np.where(made, KIND["score"], KIND["fg"])
        # ---------------- 5. clock
        for kk in np.unique(kind):
            if kk < 0:
                continue
            m = kind == kk
            for rr in np.unique(reg[m]):
                mm = np.flatnonzero(m & (reg == rr))
                elapsed[mm] = _draw(P.clock[(int(kk), int(rr))], rng.random(len(mm)))
        tm = np.array([preps[0].tempo, preps[1].tempo])[of] * np.exp(Z[a, of, zi["pace"]])
        elapsed = np.where(reg == 0, elapsed * tm, elapsed)
        # a snap cannot consume more than the time left in its half (or in regulation / OT)
        left = np.where(ot[a], gg, np.where(gg > 1800, gg - 1800, gg))
        elapsed = np.minimum(elapsed, np.maximum(left, 0) + 1e-3)
        tsnap = np.isin(cls, [CL["run"], CL["pass"], CL["kneel"], CL["spike"], CL["punt"], CL["fg"]]) | (kind == KIND["nplay"])
        acc(of[tsnap], a[tsnap], "top_sec", elapsed[tsnap])
        g_old = g[a].copy()
        g[a] = g_old - elapsed
        # ---------------- possession changes (after the clock so half/game ends can override them)
        # TD: kickoff to the other team
        if len(j) and is_td.any():
            kickoff_to(ii[is_td], 1 - of[j][is_td])
        if len(j) and is_sf.any():
            sfi = ii[is_sf]
            new_poss(sfi, 1 - of[j][is_sf], np.clip(_draw(P.ko_start, rng.random(len(sfi))) - 10, 20, 90))
        if len(j) and tv.any():
            nt = 1 - of[j][tv]
            ri = ti[rtd]
            if len(ri):   # defensive return TD: defense scores, then kicks off to the original offense
                score[ri, nt[rtd]] += 6
                for t in (0, 1):
                    m = nt[rtd] == t
                    try_after(ri[m], t)
                kickoff_to(ri, 1 - nt[rtd])
            nr = ~rtd
            if nr.any():
                new_poss(ti[nr], nt[nr], new_yl[nr])
        # turnover on downs
        if len(j):
            dn = live & (down[ii] > 4)
            if dn.any():
                di = ii[dn]
                new_poss(di, 1 - of[j][dn], 100 - yl[di])
        if len(jp):
            ip = a[jp]
            b = np.minimum(yl[ip] // 10, 9).astype(int)
            nyp = np.zeros(len(jp), np.float32)
            rt = np.zeros(len(jp), bool)
            for bb in np.unique(b):
                m = b == bb
                pool = P.punt_pool[int(bb)]
                dd = pool[np.minimum((rng.random(int(m.sum())) * len(pool)).astype(int), len(pool) - 1)]
                nyp[m], rt[m] = dd[:, 0], dd[:, 1] > 0
            recv = 1 - of[jp]
            if rt.any():
                score[ip[rt], recv[rt]] += 6
                for t in (0, 1):
                    m = recv[rt] == t
                    try_after(ip[rt][m], t)
                kickoff_to(ip[rt], of[jp][rt])
            if (~rt).any():
                new_poss(ip[~rt], recv[~rt], nyp[~rt])
        if len(jf):
            iff = a[jf]
            score[iff[made], of[jf][made]] += 3
            kickoff_to(iff[made], 1 - of[jf][made])
            mi = ~made
            if mi.any():
                new_poss(iff[mi], 1 - of[jf][mi], 100 - np.maximum(yl[iff[mi]] + 7, 20))
        # ---------------- half / game boundaries
        reg_a = ~ot[a]
        h_end = reg_a & (g_old > 1800) & (g[a] <= 1800)
        if h_end.any():
            hi = a[h_end]
            half_margin[s0 + hi - 0] = score[hi, 0] - score[hi, 1]
            g[hi] = 1800.0
            kickoff_to(hi, 1 - r0[hi])
        g_end = (g[a] <= 0)
        if g_end.any():
            ei = a[g_end]
            tie = score[ei, 0] == score[ei, 1]
            fin = ei[~tie | ot[ei]]
            done[fin] = True
            st = ei[tie & ~ot[ei]]
            if len(st):        # regular-season overtime: 10:00, coin toss
                ot[st] = True
                g[st] = 600.0
                kickoff_to(st, rng.integers(0, 2, len(st)).astype(np.int8))
                ot_npos[st] = 1
        # OT termination after scores
        mo = ot[a] & ~done[a]
        if mo.any():
            oi = a[mo]
            delta = score[oi] - sc_before[mo]
            lead = score[oi, 0] != score[oi, 1]
            stop = lead & (delta.sum(1) > 0) & ((npos_before[mo] >= 2) | (delta.max(1) >= 6))
            done[oi[stop]] = True
    for t in (0, 1):
        O[t]["points"][sl] = score[:, t]
    return steps


_RUSH: dict = {}
_PASS: dict = {}
