"""Role-change context: who is missing, who is throwing, and who the other quarterback is.

Everything here is knowable about 90 minutes before kickoff (after inactives / the announced starter):
  * teammate absences   a "regular" (>= 50% offensive snaps over his team's last 3 games, or a 15%+ target or 25%+
                        carry share over the last 7) who has no snap this week. Backtest: snap counts (= inactive or
                        out). Live: injury report Out / Doubtful (+ manual --out), until inactives post.
  * vacated shares      target / carry / air-yard share those absentees held over the last 7 games, in total and at
                        the player's own position (WR out -> WRs inherit most, league redistribution is ~1/3 named)
  * defense absences    opponent regulars (>= 50% defensive snaps, last 3 games) missing this week, by unit:
                        DL (DE/DT/NT/DL), LB, secondary (CB/S/FS/SS/DB). Count and snap-share weighted.
  * QB change           this week's starter is not the passer who threw most over the team's last 3 games
  * QB quality          EPA per dropback of this week's starter on his own earlier dropbacks this season, shrunk to
                        league with 150 pseudo-dropbacks; the same for the OPPONENT's starter (a bad opposing QB =
                        short drives = more plays and short fields for this offense)
  * QB vs blitz         opponent starter's EPA/dropback when blitzed minus when not (FTN, shrunk), times this
                        player's own defense blitz rate vs league: "their QB collapses vs the blitz and we blitz"
  * drive sustain       opponent offense 3-and-out rate on its last 7 games' drives (pbp fixed_drive)
Backtest starters are the passer with the most dropbacks in the game (the announced starter in almost every game; a
mid-game benching shows up as a mild optimism, stated in the write-up).
"""
from __future__ import annotations

import glob
import os
from functools import lru_cache

import numpy as np
import pandas as pd

from . import data

DL = {"DE", "DT", "NT", "DL"}
LB = {"LB", "ILB", "OLB", "MLB"}
DB = {"CB", "S", "FS", "SS", "DB"}
K_QB = 150.0
K_BLITZ = 60.0


@lru_cache(maxsize=4)
def _snaps_all(season):
    f = data.pbp_log.side_file("snaps", season)
    s = pd.read_parquet(f, columns=["game_type", "week", "pfr_player_id", "player", "position", "team",
                                    "offense_snaps", "offense_pct", "defense_snaps", "defense_pct"])
    return s[s.game_type.eq("REG")].copy()


def _unit(pos):
    return "DL" if pos in DL else "LB" if pos in LB else "DB" if pos in DB else None


@lru_cache(maxsize=4)
def injuries(season: int) -> pd.DataFrame:
    files = sorted(glob.glob(os.path.join(data.NV, f"injuries/injuries_{season}_pulled_*.parquet")))
    f = files[-1] if files else os.path.join(data.NV, f"injuries_{season}.parquet")
    if not os.path.exists(f):
        return pd.DataFrame(columns=["team", "week", "gsis_id", "full_name", "position", "report_status"])
    i = pd.read_parquet(f)
    return i[i.game_type.eq("REG")] if "game_type" in i else i


def _regulars(s, team, weeks, side):
    pct = f"{side}_pct"
    x = s[(s.team == team) & s.week.isin(weeks)]
    m = x.groupby("pfr_player_id").agg(pct=(pct, lambda v: v.sum() / max(len(weeks), 1)), pos=("position", "last"),
                                       name=("player", "last"))
    return m[m.pct >= 0.5]


def defense_absences(season, defteam, week, live_out: set | None = None) -> dict:
    s = _snaps_all(season)
    weeks = data.last_n_weeks(season, defteam, week, 3)
    reg = _regulars(s, defteam, weeks, "defense")
    if live_out is None:
        here = set(s[(s.team == defteam) & (s.week == week) & (s.defense_snaps > 0)].pfr_player_id)
        gone = reg[~reg.index.isin(here)]
    else:
        gone = reg[reg['name'].isin(live_out) | reg.index.isin(live_out)]
    out = {"def_out_n": int(len(gone)), "def_out_names": "; ".join(f"{r['name']} ({r['pos']})" for _, r in gone.iterrows())}
    for u in ("DL", "LB", "DB"):
        g = gone.loc[np.array([_unit(p) == u for p in gone.pos], dtype=bool)]
        out[f"def_out_{u}"] = int(len(g))
        out[f"def_out_{u}_pct"] = float(g.pct.sum())
    return out


def _dropbacks(season):
    p = data.pbp(season)
    d = p[((p.pass_attempt == 1) | (p.sack == 1) | (p.qb_scramble == 1)) & p.passer_player_id.notna()
          & (p.two_point_attempt == 0)].copy()
    d["epa"] = d.epa.fillna(0)
    f = data.ftn(season)[["game_id", "play_id", "n_blitzers"]]
    return d.merge(f, on=["game_id", "play_id"], how="left")


_DB: dict = {}


def dropbacks(season):
    if season not in _DB:
        _DB[season] = _dropbacks(season)
    return _DB[season]


def starter(season, team, week, live_qb=None):
    if live_qb:
        return live_qb
    d = dropbacks(season)
    x = d[(d.posteam == team) & (d.week == week)]
    if x.empty:
        return None
    return x.passer_player_id.value_counts().index[0]


def recent_starter(season, team, week):
    d = dropbacks(season)
    weeks = data.last_n_weeks(season, team, week, 3)
    x = d[(d.posteam == team) & d.week.isin(weeks)]
    return None if x.empty else x.passer_player_id.value_counts().index[0]


def qb_quality(season, qb, week) -> dict:
    d = dropbacks(season)
    d = d[d.week < week]
    lg = float(d.epa.mean()) if len(d) else 0.0
    me = d[d.passer_player_id == qb]
    n = len(me)
    epa = (me.epa.sum() + K_QB * lg) / (n + K_QB)
    bl = d.n_blitzers.fillna(0) > 0
    lg_gap = float(d[bl].epa.mean() - d[~bl].epa.mean()) if bl.any() else 0.0
    mb = me.n_blitzers.fillna(0) > 0
    nb, nn = int(mb.sum()), int((~mb).sum())
    eb = (me[mb].epa.sum() + K_BLITZ * float(d[bl].epa.mean())) / (nb + K_BLITZ)
    en = (me[~mb].epa.sum() + K_BLITZ * float(d[~bl].epa.mean())) / (nn + K_BLITZ)
    return {"epa_db": float(epa), "epa_db_rel": float(epa - lg), "dropbacks": n,
            "blitz_gap": float((eb - en) - lg_gap), "name": me.passer_player_name.iloc[-1] if n else None}


@lru_cache(maxsize=4)
def drives(season) -> pd.DataFrame:
    """Per offense drive: plays and first downs, from pbp (series of plays sharing game_id + posteam + drive)."""
    cols = ["game_id", "week", "posteam", "fixed_drive", "play_type", "first_down", "qb_kneel"]
    d = data.pbp_log.load_season(season, columns=cols)
    d = d[d.posteam.notna() & d.play_type.isin(["pass", "run"])]
    g = d.groupby(["game_id", "week", "posteam", "fixed_drive"]).agg(plays=("play_type", "size"),
                                                                  fd=("first_down", "sum")).reset_index()
    return g


def sustain(season, team, week, n_games=7) -> dict:
    g = drives(season)
    weeks = data.last_n_weeks(season, team, week, n_games)
    x = g[(g.posteam == team) & g.week.isin(weeks)]
    lg = g[g.week < week]
    tao = lambda z: float(((z.fd == 0) & (z.plays <= 3)).mean()) if len(z) else np.nan
    return {"three_out": tao(x), "three_out_rel": tao(x) - tao(lg), "plays_per_drive": float(x.plays.mean()) if len(x) else np.nan}


def team_context(season, team, opp, week, live=False, live_qb=None, live_opp_qb=None, live_out=None,
                 live_opp_out=None) -> dict:
    """Context for one offense in one game (shared by all its skill players)."""
    me_qb = starter(season, team, week, live_qb) if not live else (live_qb or recent_starter(season, team, week))
    opp_qb = starter(season, opp, week, live_opp_qb) if not live else (live_opp_qb or recent_starter(season, opp, week))
    prev = recent_starter(season, team, week)
    q = qb_quality(season, me_qb, week) if me_qb else {}
    oq = qb_quality(season, opp_qb, week) if opp_qb else {}
    # this team's defense blitz rate (it faces the opponent QB)
    d = dropbacks(season)
    d = d[d.week < week]
    br = float((d[d.defteam == team].n_blitzers.fillna(0) > 0).mean()) if (d.defteam == team).any() else np.nan
    lgb = float((d.n_blitzers.fillna(0) > 0).mean()) if len(d) else np.nan
    su = sustain(season, opp, week)
    out = {"qb_change": int(bool(me_qb and prev and me_qb != prev)), "qb_epa_rel": q.get("epa_db_rel", 0.0),
           "qb_dropbacks_prior": q.get("dropbacks", 0), "qb_name": q.get("name"),
           "opp_qb_epa_rel": oq.get("epa_db_rel", 0.0), "opp_qb_name": oq.get("name"),
           "opp_qb_blitz_gap": oq.get("blitz_gap", 0.0),
           "own_blitz_rel": br / lgb if lgb else 1.0,
           "opp_blitz_collapse": -oq.get("blitz_gap", 0.0) * (br / lgb if lgb else 1.0),
           "opp_three_out_rel": su["three_out_rel"]}
    out.update(defense_absences(season, opp, week, live_opp_out))
    return out


def team_shares(season, team, week, hist: pd.DataFrame) -> pd.DataFrame:
    """Every player's last-7-game target / carry / air share for this team, plus a `regular` flag."""
    weeks3 = data.last_n_weeks(season, team, week, 3)
    weeks7 = data.last_n_weeks(season, team, week, 7)
    h = hist[(hist.team == team) & hist.week.isin(weeks7)]
    tot = h.groupby("week")[["team_targets", "team_carries", "team_air"]].first().sum()
    sh = h.groupby("player_id").agg(t=("targets", "sum"), c=("carries", "sum"), a=("air", "sum"), pos=("pos", "last"))
    sh["tgt_share"] = sh.t / max(tot.team_targets, 1)
    sh["car_share"] = sh.c / max(tot.team_carries, 1)
    sh["air_share"] = sh.a / max(tot.team_air, 1)
    snap3 = h[h.week.isin(weeks3)].groupby("player_id").offense_pct.sum() / max(len(weeks3), 1)
    sh["snap3"] = snap3.reindex(sh.index).fillna(0)
    sh["regular"] = (sh.snap3 >= 0.5) | (sh.tgt_share >= 0.15) | (sh.car_share >= 0.25)
    return sh


def vacated(sh: pd.DataFrame, present: set, pos: str, pid: str) -> dict:
    """Shares left by absent regulars, and this player's expected slice of the same-position share
    (vacated x his share / share of the same-position players still here)."""
    reg = sh[sh.regular]
    gone = reg[~reg.index.isin(present) & (reg.index != pid)]
    same = gone[gone.pos == pos]
    here = sh[sh.index.isin(present) & (sh.pos == pos)]
    mine = sh.loc[pid] if pid in sh.index else None
    t_i = float(mine.tgt_share) if mine is not None else 0.0
    c_i = float(mine.car_share) if mine is not None else 0.0
    inh_t = float(same.tgt_share.sum()) * t_i / max(float(here.tgt_share.sum()), 0.05)
    inh_c = float(same.car_share.sum()) * c_i / max(float(here.car_share.sum()), 0.05)
    return {"inherit_tgt": inh_t, "inherit_car": inh_c, "vac_tgt": float(gone.tgt_share.sum()), "vac_car": float(gone.car_share.sum()),
            "vac_air": float(gone.air_share.sum()), "vac_tgt_same": float(same.tgt_share.sum()),
            "vac_car_same": float(same.car_share.sum()), "teammates_out": int(len(gone)),
            "teammates_out_ids": ";".join(gone.index)}
