"""sim_v7 — three genuinely distinct NFL game/player simulation methods x three game scripts.

THIS IS A NEW ENGINE, NOT THE ORIGINAL sim_v6. The original (blob ab2144f0...) is preserved verbatim in
engines/sim_v6_recovered/ for provenance; its 'bias' mode is the MC sampler with a different multiplier
(identical medians in a 100K re-run), and it has no game-script axis, so it cannot meet the 3x3 contract.

Methods
  mc    Parametric Monte Carlo. Team TD/FG counts ~ Poisson around market-implied points with a shared pace
        factor and a per-team efficiency shock; quarter points by multinomial allocation of scores; team pass/rush
        volume from the simulated margin (league-fitted log-linear script slopes); player opportunity by
        Beta/multinomial shares; efficiency by Beta catch rate and Gamma yards; TDs allocated from team TDs by
        red-zone share. Player production is therefore tied to team scoring and game script.
  bias  Calibrated Bias. MC draws passed through a per-market probabilistic recalibration map fitted on
        chronological walk-forward PIT residuals (calibration.py). The map is applied as a monotone transform of
        each trial's draw, so the joint structure with team scoring is preserved. Status per market comes from
        the holdout scorecard: CALIBRATED_HOLDOUT_VALIDATED or EXPERIMENTAL_UNVALIDATED. No artifact -> REFUSED.
  gr    Game Randomness. Possession-driven empirical resampling: alternating drives on a 60-minute clock, each
        drive resampled from the team's real 2024-26 drives in the same game-state bucket (trailing 8+, within 7,
        leading 8+) and half. A resampled drive carries its real duration, points, and every player's real
        production on that drive, so player outcomes, team score, quarter score and script are jointly sampled.

Scenarios (favorite perspective; H = first-half margin, F = final regulation margin), disjoint, by rejection:
  favorite_controls  H > 0 and F >= 10
  competitive        |H| <= 6 and |F| <= 7
  underdog_chases    H >= 7 and F < 10     (dog trails by a score+ at half and is chasing)
  residual           exhaustive complement of the three primary scripts (reported separately)

Unconditional market probabilities weight each scenario's conditional distribution by its
empirical scenario frequency (acceptance_rate / sum of rates over the exhaustive partition).
"""
from __future__ import annotations

import hashlib
import os
import time

import numpy as np

from . import data as D
from . import calibration_gate as CG
from . import opportunity_v6 as O6
from . import share_gauge as SG
from . import scoring as SCORE

METHODS = ("mc", "bias", "gr")
PRIMARY_SCENARIOS = ("favorite_controls", "competitive", "underdog_chases")
RESIDUAL_SCENARIO = "residual"
SCENARIOS = PRIMARY_SCENARIOS  # default run_cells contract: primary cells
ALL_SCENARIOS = PRIMARY_SCENARIOS + (RESIDUAL_SCENARIO,)
PCTS = (5, 10, 15, 20, 25, 50, 75, 90, 95)
QB_STATS = ("att", "cmp", "passyds", "passtd", "car", "rushyds", "rushtd")
SK_STATS = ("tgt", "rec", "recyds", "rectd", "car", "rushyds", "rushtd")
MARKET = {"att": "pass_att", "cmp": "pass_cmp", "passyds": "pass_yds", "passtd": "pass_td", "car": "rush_att",
          "rushyds": "rush_yds", "rushtd": "rush_td", "tgt": "targets", "rec": "receptions", "recyds": "rec_yds",
          "rectd": "rec_td"}
# Joint TD capacity (2026-12-21 bias repair). Before this, receiving/rushing TDs were multinomial draws made
# BEFORE catches/carries, so 1-10% of draws credited a TD to a player with zero receptions (or carries) in that
# same draw. False restores the unconstrained allocation (draw order differs from 7.3.1).
TD_CAPACITY = os.environ.get("SIMV7_TD_CAPACITY", "1") == "1"
# Target fill (challenger, DEFAULT OFF). Same logic as RUSH_FILL_RESERVE for targets: modelled receivers' shares
# are scaled up so the unmodelled bucket keeps exactly TARGET_RESERVE (0.06 = 2024-25 fit-block share of team
# attempts thrown to unmodelled players). Replay showed the bucket at ~13% of attempts vs ~6% real.
TARGET_FILL_RESERVE = os.environ.get("SIMV7_TARGET_FILL", "0") == "1"
# Shared game-environment shock (game-script challenger, DEFAULT 0 = off and draw-for-draw identical). Each team's
# efficiency shock becomes rho*z_game + sqrt(1-rho^2)*z_team, so weather/officiating/game-flow style shocks move
# both offenses together. V5.1 found real home/away points correlation +0.08/+0.13 vs sim about -0.02.
ENV_RHO = float(os.environ.get("SIMV7_ENV_RHO", "0") or 0)
TARGET_RESERVE = 0.06
# Game Randomness hears the market, coverage and board opportunity (gr_board_inputs.py). SIMV7_GR_BOARD_INPUTS=0
# restores the 7.3.2 replay, which ignored all three.
GR_BOARD_INPUTS = os.environ.get("SIMV7_GR_BOARD_INPUTS", "1") == "1"
# Points no longer share the yardage efficiency shock, and scoring chances are limited (scoring.py).
SCORING_DECOUPLED = os.environ.get("SIMV7_SCORING_DECOUPLED", "1") == "1"
# Conserved team volume and shares (opportunity_v6.py). RB_V3, when switched on, still supplies its own back shares.
# Both switches exist so the walk-forward benchmark can measure each change on its own.
OPPORTUNITY_V6 = os.environ.get("SIMV7_OPPORTUNITY_V6", "1") == "1"
# Share, range and rushing-defense gauges (share_gauge.py). The share switches live in opportunity_v6.py.
RANGE_GAUGE = os.environ.get("SIMV7_RANGE_GAUGE", "1") == "1"
RUSH_DEFENSE_GAUGE = os.environ.get("SIMV7_RUSH_DEFENSE_GAUGE", "1") == "1"
_GAUGES_OFF = [n for n, on in (("target", O6.TARGET_GAUGE), ("carry", O6.CARRY_GAUGE), ("range", RANGE_GAUGE),
                               ("rush-defense", RUSH_DEFENSE_GAUGE)) if not on]
_VERSION = "sim_v7.5.0" if GR_BOARD_INPUTS else "sim_v7.5.0-gr-board-off"
ENGINE_VERSION = (f"{_VERSION}-joint-td-capacity" if TD_CAPACITY else f"{_VERSION}-td-capacity-off") + (
    "+gr-board-inputs" if GR_BOARD_INPUTS else "") + (
    "" if SCORING_DECOUPLED else "-scoring-coupled") + ("" if OPPORTUNITY_V6 else "-opportunity-v5") + (
    "".join(f"-{n}-gauge-off" for n in _GAUGES_OFF)) + (
    "+target-fill" if TARGET_FILL_RESERVE else "") + (f"+env-rho{ENV_RHO:g}" if ENV_RHO > 0 else "")


# Carries of backs who are out are redistributed over the active rushers instead of the other bucket
# (see opportunity.allocate_means). False reproduces the pre-fix engine for before/after comparisons.
RUSH_FILL_RESERVE = True

# RB V3 (research/rb_audit_2026-12-05, NFL-60). DEFAULT OFF. When on, MC only:
#  * RB/FB carry shares = recency-weighted (half-life 3 appearances) share of team rushes over the player's own
#    appearances in the window, renormalised over the rushers in ctx (pass inactives through team_context(exclude=)),
#    drawn JOINTLY from Dirichlet(kappa * means) instead of independent Betas (kappa=7 fitted on 2025 dev).
#  * RB/FB yards per carry = 9-bucket distribution (<0,0,1-3,4-6,7-9,10-14,15-19,20-39,40+), player counts shrunk
#    to league with k=300 pseudo-carries, values drawn from the league's real in-bucket RB yards (the 40+ pool holds
#    the real field-capped tail, so no draw exceeds an observed run), then x defence and game-efficiency factors.
# Non-RB rushers, GR and every other market are unchanged. Set env SIMV7_RB_V3=1 or engine.RB_V3=True.
RB_V3 = os.environ.get("SIMV7_RB_V3", "0") == "1"
RB_V3_KAPPA = 7.0
RB_V3_KEEP_RB_MASS = os.environ.get("SIMV7_RB_V3_KEEP_MASS", "0") == "1"  # off: worse on 2025 dev
RB_V3_K_BUCKET = 300.0
RB_V3_HALF_LIFE = 3.0
RB_BUCKET_EDGES = np.array([-99, 0, 1, 4, 7, 10, 15, 20, 40])


def _rb_v3_shares(ctx, ids):
    """Recency-weighted share of team rushes over each player's appearances (rows with any touch) in the window."""
    pg = ctx.pgame
    g = ctx.games.set_index("game_id")
    out = []
    for gs in ids:
        x = pg[(pg.gsis == gs) & ((pg.car + pg.tgt) > 0)].set_index("game_id")
        x = x.loc[[i for i in ctx.game_ids if i in x.index]]
        if x.empty:
            # No measured role is not evidence for a fabricated two-percent share.
            # An explicit current board prior may still supply workload downstream.
            out.append(0.0)
            continue
        s = (x.car / g.ra.reindex(x.index).clip(lower=1)).values
        w = 0.5 ** ((len(s) - 1 - np.arange(len(s))) / RB_V3_HALF_LIFE)
        out.append(float((w * s).sum() / w.sum()))
    return out


def _rb_v3_joint_shares(rng, means, n, *, kappa=RB_V3_KAPPA, reserve=0.02):
    """Draw active-player carry shares jointly; zero means stay exactly zero.

    Any unallocated mass is the explicit residual OTHER bucket. This avoids a
    per-player minimum concentration that gave zero-history players synthetic
    carries while keeping the team carry multinomial conservative.
    """
    m = np.asarray(means, dtype=float)
    if m.ndim != 1 or not np.isfinite(m).all() or (m < 0).any():
        raise ValueError("invalid RB workload means")
    if not 0 <= reserve < 1 or not np.isfinite(kappa) or kappa <= 0 or n < 0:
        raise ValueError("invalid RB joint-share configuration")
    total = float(m.sum())
    cap = 1.0 - reserve
    if total > cap:
        m = m * (cap / total)
    other = max(1.0 - float(m.sum()), reserve)
    alpha = np.r_[m * kappa, other * kappa]
    enabled = alpha > 0
    draws = np.zeros((int(n), len(alpha)), dtype=float)
    if n and enabled.any():
        draws[:, enabled] = rng.dirichlet(alpha[enabled], int(n))
    return draws[:, :-1]


def _rb_v3_rush_yards(rng, carries, player_yards, lg, factor):
    """Sum of per-carry bucket draws for one player across n trials (carries: int array length n)."""
    pool = lg.get("rb_bucket_pools")
    if pool is None:
        raise ValueError("RB_V3 needs league rb_bucket_pools (data.league_params)")
    lp = np.asarray(lg["rb_bucket_probs"], float)
    ys = np.asarray(player_yards, float)
    cnt = np.bincount(np.searchsorted(RB_BUCKET_EDGES, ys, side="right") - 1, minlength=9)[:9] if len(ys) else np.zeros(9)
    p = (cnt + RB_V3_K_BUCKET * lp) / (cnt.sum() + RB_V3_K_BUCKET)
    tot = int(carries.sum())
    out = np.zeros(len(carries))
    if tot == 0:
        return out
    b = rng.choice(9, size=tot, p=p / p.sum())
    y = np.empty(tot)
    for k in range(9):
        m = b == k
        if m.any():
            y[m] = rng.choice(pool[k], m.sum())
    idx = np.repeat(np.arange(len(carries)), carries.astype(int))
    out = np.bincount(idx, weights=y, minlength=len(carries))
    return out * factor


def seed_for(base: int, *parts) -> int:
    return (base + int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)) % (2**32)


def classify(H: np.ndarray, F: np.ndarray, include_residual: bool = False) -> dict:
    primary = {"favorite_controls": (H > 0) & (F >= 10),
               "competitive": (np.abs(H) <= 6) & (np.abs(F) <= 7),
               "underdog_chases": (H >= 7) & (F < 10)}
    if include_residual:
        hit = np.zeros(len(H), dtype=bool)
        for m in primary.values():
            hit |= m
        primary[RESIDUAL_SCENARIO] = ~hit
    return primary


def stat_keys(ctx) -> list:
    out = []
    for gs, role in zip(ctx.players.gsis, ctx.players.role):
        out += [(gs, s) for s in (QB_STATS if role == "QB" else SK_STATS)]
    return out


# --------------------------------------------------------------------------------------------- MC
def _beta(rng, m, v, n):
    m = float(np.clip(m, 1e-3, 0.999))
    v = float(max(min(v, m * (1 - m) * 0.9), 1e-5))
    k = m * (1 - m) / v - 1
    return rng.beta(m * k, (1 - m) * k, n)


def _gamma_sum(rng, k, mean, var, shift=0.0):
    """Sum of k iid (Gamma(mean+shift, var) - shift) draws, vectorised: Gamma(k*a, theta) - shift*k."""
    m = mean + shift
    var = max(var, 1.0)
    a, th = m * m / var, var / m
    out = np.zeros(len(k))
    pos = k > 0
    out[pos] = rng.gamma(k[pos] * a, th) - shift * k[pos]
    return out


def _shares(ctx, col, teamcol, ids):
    pg = ctx.pgame
    g = ctx.games.set_index("game_id")
    res = []
    for gs in ids:
        x = pg[pg.gsis == gs].set_index("game_id")[col].reindex(ctx.game_ids).fillna(0)
        s = (x / g[teamcol].reindex(ctx.game_ids).clip(lower=1)).values
        active = (x.values > 0)
        sa = s[active] if active.any() else s
        last3 = s[-3:][active[-3:]] if active[-3:].any() else sa
        m = 0.6 * sa.mean() + 0.4 * last3.mean()
        v = max(np.var(sa, ddof=1) if len(sa) > 1 else (m * 0.3) ** 2, (m * 0.15) ** 2, 1e-4)
        res.append((m, v))
    return res


def mc_team_plan(ctx, opp_ctx, implied_pts: float | None):
    lg = ctx.league
    g = ctx.games
    pts_hist = g.pts.mean()
    if implied_pts is None:   # no market: regress team scoring and opponent allowance to league mean
        implied_pts = 0.5 * (0.6 * pts_hist + 0.4 * lg["pts_mean"]) + 0.5 * (0.6 * opp_ctx.games.opp_pts.mean() + 0.4 * lg["pts_mean"])
    td7, fg3 = 7 * g.td.sum(), 3 * g.fg.sum()
    r = (td7 + 20 * 0.70) / (td7 + fg3 + 20)
    p_pass = (g.pass_td.sum() + 2 * 0.6) / (g.td.sum() + 2)
    qtot = g[["q1", "q2", "q3", "q4"]].sum().values
    qsh = (qtot + 40 * np.array([0.2, 0.3, 0.2, 0.3])) / (qtot.sum() + 40)
    return dict(implied=float(implied_pts), lam_td=r * implied_pts / 6.95, lam_fg=(1 - r) * implied_pts / 3.0,
                p_pass=float(p_pass), qsh=qsh / qsh.sum(), pa=g.pa.mean(), ra=g.ra.mean(),
                db=g.db.mean(), designed=(g.ra - g.scr - g.kn).mean(),
                exp_margin=0.0)


def _coverage_share_means(ctx, rec_ids, adj) -> list:
    """Historical Beta means tilted by coverage allocation multipliers (inferred/measured mix)."""
    base = _shares(ctx, "tgt", "pa", rec_ids) if rec_ids else []
    alloc = (adj.get("coverage_allocation") or {}).get("receivers") or {}
    out = []
    for i, gs in enumerate(rec_ids):
        m, v = base[i]
        mult = float((alloc.get(gs) or {}).get("target_share_multiplier") or 1.0)
        # Board target-share levels are applied once by opportunity.allocate_means.
        # Coverage here changes matchup-specific allocation only, avoiding double counting.
        m = float(np.clip(m * mult, 1e-3, 0.85))
        out.append((m, v))
    return out


def _capacity_alloc(rng, total, weights, cap, rounds: int = 12):
    """Multinomial(total, weights) per draw, constrained to alloc <= cap per draw. Excess is re-drawn over
    buckets with spare capacity (same weights). Returns (alloc, spill) where spill = units that fit nowhere."""
    total = np.asarray(total, dtype=np.int64)
    weights = np.asarray(weights, dtype=float)
    A = rng.multinomial(total, weights)
    for _ in range(rounds):
        ex = np.maximum(A - cap, 0)
        if not ex.any():
            break
        A = A - ex
        left = ex.sum(1)
        w = weights[None, :] * (cap - A > 0)
        ws = w.sum(1)
        rows = np.flatnonzero((left > 0) & (ws > 0))
        if not len(rows):
            break
        A[rows] += rng.multinomial(left[rows], w[rows] / ws[rows, None])
    A = np.minimum(A, cap)
    return A, total - A.sum(1)


def _rz_td_weights(ctx, ids, team_rz, share_mean, kind: str, opp_allow: float = 1.0):
    """Red-zone / goal-line TD allocation weights with defensive allowance tilt."""
    # kind: 'pass' uses rz targets; 'rush' uses rz carries; goal-line = yardline<=5 approx via 0.35 of RZ
    w = []
    for i, g in enumerate(ids):
        rz_t, rz_c = ctx.rz.get(g, (0.0, 0.0))
        rz = rz_t if kind == "pass" else rz_c
        sh = float(share_mean[i]) if i < len(share_mean) else 0.0
        gl = 0.35 * rz  # proxy goal-line usage from RZ (measured RZ counts; GL not separately tagged here)
        w.append((rz + 2 * gl + 3 * sh) * float(opp_allow))
    w.append(max(0.03 * (sum(w) + 1), 0.03))  # _other
    w = np.asarray(w, dtype=float)
    return w / w.sum()


def mc_batch(ctxs: dict, plans: dict, n: int, rng) -> dict:
    """One batch of n MC games. ctxs/plans keyed by team. Returns dict of float32 arrays."""
    teams = list(ctxs)
    lg = ctxs[teams[0]].league
    sig_e = 0.5 * lg["sd_log_ypp"]
    pace = rng.lognormal(0, 0.06, n)
    out, pts, qp = {}, {}, {}
    eff = {}
    z_game = rng.standard_normal(n) if ENV_RHO > 0 else None
    for t in teams:
        P = plans[t]
        z = rng.standard_normal(n)
        if z_game is not None:
            z = ENV_RHO * z_game + np.sqrt(1 - ENV_RHO ** 2) * z
        if not SCORING_DECOUPLED:
            e = np.exp(sig_e * z - sig_e ** 2 / 2)
            eff[t] = e
        # Mild opponent-defense points tilt when available
        opp = [x for x in teams if x != t][0]
        def_pts = float((plans[t].get("defensive") or {}).get("opp_points_factor", 1.0))
        lesson_pts = float(plans[t].get("lesson_points_factor", 1.0))
        if SCORING_DECOUPLED:
            td, fg = SCORE.draw_scores(rng, P["lam_td"] * def_pts * lesson_pts, P["lam_fg"] * def_pts, n)
        else:
            td = rng.poisson(P["lam_td"] * e * pace * def_pts * lesson_pts)
            fg = rng.poisson(P["lam_fg"] * pace * def_pts)
        tdq = rng.multinomial(td, P["qsh"])
        fgq = rng.multinomial(fg, P["qsh"])
        xpq = rng.binomial(tdq, 0.95)
        qp[t] = 6 * tdq + xpq + 3 * fgq
        pts[t] = qp[t].sum(1)
        if SCORING_DECOUPLED:
            eff[t] = SCORE.efficiency_shock(z, pts[t], sig_e)
        out[f"{t}|td"] = td
    for t in teams:
        o = [x for x in teams if x != t][0]
        ctx, P = ctxs[t], plans[t]
        margin = pts[t] - pts[o]
        exp_m = P["implied"] - plans[o]["implied"]
        noise = rng.lognormal(0, 0.10, n)
        adj = P.get("defensive", {})
        qb = ctx.players.gsis.iloc[0]
        scr_prof = adj.get("scramble") or {}
        layered = ("MEASURED", "EXPERIMENTAL_UNVALIDATED")
        from . import scramble as SC
        if OPPORTUNITY_V6 and scr_prof.get("status") not in layered:
            scr_prof = SC.qb_scramble_profile(qb, ctx.cutoff)
        layered = scr_prof.get("status") in layered
        v6 = O6.expected_volume(lg["volume_v6"], t, o, exp_m) if OPPORTUNITY_V6 else None
        # With the pressure layer on, the draw is dropbacks; attempts are what remains after sacks and scrambles.
        passes = v6["db"] if v6 else P["db"] if layered else P["pa"]
        rushes = v6["skr"] if v6 else P["designed"] if layered else P["ra"]
        PA0 = rng.poisson(np.clip(passes * pace * noise * np.exp(lg["bP"] * (margin - exp_m)), 5, 90 if layered else 80))
        shared = P.get("shared_intelligence") or {}
        from .shared_intelligence import require_enabled_recall, yard_multiplier
        require_enabled_recall(shared)
        applied = set()
        if not layered:   # this factor is a sack-rate ratio; the layer already removes sacks once
            PA0 = rng.binomial(PA0, min(1., adj.get("attempts", 1.))) + rng.poisson(PA0 * max(0., adj.get("attempts", 1.) - 1.))
        RA = rng.poisson(np.clip(rushes * pace / noise ** 0.5 * np.exp(lg["bR"] * (margin - exp_m)), 5, 60))
        pl = ctx.players
        rec_ids = [g for g, r in zip(pl.gsis, pl.role) if r != "QB" and ctx.pgame[ctx.pgame.gsis == g].tgt.sum() > 0]
        # Designed rushers exclude QB scramble volume; QB designed runs handled via scramble profile
        rush_ids = [g for g in pl.gsis if g != qb and ctx.pgame[ctx.pgame.gsis == g].car.sum() > 0]
        # --- pressure / scramble on true dropbacks
        if layered:
            scr = SC.apply_scramble_to_dropbacks(rng, n, PA0, scr_prof)
            PA = scr["attempts"]
            sacks, untargeted = scr["sacked"].astype(int), scr["throwaway"].astype(int)
            qb_scr_att = scr["scrambled"]
            qb_scr_yds = scr["scramble_yds"]
            qb_scr_td = scr["scramble_td"]
            designed_mu = scr["designed_qb_att_mean"]
            designed_ypc = scr["designed_ypc"]
        else:
            PA = PA0.astype(np.float32)
            qb_scr_att = qb_scr_yds = qb_scr_td = np.zeros(n, np.float32)
            designed_mu, designed_ypc = 0.0, 2.5
            sacks = untargeted = np.zeros(n, dtype=int)
        # --- targets (coverage-tilted shares)
        from . import opportunity as OP
        from . import opportunity_window as OW
        opportunity = adj.get("opportunity") or {}
        PA_i = np.maximum(np.asarray(PA, dtype=int), 0)
        means = OP.allocate_means(_coverage_share_means(ctx, rec_ids, adj), rec_ids,
                                  opportunity.get("receivers") or {},
                                  recent_five=OW.shares(ctx, rec_ids, "target"),
                                  **({"reserve": TARGET_RESERVE, "fill_reserve": True} if TARGET_FILL_RESERVE else {}))
        means = OP.apply_workload(means, rec_ids, P.get("workload"), "target")
        if v6:
            pv = O6.draw_shares(rng, O6.means(ctx, rec_ids, "target", opportunity.get("receivers") or {},
                                              P.get("workload")), "target", n,
                                SG.kappas(ctx, rec_ids, "target") if RANGE_GAUGE and O6.TARGET_GAUGE else None)
            T = rng.multinomial(PA_i - untargeted, pv)
        else:
            sh = np.column_stack([_beta(rng, m, v, n) for m, v in means]) if rec_ids else np.zeros((n, 0))
            tot = sh.sum(1, keepdims=True)
            cap_sh = 1 - TARGET_RESERVE if TARGET_FILL_RESERVE else 0.97
            sh = np.where(tot > cap_sh, sh * cap_sh / np.maximum(tot, 1e-9), sh)
            pv = np.column_stack([sh, 1 - sh.sum(1)]) if rec_ids else np.ones((n, 1))
            T = rng.multinomial(PA_i, pv)
        # --- carries (skill only; QB designed added below)
        rush_means = OP.allocate_means(_shares(ctx, "car", "ra", rush_ids), rush_ids,
                                        opportunity.get("rushers") or {}, reserve=.02,
                                        recent_five=OW.shares(ctx, rush_ids, "carry"),
                                        fill_reserve=RUSH_FILL_RESERVE)
        rush_means = OP.apply_workload(rush_means, rush_ids, P.get("workload"), "carry")
        posmap = ctx.players.set_index("gsis").pos
        rb_mask = np.array([posmap.get(g_, "") in ("RB", "FB") for g_ in rush_ids], bool)
        if RB_V3 and rush_ids and rb_mask.any():
            v3 = _rb_v3_shares(ctx, rush_ids)
            hist = [(v3[i], 0.0) if rb_mask[i] else (rush_means[i][0], 0.0) for i in range(len(rush_ids))]
            m3 = np.array([m for m, _ in OP.allocate_means(
                hist, rush_ids, opportunity.get("rushers") or {}, reserve=.02, fill_reserve=True)])
            if RB_V3_KEEP_RB_MASS:  # redistribute among RBs only; total RB carry mass stays the base engine's
                base_mass = sum(rush_means[i][0] for i in range(len(rush_ids)) if rb_mask[i])
                if m3[rb_mask].sum() > 0:
                    m3[rb_mask] = m3[rb_mask] * base_mass / m3[rb_mask].sum()
                m3[~rb_mask] = [rush_means[i][0] for i in range(len(rush_ids)) if not rb_mask[i]]
            if P.get("workload"):  # opt-in personnel scenario wins over the V3 RB split
                m3 = np.array([mm for mm, _ in OP.apply_workload([(x, 0.0) for x in m3], rush_ids, P["workload"], "carry")])
            dd_players = _rb_v3_joint_shares(rng, m3, n)
            shr = dd_players * (1 - 1e-9)
        elif v6:
            shr = O6.draw_shares(rng, O6.means(ctx, rush_ids, "carry", opportunity.get("rushers") or {},
                                               P.get("workload")), "carry", n,
                                 SG.kappas(ctx, rush_ids, "carry") if RANGE_GAUGE and O6.CARRY_GAUGE else None
                                 )[:, :-1] * (1 - 1e-9)
        else:
            shr = np.column_stack([_beta(rng, m, v, n) for m, v in rush_means]) if rush_ids else np.zeros((n, 0))
            tot = shr.sum(1, keepdims=True)
            shr = np.where(tot > 0.98, shr * 0.98 / np.maximum(tot, 1e-9), shr)
        # Reserve a designed-QB slice from RA so scrambles are not double-counted into RA shares
        qb_des = rng.poisson(np.clip(designed_mu * pace, 0, 8)) if designed_mu > 0 else np.zeros(n, dtype=int)
        if v6:   # V6 volume is non-quarterback rushes, so the quarterback's own runs are added, not carved out
            RA_skill, RA = RA, RA + qb_des
        else:
            RA_skill = np.maximum(RA - qb_des, 0)
        C = rng.multinomial(RA_skill, np.column_stack([shr, 1 - shr.sum(1)])) if rush_ids else np.zeros((n, 1), dtype=int)
        e = eff[t]
        opp = o
        recent_catch_profiles = OW.window(ctx)["players"]
        tot_rec, tot_ry = np.zeros(n), np.zeros(n)
        R_all = []
        for i, g in enumerate(rec_ids + ["_other"]):
            pos = "WR" if g == "_other" else ctx.players.set_index("gsis").pos.get(g, "WR")
            if g == "_other":
                cr_m, cr_n, y_m, y_v = lg["cr_targeted" if v6 else "cr_all"], 0, lg["ypr_all"], lg["ypr_var_all"]
            else:
                x = ctx.pgame[ctx.pgame.gsis == g]
                cr_n = x.tgt.sum()
                cr_m = (x.rec.sum() + 20 * lg["cr"].get(pos, lg["cr_all"])) / (cr_n + 20)
                cr_m = OP.blend_recent_catch_rate(cr_m, recent_catch_profiles.get(g))
                ys = ctx.rec_yards[g]
                k = len(ys)
                lm, lv = lg["ypr"].get(pos, lg["ypr_all"]), lg["ypr_var"].get(pos, lg["ypr_var_all"])
                y_m = (ys.sum() + 30 * lm) / (k + 30) if k else lm
                y_v = ((ys.var() if k > 1 else lv) * k + lv * 30) / (k + 30)
            a_cr = 1 + 0.5 * (lg["opp_cr"].get((opp, pos), 1.0) - 1)
            a_y = 1 + 0.5 * (lg["opp_ypt"].get((opp, pos), 1.0) / lg["opp_cr"].get((opp, pos), 1.0) - 1)
            a_y, applied = yard_multiplier(a_y, shared, g, "rec_yards", applied)
            cr = np.clip(_beta(rng, min(cr_m * a_cr * adj.get("completion", 1.), 0.92), (0.06) ** 2, n), 0, 1)
            R = rng.binomial(T[:, i], cr)
            Y = _gamma_sum(rng, R, y_m * a_y * adj.get("yards_per_completion", 1.), y_v * a_y ** 2) * e
            tot_rec += R
            tot_ry += Y
            R_all.append(R)
            if g != "_other":
                out[f"{g}|tgt"], out[f"{g}|rec"], out[f"{g}|recyds"] = T[:, i], R, Y
        # --- TDs with RZ / GL / defense allowances
        td = out[f"{t}|td"]
        # QB pressure response: more sacks/scrambles slightly shift TD mix toward rush
        scr_frac = qb_scr_att / np.maximum(PA0, 1)
        p_pass = np.clip(P["p_pass"] * (1.0 - 0.15 * scr_frac) * float(adj.get("pass_td_factor", 1.0)), 0.25, 0.85)
        ptd = rng.binomial(td, p_pass)
        rtd = td - ptd
        rzt, rzc = ctx.rz["_team"]
        tsh = pv.mean(0) if pv.size else np.array([1.0])
        opp_pass_allow = 1 + 0.5 * (lg["opp_cr"].get((o, "WR"), 1.0) - 1)
        opp_rush_allow = 1 + 0.5 * (lg["opp_ypc"].get(o, 1.0) - 1)
        rz_p = _rz_td_weights(ctx, rec_ids, rzt, tsh, "pass", opp_pass_allow)
        if TD_CAPACITY:
            # A receiving TD needs a reception: allocate pass TDs only up to each receiver's simulated catches
            # in the SAME draw; any pass TD with no catch anywhere becomes a rush TD (team TDs/points unchanged).
            RT, spill = _capacity_alloc(rng, ptd, rz_p, np.column_stack(R_all).astype(np.int64))
            ptd, rtd = ptd - spill, rtd + spill
        else:
            RT = rng.multinomial(ptd, rz_p)
        csh = shr.mean(0) if rush_ids else np.zeros(0)
        # include QB designed+scramble in rush TD pool as final bucket before _other
        rush_td_ids = rush_ids + ([qb] if (designed_mu > 0 or qb_scr_att.mean() > 0) else [])
        csh_qb = list(csh) + ([max(designed_mu, 0.5) / max(P["ra"], 1)] if qb in rush_td_ids else [])
        rz_r = _rz_td_weights(ctx, rush_td_ids, rzc, csh_qb, "rush", opp_rush_allow)
        if TD_CAPACITY:
            # A rushing TD needs a carry in the same draw. The final (_other) bucket is the uncapped sink.
            qb_cap = (qb_des + np.asarray(qb_scr_att)).astype(np.int64)
            cap = [C[:, i] for i in range(len(rush_ids))] + ([qb_cap] if qb in rush_td_ids else [])
            cap.append(np.full(n, 10**6, dtype=np.int64))
            UT, _ = _capacity_alloc(rng, rtd, rz_r, np.column_stack(cap).astype(np.int64))
        else:
            UT = rng.multinomial(rtd, rz_r)
        for i, g in enumerate(rec_ids):
            out[f"{g}|rectd"] = RT[:, i]
        # Consistency: pass_td equals sum of allocated receiving TDs (including _other bucket)
        # Modeled receivers get RT[:, :-1]; QB passtd = ptd (= sum RT)
        a_ypc = 1 + 0.5 * (lg["opp_ypc"].get(opp, 1.0) - 1)
        for i, g in enumerate(rush_ids):
            ys = ctx.rush_yards[g]
            k = len(ys)
            y_m = (ys.sum() + 60 * lg["ypc"]) / (k + 60)
            y_v = ((ys.var() if k > 1 else lg["ypc_var"]) * k + lg["ypc_var"] * 60) / (k + 60)
            out[f"{g}|car"] = C[:, i]
            rb_f = float(P.get("lesson_rb_rush_factor", 1.0)) if posmap.get(g, "") in ("RB", "FB") else 1.0
            gauged = RUSH_DEFENSE_GAUGE and rb_mask[i] and not RB_V3 and ctx.rush_gauge
            if gauged:                          # own rate plus shrunk defense residual, in place of the raw allowance
                y_m = SG.rush_mean(ctx.rush_gauge, g, o)
            rush_factor, applied = yard_multiplier(1.0 if gauged else a_ypc, shared, g, "rush_yards", applied)
            if RB_V3 and rb_mask[i]:
                out[f"{g}|rushyds"] = _rb_v3_rush_yards(rng, C[:, i], ys, lg, rush_factor * e) * rb_f
            else:
                out[f"{g}|rushyds"] = _gamma_sum(rng, C[:, i], y_m * rush_factor, y_v, shift=6.0) * e * rb_f
            out[f"{g}|rushtd"] = UT[:, i]
        # QB: designed runs + scrambles (no double-count with skill RA)
        qb_des_yds = _gamma_sum(rng, qb_des, designed_ypc * a_ypc, max(lg["ypc_var"], 9.0), shift=3.0) * e
        # Official quarterback carries include kneels, about one yard lost each, mostly by the winner.
        kneels = rng.poisson(np.where(margin > 0, lg["kneels"]["won"], lg["kneels"]["other"])) if layered else 0
        qb_rush_att = qb_des + qb_scr_att + kneels
        qb_rush_yds = qb_des_yds + qb_scr_yds - kneels
        # QB rush TDs from scramble TDs + share of rush TD multinomial if qb in rush_td_ids
        if qb in rush_td_ids:
            qi = rush_td_ids.index(qb)
            qb_rush_td = UT[:, qi] + qb_scr_td
            # scramble TDs already part of game; avoid exceeding team rush TDs by capping display
            # Statistical consistency: team rush TDs = sum skill rushtd + QB designed/scramble share
            # Re-assign: skill UT already sums with QB bucket to rtd; scramble TD is pathway into that bucket
            # so use UT qb bucket as authority and keep scramble_td as informational component
            qb_rush_td = UT[:, qi]
        else:
            qb_rush_td = qb_scr_td
        out[f"{qb}|att"] = PA_i.astype(np.float32)
        out[f"{qb}|cmp"] = tot_rec
        out[f"{qb}|passyds"] = tot_ry
        out[f"{qb}|passtd"] = ptd  # == sum(RT) receiving TDs including _other
        out[f"{qb}|car"] = qb_rush_att
        out[f"{qb}|rushyds"] = qb_rush_yds
        out[f"{qb}|rushtd"] = qb_rush_td
        # Team opportunity totals (DOOE diagnostics). Pure outputs: no RNG draws, so seeded runs are unchanged.
        out[f"{t}|team_dropbacks"] = PA0.astype(np.float32)          # attempts + sacks + scrambles with the layer on
        out[f"{t}|team_targets"] = PA_i.astype(np.float32)           # official attempts (== QB att), incl. untargeted
        out[f"{t}|team_sacks"] = sacks.astype(np.float32)
        out[f"{t}|team_untargeted"] = untargeted.astype(np.float32)
        out[f"{t}|other_targets"] = T[:, -1].astype(np.float32)
        out[f"{t}|other_rec_yds"] = np.asarray(Y, np.float32)
        out[f"{t}|other_carries"] = C[:, -1].astype(np.float32) if rush_ids else RA_skill.astype(np.float32)
        out[f"{t}|team_scrambles"] = np.asarray(qb_scr_att, np.float32)
        out[f"{t}|team_designed"] = RA.astype(np.float32)            # designed rushes incl. QB designed slice
        out[f"{t}|team_skill_designed"] = RA_skill.astype(np.float32)
        out[f"{t}|pass_td_team"] = ptd.astype(np.float32)
        out[f"{t}|rush_td_team"] = rtd.astype(np.float32)
        for gs, s in stat_keys(ctx):
            out.setdefault(f"{gs}|{s}", np.zeros(n))
        out[f"{t}|pts"] = pts[t]
        for q in range(4):
            out[f"{t}|q{q+1}"] = qp[t][:, q]
    keep = {}
    for k, v in out.items():
        if k.endswith("|td") and k.split("|")[0] in ctxs:
            continue  # drop internal team td counter
        keep[k] = np.asarray(v, dtype=np.float32)
    return keep


# --------------------------------------------------------------------------------------------- GR
class DrivePool:
    def __init__(self, ctx, opp_ctx=None, defensive: dict | None = None, min_n: int = 12):
        d = ctx.drives
        self.keys = stat_keys(ctx)
        cols = [f"{g}|{s}" for g, s in self.keys]
        self.S = d[cols].to_numpy(np.float32)
        self.dur = d.dur.to_numpy(np.float64)
        self.off = d.off_pts.to_numpy(np.float32)
        self.dfp = d.def_pts.to_numpy(np.float32)
        b = np.where(d.state <= -8, 0, np.where(d.state >= 8, 2, 1))
        h = d.half.to_numpy()
        self.pools = {}
        allidx = np.arange(len(d))
        for bb in (0, 1, 2):
            for hh in (1, 2):
                idx = allidx[(b == bb) & (h == hh)]
                if len(idx) < min_n:
                    idx = allidx[b == bb]
                if len(idx) < min_n:
                    idx = allidx
                self.pools[(bb, hh)] = idx
        self.n_drives = len(d)
        # Opponent-defense reweight: upweight historical drives vs similar-allowance defenses
        self.weights = np.ones(len(d), dtype=np.float64)
        self.def_factor_pts = 1.0
        self.def_factor_yards = 1.0
        if defensive:
            od = defensive.get("opponent_defense") or {}
            # points factor from opponent league allowance already in lg; use mild board pressure tilt
            pr = od.get("pressure_rate")
            if pr is not None:
                self.def_factor_pts = float(np.clip(1.0 - 0.15 * (float(pr) - 0.28), 0.85, 1.12))
                self.def_factor_yards = float(np.clip(1.0 - 0.12 * (float(pr) - 0.28), 0.85, 1.12))
            # Reweight drives by historical opponent pass/rush allowance proximity when opp column exists
            if opp_ctx is not None and "opp" in ctx.games.columns:
                # map each drive's game to opponent; weight by how close opp_ypc was to current opponent
                lg = ctx.league
                cur = lg["opp_ypc"].get(opp_ctx.team, 1.0)
                g2opp = ctx.games.set_index("game_id")["opp"].to_dict()
                opps = d.game_id.map(g2opp)
                hist = opps.map(lambda o: lg["opp_ypc"].get(o, 1.0))
                # closer historical opp allowance → higher weight
                self.weights = np.exp(-3.0 * (hist.fillna(1.0).to_numpy() - cur) ** 2)
                self.weights = np.clip(self.weights, 0.25, 2.5)


def _drive_weights(weights, off_points, factor):
    """Move a points factor into which historical drive is drawn.

    The drive's own points stay as recorded. A factor under 1 makes a
    higher-scoring drive less likely. A factor of 1 leaves the weights alone.
    """
    factor = float(factor)
    if not np.isfinite(factor) or factor <= 0:
        raise ValueError("drive factor must be finite and positive")
    centered = np.asarray(off_points, dtype=np.float64) - np.mean(off_points)
    tilt = np.exp(np.log(factor) * centered)
    w = np.asarray(weights, dtype=np.float64) * tilt
    if not np.isfinite(w).all() or w.sum() <= 0:
        raise ValueError("drive weights collapsed")
    return w


def _weighted_choice(rng, pool_idx, weights, k):
    w = weights[pool_idx]
    w = w / w.sum()
    return rng.choice(pool_idx, size=k, replace=True, p=w)


def gr_batch(ctxs: dict, n: int, rng, max_iter: int = 60, defenses: dict | None = None,
             lesson_points: dict | None = None, workload: dict | None = None,
             removed_by_team: dict | None = None, drive_tilts: dict | None = None) -> dict:
    teams = list(ctxs)
    defenses = defenses or {}
    pools = [DrivePool(ctxs[t], opp_ctx=ctxs[[x for x in teams if x != t][0]],
                       defensive=defenses.get(t)) for t in teams]
    for t, pool in zip(teams, pools):
        if drive_tilts and t in drive_tilts:
            pool.weights = pool.weights * drive_tilts[t]
    acc = [np.zeros((n, p.S.shape[1]), np.float32) for p in pools]
    removed_by_team = removed_by_team or {}
    active_workload = [bool((workload and any(pid in workload for pid in ctxs[t].players.gsis))
                            or any(removed_by_team.get(t, {}).values())) for t in teams]
    replay_ra = [np.zeros(n, dtype=np.int64) for _ in teams]
    elapsed = np.zeros(n)
    first = rng.integers(0, 2, n)
    poss = first.copy()
    score = np.zeros((n, 2), np.float32)
    qpts = np.zeros((n, 2, 4), np.float32)
    for _ in range(max_iter):
        active = elapsed < 3600
        if not active.any():
            break
        for t in (0, 1):
            m = np.flatnonzero(active & (poss == t))
            if len(m) == 0:
                continue
            P = pools[t]
            marg = score[m, t] - score[m, 1 - t]
            b = np.where(marg <= -8, 0, np.where(marg >= 8, 2, 1))
            half = np.where(elapsed[m] < 1800, 1, 2)
            idx = np.empty(len(m), np.int64)
            for (bb, hh), pool in P.pools.items():
                sel = (b == bb) & (half == hh)
                k = int(sel.sum())
                if k:
                    factor = P.def_factor_pts * float((lesson_points or {}).get(teams[t], 1.0))
                    tilted = _drive_weights(P.weights, P.off, factor)
                    idx[sel] = _weighted_choice(rng, pool, tilted, k)
            st = elapsed[m]
            end = st + P.dur[idx]
            cross = (st < 1800) & (end >= 1800)
            end = np.where(cross, 1800.0, np.minimum(end, 3600.0))
            q = np.minimum(((end - 1e-6) // 900).astype(int), 3)
            # Historical drive points are already a touchdown, field goal, safety, or nothing.
            # The pressure and lesson factors chose the drive. They do not scale the points.
            off = P.off[idx]
            dfp = P.dfp[idx]
            score[m, t] += off
            score[m, 1 - t] += dfp
            qpts[m, t, q] += off
            qpts[m, 1 - t, q] += dfp
            if active_workload[t]:
                # Keep replayed counts integral; only scale yardage columns.
                factors = np.array([P.def_factor_yards if stat.endswith('yds') else 1.0 for _, stat in P.keys], dtype=np.float32)
                acc[t][m] += P.S[idx] * factors
                replay_ra[t][m] += ctxs[teams[t]].drives.ra.to_numpy(dtype=np.int64)[idx]
            else:
                acc[t][m] += P.S[idx] * np.float32(P.def_factor_yards)
            elapsed[m] = end
            poss[m] = np.where(cross, 1 - first[m], 1 - t)
            active = elapsed < 3600
    out = {}
    for ti, t in enumerate(teams):
        for j, (g, s) in enumerate(pools[ti].keys):
            out[f"{g}|{s}"] = acc[ti][:, j]
        if active_workload[ti]:
            from .gr_workload import reallocate_replay
            reallocate_replay(out, ctxs[t], replay_ra[ti], workload or {}, rng, pools[ti].def_factor_yards,
                              removed=removed_by_team.get(t, {}))
        out[f"{t}|pts"] = score[:, ti]
        for q in range(4):
            out[f"{t}|q{q+1}"] = qpts[:, ti, q]
    return out


# --------------------------------------------------------------------------------------------- BIAS
def apply_recalibration(x: np.ndarray, ginv: np.ndarray, rng) -> np.ndarray:
    """Monotone transform: x_i -> Q_raw(G^-1(F_raw(x_i))). ginv = G^-1 tabulated on a uniform grid of [0,1]."""
    n = len(x)
    order = np.lexsort((rng.random(n), x))
    u = np.empty(n)
    u[order] = (np.arange(n) + 0.5) / n
    grid = np.linspace(0, 1, len(ginv))
    u2 = np.clip(np.interp(u, grid, ginv), 0, 1 - 1e-9)
    xs = x[order]
    return xs[(u2 * n).astype(int)]


# --------------------------------------------------------------------------------------------- driver

def joint_bias_reweight(X: dict, ctxs: dict, calib: dict, rng,
                        *, legacy_weight: float = 0.20, calibrated_eligible: bool = False) -> tuple[dict, dict]:
    """Reweight whole simulated plays together, never individual player outputs.

    For a matching engine calibration map, anchor the QB passing-yard PIT on
    both teams. A mismatched older map is only an experimental 20% sensitivity
    prior; all probabilities remain UNVALIDATED. Since *rows* are resampled,
    each reception, target, yard, touchdown and team score retains the same
    within-draw relationships. Never rerank isolated markets.
    """
    if not X:
        return X, {"mode": "MISSING", "anchors": []}
    is_current = calibrated_eligible and calib.get("engine") == ENGINE_VERSION
    weight = 1.0 if is_current else legacy_weight
    applied = []
    grid = np.linspace(0, 1, 101)
    result = X
    for ctx in ctxs.values():
        qb_rows = ctx.players[ctx.players.role == "QB"]
        if qb_rows.empty:
            continue
        qb = str(qb_rows.iloc[0].gsis)
        anchor = f"{qb}|passyds"
        item = (calib.get("markets") or {}).get("pass_yds") or {}
        levels = np.asarray(item.get("ginv") or [], dtype=float)
        if anchor not in result or len(levels) != len(grid) or not np.isfinite(levels).all():
            continue
        if np.any(np.diff(levels) < -1e-8) or levels.min() < 0 or levels.max() > 1:
            continue
        n = len(result[anchor])
        if n < 2:
            continue
        quantile_map = np.clip((1-weight)*grid+weight*levels, 0, 1)
        order = np.lexsort((rng.random(n), result[anchor]))
        ranks = np.empty(n, dtype=np.int64)
        ranks[order] = np.arange(n)
        quantiles = (ranks+0.5)/n
        target = np.minimum((np.interp(quantiles, grid, quantile_map)*n).astype(int), n-1)
        pick = order[target]
        result = {key: values[pick] for key, values in result.items()}
        applied.append({"player_id": qb, "anchor": "pass_yds", "map_weight": weight})
    return result, {"mode": ("MATCHING_ENGINE_JOINT_PIT" if is_current else
                             "LEGACY_EXPERIMENTAL_JOINT_SENSITIVITY"),
                    "source_engine": calib.get("engine"), "anchors": applied,
                    "validated": False}


GR_PILOT_TRIALS = 4000
GR_PILOT_ROUNDS = 3


def gr_board_tilts(game: dict, ctxs: dict, defenses: dict, seed: int) -> tuple[dict, dict]:
    """{team: weight multiplier per real drive}, {team: receipt}.

    Drives are drawn by score and half, so the average drive does not translate directly into game points. Fixed-seed
    pilot games measure what GR scores, and each round corrects the drive goal by the miss.
    """
    if not GR_BOARD_INPUTS:
        return {}, {}
    from . import gr_board_inputs as GBI
    implied = game.get("implied") or {}
    for t, value in implied.items():
        GBI.checked(value, "implied points", 0.5, 80)
    profiles = game.get("defensive_profiles") or {}   # roles hold whoever plays quarterback
    points_only = bool(game.get("workload") or game.get("personnel_scenario"))
    base = {}
    for t, ctx in ctxs.items():
        pool = DrivePool(ctx, opp_ctx=ctxs[[x for x in ctxs if x != t][0]], defensive=defenses.get(t))
        base[t] = _drive_weights(pool.weights, pool.off, pool.def_factor_pts)

    def pilot(tilts):
        X = gr_batch(ctxs, GR_PILOT_TRIALS, np.random.default_rng(seed_for(seed, game["game_id"], "gr_pilot")),
                     defenses=defenses, drive_tilts=tilts)
        return {t: max(float(X[f"{t}|pts"].mean()), 0.1) for t in ctxs}

    def build(ratio):
        built = {t: GBI.build(ctx, base[t], implied.get(t), ratio[t], profiles.get(t), points_only=points_only)
                 for t, ctx in ctxs.items()}
        return {t: b[0] for t, b in built.items()}, {t: b[1] for t, b in built.items()}

    ratio = {t: 1.0 for t in ctxs}
    if not implied:
        return build(ratio)
    before = now = pilot(None)
    for _ in range(GR_PILOT_ROUNDS):
        ratio = {t: float(np.clip(ratio[t] * implied[t] / now[t], *GBI.POINTS_RATIO_LIMITS)) for t in ctxs}
        tilts, receipts = build(ratio)
        now = pilot(tilts)
    for t, r in receipts.items():
        r["market"] |= {"gr_points_before": round(before[t], 2), "gr_points_after": round(now[t], 2)}
    return tilts, receipts


def run_cells(game: dict, methods=METHODS, scenarios=SCENARIOS, n: int = 100_000, seed: int = 20261129,
              batch: int = 100_000, max_raw_mult: int = 40, calib: dict | None = None, log=print,
              include_residual: bool = True, calibration_eligible: bool = False) -> dict:
    """Run method x scenario cells for one game. game: game_id, home, away, cutoff, fav, implied{team:pts}, exclude.

    Primary scenarios always collected to `n` accepted trials. When include_residual=True, the exhaustive
    residual complement is collected in parallel (reported separately; not pooled into primary cells).
    """
    home, away = game["home"], game["away"]
    ctxs = {t: D.team_context(t, game["cutoff"],
                               exclude=set(game.get("exclude", ())),
                               starter_qb=(game.get("starter_qbs") or {}).get(t),
                               starter_qb_id=(game.get("starter_qb_ids") or {}).get(t),
                               returning=set(game.get("returning", ())))
            for t in (home, away)}
    # Explicit research inactivity scenarios require GR to redistribute the removed
    # player's historical opportunity, rather than silently dropping their share.
    # The normal production path has no personnel_scenario and remains unchanged.
    removed_by_team = {}
    removed_ids = set((game.get("personnel_scenario") or {}).get("exclude_add") or ())
    if removed_ids:
        for t in ctxs:
            reference = D.team_context(
                t, game["cutoff"], exclude=set(game.get("exclude", ())) - removed_ids,
                starter_qb=(game.get("starter_qbs") or {}).get(t),
                starter_qb_id=(game.get("starter_qb_ids") or {}).get(t),
                returning=set(game.get("returning", ())) | removed_ids)
            removed = reference.pgame[reference.pgame.gsis.isin(removed_ids)]
            counts = {"target": int(removed.tgt.sum()), "carry": int(removed.car.sum())}
            if any(counts.values()):
                removed_by_team[t] = counts
    fav = game["fav"]
    dog = away if fav == home else home
    imp = game.get("implied") or {}
    plans = {t: mc_team_plan(ctxs[t], ctxs[[x for x in ctxs if x != t][0]], imp.get(t)) for t in ctxs}
    defenses = {}
    for t, plan in plans.items():
        if game.get("workload"):   # opt-in personnel scenario; absent in every production config
            plan["workload"] = dict(game["workload"])
        adj = game.get("defensive_profiles", {}).get(t, {})
        if adj.get("qb_id") == ctxs[t].players.gsis.iloc[0]:
            plan["defensive"] = adj
            defenses[t] = adj
        elif adj:
            # still pass opponent-defense / allocation even if qb_id mismatch (injury replacement)
            plan.setdefault("defensive", {}).update({
                k: adj[k] for k in ("coverage_allocation", "opponent_defense", "scramble",
                                    "completion", "yards_per_completion", "attempts") if k in adj
            })
            defenses[t] = adj
    shared_summary = None
    si_recall = game.get("shared_intelligence_recall")
    if si_recall:
        from .shared_intelligence import build_for_game
        shared_by_team, shared_summary = build_for_game(ctxs, game["game_id"], **si_recall)
        for t, plan in plans.items():
            if shared_by_team.get(t):
                plan["shared_intelligence"] = shared_by_team[t]
    from .lesson_draw import points_factor
    draw = game.get("lesson_draw") or {}
    for t, plan in plans.items():
        opp = [x for x in plans if x != t][0]
        shift = float((draw.get(opp) or {}).get("inside_rb_shift") or 0.0)
        plan["lesson_rb_rush_factor"] = 1.0 - max(0.0, shift)
        plan["lesson_points_factor"] = points_factor(plan, shift)
    collect = list(scenarios)
    if include_residual and RESIDUAL_SCENARIO not in collect:
        collect = list(collect) + [RESIDUAL_SCENARIO]
    gr_tilts, gr_receipts = gr_board_tilts(game, ctxs, defenses, seed) if "gr" in methods else ({}, {})
    results = {}
    for method in methods:
        base = "mc" if method == "bias" else method
        if method == "bias" and not calib:
            results[method] = {"execution_status": "REFUSED_NO_CALIBRATION_ARTIFACT"}
            continue
        rng = np.random.default_rng(seed_for(seed, game["game_id"], method))
        acc = {s: [] for s in collect}
        have = {s: 0 for s in collect}
        hits = {s: 0 for s in collect}
        raw = 0
        t0 = time.time()
        # Primary cells must reach n; residual also targets n but does not block primary completion beyond max_raw
        while (min(have[s] for s in scenarios) < n or
               (include_residual and have[RESIDUAL_SCENARIO] < n)) and raw < max_raw_mult * n:
            if base == "mc":
                b = mc_batch(ctxs, plans, batch, rng)
            else:
                b = gr_batch(ctxs, batch, rng, defenses=defenses,
                             lesson_points={t: plans[t].get("lesson_points_factor", 1.0) for t in plans},
                             workload=game.get("workload"), removed_by_team=removed_by_team, drive_tilts=gr_tilts)
            raw += batch
            H = (b[f"{fav}|q1"] + b[f"{fav}|q2"]) - (b[f"{dog}|q1"] + b[f"{dog}|q2"])
            F = b[f"{fav}|pts"] - b[f"{dog}|pts"]
            masks = classify(H, F, include_residual=include_residual)
            for s in collect:
                if s not in masks:
                    continue
                hits[s] += int(masks[s].sum())
                need = n - have[s]
                if need <= 0:
                    continue
                idx = np.flatnonzero(masks[s])[:need]
                if len(idx):
                    acc[s].append({k: v[idx] for k, v in b.items()})
                    have[s] += len(idx)
            # Early exit once primaries are full even if residual lags (residual filled opportunistically)
            if min(have[s] for s in scenarios) >= n and (not include_residual or have[RESIDUAL_SCENARIO] >= n or raw >= 5 * n):
                if min(have[s] for s in scenarios) >= n and (not include_residual or have.get(RESIDUAL_SCENARIO, 0) >= n):
                    break
                if min(have[s] for s in scenarios) >= n and raw >= max_raw_mult * n:
                    break
        cells = {}
        for s in collect:
            parts = acc[s]
            X = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]} if parts else {}
            if method == "bias" and X:
                crng = np.random.default_rng(seed_for(seed, game["game_id"], method, s, "joint_recal"))
                X, joint_audit = joint_bias_reweight(X, ctxs, calib, crng,
                                                  calibrated_eligible=calibration_eligible)
                # See method execution receipts; do not mark legacy maps calibrated.
                if not joint_audit["anchors"]:
                    log(f"  {game['game_id']} {method}/{s}: no eligible joint anchor")
            integrity=CG.draw_integrity(X, ctxs) if X else {"status":"REFUSED","failures":[{"reason":"empty cell"}]}
            status=("REFUSED_INTEGRITY_VIOLATION" if integrity["status"]!="PASS"
                    else "OK" if have[s] >= n else "PARTIAL_SCENARIO_RARE")
            cells[s] = dict(X=X, trial_count=have[s], acceptance_rate=round(hits[s] / max(raw, 1), 5),
                            execution_status=status,
                            integrity={"status":integrity["status"],
                                       "observations_checked":integrity.get("observations_checked",0),
                                       "failures":integrity.get("failures",[])},
                            is_residual=(s == RESIDUAL_SCENARIO))
        # Exhaustive partition frequencies for unconditional market probabilities
        freq = {s: cells[s]["acceptance_rate"] for s in collect}
        freq_sum = sum(freq.values()) or 1.0
        scenario_frequency = {s: round(freq[s] / freq_sum, 6) for s in collect}
        results[method] = dict(cells=cells, raw_trials=raw, seconds=round(time.time() - t0, 2),
                               seed=seed_for(seed, game["game_id"], method),
                               scenario_frequency=scenario_frequency,
                               primary_scenarios=list(scenarios),
                               residual_scenario=RESIDUAL_SCENARIO if include_residual else None)
        log(f"  {game['game_id']} {method}: raw={raw} accepted={have} freq={scenario_frequency} in {results[method]['seconds']}s")
    return dict(ctxs=ctxs, plans=plans, results=results, fav=fav, dog=dog, shared_intelligence=shared_summary,
                gr_drive_tilts=gr_tilts, gr_board_inputs=gr_receipts)


def summarize(x: np.ndarray) -> dict:
    x = np.asarray(x, dtype=np.float64)
    q = np.percentile(x, PCTS)
    d = {f"p{p}": round(float(v), 3) for p, v in zip(PCTS, q)}
    d["median"] = d.pop("p50")
    d.update(mean=round(float(x.mean()), 3), sd=round(float(x.std()), 3))
    return d


def line_probs(x: np.ndarray, lines: list) -> list:
    out = []
    for L in lines:
        v = float(L["line"])
        out.append(dict(book=L.get("book"), line=v, p_over=round(float((x > v).mean()), 5),
                        p_under=round(float((x < v).mean()), 5), p_push=round(float((x == v).mean()), 5)))
    return out
