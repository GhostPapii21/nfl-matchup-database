"""Drive-by-drive, play-by-play Monte Carlo driven by the learning blueprint.

Every dropback runs the same chain, so the pieces interact instead of being
applied as flat multipliers:

    situation (down, distance, score, clock)
      -> run or dropback (team neutral pass rate, shifted by script and down)
      -> rush plan: 4 or 5+ (defense's situational 5+ rate, shrunk)
      -> pressure (defense rate for that rush group x QB's own rate, odds combine)
      -> sack / scramble / throwaway / INT (group- and QB-specific)
      -> zone (QB's 12-zone shares; pressure pulls throws short; wind trims deep)
      -> target (receiver zone footprint x target share; under stress the QB's
         checkdown tree takes over the short zones)
      -> catch (league zone rate, tilted by defense and QB zone history)
      -> yards (league zone yardage draw x defense zone leakage)
      -> first down / TD / drive end, clock runs, next drive.

Causal edges only touch the simulation when the reasoner gave them weight > 0
(i.e. they held out of sample). Today none do, so they are reported but inert.

Outputs per sim: player and team box scores plus mechanism counters (blitz
rate, pressure rate, checkdown share, zone targets, 3rd-down conversion,
three-and-outs) that the post-game grader compares with what happened.
"""
from __future__ import annotations

import bisect
import math
import random
from collections import defaultdict

import numpy as np
import pandas as pd

from analytics import pit_data as D
from analytics.learning_blueprint import ZONES

LEAGUE_SEC_PER_PLAY = 28.0
# One global yards multiplier, fit on DEV weeks 6-9 only (sim.calibrate) so league-average simulated
# points match actual league points. The iid play draws lose the sequencing real offenses have
# (play calls built for the sticks), which shows up as too few short 3rd downs and ~5 pts/team low.
EFFICIENCY = 1.2  # sim/calibration_dev.json (base features)
# Charted-metric features (2026-12-12). Each is a switch so its value can be tested held-out.
#   pfr_pressure : tilt pressure odds by PFR charted pressure rates (QB faced x defense created)
#   accuracy     : catch odds tilted by QB bad-throw rate, receiver drop rate and NGS separation
#   contact      : RB carry yards tilted by the back's own yards after contact
SEPARATION_LOGIT_PER_YD = 0.38   # fit on 2025 NGS season totals (receivers with 30+ targets): prior season only
ALL_FEATURES = ("pfr_pressure", "accuracy", "contact")
FG_MAKE = [(20, 0.99), (30, 0.96), (40, 0.88), (50, 0.74), (57, 0.55), (70, 0.0)]


def _logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _inv(x):
    return 1 / (1 + math.exp(-x))


def combine(a, b, lg):
    """Odds-ratio (log5) combine of an offense rate and a defense rate around a league rate."""
    if a is None and b is None:
        return lg
    a = lg if a is None else a
    b = lg if b is None else b
    return _inv(_logit(a) + _logit(b) - _logit(lg))


def _shrink(x, n, lg, m):
    if x is None or n is None:
        return lg
    return (x * n + lg * m) / (n + m)


class Pools:
    """Empirical yardage pools (league zone completions, team runs, scrambles), all as of bp.as_of."""

    def __init__(self, as_of, season: int = 2026):
        p = D.asof_filter(D.plays_season(season), as_of)
        p = p[p.season == season]
        comp = p[p.is_att & (p.complete_pass == 1) & p.zone.notna()]
        self.zone_yards = {z: comp.loc[comp.zone == z, "receiving_yards"].dropna().astype(int).tolist() or [5]
                           for z in ZONES}
        comp = comp.assign(late=comp.down.isin([3, 4]))
        self.zone_yards_sit = {}
        for (z, late, b), g in comp.groupby(["zone", "late", "dist_bucket"]):
            if len(g) >= 25:
                self.zone_yards_sit[(z, bool(late), b)] = g.receiving_yards.fillna(0).astype(int).tolist()
        runs = p[(p.rush == 1) & (p.qb_scramble.fillna(0) == 0) & p.rusher_player_id.notna()]
        self.run_off = {t: g.rushing_yards.fillna(0).astype(int).tolist() for t, g in runs.groupby("posteam")}
        self.run_def = {t: g.rushing_yards.fillna(0).astype(int).tolist() for t, g in runs.groupby("defteam")}
        self.run_league = runs.rushing_yards.fillna(0).astype(int).tolist() or [4]
        sy = runs[runs.down.isin([3, 4]) & (runs.ydstogo <= 2)]
        self.run_short = sy.rushing_yards.fillna(0).astype(int).tolist() or [2]
        scr = p[p.qb_scramble.fillna(0) == 1]
        self.scramble = scr.rushing_yards.fillna(0).astype(int).tolist() or [6]
        sk = p[p.sack.fillna(0) == 1]
        self.sack = sk.yards_gained.fillna(-7).astype(int).tolist() or [-7]
        scrim = p[p.play_type.isin(["pass", "run"])]
        starts = scrim.groupby(["game_id", "fixed_drive"]).agg(t=("drive_start_transition", "first"),
                                                              yl=("yardline_100", "first"))
        self.start = {k: starts.loc[starts.t == k, "yl"].dropna().astype(int).tolist() or [d]
                      for k, d in (("KICKOFF", 70), ("PUNT", 78), ("INTERCEPTION", 55), ("FUMBLE", 47))}
        sp = p[p.play_type.isin(["pass", "run", "no_play"])]
        pen = sp[sp.penalty.fillna(0) == 1]
        n = max(len(sp), 1)
        dpen = pen[pen.penalty_team == pen.defteam]
        open_ = pen[pen.penalty_team == pen.posteam]
        self.def_pen = len(dpen) / n
        self.def_pen_fd = float(dpen.first_down_penalty.fillna(0).mean()) if len(dpen) else 0.75
        self.def_pen_yds = dpen.penalty_yards.fillna(5).astype(int).tolist() or [5]
        self.off_pen = len(open_) / n
        self.off_pen_yds = open_.penalty_yards.fillna(10).astype(int).tolist() or [10]
        dbp = p[p.is_att & p.zone.notna()]
        clean = dbp[~dbp.pressure].zone.value_counts(normalize=True)
        pres = dbp[dbp.pressure].zone.value_counts(normalize=True)
        self.pressure_zone_tilt = {z: float(pres.get(z, 0.01) / max(clean.get(z, 0.01), 1e-3)) for z in ZONES}
        late = dbp[dbp.down.isin([3, 4])]
        self.late_tilt = {}
        for b, h in late.groupby("dist_bucket"):
            vc = h.zone.value_counts(normalize=True)
            self.late_tilt[b] = {z: float(vc.get(z, 0.005) / max(clean.get(z, 0.005), 1e-3)) for z in ZONES}
        cl = dbp[~dbp.pressure]
        self.zone_catch = {z: float(cl.loc[cl.zone == z, "complete_pass"].fillna(0).mean()) for z in ZONES}
        pr = dbp[dbp.pressure]
        self.pressured_delta = (_logit(float(pr.complete_pass.fillna(0).mean())) -
                                _logit(float(cl.complete_pass.fillna(0).mean()))) if len(pr) > 50 else -1.0


def _cum(weights: dict):
    keys = list(weights)
    tot = 0.0
    cum = []
    for k in keys:
        tot += max(weights[k], 0.0)
        cum.append(tot)
    return keys, cum, tot


def _pick(rng, keys, cum, tot):
    return keys[bisect.bisect_left(cum, rng.random() * tot)] if tot > 0 else keys[0]


class Side:
    """Everything one offense needs against one defense."""

    def __init__(self, bp, pools: Pools, off, de, qb_id, ctx, active_edges, features=()):
        self.off, self.de, self.qb = off, de, qb_id
        self.features = set(features)
        C = bp.layers.get("charted") or {}
        CL = C.get("league") or {}
        L = bp.layers
        lgd = L["defense"]["league"]
        self.lg_blitz = lgd["rate_5plus"] or 0.3
        d = L["defense"]["teams"].get(de, {})
        q = L["qb"]["qbs"].get(qb_id, {}) if qb_id else {}
        t = L["team_drive"].get(off, {})
        self.name_qb = q.get("name", "QB")
        self.pass_rate = _shrink(t.get("neutral_pass_rate"), 300, 0.58, 300)
        self.sec = t.get("sec_per_play_neutral") or LEAGUE_SEC_PER_PLAY
        sit = (d.get("situational_5plus") or {}).get("down_bucket", {})
        base_b = d.get("rate_5plus_shrunk") or self.lg_blitz
        self.blitz_by_down = {k: (sit.get(k, {}) or {}).get("shrunk") or base_b for k in ("1st", "2nd", "3rd/4th")}
        self.grp = {}
        for gname in ("vs_4man", "vs_5plus"):
            lg = lgd[gname]
            dd = d.get(gname) or {}
            qq = q.get(gname) or {}
            nd, nq = dd.get("dropbacks") or 0, qq.get("dropbacks") or 0
            def comb(key, lgk=None, m=80):
                lgv = lg.get(lgk or key) or 0.05
                dv = _shrink(dd.get(key), nd, lgv, m)
                qv = _shrink(qq.get(key), nq, lgv, m)
                return combine(qv, dv, lgv)
            self.grp[gname] = {"pressure": comb("pressure_rate"), "sack": comb("sack_rate"),
                               "pressure_raw": comb("pressure_rate"),
                               "int": comb("int_rate"), "throwaway": _shrink(dd.get("throwaway_rate"), nd,
                                                                             lg.get("throwaway_rate") or 0.03, 80),
                               "scramble": _shrink(qq.get("scramble_rate"), nq, 0.05, 80)}
        if "pfr_pressure" in self.features and CL.get("qb_pressured_rate") and CL.get("def_pressure_rate"):
            lgq, lgd_ = CL["qb_pressured_rate"], CL["def_pressure_rate"]
            cq = (C["qb"].get(qb_id) or {})
            cd = (C["defense"].get(de) or {})
            qv = _shrink(cq.get("pressured_rate"), cq.get("dropbacks"), lgq, 150)
            dv = _shrink(cd.get("pressure_rate"), cd.get("dropbacks"), lgd_, 150)
            tilt = combine(qv / lgq * lgd_, dv, lgd_) / lgd_
            for g in self.grp.values():
                g["pressure"] = min(0.6, g["pressure"] * tilt)
        self.qb_acc = 0.0
        self.rec_acc = {}
        if "accuracy" in self.features and CL.get("bad_throw_rate"):
            cq = C["qb"].get(qb_id) or {}
            lgb = CL["bad_throw_rate"]
            qb_b = _shrink(cq.get("bad_throw_rate"), cq.get("dropbacks"), lgb, 200)
            self.qb_acc = _logit(1 - qb_b) - _logit(1 - lgb)
            lgdrop, lgsep = CL.get("drop_rate") or 0.045, CL.get("separation") or 2.95
            for rid, cr in (C.get("receiver") or {}).items():
                x = 0.0
                if cr.get("drop_rate") is not None:
                    x += _logit(1 - _shrink(cr["drop_rate"], cr.get("targets"), lgdrop, 80)) - _logit(1 - lgdrop)
                if cr.get("separation") is not None:
                    n = cr.get("ngs_targets") or 0
                    x += SEPARATION_LOGIT_PER_YD * (cr["separation"] - lgsep) * n / (n + 40)
                self.rec_acc[rid] = x
        self.rush_mult = {}
        if "contact" in self.features and CL.get("yac_per_carry"):
            ybc, yac = CL["ybc_per_carry"], CL["yac_per_carry"]
            for gid, cr in (C.get("rusher") or {}).items():
                v = _shrink(cr["yac_per_carry"], cr["carries"], yac, 60)
                self.rush_mult[gid] = (ybc + v) / (ybc + yac)
        # zones: QB tendency, wind trim on DEEP
        sp = L["spatial"]
        qz = (sp["qbs"].get(qb_id) or {}).get("zones") or {}
        lgz = sp["league"]
        lg_tot = sum(v["targets"] for v in lgz.values()) or 1
        self.zone_w = {z: (qz.get(z, {}) or {}).get("share_shrunk") or lgz.get(z, {"targets": 1})["targets"] / lg_tot
                       for z in ZONES}
        wind = ctx.get("wind_mph")
        self.wind_note = None
        if wind is not None and wind >= 15 and not ctx.get("indoor"):
            curve = L["weather"].get("curves", {}).get("wind_20_plus" if wind >= 20 else "wind_15_plus", {})
            r = (curve.get("deep_share") or {}).get("ratio") or 1.0
            for z in ZONES:
                if z.endswith("DEEP"):
                    self.zone_w[z] *= r
            self.ypa_wind = (curve.get("ypa") or {}).get("ratio") or 1.0
            self.wind_note = f"deep x{r:.2f}, yards/att x{self.ypa_wind:.2f} from {curve.get('ypa', {}).get('n')} team-games"
        else:
            self.ypa_wind = 1.0
        self.zone_keys, self.zone_cum, self.zone_tot = _cum(self.zone_w)
        pz = {z: self.zone_w[z] * pools.pressure_zone_tilt[z] for z in ZONES}
        self.pz_keys, self.pz_cum, self.pz_tot = _cum(pz)
        self.late = {b: _cum({z: self.zone_w[z] * t[z] for z in ZONES}) for b, t in pools.late_tilt.items()}
        dz = sp["defenses"].get(de, {})
        self.vuln = {z: (dz.get(z) or {}).get("vuln_index") or 1.0 for z in ZONES}
        self.dcatch = {z: (dz.get(z) or {}).get("catch_rate") for z in ZONES}
        self.dn = {z: (dz.get(z) or {}).get("targets") or 0 for z in ZONES}
        self.qcomp = {z: ((qz.get(z) or {}).get("comp"), (qz.get(z) or {}).get("n") or 0) for z in ZONES}
        self.lg_catch = pools.zone_catch
        self.pressured_delta = pools.pressured_delta
        # yards per completion tilt: QB (offense) and defense, each shrunk to league with 30 completions
        self.ypc_mult = {}
        for z in ZONES:
            lgc = (lgz.get(z) or {}).get("ypc") or 1.0
            qq = qz.get(z) or {}
            dd = dz.get(z) or {}
            qm = _shrink(qq.get("ypc"), qq.get("completions") or 0, lgc, 30) / lgc
            dm = _shrink(dd.get("ypc"), dd.get("completions") or 0, lgc, 30) / lgc
            self.ypc_mult[z] = qm * dm
        # receivers
        absent = ctx.get("absent") or set()
        recs = {rid: r for rid, r in sp["receivers"].items() if r["team"] == off and rid not in absent
                and rid not in ctx.get("moved_out", set())}
        self.rec_names = {rid: r["name"] for rid, r in recs.items()}
        share_total = sum(r.get("target_share_of_team_att") or 0 for r in recs.values())
        other = max(0.05, 1 - share_total)
        self.by_zone = {}
        for z in ZONES:
            w = {rid: (r.get("target_share_of_team_att") or 0) * (r["zones"].get(z) or 0) * 12 for rid, r in recs.items()}
            w["OTHER"] = other
            self.by_zone[z] = _cum(w)
        tree = ((q.get("checkdown_tree") or {}).get("receivers")) or []
        ck = {r["gsis"]: (r.get("checkdown_share") or 0) for r in tree if r["gsis"] in recs}
        ck["OTHER"] = max(0.1, 1 - sum(ck.values()))
        self.checkdown = _cum(ck)
        # runs: carry shares from last-4 usage
        pl = L["players"]
        carriers = {g: (p["last4"]["carries"] or 0) for g, p in pl.items()
                    if p["team"] == off and g not in absent and g != qb_id and (p["last4"]["carries"] or 0) > 0
                    and g not in ctx.get("moved_out", set())}
        self.carrier_names = {g: pl[g]["name"] for g in carriers}
        dr = q.get("designed_rush_share") or 0.0
        qb_carries = dr * sum(carriers.values()) / max(1e-6, 1 - dr) if carriers else 1.0
        if qb_id:
            carriers[qb_id] = qb_carries
        self.carry = _cum(carriers or {"OTHER": 1.0})
        self.run_off = pools.run_off.get(off) or pools.run_league
        self.run_def = pools.run_def.get(de) or pools.run_league
        self.pools = pools
        # active (out-of-sample proven) edges nudge their subject's parameters
        self.edge_mult = defaultdict(lambda: 1.0)
        for e in active_edges:
            if e.team == off and e.weight > 0:
                self.edge_mult[(e.subject, e.effect_stat)] *= 1 + 0.15 * e.weight * e.direction

    def blitz_p(self, down):
        return self.blitz_by_down.get("1st" if down == 1 else "2nd" if down == 2 else "3rd/4th")

    def catch_p(self, z, pressured, rid=None):
        lg = self.lg_catch.get(z, 0.65)
        x = _logit(lg) + self.qb_acc + self.rec_acc.get(rid, 0.0)
        dc = self.dcatch.get(z)
        if dc is not None:
            x += (_logit(_shrink(dc, self.dn[z], lg, 40)) - _logit(lg))
        qc, qn = self.qcomp[z]
        if qc is not None:
            x += (_logit(_shrink(qc, qn, lg, 40)) - _logit(lg))
        if pressured:
            x += self.pressured_delta
        return _inv(x)


class GameSim:
    def __init__(self, bp, ctx, active_edges=(), pools: Pools | None = None, efficiency: float | None = None,
                 features=()):
        self.bp, self.ctx = bp, ctx
        self.eff = EFFICIENCY if efficiency is None else efficiency
        self.pools = pools or Pools(bp.as_of)
        h, a = ctx["home"], ctx["away"]
        self.sides = {h: Side(bp, self.pools, h, a, ctx["qb_ids"].get(h), ctx, active_edges, features),
                      a: Side(bp, self.pools, a, h, ctx["qb_ids"].get(a), ctx, active_edges, features)}

    # --------------------------------------------------------------- one game
    def play_game(self, rng: random.Random):
        h, a = self.ctx["home"], self.ctx["away"]
        st = defaultdict(lambda: defaultdict(float))     # player box
        tm = {t: defaultdict(float) for t in (h, a)}     # team box + mechanisms
        score = {h: 0, a: 0}
        poss = h if rng.random() < 0.5 else a
        second_half = a if poss == h else h
        P = self.pools
        for half in (1, 2):
            clock = 1800.0
            start = P.start["KICKOFF"][int(rng.random() * len(P.start["KICKOFF"]))]
            if half == 2:
                poss = second_half
            while clock > 0:
                clock, end, spot = self._drive(rng, poss, h if poss == a else a, score, clock, st, tm, half, start)
                poss = h if poss == a else a
                if end in ("TD", "FG"):
                    pool = P.start["KICKOFF"]
                    start = pool[int(rng.random() * len(pool))]
                elif end == "PUNT":
                    pool = P.start["PUNT"]
                    start = pool[int(rng.random() * len(pool))]
                elif end == "INT":
                    pool = P.start["INTERCEPTION"]
                    start = pool[int(rng.random() * len(pool))]
                else:                                   # downs, fumble, missed FG: ball at the spot
                    start = min(80, max(1, 100 - spot))
        return score, st, tm

    def _drive(self, rng, off, de, score, clock, st, tm, half, start=70):
        """Returns (clock, end_type, spot yardline_100 for the offense when the drive ended)."""
        s = self.sides[off]
        P = self.pools
        yl = start
        down, togo, first_downs, plays = 1, 10, 0, 0
        T = tm[off]
        T["drives"] += 1
        while clock > 0:
            diff = score[off] - score[de]
            sc = -0.6 if diff >= 9 else 0.6 if diff <= -9 else 0.0
            if half == 2 and clock < 600:
                sc *= 2
            dn = {1: -0.25, 2: 0.0, 3: 1.4, 4: 1.4}[down] + (0.5 if togo >= 7 and down >= 2 else 0)
            ppass = _inv(_logit(s.pass_rate) + sc + dn - (0.8 if togo <= 2 and down >= 3 else 0))
            gained, turnover, clock_stop = 0, False, False
            who, how = None, None
            u = rng.random()
            if u < P.def_pen:
                y = min(P.def_pen_yds[int(rng.random() * len(P.def_pen_yds))], max(yl - 1, 1))
                yl -= y
                T["penalty_first_downs"] += 1
                if rng.random() < P.def_pen_fd or y >= togo:
                    down, togo = 1, min(10, yl)
                else:
                    togo -= y
                clock -= 5
                continue
            if u < P.def_pen + P.off_pen:
                y = P.off_pen_yds[int(rng.random() * len(P.off_pen_yds))]
                y = min(y, max(0, 99 - yl))
                yl += y
                togo += y
                clock -= 5
                continue
            plays += 1
            T["plays"] += 1
            if rng.random() < ppass:
                T["dropbacks"] += 1
                blitz = rng.random() < s.blitz_p(down)
                g = s.grp["vs_5plus" if blitz else "vs_4man"]
                T["blitz"] += blitz
                pressured = rng.random() < g["pressure"]
                T["pressure"] += pressured
                psack = g["sack"] / max(g["pressure"], 1e-3) if pressured else 0.0
                # with a pressure tilt the sack rate itself stays as measured (sacks are not re-tilted)
                if pressured and rng.random() < min(psack, 0.6):
                    gained = s.pools.sack[int(rng.random() * len(s.pools.sack))]
                    st[s.qb]["sacks"] += 1
                    T["sacks"] += 1
                elif rng.random() < g["scramble"] * (1.6 if pressured else 0.6):
                    gained = s.pools.scramble[int(rng.random() * len(s.pools.scramble))]
                    st[s.qb]["rush_yds"] += gained
                    st[s.qb]["carries"] += 1
                    who, how = s.qb, "rush"
                elif rng.random() < g["throwaway"] * (1.8 if pressured else 0.5):
                    st[s.qb]["att"] += 1
                    clock_stop = True
                elif rng.random() < g["int"] * (1.4 if pressured else 0.9):
                    st[s.qb]["att"] += 1
                    st[s.qb]["int"] += 1
                    turnover = "INT"
                else:
                    st[s.qb]["att"] += 1
                    stress = pressured or blitz
                    lb = "short" if togo <= 3 else "medium" if togo <= 7 else "long"
                    if pressured:
                        z = _pick(rng, s.pz_keys, s.pz_cum, s.pz_tot)
                    elif down >= 3 and lb in s.late:
                        z = _pick(rng, *s.late[lb])
                    else:
                        z = _pick(rng, s.zone_keys, s.zone_cum, s.zone_tot)
                    if stress and z.endswith(("BLOS", "SHORT")) and rng.random() < 0.5:
                        rid = _pick(rng, *s.checkdown)
                    else:
                        rid = _pick(rng, *s.by_zone[z])
                    T["targets"] += 1
                    T["zone_" + z] += 1
                    T["stress_att"] += stress
                    if stress and self._is_checkdown(z):
                        T["checkdowns_stress"] += 1
                    st[rid]["targets"] += 1
                    if rng.random() < s.catch_p(z, pressured, rid) * s.edge_mult[(rid, "receptions")]:
                        pool = s.pools.zone_yards_sit.get((z, down >= 3, lb)) or s.pools.zone_yards[z]
                        y = pool[int(rng.random() * len(pool))]
                        y = int(round(y * s.ypc_mult[z] * s.ypa_wind * s.edge_mult[(rid, "rec_yds")] * self.eff))
                        gained = min(y, yl)
                        st[rid]["receptions"] += 1
                        st[rid]["rec_yds"] += gained
                        st[s.qb]["comp"] += 1
                        st[s.qb]["pass_yds"] += gained
                        who, how = rid, "rec"
                    else:
                        clock_stop = True
            else:
                rid = _pick(rng, *s.carry)
                if down >= 3 and togo <= 2:
                    pool = s.pools.run_short
                else:
                    pool = s.run_off if rng.random() < 0.5 else s.run_def
                gained = min(pool[int(rng.random() * len(pool))], yl)
                gained = min(int(round(gained * s.edge_mult[(rid, "rush_yds")] * self.eff
                                       * s.rush_mult.get(rid, 1.0))), yl)
                st[rid]["carries"] += 1
                st[rid]["rush_yds"] += gained
                who, how = rid, "rush"
                if rng.random() < 0.012:
                    turnover = "FUMBLE"
            clock -= 6 if clock_stop else s.sec
            if turnover:
                T["turnovers"] += 1
                return clock, turnover, yl - gained
            yl -= gained
            if yl <= 0:
                score[off] += 7
                T["td"] += 1
                if how == "rec":
                    st[who]["rec_td"] += 1
                    st[s.qb]["pass_td"] += 1
                elif who is not None:
                    st[who]["rush_td"] += 1
                return clock - 5, "TD", 0
            if down >= 3:
                T["third_att"] += 1
                T["third_att_" + ("short" if togo <= 3 else "medium" if togo <= 7 else "long")] += 1
            if gained >= togo:
                if down >= 3:
                    T["third_conv"] += 1
                    T["third_conv_" + ("short" if togo <= 3 else "medium" if togo <= 7 else "long")] += 1
                first_downs += 1
                T["first_downs"] += 1
                down, togo = 1, min(10, yl)
                continue
            togo -= gained
            down += 1
            if down == 4:
                fg_dist = yl + 17
                go = (togo <= 1 and yl <= 50) or (togo <= 3 and clock < 300 and score[off] < score[de])
                if go:
                    continue
                if fg_dist <= 57:
                    make = next(p for d_, p in FG_MAKE if fg_dist <= d_)
                    if rng.random() < make:
                        score[off] += 3
                        T["fg"] += 1
                        return clock - 5, "FG", yl
                    T["fg_miss"] += 1
                    return clock - 5, "MISSED_FG", yl + 7
                if first_downs == 0:
                    T["three_and_out"] += 1
                T["punts"] += 1
                return clock - 10, "PUNT", yl
            if down > 4:
                return clock, "DOWNS", yl
        return clock, "HALF", yl

    @staticmethod
    def _is_checkdown(z):
        return z.endswith(("BLOS", "SHORT"))

