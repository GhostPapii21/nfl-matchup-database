"""Point-in-time player-type, QB, defense and offense-structure features for every FanDuel main line (2024-26).

python research/player_type_splits_2026-12-07/features.py --data /tmp/bt --out /tmp/bt/out

Reads /tmp/bt/out/rows.parquet (built by research/breakout_triggers_2026-12-07/build.py) and adds, for each row, features
computed ONLY from games that kicked off before the row's game (rolling last 8 games, any season):

Player type (Rico: "are we treating every RB/WR/TE the same?")
  role       WR: ALPHA (24%+ target share and 7+ targets/g), DEEP (aDOT 12.5+), SHORT (aDOT <= 7.5), MID
             TE: TE1 (15%+ target share), TE2
             RB: LEAD (55%+ carry share), COMMITTEE (30-55%), BACKUP (<30%); RB_PASS flag = 10%+ target share
  catch_rate receptions / targets, drop_rate (FTN charting drops / catchable targets), cv = sd / mean of the stat
QB ("can the QB throw the ball in this game")
  qb_epa     starting QB's EPA per dropback, last 8 games he played; qb_catchable = FTN catchable-ball rate; qb_sack
Opponent defense
  d_epa_pass EPA/dropback allowed, d_expl_pass 20+ yd completions per dropback, d_sack sacks per dropback,
  d_epa_rush EPA/carry allowed, d_expl_rush 10+ yd runs per carry, d_man man-coverage rate (2024-25 only: NGS
  participation data does not exist for 2026), plus d_rec_idx / d_rush_idx from build.py (yards allowed to the position)
Offense structure
  o_pass_rate neutral pass rate (win prob 20-80%), o_plays plays per game, implied_tt (already in rows)
The starting QB is the passer on the team's first dropback (an approximation of the inactive list, as in build.py).
"""
from __future__ import annotations

import argparse
import glob

import numpy as np
import pandas as pd

NV = "data/historical/nflverse"
COLS = ["game_id", "play_id", "season", "week", "posteam", "defteam", "pass_attempt", "rush_attempt", "sack", "qb_scramble",
        "two_point_attempt", "complete_pass", "yards_gained", "passer_player_id", "receiver_player_id", "epa", "wp",
        "qb_dropback"]


def load_pbp(data):
    parts = [pd.read_parquet(f"{NV}/play_by_play_2024.parquet", columns=COLS),
             pd.read_parquet(f"{data}/pbp_2025.parquet", columns=COLS),
             pd.read_parquet(f"{NV}/pbp_2026_w1_12_pulled_20261201T1507Z.parquet", columns=COLS)]
    for f in sorted(glob.glob(f"{data}/wk13/2026_13_*.parquet")):
        parts.append(pd.read_parquet(f).reindex(columns=COLS))
    p = pd.concat(parts, ignore_index=True)
    p = p[p.posteam.notna() & (p.two_point_attempt.fillna(0) != 1)]
    for c in ["pass_attempt", "rush_attempt", "sack", "qb_scramble", "complete_pass", "qb_dropback"]:
        p[c] = p[c].fillna(0)
    p["db"] = ((p.qb_dropback == 1) | (p.pass_attempt == 1)).astype(int)
    p["car"] = ((p.rush_attempt == 1) & (p.qb_scramble == 0) & (p.db == 0)).astype(int)
    p["expl_pass"] = ((p.complete_pass == 1) & (p.yards_gained >= 20)).astype(int)
    p["expl_rush"] = ((p.car == 1) & (p.yards_gained >= 10)).astype(int)
    p["neutral"] = p.wp.between(.2, .8).astype(int)
    return p


def roll(df, key, num_den, order="kickoff", n=8):
    """Rolling ratio of sums over the previous n games per key (current game excluded)."""
    df = df.sort_values(order).copy()
    g = df.groupby(key)
    for name, (num, den) in num_den.items():
        a = g[num].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum())
        b = g[den].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum())
        df[name] = a / b.where(b > 0)
        df[name + "_den"] = b
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    rows = pd.read_parquet(f"{a.out}/rows.parquet")
    p = load_pbp(a.data)
    ko = rows.groupby("game_id").kickoff.first()
    tg = pd.read_parquet(f"{a.out}/team_games.parquet")[["game_id", "kickoff"]].drop_duplicates("game_id").set_index("game_id").kickoff
    ko = pd.concat([ko, tg]).groupby(level=0).first()
    p["kickoff"] = p.game_id.map(ko)
    p = p[p.kickoff.notna()]

    # offense per team-game
    p["ep_db"] = np.where(p.db == 1, p.epa, 0.0)
    p["ep_car"] = np.where(p.car == 1, p.epa, 0.0)
    p["n_db"] = p.db * p.neutral
    p["n_play"] = (p.db + p.car).clip(upper=1) * p.neutral
    p["play"] = (p.db + p.car).clip(upper=1)
    off = p.groupby(["game_id", "posteam", "kickoff"]).agg(n_db=("n_db", "sum"), n_play=("n_play", "sum"), play=("play", "sum"),
                                                          one=("play", "size")).reset_index()
    off["one"] = 1
    off = roll(off, "posteam", {"o_pass_rate": ("n_db", "n_play"), "o_plays": ("play", "one")})
    # defense per team-game (what the defense allowed)
    de = p.groupby(["game_id", "defteam", "kickoff"]).agg(ep_db=("ep_db", "sum"), db=("db", "sum"), ep_car=("ep_car", "sum"),
                                                         car=("car", "sum"), expl_pass=("expl_pass", "sum"),
                                                         expl_rush=("expl_rush", "sum"), sack=("sack", "sum")).reset_index()
    de = roll(de, "defteam", {"d_epa_pass": ("ep_db", "db"), "d_epa_rush": ("ep_car", "car"), "d_expl_pass": ("expl_pass", "db"),
                              "d_expl_rush": ("expl_rush", "car"), "d_sack": ("sack", "db")})
    # QB per game he passed in
    q = p[(p.db == 1) & p.passer_player_id.notna()].groupby(["game_id", "passer_player_id", "kickoff"]).agg(
        ep=("epa", "sum"), db=("db", "size"), sack=("sack", "sum")).reset_index()
    # FTN catchable-ball rate per QB and drops per receiver (2024-26; wk13 not charted yet)
    ftn = []
    for y in (2024, 2025, 2026):
        f = pd.read_parquet(f"{NV}/charting/ftn_charting_{y}.parquet",
                            columns=["nflverse_game_id", "nflverse_play_id", "is_catchable_ball", "is_drop", "is_throw_away"])
        ftn.append(f)
    ftn = pd.concat(ftn).rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
    pa = p[(p.pass_attempt == 1) & (p.sack == 0)][["game_id", "play_id", "kickoff", "passer_player_id", "receiver_player_id"]]
    pa = pa.merge(ftn, on=["game_id", "play_id"], how="inner")
    pa["att"] = (pa.is_throw_away != True).astype(int)  # noqa: E712
    pa["catchable"] = (pa.is_catchable_ball == True).astype(int)  # noqa: E712
    pa["drop"] = (pa.is_drop == True).astype(int)  # noqa: E712
    qf = pa.groupby(["game_id", "passer_player_id"]).agg(att=("att", "sum"), catchable=("catchable", "sum")).reset_index()
    q = q.merge(qf, on=["game_id", "passer_player_id"], how="left")
    q[["att", "catchable"]] = q[["att", "catchable"]].fillna(0)
    q = roll(q, "passer_player_id", {"qb_epa": ("ep", "db"), "qb_sack": ("sack", "db"), "qb_catchable": ("catchable", "att")})
    rf = pa[pa.receiver_player_id.notna()].groupby(["game_id", "receiver_player_id", "kickoff"]).agg(
        catchable=("catchable", "sum"), drop=("drop", "sum")).reset_index()
    rf = roll(rf, "receiver_player_id", {"drop_rate": ("drop", "catchable")})
    # man-coverage rate faced by each defense (NGS participation, 2024-25)
    man = []
    for y in (2024, 2025):
        pt = pd.read_parquet(f"{NV}/charting/participation_{y}.parquet", columns=["nflverse_game_id", "play_id", "defense_man_zone_type"])
        man.append(pt.rename(columns={"nflverse_game_id": "game_id"}))
    man = pd.concat(man)
    man = man[man.defense_man_zone_type.isin(["MAN_COVERAGE", "ZONE_COVERAGE"])]
    man = man.merge(p[["game_id", "play_id", "defteam", "kickoff"]], on=["game_id", "play_id"], how="inner")
    man["m"] = (man.defense_man_zone_type == "MAN_COVERAGE").astype(int)
    man["one"] = 1
    md = man.groupby(["game_id", "defteam", "kickoff"]).agg(m=("m", "sum"), one=("one", "sum")).reset_index()
    md = roll(md, "defteam", {"d_man": ("m", "one")})

    # league means for the neutral fallback when a QB/defense has no history
    R = rows.copy()
    R = R.merge(off[["game_id", "posteam", "o_pass_rate", "o_plays"]].rename(columns={"posteam": "team"}), on=["game_id", "team"], how="left")
    R = R.merge(de[["game_id", "defteam", "d_epa_pass", "d_epa_rush", "d_expl_pass", "d_expl_rush", "d_sack"]].rename(
        columns={"defteam": "opp"}), on=["game_id", "opp"], how="left")
    R = R.merge(md[["game_id", "defteam", "d_man"]].rename(columns={"defteam": "opp"}), on=["game_id", "opp"], how="left")
    R = R.merge(q[["game_id", "passer_player_id", "qb_epa", "qb_sack", "qb_catchable", "qb_epa_den"]].rename(
        columns={"passer_player_id": "qb_id", "qb_epa_den": "qb_db_hist"}), on=["game_id", "qb_id"], how="left")
    # a QB with fewer than 60 prior dropbacks is "unproven": his rate is shrunk to the league mean
    lg = q.ep.sum() / q.db.sum()
    w = (R.qb_db_hist.fillna(0) / (R.qb_db_hist.fillna(0) + 150))
    R["qb_epa"] = w * R.qb_epa.fillna(lg) + (1 - w) * lg
    R = R.merge(rf[["game_id", "receiver_player_id", "drop_rate", "drop_rate_den"]].rename(
        columns={"receiver_player_id": "pid"}), on=["game_id", "pid"], how="left")
    # player type
    R["adot"] = R.air_l8 / R.targets_l8.where(R.targets_l8 > 0)
    R["catch_rate"] = R.rec_l8 / R.targets_l8.where(R.targets_l8 > 0)
    role = np.full(len(R), "OTHER", dtype=object)
    wr, te, rb = R.grp.eq("WR"), R.grp.eq("TE"), R.grp.eq("RB")
    role[wr] = "WR_MID"
    role[wr & (R.adot <= 7.5)] = "WR_SHORT"
    role[wr & (R.adot >= 12.5)] = "WR_DEEP"
    role[wr & (R.tshare_l8 >= .24) & (R.targets_l8 >= 7)] = "WR_ALPHA"
    role[te] = "TE2"
    role[te & (R.tshare_l8 >= .15)] = "TE1"
    role[rb] = "RB_BACKUP"
    role[rb & (R.cshare_l8 >= .30)] = "RB_COMMITTEE"
    role[rb & (R.cshare_l8 >= .55)] = "RB_LEAD"
    role[R.pos.eq("QB")] = "QB"
    R["role"] = role
    R["rb_pass"] = (rb & (R.tshare_l8 >= .10)).astype(int)
    stat_mean = {"player_receiving_yards": "rec_yds_l8", "player_rushing_yards": "rush_yds_l8", "player_receptions": "rec_l8"}
    stat_sd = {"player_receiving_yards": "rec_yds_sd8", "player_rushing_yards": "rush_yds_sd8", "player_receptions": "rec_sd8"}
    R["cv"] = np.nan
    for m in stat_mean:
        s = R.market == m
        R.loc[s, "cv"] = R.loc[s, stat_sd[m]] / R.loc[s, stat_mean[m]].clip(lower=1)
    R["line_vs_avg"] = np.nan  # line relative to the player's own last-8 average (book shading / slump)
    for m in stat_mean:
        s = R.market == m
        R.loc[s, "line_vs_avg"] = R.loc[s, "line"] / R.loc[s, stat_mean[m]].clip(lower=1)
    R.to_parquet(f"{a.out}/rows_splits.parquet")
    cols = ["role", "rb_pass", "catch_rate", "drop_rate", "cv", "adot", "qb_epa", "qb_sack", "qb_catchable", "d_epa_pass",
            "d_expl_pass", "d_sack", "d_epa_rush", "d_expl_rush", "d_man", "d_rec_idx", "d_rush_idx", "o_pass_rate", "o_plays", "implied_tt"]
    print(R.groupby("season")[cols].apply(lambda d: d.notna().mean()).round(2).T.to_string())
    print(R.groupby(["market", "role"]).size().unstack(0).to_string())


if __name__ == "__main__":
    main()
