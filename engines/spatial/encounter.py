"""Task 4: individual defender profiles and an EXPLICITLY INFERRED encounter distribution (Equation D).

What exists publicly and what does not:
  * VERIFIED coverage assignments (who covered whom on each snap): not published in any free source (PFF/NGS
    licensed). The verified share is therefore 0 everywhere and stays 0; nothing is upgraded to "verified".
  * The only per-target defender signal in nflverse pbp is the credited pass defender (pass_defense_1/2, interception
    player). A credit means the defender reached the ball; it is NOT an assignment, and an un-credited target (most
    completions) has no defender at all. Tacklers are deliberately NOT used (brief: tackle != responsibility).

Equation D (as implemented):
    P(unknown | pos, zone)              = 1 - c(pos, zone)            c = league share of such targets with a credit
    P(defender j | pos, zone, defense)  = c(pos, zone) * q_j          q = defense's credit distribution for that
                                                                          (pos, depth-band) cell, shrunk toward the
                                                                          defense's position-group snap mix
    sum_j P(j) + P(unknown) = 1 exactly (tested).
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from .charting import ledger, positions
from .data import REPO, ROSTER_2026
from .zones import NZ, ZONES

DEF_GROUP = {"CB": "CB", "DB": "CB", "S": "S", "FS": "S", "SS": "S", "LB": "LB", "ILB": "LB", "OLB": "LB", "MLB": "LB"}
SNAPS = {2025: "data/historical/nflverse/snaps_2025.parquet",
         2026: "data/historical/nflverse/snaps_2026_w1_12_pulled_20261201T1507Z.parquet"}


def def_groups() -> dict:
    """gsis -> CB/S/LB using the latest 2026 roster depth_chart_position (nflverse `position` is just "DB")."""
    pos = {k: DEF_GROUP.get(v) for k, v in positions().items()}
    try:
        r = pd.read_parquet(os.path.join(REPO, ROSTER_2026)).sort_values("week")
        r = r.drop_duplicates("gsis_id", keep="last")
        pos.update({k: DEF_GROUP.get(v, pos.get(k)) for k, v in zip(r.gsis_id, r.depth_chart_position)})
    except Exception:
        pass
    return {k: v for k, v in pos.items() if v}


def _depth_band(z):
    return "UNK" if z == NZ - 1 else ("short" if z < 6 else "deep")   # behind/0-9 vs 10+


def defender_snaps(cutoff, seasons=(2025, 2026)):
    fr = []
    for s in seasons:
        x = pd.read_parquet(os.path.join(REPO, SNAPS[s]))
        fr.append(x[["game_id", "season", "week", "player", "pfr_player_id", "position", "team", "defense_snaps", "defense_pct"]])
    s = pd.concat(fr, ignore_index=True)
    g = pd.read_csv(os.path.join(REPO, "data/historical/nflverse/games.csv"))[["game_id", "gameday"]]
    s = s.merge(g, on="game_id", how="left")
    s = s[s.gameday < cutoff]
    s["grp"] = s.position.map(DEF_GROUP)
    return s[s.grp.notna()]


def defender_profiles(cutoff: str, season: int) -> pd.DataFrame:
    """Per defender: snaps, PBUs, INTs, credits by targeted position and depth; last-6 and season windows."""
    L = ledger(cutoff=cutoff)
    T = L[(L.outcome == "target") & (L.season >= season - 1)]
    pos = positions()
    cred = []
    for c in ("pass_defense_1_player_id", "pass_defense_2_player_id", "interception_player_id"):
        x = T[T[c].notna()][["game_id", "game_date", "season", "defteam", "rec_pos", "zone", "route_family", "man_zone", c]]
        x = x.rename(columns={c: "def_id"})
        x["kind"] = "int" if c.startswith("interception") else "pbu"
        cred.append(x)
    C = pd.concat(cred, ignore_index=True).drop_duplicates(["game_id", "def_id", "zone", "rec_pos", "kind"])
    C["depth"] = C.zone.map(_depth_band)
    C["grp"] = C.def_id.map(def_groups()).fillna("OTHER")
    rows = []
    for (d, team), x in C.groupby(["def_id", "defteam"]):
        r = {"def_id": d, "team": team, "grp": x.grp.iat[0], "credits": len(x), "pbu": int((x.kind == "pbu").sum()),
             "int": int((x.kind == "int").sum()), "season_credits": int((x.season == season).sum())}
        for p in ("WR", "TE", "RB"):
            r[f"credits_vs_{p}"] = int((x.rec_pos == p).sum())
        for b in ("short", "deep"):
            r[f"credits_{b}"] = int((x.depth == b).sum())
        rf = x[x.route_family.isin(["unknown", "n/a"]) == False]
        r["credits_by_route_2025"] = rf.route_family.value_counts().to_dict() if len(rf) else {}
        r["credits_vs_man_2025"] = int((x.man_zone == "man").sum())
        r["credits_vs_zone_2025"] = int((x.man_zone == "zone").sum())
        rows.append(r)
    P = pd.DataFrame(rows)
    names = {}
    for c, n in (("pass_defense_1_player_id", None),):
        pass
    try:
        ros = pd.read_parquet(os.path.join(REPO, ROSTER_2026))
        names = dict(zip(ros.gsis_id, ros.full_name))
    except Exception:
        pass
    P.insert(1, "name", P.def_id.map(names))
    P["targets_allowed"] = np.nan          # BLOCKED: requires coverage assignment
    P["coverage_snaps"] = np.nan           # BLOCKED: requires coverage assignment
    P["alignment_slot_boundary"] = "unavailable"
    return P


def credit_rate(cutoff: str, season: int) -> pd.DataFrame:
    """League c(pos, zone): share of targets with any credited defender (prior + current season)."""
    L = ledger(cutoff=cutoff)
    T = L[(L.outcome == "target") & (L.season >= season - 1) & L.rec_pos.isin(["WR", "TE", "RB"])]
    has = T.pass_defense_1_player_id.notna() | T.interception_player_id.notna()
    return T.assign(has=has).groupby(["rec_pos", "zone"]).has.mean().rename("c").reset_index()


def encounter_table(cutoff: str, season: int, defense: str, active_def_ids: list | None = None, k: float = 8.0) -> pd.DataFrame:
    """Rows: (rec_pos, zone, defender|UNKNOWN, prob, basis). Sums to 1 per (rec_pos, zone)."""
    L = ledger(cutoff=cutoff)
    T = L[(L.outcome == "target") & (L.season >= season - 1) & (L.defteam == defense) & L.rec_pos.isin(["WR", "TE", "RB"])]
    pos = positions()
    cr = credit_rate(cutoff, season).set_index(["rec_pos", "zone"]).c
    cred = []
    for c in ("pass_defense_1_player_id", "interception_player_id"):
        x = T[T[c].notna()][["rec_pos", "zone", "season", c]].rename(columns={c: "def_id"})
        cred.append(x)
    C = pd.concat(cred, ignore_index=True)
    C["w"] = np.where(C.season == season, 1.0, 0.5)
    C["depth"] = C.zone.map(_depth_band)
    snaps = defender_snaps(cutoff)
    sn = snaps[(snaps.team == defense) & (snaps.season == season)]
    mp = {}
    try:
        ros = pd.read_parquet(os.path.join(REPO, ROSTER_2026))
        mp = dict(zip(ros.pfr_id, ros.gsis_id)) if "pfr_id" in ros else {}
        names = dict(zip(ros.gsis_id, ros.full_name))
    except Exception:
        names = {}
    sn = sn.assign(def_id=sn.pfr_player_id.map(mp)).dropna(subset=["def_id"])
    dg = def_groups()
    sn = sn.assign(grp=sn.def_id.map(dg).fillna(sn.grp))
    recent = sn.sort_values("gameday").groupby("def_id").tail(6)
    mix = recent.groupby(["def_id", "grp"]).defense_pct.mean().reset_index()
    if active_def_ids is not None:
        mix = mix[mix.def_id.isin(active_def_ids)]
        C = C[C.def_id.isin(active_def_ids)]
    # prior over defenders for a receiver position/depth: snap share x league position-group credit propensity
    LT = L[(L.outcome == "target") & (L.season >= season - 1) & L.pass_defense_1_player_id.notna()]
    lg = LT.assign(grp=LT.pass_defense_1_player_id.map(def_groups()), depth=LT.zone.map(_depth_band)) \
        .groupby(["rec_pos", "depth"]).grp.value_counts(normalize=True)
    out = []
    for rp in ("WR", "TE", "RB"):
        for z in range(NZ):
            dep = _depth_band(z)
            prior = mix.copy()
            prior["g"] = [lg.get((rp, dep, g), 0.0) for g in prior.grp]
            prior["p"] = prior.defense_pct * prior.g
            if prior.p.sum() <= 0:
                prior["p"] = prior.defense_pct
            prior["p"] /= prior.p.sum()
            obs = C[(C.rec_pos == rp) & (C.depth == dep)].groupby("def_id").w.sum()
            n = obs.sum()
            post = {d: (obs.get(d, 0.0) + k * p) / (n + k) for d, p in zip(prior.def_id, prior.p)}
            s = sum(post.values())
            c = float(cr.get((rp, z), 0.15))
            for d, v in post.items():
                out.append({"rec_pos": rp, "zone": ZONES[z], "defender_id": d, "defender": names.get(d, d),
                            "prob": c * v / s, "basis": "inferred_from_pass_defense_credits_and_snap_mix"})
            out.append({"rec_pos": rp, "zone": ZONES[z], "defender_id": "UNKNOWN", "defender": "unknown / no credited defender",
                        "prob": 1 - c, "basis": "unknown"})
    E = pd.DataFrame(out)
    E["verified_share"] = 0.0
    return E
