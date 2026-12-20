"""Defensive matchup intelligence (P1), point-in-time, from nflverse play-by-play + FTN charting.

What is measured vs what is not:
- Sacks and QB hits are event counts (and rates per dropback). They are NOT pressure rate.
- Blitz rate = share of FTN-charted dropbacks with 5+ pass rushers (FTN charts rushers directly).
- Field location = pass lane (left/middle/right) x air-yards depth from play-by-play. No coverage
  assignment, route or alignment is inferred.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from analytics import pit_data

MIN_ZONE_ATT = 15


def prepare(plays: pd.DataFrame, pctx: dict) -> dict:
    p = plays[plays.defteam.notna()].copy()
    pos = pctx["player_games"].drop_duplicates("player_id").set_index("player_id")["position"]
    p["rec_pos"] = p.receiver_player_id.map(pos)
    p["rush_pos"] = p.rusher_player_id.map(pos)
    roster = pctx["roster"]
    snaps = pctx["snaps"]
    g = pit_data.games()
    return {"plays": p, "roster": roster, "snaps": snaps, "games": g}


def _window_games(p: pd.DataFrame, team: str, as_of, side: str, n=None) -> pd.DataFrame:
    col = "defteam" if side == "def" else "posteam"
    mine = p[(p[col] == team) & (p.avail_ts <= pd.Timestamp(as_of))]
    season = mine.season.max()
    mine = mine[mine.season == season]
    if n:
        keep = mine.drop_duplicates("game_id").sort_values("kickoff_ts").game_id.tail(n)
        mine = mine[mine.game_id.isin(keep)]
    return mine


def _allowances(d: pd.DataFrame) -> dict:
    if d.empty:
        return {"games": 0}
    ng = d.game_id.nunique()
    db = d[d.is_db]
    att = d[d.is_att]
    ru = d[((d["rush"].fillna(0) == 1) | (d.qb_scramble.fillna(0) == 1)) & (d.qb_kneel.fillna(0) == 0)]
    tg = d[(d["pass"].fillna(0) == 1) & d.receiver_player_id.notna()]
    out = {"games": int(ng), "game_ids": sorted(d.game_id.unique().tolist()),
           "pass_att_pg": round(len(att) / ng, 2),
           "pass_yds_pg": round(float(att.passing_yards.fillna(0).sum()) / ng, 1),
           "yds_per_att": round(float(att.passing_yards.fillna(0).sum()) / max(1, len(att)), 2),
           "epa_per_dropback": round(float(db.epa.mean()), 3) if len(db) else None,
           "rush_att_pg": round(len(ru) / ng, 2),
           "rush_yds_pg": round(float(ru.rushing_yards.fillna(ru.yards_gained).fillna(0).sum()) / ng, 1),
           "yds_per_carry": round(float(ru.rushing_yards.fillna(ru.yards_gained).fillna(0).sum()) / max(1, len(ru)), 2),
           "sacks_pg": round(float(d.sack.fillna(0).sum()) / ng, 2),
           "qb_hits_pg": round(float(d.qb_hit.fillna(0).sum()) / ng, 2),
           "sack_rate_per_dropback": round(float(db.sack.fillna(0).mean()), 3) if len(db) else None,
           "qb_hit_rate_per_dropback": round(float(db.qb_hit.fillna(0).mean()), 3) if len(db) else None,
           "sack_qb_hit_kind": "event counts from play-by-play; NOT a measured pressure rate"}
    ch = db[db.charted]
    out["blitz"] = {"charted_dropbacks": int(len(ch)), "dropbacks": int(len(db)),
                    "blitz_rate_5plus": round(float((ch.n_pass_rushers >= 5).mean()), 3) if len(ch) else None,
                    "avg_pass_rushers": round(float(ch.n_pass_rushers.mean()), 2) if len(ch) else None,
                    "source": "FTN charting (n_pass_rushers), directly charted"}
    pos = {}
    for P in ("WR", "TE", "RB"):
        t = tg[tg.rec_pos == P]
        pos[P] = {"targets_pg": round(len(t) / ng, 2), "receptions_pg": round(float(t.complete_pass.fillna(0).sum()) / ng, 2),
                  "rec_yds_pg": round(float(t.receiving_yards.fillna(0).sum()) / ng, 1),
                  "target_share_allowed": round(len(t) / max(1, len(tg)), 3)}
    r = ru[ru.rush_pos == "RB"]
    pos["RB"]["rush_yds_pg"] = round(float(r.rushing_yards.fillna(r.yards_gained).fillna(0).sum()) / ng, 1)
    pos["RB"]["combined_yds_pg"] = round(pos["RB"]["rush_yds_pg"] + pos["RB"]["rec_yds_pg"], 1)
    pos["unknown_position_targets"] = int(tg.rec_pos.isna().sum())
    out["positional"] = pos
    return out


def _zones(d: pd.DataFrame) -> pd.DataFrame:
    a = d[d.is_att & d.zone.notna()]
    z = a.groupby("zone").agg(att=("epa", "size"), epa=("epa", "mean"),
                              yds=("passing_yards", lambda s: s.fillna(0).mean()),
                              cmp=("complete_pass", "mean"))
    z["share"] = z.att / max(1, z.att.sum())
    return z


def destinations(team_def: pd.DataFrame, league: pd.DataFrame) -> dict:
    z, lz = _zones(team_def), _zones(league)
    out, flags = [], []
    for zone in lz.index:
        row = {"zone": zone, "league_share": round(float(lz.loc[zone, "share"]), 3),
               "league_epa_per_att": round(float(lz.loc[zone, "epa"]), 3)}
        if zone in z.index:
            r = z.loc[zone]
            row.update({"att": int(r.att), "share": round(float(r.share), 3), "epa_per_att": round(float(r.epa), 3),
                        "yds_per_att": round(float(r.yds), 2), "comp_pct": round(float(r.cmp), 3)})
            if r.att >= MIN_ZONE_ATT and r.epa - lz.loc[zone, "epa"] >= 0.15:
                flags.append({"zone": zone, "att": int(r.att), "epa_over_league": round(float(r.epa - lz.loc[zone, "epa"]), 3)})
        else:
            row.update({"att": 0})
        out.append(row)
    return {"zones": out, "vulnerable_zones": sorted(flags, key=lambda f: -f["epa_over_league"]),
            "zone_definition": "lane (L/M/R from pass_location) x depth (BLOS <0, SHORT 0-9, INT 10-19, DEEP 20+ air yards)",
            "flag_rule": f">= {MIN_ZONE_ATT} attempts and EPA/att allowed >= league + 0.15. Descriptive; not validated."}


def coach_changes(team: str, g: pd.DataFrame, season: int, as_of) -> dict:
    s = g[(g.season == season) & (g.kickoff_ts <= pd.Timestamp(as_of)) & ((g.home_team == team) | (g.away_team == team))]
    coaches = [(r.home_coach if r.home_team == team else r.away_coach, r.game_id) for r in s.sort_values("kickoff_ts").itertuples()]
    changes = [{"game_id": gid, "from": coaches[i - 1][0], "to": c} for i, (c, gid) in enumerate(coaches) if i and c != coaches[i - 1][0]]
    return {"head_coach_latest": coaches[-1][0] if coaches else None, "head_coach_changes": changes,
            "coordinators": "not in a structured source (MISSING)"}


def key_defenders_out(team: str, ctx: dict, season: int) -> list[dict]:
    sn, ro = ctx["snaps"], ctx["roster"]
    d = sn[(sn.team == team) & (sn.season == season) & (sn.defense_snaps > 0)]
    if d.empty:
        return []
    share = d.groupby(["pfr_player_id", "player", "position"]).defense_pct.mean().reset_index()
    share = share[share.defense_pct >= 0.5]
    wk = ro[(ro.team == team) & (ro.season == season)]
    if wk.empty:
        return []
    latest = wk[wk.week == wk.week.max()].set_index("pfr_id")["status"]
    out = []
    for r in share.itertuples():
        st = latest.get(r.pfr_player_id)
        if st in {"RES", "INA", "CUT", "TRD", "RET"}:
            out.append({"player": r.player, "position": r.position, "season_def_snap_pct": round(float(r.defense_pct), 3),
                        "roster_status": st})
    return out


def defense_block(team: str, as_of, ctx: dict) -> dict:
    p = ctx["plays"]
    season = int(p[p.avail_ts <= pd.Timestamp(as_of)].season.max())
    league = p[(p.avail_ts <= pd.Timestamp(as_of)) & (p.season == season)]
    season_d = _window_games(p, team, as_of, "def")
    lg = _allowances(league)
    n_def = league.groupby("defteam").game_id.nunique().sum()
    return {"windows": {"last5": _allowances(_window_games(p, team, as_of, "def", 5)),
                        "last10": _allowances(_window_games(p, team, as_of, "def", 10)),
                        "season": _allowances(season_d)},
            "league_per_team_game": {"sacks_pg": round(float(league.sack.fillna(0).sum()) / max(1, n_def), 2),
                                     "blitz_rate_5plus": lg["blitz"]["blitz_rate_5plus"]},
            "throw_destinations_allowed": destinations(season_d, league),
            "coaching": coach_changes(team, ctx["games"], season, as_of),
            "key_defenders_unavailable": key_defenders_out(team, ctx, season)}


def usage_vs_comparable(off: str, opp: str, as_of, ctx: dict) -> dict:
    """Offense's RB/TE target share vs defenses in the same tercile (target share allowed to RB/TE) as ``opp``."""
    p = ctx["plays"]
    as_of = pd.Timestamp(as_of)
    season = int(p[p.avail_ts <= as_of].season.max())
    s = p[(p.avail_ts <= as_of) & (p.season == season) & (p["pass"].fillna(0) == 1) & p.receiver_player_id.notna()]
    out = {"method": "defenses split into terciles by season share of targets allowed to each position; "
                     "offense's share in games vs the opponent's tercile compared with all its games",
           "validated": False}
    for P in ("RB", "TE"):
        allowed = s.groupby("defteam").rec_pos.apply(lambda x: (x == P).mean())
        if opp not in allowed.index or len(allowed) < 6:
            out[P] = {"status": "insufficient"}
            continue
        terc = pd.qcut(allowed.rank(method="first"), 3, labels=["low", "mid", "high"])
        same = terc[terc == terc[opp]].index.difference([opp])
        mine = s[s.posteam == off]
        vs = mine[mine.defteam.isin(same)]
        out[P] = {"opponent_share_allowed": round(float(allowed[opp]), 3), "opponent_tercile": str(terc[opp]),
                  "offense_share_all_games": round(float((mine.rec_pos == P).mean()), 3) if len(mine) else None,
                  "offense_share_vs_same_tercile": round(float((vs.rec_pos == P).mean()), 3) if len(vs) else None,
                  "games_vs_same_tercile": int(vs.game_id.nunique()),
                  "comparable_defenses": sorted(same.tolist())}
    return out
