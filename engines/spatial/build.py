"""Build TeamSpecs for one game strictly from data before `cutoff`.

Context  = everything fitted once per cutoff (shared by all games that week).
Variant  = feature switches used by the ablation ladder in validate.py.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.special import logit as _logit, expit

from . import data as D
from .fit import (AllocParams, CompletionModel, DefParams, DirParams, PlayPools, QBGames, RushPools, POS_GROUP,
                  allocation, defense_efficiency, defense_profiles, fit_volume, league_prior, position_zone_profiles,
                  qb_direction, tilt, volume_mean)
from .sim import TeamSpec
from .zones import NZ, UNK

PARAMS = os.path.join(os.path.dirname(__file__), "params_spatial.json")


@dataclass
class Variant:
    name: str = "full"
    zones: bool = True          # spatial structure (Eq A + C joint) vs zone-free baseline
    def_tilt: bool = True       # Eq B directional tilt
    def_comp: bool = True       # defensive completion effect (efficiency, separate from opportunity)
    eta: float = 0.0            # snap-share role exponent
    correlated: bool = True     # QB-game latent + Dirichlet role/zone shocks
    def_rush: bool = False
    cov_tilt: bool = False      # research: opponent prior-season man rate x QB man/zone direction ratios (qdre.py)


VARIANTS = {
    "V0_baseline_no_zones": Variant("V0_baseline_no_zones", zones=False, def_tilt=False, def_comp=False),
    "V1_zones_neutral": Variant("V1_zones_neutral", def_tilt=False, def_comp=False),
    "V2_zones_def_tilt": Variant("V2_zones_def_tilt", def_comp=False),
    "V3_plus_def_completion": Variant("V3_plus_def_completion"),
    "V4_plus_snap_role": Variant("V4_plus_snap_role", eta=0.5),
    "V3_uncorrelated": Variant("V3_uncorrelated", correlated=False),
    "V5_coverage_tilt": Variant("V5_coverage_tilt", cov_tilt=True),
}


def load_params():
    if os.path.exists(PARAMS):
        j = json.load(open(PARAMS))
        return (DirParams(**j["best_dir_params"]), DefParams(**j["best_def_params"]), j.get("phi", {}).get("league", 270.0),
                j.get("completion", {}).get("sigma_game_oos", 0.175), j.get("role_a", 25.0))
    return DirParams(lam=0.08, kappa=100, prior="league", sigma_season=0.5), DefParams(lam_days=400, m=20, beta=0.5), 270.0, 0.175, 25.0


class Context:
    def __init__(self, cutoff: str, role_a: float | None = None, rush_a: float = 30.0):
        self.cutoff = cutoff
        self.dp, self.defp, self.phi, self.sigma_game, role_fit = load_params()
        role_a = role_fit if role_a is None else role_a
        self.ap = AllocParams()
        self.role_a, self.rush_a = role_a, rush_a
        Tall = D.targets()
        self.T = Tall[Tall.game_date < cutoff]
        self.R = D.rushes(cutoff)
        self.S = D.scrambles(cutoff)
        self.pos = D.positions()
        self.qg = QBGames(self.T)
        self.league = league_prior(self.T, cutoff)
        self._pre = None
        self.comp = CompletionModel().fit(self.T, cutoff)
        self.pools = PlayPools(self.T, cutoff, self.pos)
        self.rpools = RushPools(self.R, cutoff, self.pos)
        self.vol = fit_volume(cutoff)
        self.posprof = position_zone_profiles(self.T, self.pos)
        self.eff = defense_efficiency(self.T, None, cutoff, self.defp)
        self.snaps = D.snaps()
        self.snaps = self.snaps[self.snaps.game_date < cutoff]

    # Equation B inputs: pregame expectations of every earlier QB-game
    def def_profiles(self):
        if self._pre is None:
            rows = self.qg.qb
            P = []
            lg = {}
            for r in rows.itertuples(index=False):
                d = r.game_date
                if d not in lg:
                    lg[d] = league_prior(self.T[self.T.game_date < d], d)
                P.append(qb_direction(self.qg, r.passer_player_id, r.posteam, r.season, d, lg[d], self.dp)[0])
            C = rows[list(range(NZ))].values.astype(float)
            pre = pd.DataFrame({"defteam": rows.defteam.values, "game_date": rows.game_date.values, "obs": list(C),
                                "exp": list(C.sum(1)[:, None] * np.vstack(P))})
            self._pre = defense_profiles(pre, self.cutoff, self.defp)
        return self._pre

    def snap_info(self, team, players):
        """games_on (game ids with >=1 offensive snap for this team) and recent ewm snap share per player."""
        s = self.snaps[(self.snaps.team == team) & (self.snaps.offense_snaps > 0)].sort_values("game_date")
        on, prior = {}, {}
        for pid, g in s.groupby("gsis_id"):
            if pid in players:
                on[pid] = list(g.game_id)
                prior[pid] = float(g.offense_pct.ewm(alpha=0.3).mean().iloc[-1])
        return on, prior

    def snap_ratio(self, team, players):
        s = self.snaps[(self.snaps.team == team)].sort_values("game_date")
        out = {}
        for pid in players:
            x = s[s.gsis_id == pid].offense_pct.values
            if len(x) >= 2:
                hist = pd.Series(x).ewm(alpha=0.15).mean().iloc[-1]
                out[pid] = float(x[-1] / max(hist, 0.05))
        return out

    POS_CARRY_RATE = {"RB": 0.896, "QB": 0.058, "WR": 0.012, "TE": 0.0}  # team designed-carry share per unit snap share (2024-26)

    def rush_shares(self, team, rushers):
        h = self.R[self.R.posteam == team]
        gids = list(dict.fromkeys(h.sort_values("game_date").game_id))
        k = len(gids)
        gw = {g: np.exp(-0.15 * (k - 1 - j)) for j, g in enumerate(gids)}
        h = h.assign(w=h.game_id.map(gw))
        tw = h.groupby("game_id").w.sum()
        played = h.groupby("rusher_player_id").game_id.unique()
        son, sprior = self.snap_info(team, set(rushers))
        sh = []
        for pid in rushers:
            # denominator: team carries in games the player had offensive snaps (or a carry), so a back who is on the
            # field but rarely carries is not credited with the share he got in the one game the starter sat
            on = [g for g in set(played.get(pid, [])) | set(son.get(pid, [])) if g in tw.index]
            den = float(tw.reindex(on).fillna(0).sum())
            num = float(h.loc[h.rusher_player_id == pid, "w"].sum())
            # prior scales with recent snap share (a back with no snaps gets almost nothing, not a flat 25%)
            pg = POS_GROUP.get(self.pos.get(pid, "RB"), "RB")
            prior = self.POS_CARRY_RATE.get(pg, 0.01) * sprior.get(pid, 0.10 if pg == "RB" else 1.0 if pg == "QB" else 0.0)
            sh.append((num + 6 * prior) / (den + 6))
        sh = np.array(sh)
        # OTHER = active-but-unmodeled rushers only (floor 2%). Carries of injured or departed backs are NOT kept in
        # OTHER: they are redistributed over the active set (same rule as targets; the earlier version kept them,
        # which under-projected lead backs whose teammates were out, e.g. Week 12 Henry/Hampton/Stevenson).
        other = 0.02
        sh = sh / sh.sum() * (1 - other) if sh.sum() > 0 else sh
        return np.append(sh, other)


def team_spec(ctx: Context, team: str, opp: str, qb: str, receivers: list, rushers: list, var: Variant) -> TeamSpec:
    season = int(ctx.cutoff[:4]) if ctx.cutoff[5:7] > "06" else int(ctx.cutoff[:4]) - 1
    P, _ = qb_direction(ctx.qg, qb, team, season, ctx.cutoff, ctx.league, ctx.dp)
    X = ctx.def_profiles().get(opp) if var.def_tilt else None
    Pm = tilt(P, X, ctx.defp.beta) if X is not None else P
    if var.cov_tilt:
        if getattr(ctx, "_cov", None) is None:
            from .case_study import CoverageTilt
            ctx._cov = CoverageTilt(ctx.cutoff, season)
        f, _ = ctx._cov.factor(qb, opp)
        Pm = Pm * f / (Pm * f).sum()
    sr = ctx.snap_ratio(team, receivers) if var.eta else None
    ap = AllocParams(eta=var.eta)
    on, sprior = ctx.snap_info(team, set(receivers))
    players, share, joint, cond, info = allocation(ctx.T[ctx.T.posteam == team], team, ctx.cutoff, receivers, ctx.pos,
                                                   ctx.posprof, ap, sr, games_on=on, snap_prior=sprior)
    k = len(players)
    pos = [POS_GROUP.get(ctx.pos.get(p, "WR"), "WR") for p in players[:-1]] + ["WR"]
    zs = np.arange(NZ)
    L_neu = np.vstack([ctx.comp.logit(qb, p if p != "OTHER" else None, opp, zs, use_def=False) for p in players]).T
    L_mat = np.vstack([ctx.comp.logit(qb, p if p != "OTHER" else None, opp, zs, use_def=True) for p in players]).T
    ys = {}
    for i, p in enumerate(players):
        for z in range(NZ):
            own, pool, w = ctx.pools.sampler(p if p != "OTHER" else None, pos[i], z)
            ys[(i, z)] = (own, pool, w)
    if not var.zones:
        # zone-free baseline: P(i | z) = share_i everywhere, one completion prob per player, zone-agnostic pools
        aff = joint / np.clip(joint.sum(1, keepdims=True), 1e-12, None)
        cond = np.repeat(share[None, :] / share.sum(), NZ, 0)
        pbar = (aff * expit(L_neu.T)).sum(1)
        L_neu = np.repeat(_logit(np.clip(pbar, 1e-4, 1 - 1e-4))[None, :], NZ, 0)
        L_mat = L_neu
        for i, p in enumerate(players):
            own = [ctx.pools.own.get((p, b)) for b in range(5)]
            own = [o for o in own if o is not None]
            own = np.vstack(own) if own else None
            pool = ctx.pools.allz.get(pos[i], ctx.pools.allz["WR"])
            w = 0 if own is None else len(own) / (len(own) + ctx.pools.m)
            for z in range(NZ):
                ys[(i, z)] = (own, pool, w)
    if not var.def_comp:
        L_mat = L_neu
    yf_neu = np.ones(NZ)
    yf_mat = np.ones(NZ)
    if ctx.defp.gamma and opp in ctx.eff:
        e = ctx.eff[opp]
        yf_mat = np.exp(ctx.defp.gamma * np.array([e[4] if z == UNK else e[z // 3] for z in range(NZ)]))
    rush_players = list(rushers) + ["OTHER"]
    rpos = [POS_GROUP.get(ctx.pos.get(p, "RB"), "RB") for p in rushers] + ["RB"]
    rshare = ctx.rush_shares(team, rushers) if rushers else np.array([1.0])
    rs = {j: ctx.rpools.sampler(p if p != "OTHER" else None, rpos[j]) for j, p in enumerate(rush_players)}
    sc = ctx.S[ctx.S.rusher_player_id == qb]
    scr = np.column_stack([sc.rushing_yards.fillna(0).values, np.zeros(len(sc))]) if len(sc) >= 5 else \
        np.column_stack([ctx.S.rushing_yards.fillna(0).values, np.zeros(len(ctx.S))])
    vm = ctx.vol
    vol = {c: ((lambda mg, c=c: volume_mean(vm, c, team, opp, mg)), vm.size[c]) for c in ("pass", "rush", "scr")}
    big = 1e6
    return TeamSpec(team=team, opp=opp, qb=qb, players=players, pos=pos, share=share, cond=cond,
                    P={"neutral": P if var.zones else ctx.league, "matchup": Pm if var.zones else ctx.league,
                       "opp_only": Pm if var.zones else ctx.league},
                    phi=ctx.phi if var.correlated else big, role_a=ctx.role_a if var.correlated else big,
                    logit={"neutral": L_neu, "matchup": L_mat, "opp_only": L_neu}, sigma_game=ctx.sigma_game if var.correlated else 0.0,
                    ysamp=ys, yfac={"neutral": yf_neu, "matchup": yf_mat, "opp_only": yf_neu}, rushers=rush_players, rpos=rpos,
                    rshare=rshare, rsamp=rs, rush_a=ctx.rush_a if var.correlated else big, scr_samp=scr, vol=vol)
