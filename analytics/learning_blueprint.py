"""Learning blueprint: four queryable memory layers built strictly as of a time.

    from analytics.learning_blueprint import Blueprint
    bp = Blueprint.build(as_of="2026-12-13T17:00:00Z")
    bp.recall("defense", "BAL")          # front / blitz / rush-package profile
    bp.recall("qb", "00-0034796")        # archetype, 4 vs 5+ splits, checkdown tree, drive index
    bp.recall("spatial", ("00-0034796", "00-0036900", "CIN"))   # QB x receiver x defense
    bp.recall("weather")                 # wind / precip / temp / venue / roster-shock curves

    python -m analytics.learning_blueprint --as-of 2026-12-13T17:00:00Z --out runs/blueprint_w14

Point-in-time rule: every source row has avail_ts (see analytics.pit_data) and
only rows with avail_ts < as_of are used. ``bp.max_data_ts`` records the newest
row that went in, and ``Blueprint.check_before(kickoff)`` raises if it is not
strictly earlier than a kickoff.

What the data can and cannot see (stated, never inferred):
- Rushers / blitzers per play: FTN charting 2026 (99% of dropbacks).
- Pressure: sack or QB hit (event proxy). Charted hurries are not in any free
  2026 feed. Quick pressure (<2.5 s) needs per-play time to throw, which only
  exists in 2023-25 participation; it is shown as a prior-season team prior.
- Simulated pressure (4 or fewer rushers incl. a second-level blitzer): FTN
  marks n_blitzers only when 5+ rush, so it is UNOBSERVABLE here.
- Coverage behind the rush: per play only in 2023-25 participation (prior
  seasons, staff turnover makes it a weak prior); 2026 only as Sharp
  season-to-date team rates (snapshot, not split by rush count).
- Field lanes: play-by-play has left / middle / right only. The 5-lane grid
  (outside vs slot/hash) needs throw x-coordinates that no free 2026 source
  has, so the matrix is 3 lanes x 4 depths = 12 zones.
- Routes run, alignment and TPRR: no 2026 route participation. Target share of
  team attempts is used and labelled as the proxy.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from analytics import pit_data as D

SCHEMA = "learning-blueprint/1"
ZONES = [f"{l}_{d}" for d in ("BLOS", "SHORT", "INT", "DEEP") for l in ("L", "M", "R")]
UNOBSERVABLE = {
    "sim_pressure_rate": "FTN only counts blitzers when 5+ rush; simulated pressure cannot be seen",
    "quick_pressure_2026": "needs per-play time to throw; 2026 participation feed is 404 (2023-25 prior shown)",
    "coverage_by_rush_2026": "no 2026 per-play coverage; 2023-25 participation prior + Sharp 2026 team snapshot",
    "five_lane_grid": "pbp pass_location is left/middle/right only; outside vs slot lanes need NGS x-coords",
    "routes_tprr_alignment": "no 2026 route participation; target share of team attempts is the proxy",
    "hot_route_ttt_2026": "per-play time to throw missing in 2026; hot-route proxy = throw vs 5+ rush, air <= 5",
    "shadow_bracket": "no coverage assignment data; WR1 funnel limiter cannot be measured",
    "ol_injury_curve": "no snap-level OL participation for 2026; not estimated",
}
PRIOR_N = {"rate": 60.0, "zone": 40.0, "qb_split": 80.0}


def shrink(k, n, prior, m):
    """Empirical-Bayes shrink of k/n toward prior with m pseudo-observations."""
    return float((k + prior * m) / (n + m)) if n + m > 0 else float(prior)


def _r(x, nd=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    return round(float(x), nd)


def _rate(mask: pd.Series, base: pd.Series | None = None):
    base = mask.index.to_series().astype(bool) if base is None else base
    n = int(base.sum())
    return (_r(mask[base].mean()) if n else None), n


# --------------------------------------------------------------------------- layer 1

def _disruption(d: pd.DataFrame) -> dict:
    att = d["is_att"]
    out = {"dropbacks": int(len(d))}
    out["pressure_rate"] = _r(d["pressure"].mean()) if len(d) else None
    out["sack_rate"] = _r(d["sack"].fillna(0).mean()) if len(d) else None
    out["incompletion_rate"] = _r((d.loc[att, "complete_pass"].fillna(0) == 0).mean()) if att.any() else None
    out["throwaway_rate"] = _r(d["is_throw_away"].fillna(False).astype(float).mean()) if len(d) else None
    out["int_rate"] = _r(d["interception"].fillna(0).mean()) if len(d) else None
    out["twp_rate"] = _r(d["is_interception_worthy"].fillna(False).astype(float).mean()) if len(d) else None
    out["epa_per_db"] = _r(d["epa"].mean()) if len(d) else None
    return out


def defense_layer(p: pd.DataFrame, part: pd.DataFrame, hist: pd.DataFrame, sharp: pd.DataFrame | None) -> dict:
    db = p[p.is_db & p.charted]
    league_blitz = float(db.blitz5.mean()) if len(db) else 0.3
    # prior-season coverage behind the rush, per defense, from 2023-25 participation (newest season only)
    cov = {}
    if len(part):
        s = int(part.season.max())
        pp = part[part.season == s].merge(
            hist[hist.season == s][["game_id", "play_id", "defteam"]].rename(columns={"game_id": "nflverse_game_id"}),
            on=["nflverse_game_id", "play_id"], how="inner")
        pp = pp[pp.number_of_pass_rushers.fillna(0) > 0]
        pp["grp"] = np.where(pp.number_of_pass_rushers >= 5, "5plus", "4man")
        ct = pp.defense_coverage_type.fillna("")
        pp["single_high"] = ct.isin(["COVER_1", "COVER_3"])
        pp["two_high"] = ct.isin(["COVER_2", "COVER_4", "COVER_6", "2_MAN", "COVER_9"])
        pp["man"] = pp.defense_man_zone_type == "MAN_COVERAGE"
        pp["quick_pressure"] = pp.was_pressure.fillna(False).astype(bool) & (pp.time_to_throw < 2.5)
        for (team, grp), g in pp.groupby(["defteam", "grp"]):
            known = g[g.defense_man_zone_type.isin(["MAN_COVERAGE", "ZONE_COVERAGE"])]
            cov.setdefault(team, {"season": s, "source": "nflverse participation (prior season)"})[grp] = {
                "n": int(len(g)), "man_rate": _r(known.man.mean()) if len(known) else None,
                "single_high_rate": _r(g.single_high.mean()), "two_high_rate": _r(g.two_high.mean()),
                "pressure_rate": _r(g.was_pressure.astype(float).mean()),
                "quick_pressure_rate": _r(g.quick_pressure.mean())}
    league_zone = _zone_table(p[p.is_att])
    out = {}
    for team, g in db.groupby("defteam"):
        n = len(g)
        k5 = int(g.blitz5.sum())
        rec = {"team": team, "dropbacks_charted": n,
               "rate_4man": _r(g.four_man.mean()), "rate_5plus": _r(g.blitz5.mean()),
               "rate_5plus_shrunk": _r(shrink(k5, n, league_blitz, PRIOR_N["rate"])),
               "rate_sim_pressure": None,
               "situational_5plus": {}}
        for col in ("down_bucket", "dist_bucket", "script", "half"):
            sub = {}
            for key, h in g.groupby(col):
                sub[str(key)] = {"n": int(len(h)), "rate": _r(h.blitz5.mean()),
                                 "shrunk": _r(shrink(int(h.blitz5.sum()), len(h), rec["rate_5plus_shrunk"], 30))}
            rec["situational_5plus"][col] = sub
        rec["vs_4man"] = _disruption(g[g.four_man])
        rec["vs_5plus"] = _disruption(g[g.blitz5])
        rec["coverage_prior"] = cov.get(team)
        if sharp is not None and len(sharp):
            row = sharp[sharp.team == team]
            if len(row):
                r = row.iloc[0]
                rec["coverage_2026_snapshot"] = {"man_pct": r.man_pct, "zone_pct": r.zone_pct,
                                                 "mofc_pct": r.mofc_pct, "mofo_pct": r.mofo_pct,
                                                 "pulled_utc": str(r.pulled_utc), "split_by_rush": False}
        # where it leaks when sending 5+: zone yards/target vs its own 4-man and vs league
        att = p[(p.defteam == team) & p.is_att & p.charted]
        z5, z4 = _zone_table(att[att.blitz5]), _zone_table(att[att.four_man])
        soft = []
        for z in ZONES:
            a, b, lg = z5.get(z), z4.get(z), league_zone.get(z)
            if a and lg and a["targets"] >= 4:
                soft.append({"zone": z, "targets_5plus": a["targets"], "ypt_5plus": a["ypt"],
                             "ypt_4man": b["ypt"] if b else None, "league_ypt": lg["ypt"],
                             "lift": _r(a["ypt"] - lg["ypt"], 2)})
        rec["soft_spots_when_blitzing"] = sorted(soft, key=lambda x: -(x["lift"] or -99))[:3]
        out[team] = rec
    return {"league": {"rate_5plus": _r(league_blitz), "vs_4man": _disruption(db[db.four_man]),
                       "vs_5plus": _disruption(db[db.blitz5])}, "teams": out}


# --------------------------------------------------------------------------- layer 2

def _zone_table(att: pd.DataFrame) -> dict:
    out = {}
    if not len(att):
        return out
    for z, g in att.dropna(subset=["zone"]).groupby("zone"):
        yds = g["receiving_yards"].fillna(0)
        c = g[g.complete_pass.fillna(0) == 1]
        out[z] = {"targets": int(len(g)), "catch_rate": _r(g.complete_pass.fillna(0).mean()),
                  "ypc": _r(c.receiving_yards.fillna(0).mean(), 2) if len(c) else None, "completions": int(len(c)),
                  "ypt": _r(yds.mean(), 2), "epa": _r(g.epa.mean()),
                  "explosive_rate": _r((yds >= 20).mean())}
    return out


def _drive_table(p: pd.DataFrame) -> pd.DataFrame:
    """One row per (game, offense, drive) with sustainability fields."""
    pl = p[p.play_type.isin(["pass", "run"]) & p.posteam.notna()]
    if not len(pl):
        return pd.DataFrame()
    key = ["game_id", "posteam", "defteam", "fixed_drive"]
    g = pl.groupby(key)
    d = pd.DataFrame({"plays": g.size(), "first_downs": g.first_down.sum(),
                      "min_yl": g.yardline_100.min(), "result": g.fixed_drive_result.last(),
                      "avail_ts": g.avail_ts.max()}).reset_index()
    d["three_and_out"] = (d.first_downs == 0) & d.result.isin(["Punt"])
    d["rz_trip"] = d.min_yl <= 20
    d["td"] = d.result == "Touchdown"
    return d


def qb_layer(p: pd.DataFrame, ngs: pd.DataFrame, roster_pos: dict, def_rank: dict) -> dict:
    db = p[p.is_db & p.passer_player_id.notna()]
    lg = {"scramble": float(db.qb_scramble.fillna(0).mean()) if len(db) else 0.06}
    ttt = {}
    if len(ngs):
        w = ngs.dropna(subset=["avg_time_to_throw"])
        for gid, g in w.groupby("player_gsis_id"):
            ttt[gid] = _r(np.average(g.avg_time_to_throw, weights=g.attempts.clip(lower=1)), 3)
    drives = _drive_table(p)
    third = p[p.down.isin([3, 4]) & p.play_type.isin(["pass", "run"])]
    out = {}
    for qb, g in db.groupby("passer_player_id"):
        n = len(g)
        if n < 15:
            continue
        team = g.posteam.mode().iloc[0]
        name = g.passer_player_name.dropna().mode().iloc[0] if g.passer_player_name.notna().any() else qb
        runs = p[p.designed_qb_run & (p.rusher_player_id == qb)]
        rec = {"gsis": qb, "name": name, "team": team, "dropbacks": n, "games": int(g.game_id.nunique()),
               "scramble_rate": _r(g.qb_scramble.fillna(0).mean()),
               "pressure_rate": _r(g.pressure.mean()), "sack_rate": _r(g.sack.fillna(0).mean()),
               "int_rate": _r(g.interception.fillna(0).mean()),
               "designed_rush_share": _r(len(runs) / (n + len(runs))),
               "avg_time_to_throw": ttt.get(qb),
               "out_of_pocket_rate": _r(g.is_qb_out_of_pocket.dropna().astype(float).mean())
               if g.is_qb_out_of_pocket.notna().any() else None}
        mobile = (rec["scramble_rate"] or 0) >= 0.07 or (rec["designed_rush_share"] or 0) >= 0.08
        t = rec["avg_time_to_throw"]
        tempo = "quick" if t is not None and t < 2.65 else "slow" if t is not None and t > 2.95 else "average"
        rec["archetype"] = f"{'mobile' if mobile else 'pocket'}_{tempo}"
        c = g[g.charted]
        for lab, h in (("vs_4man", c[c.four_man]), ("vs_5plus", c[c.blitz5])):
            a = h[h.is_att]
            rec[lab] = {"dropbacks": int(len(h)),
                        "comp_pct": _r(a.complete_pass.fillna(0).mean()) if len(a) else None,
                        "cpoe": _r(a.cpoe.mean(), 2) if a.cpoe.notna().any() else None,
                        "epa_per_db": _r(h.epa.mean()) if len(h) else None,
                        "sack_rate": _r(h.sack.fillna(0).mean()) if len(h) else None,
                        "scramble_rate": _r(h.qb_scramble.fillna(0).mean()) if len(h) else None,
                        "int_rate": _r(h.interception.fillna(0).mean()) if len(h) else None,
                        "pressure_rate": _r(h.pressure.mean()) if len(h) else None}
        rec["garbage_share_5plus"] = _r(c[c.blitz5].garbage.mean()) if c.blitz5.any() else None
        a5, a4 = rec["vs_5plus"], rec["vs_4man"]
        if a5["epa_per_db"] is not None and a4["epa_per_db"] is not None:
            # shrink the blitz-minus-4man EPA gap: SE of a per-dropback EPA mean is ~1.4/sqrt(n)
            n5 = a5["dropbacks"]
            raw = a5["epa_per_db"] - a4["epa_per_db"]
            rec["blitz_epa_delta"] = _r(raw)
            rec["blitz_epa_delta_shrunk"] = _r(raw * n5 / (n5 + PRIOR_N["qb_split"]))
        # checkdown / hot-route tree under pressure or 5+ rush
        stress = g[g.is_att & (g.pressure | g.blitz5.fillna(False))]
        tree = []
        if len(stress):
            ck = stress[(stress.air_yards <= 3)]
            hot = stress[stress.blitz5.fillna(False) & (stress.air_yards <= 5)]
            for rid, rg in stress.groupby("receiver_player_id"):
                tree.append({"gsis": rid, "name": rg.receiver_player_name.dropna().iloc[0]
                             if rg.receiver_player_name.notna().any() else rid,
                             "pos": roster_pos.get(rid), "stress_targets": int(len(rg)),
                             "checkdown_share": _r((ck.receiver_player_id == rid).mean()) if len(ck) else None,
                             "hot_share": _r((hot.receiver_player_id == rid).mean()) if len(hot) else None})
            tree.sort(key=lambda x: -((x["checkdown_share"] or 0) + (x["hot_share"] or 0)))
        rec["checkdown_tree"] = {"stress_attempts": int(len(stress)),
                                 "checkdown_rate": _r((stress.air_yards <= 3).mean()) if len(stress) else None,
                                 "receivers": tree[:5], "hot_proxy": UNOBSERVABLE["hot_route_ttt_2026"]}
        # drive sustainability for the games this QB started (most dropbacks for the team)
        games_q = g.groupby("game_id").size()
        games_q = games_q[games_q >= 10].index
        dq = drives[drives.game_id.isin(games_q) & (drives.posteam == team)] if len(drives) else drives
        tq = third[third.game_id.isin(games_q) & (third.posteam == team)]
        rec["drive_index"] = _drive_index(dq, tq, def_rank)
        out[qb] = rec
    return {"league": lg, "qbs": out}


def _drive_index(d: pd.DataFrame, third: pd.DataFrame, def_rank: dict) -> dict:
    def one(dd, tt):
        if not len(dd):
            return None
        rz = dd[dd.rz_trip]
        return {"drives": int(len(dd)), "third_down_conv": _r(tt.first_down.fillna(0).mean()) if len(tt) else None,
                "first_downs_per_drive": _r(dd.first_downs.mean(), 3),
                "rz_td_rate": _r(rz.td.mean()) if len(rz) else None,
                "three_and_out_rate": _r(dd.three_and_out.mean())}
    top = {t for t, r in def_rank.items() if r <= 16}
    return {"all": one(d, third),
            "vs_top_half_def": one(d[d.defteam.isin(top)], third[third.defteam.isin(top)]),
            "vs_bottom_half_def": one(d[~d.defteam.isin(top)], third[~third.defteam.isin(top)])}


def team_drive_layer(p: pd.DataFrame, def_rank: dict) -> dict:
    d = _drive_table(p)
    third = p[p.down.isin([3, 4]) & p.play_type.isin(["pass", "run"])]
    out = {}
    for team in sorted(p.posteam.dropna().unique()):
        rec = _drive_index(d[d.posteam == team], third[third.posteam == team], def_rank)
        dd = d[d.defteam == team]
        tt = third[third.defteam == team]
        rec["defense_allowed"] = _drive_index(dd, tt, {})["all"]
        pl = p[(p.posteam == team) & p.play_type.isin(["pass", "run"])]
        neu = pl[(pl.script == "neutral") & ~pl.garbage]
        rec["neutral_pass_rate"] = _r(neu.is_db.mean()) if len(neu) else None
        games = pl.game_id.nunique()
        rec["plays_per_game"] = _r(len(pl) / games, 1) if games else None
        gaps = []
        for _, dg in neu.groupby(["game_id", "fixed_drive"]):
            gs = dg.game_seconds_remaining.to_numpy()
            if len(gs) > 1:
                gaps.extend((gs[:-1] - gs[1:]).tolist())
        gaps = [x for x in gaps if 0 < x < 60]
        rec["sec_per_play_neutral"] = _r(float(np.median(gaps)), 1) if gaps else None
        out[team] = rec
    return out


# --------------------------------------------------------------------------- layer 3

def spatial_layer(p: pd.DataFrame, roster_pos: dict) -> dict:
    att = p[p.is_att & p.zone.notna()]
    lg = _zone_table(att)
    qbs, recs, defs = {}, {}, {}
    for qb, g in att.groupby("passer_player_id"):
        if len(g) < 30:
            continue
        n = len(g)
        zones = {}
        for z in ZONES:
            h = g[g.zone == z]
            cl, pr = h[~h.pressure], h[h.pressure]
            zones[z] = {"share": _r(len(h) / n), "share_shrunk": _r(shrink(len(h), n, lg[z]["targets"] / len(att)
                                                                           if z in lg else 0, PRIOR_N["zone"])),
                        "comp": _r(h.complete_pass.fillna(0).mean()) if len(h) else None,
                        "ypc": _r(h[h.complete_pass == 1].receiving_yards.fillna(0).mean(), 2)
                        if (h.complete_pass == 1).any() else None, "completions": int((h.complete_pass == 1).sum()),
                        "epa_clean": _r(cl.epa.mean()) if len(cl) else None,
                        "epa_pressured": _r(pr.epa.mean()) if len(pr) else None, "n": int(len(h))}
        qbs[qb] = {"attempts": n, "zones": zones}
    team_att = att.groupby("posteam").size()
    for rid, g in att.groupby("receiver_player_id"):
        if len(g) < 8:
            continue
        team = g.posteam.mode().iloc[0]
        n = len(g)
        games = g.game_id.unique()
        team_n = len(att[(att.posteam == team) & att.game_id.isin(games)])
        recs[rid] = {"name": g.receiver_player_name.dropna().iloc[0] if g.receiver_player_name.notna().any() else rid,
                     "team": team, "pos": roster_pos.get(rid), "targets": n,
                     "target_share_of_team_att": _r(n / team_n) if team_n else None,
                     "tprr": None, "alignment": None,
                     "yac_per_target": _r(g.yards_after_catch.fillna(0).mean(), 2),
                     "garbage_target_share": _r(g.garbage.mean()),
                     "zones": {z: _r(shrink((g.zone == z).sum(), n, 1 / 12, 6)) for z in ZONES}}
    for team, g in att.groupby("defteam"):
        zt = _zone_table(g)
        vuln = {}
        for z in ZONES:
            a, base = zt.get(z), lg.get(z)
            if not base:
                continue
            k = a["targets"] if a else 0
            ypt = a["ypt"] if a else base["ypt"]
            # shrunk yards/target allowed in zone, as a ratio to league
            sh = (ypt * k + base["ypt"] * PRIOR_N["zone"]) / (k + PRIOR_N["zone"])
            vuln[z] = {"targets": k, "ypt": a["ypt"] if a else None, "catch_rate": a["catch_rate"] if a else None,
                       "ypc": a["ypc"] if a else None, "completions": a["completions"] if a else 0,
                       "explosive_rate": a["explosive_rate"] if a else None,
                       "vuln_index": _r(sh / base["ypt"] if base["ypt"] else 1.0, 3)}
        defs[team] = vuln
    return {"league": lg, "qbs": qbs, "receivers": recs, "defenses": defs, "zones": ZONES,
            "grid_note": UNOBSERVABLE["five_lane_grid"]}


def intersection(bp_spatial: dict, qb: str, rec: str, defense: str) -> dict:
    """QB throw-zone share * receiver observed target-zone share * defensive vulnerability.

    Receiver zones are based on *targets*, not routes.  Current-season route
    participation and route destinations are unavailable, so this function never
    labels target locations as route participation. A score of 1.0 is league
    neutral after normalising by the same product with vuln_index=1.
    """
    q = bp_spatial["qbs"].get(qb)
    r = bp_spatial["receivers"].get(rec)
    dv = bp_spatial["defenses"].get(defense, {})
    if not q or not r:
        return {"score": None, "zones": [], "reason": "no history for QB or receiver"}
    rows, num, den = [], 0.0, 0.0
    for z in ZONES:
        qs = q["zones"][z]["share_shrunk"] or 0
        rs = r["zones"].get(z) or 0
        v = (dv.get(z) or {}).get("vuln_index") or 1.0
        num += qs * rs * v
        den += qs * rs
        rows.append({"zone": z, "qb_throw_share": qs, "receiver_target_zone_share": rs,
                     "share_basis": "observed_targets_not_routes", "vuln": v,
                     "product": _r(qs * rs * v, 5)})
    rows.sort(key=lambda x: -(x["product"] or 0))
    return {"score": _r(num / den, 3) if den else None, "raw": _r(num, 5), "zones": rows[:3]}


# --------------------------------------------------------------------------- layer 4

def _team_games(p: pd.DataFrame) -> pd.DataFrame:
    pl = p[p.play_type.isin(["pass", "run"]) & p.posteam.notna()]
    att = pl[pl.is_att]
    g = pl.groupby(["game_id", "posteam"])
    a = att.groupby(["game_id", "posteam"])
    t = pd.DataFrame({"plays": g.size(), "dropbacks": g.is_db.sum(),
                      "rushes": g.rush.sum(), "wind": g.wx_wind.first(), "temp": g.wx_temp.first(),
                      "precip": g.wx_precip.first(), "indoor": g.indoor.first(), "surface": g.surface.first(),
                      "season": g.season.first()})
    t["att"] = a.size()
    t["deep"] = a.apply(lambda x: (x.air_yards >= 20).sum())
    t["checkdowns"] = a.apply(lambda x: (x.air_yards <= 3).sum())
    t["pass_yds"] = a.receiving_yards.sum()
    t = t.fillna({"att": 0, "deep": 0, "checkdowns": 0, "pass_yds": 0}).reset_index()
    t["deep_share"] = t.deep / t.att.clip(lower=1)
    t["checkdown_share"] = t.checkdowns / t.att.clip(lower=1)
    t["pass_rate"] = t.dropbacks / t.plays.clip(lower=1)
    t["ypa"] = t.pass_yds / t.att.clip(lower=1)
    return t


def _effect(t: pd.DataFrame, mask: pd.Series, base: pd.Series, metric: str, rng) -> dict:
    a, b = t.loc[mask, metric].dropna(), t.loc[base, metric].dropna()
    if len(a) < 10 or len(b) < 10:
        return {"n": int(len(a)), "ratio": None}
    ratio = a.mean() / b.mean() if b.mean() else None
    boots = []
    av, bv = a.to_numpy(), b.to_numpy()
    for _ in range(300):
        x = av[rng.integers(0, len(av), len(av))].mean()
        y = bv[rng.integers(0, len(bv), len(bv))].mean()
        boots.append(x / y if y else np.nan)
    lo, hi = np.nanpercentile(boots, [5, 95])
    return {"n": int(len(a)), "ratio": _r(ratio, 3), "ci90": [_r(lo, 3), _r(hi, 3)],
            "holds": bool(lo > 1 or hi < 1)}


def weather_layer(p26: pd.DataFrame, hist: pd.DataFrame) -> dict:
    rng = np.random.default_rng(7)
    t = pd.concat([_team_games(hist), _team_games(p26)], ignore_index=True)
    outdoor = ~t.indoor.fillna(False).astype(bool)
    calm = outdoor & (t.wind < 10) & ~t.precip.fillna(False).astype(bool) & (t.temp >= 40)
    metrics = ["deep_share", "checkdown_share", "pass_rate", "ypa"]
    conds = {"wind_10_14": outdoor & t.wind.between(10, 14.9),
             "wind_15_plus": outdoor & (t.wind >= 15), "wind_20_plus": outdoor & (t.wind >= 20),
             "precip": outdoor & t.precip.fillna(False).astype(bool),
             "temp_below_32": outdoor & (t.temp < 32), "temp_32_39": outdoor & t.temp.between(32, 39.9),
             "dome": t.indoor.fillna(False).astype(bool)}
    curves = {c: {m: _effect(t, mask, calm, m, rng) for m in metrics} for c, mask in conds.items()}
    turf = outdoor & t.surface.fillna("").str.contains("turf|fieldturf|astro|sport|matrix", case=False)
    grass = outdoor & t.surface.fillna("").str.contains("grass", case=False)
    curves["turf_vs_grass"] = {m: _effect(t, turf, grass, m, rng) for m in metrics}
    return {"baseline": "outdoor, wind < 10 mph, no precip, temp >= 40 F",
            "team_games": int(len(t)), "seasons": sorted(int(s) for s in t.season.dropna().unique()),
            "curves": curves, "roster_shock": roster_shock(p26),
            "note": "ratio = condition mean / baseline mean; holds = 90% bootstrap CI excludes 1"}


def roster_shock(p: pd.DataFrame) -> dict:
    """QB-change and WR1-absent transitions in 2026 data before as_of."""
    pl = p[p.is_db & p.passer_player_id.notna()]
    if not len(pl):
        return {}
    starter = pl.groupby(["game_id", "posteam"]).passer_player_id.agg(lambda s: s.value_counts().index[0])
    gk = p.groupby("game_id").kickoff_ts.first()
    df = starter.reset_index().rename(columns={"passer_player_id": "qb"})
    df["kick"] = df.game_id.map(gk)
    df = df.sort_values(["posteam", "kick"])
    df["changed"] = df.groupby("posteam").qb.shift() != df.qb
    df.loc[df.groupby("posteam").head(1).index, "changed"] = False
    epa = pl.groupby(["game_id", "posteam"]).epa.mean().rename("epa_db").reset_index()
    df = df.merge(epa, on=["game_id", "posteam"])
    df["team_mean"] = df.groupby("posteam").epa_db.transform("mean")
    ch = df[df.changed]
    out = {"qb_change": {"n": int(len(ch)), "epa_db_vs_team_mean": _r((ch.epa_db - ch.team_mean).mean())
                         if len(ch) else None}}
    # WR1 absent: team's top target-share player over prior games has zero targets in a game
    att = p[p.is_att & p.receiver_player_id.notna()]
    tg = att.groupby(["posteam", "game_id", "receiver_player_id"]).size().rename("t").reset_index()
    tg["kick"] = tg.game_id.map(gk)
    events = []
    for team, g in tg.groupby("posteam"):
        games = g.drop_duplicates("game_id").sort_values("kick")
        for i, (gid, kick) in enumerate(zip(games.game_id, games.kick)):
            prev = g[g.kick < kick]
            if prev.game_id.nunique() < 3:
                continue
            share = prev.groupby("receiver_player_id").t.sum() / prev.t.sum()
            wr1 = share.idxmax()
            cur = g[g.game_id == gid]
            if wr1 not in set(cur.receiver_player_id):
                second = share.drop(wr1).sort_values(ascending=False)
                if len(second):
                    w2 = second.index[0]
                    events.append(float(cur[cur.receiver_player_id == w2].t.sum() / max(cur.t.sum(), 1)
                                        - second.iloc[0]))
    out["wr1_absent"] = {"n": len(events), "wr2_share_change": _r(np.mean(events)) if events else None,
                         "note": "zero targets is used as the absence signal; a healthy 0-target game counts too"}
    out["ol_injury"] = {"n": 0, "note": UNOBSERVABLE["ol_injury_curve"]}
    return out


def player_games(p: pd.DataFrame) -> pd.DataFrame:
    """One row per (game, player, role) with box-score outcomes, from plays. Used for trailing means and grading."""
    pl = p[p.play_type.isin(["pass", "run"])]
    att = pl[pl.is_att & pl.receiver_player_id.notna()]
    rec = att.groupby(["game_id", "posteam", "receiver_player_id"]).agg(
        targets=("is_att", "size"), receptions=("complete_pass", "sum"), rec_yds=("receiving_yards", "sum"),
        name=("receiver_player_name", "first")).reset_index().rename(columns={"receiver_player_id": "gsis"})
    ru = pl[(pl.rush == 1) & pl.rusher_player_id.notna()]
    rus = ru.groupby(["game_id", "posteam", "rusher_player_id"]).agg(
        carries=("rush", "size"), rush_yds=("rushing_yards", "sum"),
        rname=("rusher_player_name", "first")).reset_index().rename(columns={"rusher_player_id": "gsis"})
    db = pl[pl.is_db & pl.passer_player_id.notna()]
    qb = db.groupby(["game_id", "posteam", "passer_player_id"]).agg(
        dropbacks=("is_db", "size"), pass_yds=("passing_yards", "sum"), sacks=("sack", "sum"),
        epa_db=("epa", "mean"), qname=("passer_player_name", "first")).reset_index().rename(
        columns={"passer_player_id": "gsis"})
    out = rec.merge(rus, on=["game_id", "posteam", "gsis"], how="outer").merge(
        qb, on=["game_id", "posteam", "gsis"], how="outer")
    out["name"] = out["name"].fillna(out["rname"]).fillna(out["qname"])
    out = out.drop(columns=["rname", "qname"])
    for c in ("targets", "receptions", "rec_yds", "carries", "rush_yds", "dropbacks", "pass_yds", "sacks"):
        out[c] = out[c].fillna(0)
    k = p.groupby("game_id").agg(kickoff_ts=("kickoff_ts", "first"), avail_ts=("avail_ts", "first"),
                                 week=("week", "first"))
    return out.merge(k, left_on="game_id", right_index=True)


def player_baselines(p: pd.DataFrame, pos: dict) -> dict:
    pg = player_games(p).sort_values("kickoff_ts")
    out = {}
    stats = ["targets", "receptions", "rec_yds", "carries", "rush_yds", "dropbacks", "pass_yds", "sacks", "epa_db"]
    for gid, g in pg.groupby("gsis"):
        last4 = g.tail(4)
        out[gid] = {"name": g.name.dropna().iloc[-1] if g.name.notna().any() else gid,
                    "team": g.posteam.iloc[-1], "pos": pos.get(gid), "games": int(len(g)),
                    "last_kickoff": str(g.kickoff_ts.iloc[-1]),
                    "mean": {c: _r(g[c].mean(), 3) for c in stats},
                    "last4": {c: _r(last4[c].mean(), 3) for c in stats}}
    return out


def charted_layer(p: pd.DataFrame, as_of: pd.Timestamp, season: int) -> dict:
    """Measured (charted) metrics from PFR advanced stats and NGS receiving, as of a time.

    pressure here is PFR's charted pressure (hurries + hits + sacks), not the sack-or-hit proxy."""
    out = {"source": "nflverse pfr_advstats (PFR charting) + NGS weekly receiving", "qb": {}, "defense": {},
           "team_rush": {}, "rusher": {}, "receiver": {}, "league": {}}
    try:
        ps = D.asof_filter(D.pfr("pass", season), as_of)
        de = D.asof_filter(D.pfr("def", season), as_of)
        ru = D.asof_filter(D.pfr("rush", season), as_of)
        rc = D.asof_filter(D.pfr("rec", season), as_of)
    except FileNotFoundError:
        return out
    db = p[p.is_db & p.passer_player_id.notna()].groupby(["game_id", "passer_player_id"]).size().rename("db")
    q = ps.merge(db, left_on=["game_id", "gsis"], right_index=True, how="inner")
    q = q[q.db > 0]
    if len(q):
        out["league"]["qb_pressured_rate"] = _r(q.times_pressured.sum() / q.db.sum())
        out["league"]["bad_throw_rate"] = _r(q.passing_bad_throws.sum() / max(q.db.sum(), 1))
        for gid, g in q.groupby("gsis"):
            out["qb"][gid] = {"dropbacks": int(g.db.sum()), "pressured_rate": _r(g.times_pressured.sum() / g.db.sum()),
                              "bad_throw_rate": _r(g.passing_bad_throws.sum() / g.db.sum()),
                              "blitzed_rate_pfr": _r(g.times_blitzed.sum() / g.db.sum())}
    opp_db = p[p.is_db].groupby(["game_id", "posteam"]).size().rename("opp_db").reset_index()
    tp = de.groupby(["game_id", "team"]).def_pressures.sum().rename("pressures").reset_index()
    tp = tp.merge(opp_db, left_on="game_id", right_on="game_id")
    tp = tp[tp.posteam != tp.team]
    if len(tp):
        out["league"]["def_pressure_rate"] = _r(tp.pressures.sum() / tp.opp_db.sum())
        for team, g in tp.groupby("team"):
            out["defense"][team] = {"dropbacks": int(g.opp_db.sum()), "pressure_rate": _r(g.pressures.sum() / g.opp_db.sum())}
    if len(ru):
        out["league"]["ybc_per_carry"] = _r(ru.rushing_yards_before_contact.sum() / max(ru.carries.sum(), 1), 3)
        out["league"]["yac_per_carry"] = _r(ru.rushing_yards_after_contact.sum() / max(ru.carries.sum(), 1), 3)
        for team, g in ru.groupby("team"):
            out["team_rush"][team] = {"carries": int(g.carries.sum()),
                                      "ybc_per_carry": _r(g.rushing_yards_before_contact.sum() / max(g.carries.sum(), 1), 3)}
        for gid, g in ru.dropna(subset=["gsis"]).groupby("gsis"):
            out["rusher"][gid] = {"carries": int(g.carries.sum()),
                                  "yac_per_carry": _r(g.rushing_yards_after_contact.sum() / max(g.carries.sum(), 1), 3)}
    tg = p[p.is_att & p.receiver_player_id.notna()].groupby(["game_id", "receiver_player_id"]).size().rename("tg")
    rr = rc.merge(tg, left_on=["game_id", "gsis"], right_index=True, how="inner")
    if len(rr):
        out["league"]["drop_rate"] = _r(rr.receiving_drop.fillna(0).sum() / rr.tg.sum())
        for gid, g in rr.groupby("gsis"):
            out["receiver"].setdefault(gid, {})["drop_rate"] = _r(g.receiving_drop.fillna(0).sum() / g.tg.sum())
            out["receiver"][gid]["targets"] = int(g.tg.sum())
    stamps = [x.avail_ts.max() for x in (ps, de, ru, rc) if len(x)]
    n = D.asof_filter(D.ngs_receiving(), as_of)
    n = n[n.season == season]
    if len(n):
        stamps.append(n.avail_ts.max())
    out["max_avail_ts"] = str(max(stamps)) if stamps else None
    if len(n):
        w = n.dropna(subset=["avg_separation"])
        out["league"]["separation"] = _r(np.average(w.avg_separation, weights=w.targets.clip(lower=1)), 3)
        for gid, g in w.groupby("player_gsis_id"):
            out["receiver"].setdefault(gid, {})["separation"] = _r(np.average(g.avg_separation,
                                                                              weights=g.targets.clip(lower=1)), 3)
            out["receiver"][gid]["ngs_targets"] = int(g.targets.sum())
    return out


# --------------------------------------------------------------------------- blueprint

def _roster_positions(as_of: pd.Timestamp) -> dict:
    import glob
    files = sorted(glob.glob(os.path.join(D.NFLV, "roster_weekly_2026_pulled_*.parquet")))
    use = None
    for f in files:
        stamp = os.path.basename(f).split("_pulled_")[1].split(".")[0]
        ts = pd.Timestamp(stamp.replace("T", " ")[:-1] if stamp.endswith("Z") else stamp, tz="UTC")
        if ts < as_of:
            use = f
    if use is None:
        # Positions are a static label; when no roster pull predates as_of we borrow the earliest
        # pull for the label only (team/status from it are never used). Documented exception.
        use = files[0] if files else None
        if use is None:
            return {}
    r = pd.read_parquet(use, columns=["gsis_id", "position"])
    return dict(zip(r.gsis_id, r.position))


def _static_positions(season: int) -> dict:
    f = os.path.join(D.NFLV, f"ros_{season}.parquet")
    if not os.path.exists(f):
        return {}
    r = pd.read_parquet(f)
    idc = "gsis_id" if "gsis_id" in r else "player_id"
    return dict(zip(r[idc], r["position"]))


def roster_status(as_of: pd.Timestamp, week: int) -> pd.DataFrame:
    """Week-``week`` roster rows (team, position, status) from the newest pull strictly before as_of."""
    import glob
    best = None
    for f in sorted(glob.glob(os.path.join(D.NFLV, "roster_weekly_2026_pulled_*.parquet"))):
        stamp = os.path.basename(f).split("_pulled_")[1].split(".")[0].rstrip("Z")
        if pd.Timestamp(stamp, tz="UTC") < as_of:
            best = f
    if best is None:
        return pd.DataFrame(columns=["gsis_id", "team", "position", "status", "full_name"])
    r = pd.read_parquet(best, columns=["gsis_id", "team", "position", "status", "full_name", "week"])
    r = r[r.week == week].copy()
    r["team"] = r["team"].replace(D.TEAM_ALIAS)
    r["pulled"] = os.path.basename(best)
    return r


@dataclass
class Blueprint:
    as_of: str
    max_data_ts: str
    layers: dict
    build_seconds: float = 0.0
    sources: dict = field(default_factory=dict)

    @classmethod
    def build(cls, as_of, *, season: int = 2026, with_weather: bool = True) -> "Blueprint":
        t0 = time.time()
        as_of = pd.Timestamp(as_of)
        as_of = as_of.tz_localize("UTC") if as_of.tzinfo is None else as_of.tz_convert("UTC")
        p = D.asof_filter(D.plays_season(season), as_of)
        p = p[p.season == season]
        hist = D.asof_filter(D.plays_hist(), as_of)
        part = D.asof_filter(D.participation(), as_of)
        ngs = D.asof_filter(D.ngs_passing(), as_of)
        ngs = ngs[ngs.season == season]
        sharp = D.asof_filter(D.sharp_coverage(), as_of)
        pos = _roster_positions(as_of) if season == 2026 else _static_positions(season)
        dbp = p[p.is_db]
        def_epa = dbp.groupby("defteam").epa.mean().sort_values()
        def_rank = {t: i + 1 for i, t in enumerate(def_epa.index)}
        layers = {
            "defense": defense_layer(p, part, hist, sharp),
            "qb": qb_layer(p, ngs, pos, def_rank),
            "team_drive": team_drive_layer(p, def_rank),
            "spatial": spatial_layer(p, pos),
            "weather": weather_layer(p, hist) if with_weather else {},
            "def_rank_epa_db": def_rank,
            "players": player_baselines(p, pos),
            "charted": charted_layer(p, as_of, season),
            "unobservable": UNOBSERVABLE,
        }
        stamps = [x.avail_ts.max() for x in (p, hist, part, ngs, sharp) if len(x)]
        if layers["charted"].get("max_avail_ts"):
            stamps.append(pd.Timestamp(layers["charted"]["max_avail_ts"]))
        mx = max(stamps) if stamps else as_of - pd.Timedelta(days=9999)
        assert mx < as_of, "point-in-time violation"
        src = {"season": season, "plays_season": int(len(p)), "games_season": int(p.game_id.nunique()),
               "weeks": sorted(int(w) for w in p.week.unique()), "plays_hist": int(len(hist)),
               "participation_prior": int(len(part)), "ngs_rows": int(len(ngs)), "sharp_snapshot": bool(len(sharp))}
        return cls(as_of=as_of.isoformat(), max_data_ts=mx.isoformat(), layers=layers,
                   build_seconds=round(time.time() - t0, 2), sources=src)

    # ---- recall -------------------------------------------------------------
    def recall(self, layer: str, key=None):
        if layer == "defense":
            return self.layers["defense"]["teams"].get(key) if key else self.layers["defense"]
        if layer == "qb":
            return self.layers["qb"]["qbs"].get(key) if key else self.layers["qb"]
        if layer == "team":
            return self.layers["team_drive"].get(key)
        if layer == "spatial":
            if isinstance(key, tuple):
                return intersection(self.layers["spatial"], *key)
            return self.layers["spatial"]
        if layer == "weather":
            return self.layers["weather"]
        raise KeyError(layer)

    def team_qb(self, team: str, name: str | None = None) -> str | None:
        """QB id for a team: by name if given (schedule's listed starter), else most dropbacks."""
        qbs = [q for q in self.layers["qb"]["qbs"].values() if q["team"] == team]
        if name:
            last = name.split()[-1].lower().strip(".")
            hit = [q for q in qbs if last in str(q["name"]).lower()]
            if hit:
                return max(hit, key=lambda q: q["dropbacks"])["gsis"]
            return None
        return max(qbs, key=lambda q: q["dropbacks"])["gsis"] if qbs else None

    def check_before(self, kickoff) -> None:
        k = pd.Timestamp(kickoff)
        k = k.tz_localize("UTC") if k.tzinfo is None else k
        if not pd.Timestamp(self.max_data_ts) < k:
            raise ValueError(f"data_ts {self.max_data_ts} is not before kickoff {k.isoformat()}")
        if not pd.Timestamp(self.as_of) <= k:
            raise ValueError(f"blueprint as_of {self.as_of} is after kickoff {k.isoformat()}")

    def to_json(self) -> dict:
        return {"schema": SCHEMA, "as_of": self.as_of, "max_data_ts": self.max_data_ts,
                "build_seconds": self.build_seconds, "sources": self.sources, "layers": self.layers}

    def save(self, path: str) -> str:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(self.to_json(), fh, default=str)
        return path

    @classmethod
    def load(cls, path: str) -> "Blueprint":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            j = json.load(fh)
        return cls(as_of=j["as_of"], max_data_ts=j["max_data_ts"], layers=j["layers"],
                   build_seconds=j.get("build_seconds", 0), sources=j.get("sources", {}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    bp = Blueprint.build(a.as_of)
    path = bp.save(os.path.join(a.out, "blueprint.json.gz"))
    print(json.dumps({"saved": path, "as_of": bp.as_of, "max_data_ts": bp.max_data_ts,
                      "build_seconds": bp.build_seconds, "sources": bp.sources}, indent=1))


if __name__ == "__main__":
    main()
