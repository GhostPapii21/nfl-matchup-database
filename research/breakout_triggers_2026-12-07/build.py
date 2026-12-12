"""Build the pre-game player table for breakout-trigger research (2024, 2025, 2026 wk1-13).

python research/breakout_triggers_2026-12-07/build.py --data /tmp/bt --out /tmp/bt/out

Inputs (read-only; nothing in data/ is changed):
  - nflverse pbp 2024 (data/historical/nflverse/play_by_play_2024.parquet), 2025 (--data/pbp_2025.parquet, from the
    PR 221 branch), 2026 wk1-12 (data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet),
    2026 wk13 ESPN/nflverse per-game logs (--data/wk13/*.parquet, from the PR 221 branch).
  - FanDuel main prop lines (--data/quotes_props.csv.gz, PR 214 odds history): rec yds, receptions, rush yds.
  - data/historical/nflverse/games.csv for spread, total, roof, wind, temp, rest.

Every feature uses only games that kicked off before the row's game, except three things known by the inactives
(~90 min before kickoff): which teammates are out, and who starts at QB. "Out" is inferred from the pbp: a teammate
with a real trailing role (12%+ target share or 25%+ carry share in his recent games) who records no target and no
carry. Starting QB = passer on the team's first dropback. Both are approximations of the inactive list and depth chart.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import unicodedata

import numpy as np
import pandas as pd

NV = "data/historical/nflverse"
COLS = ["game_id", "season", "week", "posteam", "defteam", "pass_attempt", "rush_attempt", "sack", "qb_scramble",
        "two_point_attempt", "complete_pass", "yards_gained", "receiver_player_id", "receiver_player_name",
        "rusher_player_id", "rusher_player_name", "passer_player_id", "passer_player_name", "touchdown", "td_player_id",
        "yardline_100", "air_yards", "qb_dropback"]
MKT = {"player_receiving_yards": "rec_yds", "player_receptions": "rec", "player_rushing_yards": "rush_yds"}


def norm(n):
    if not isinstance(n, str):
        return None
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[.'`-]", "", n)
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


def load_pbp(data: str) -> pd.DataFrame:
    parts = [pd.read_parquet(f"{NV}/play_by_play_2024.parquet", columns=COLS),
             pd.read_parquet(f"{data}/pbp_2025.parquet", columns=COLS),
             pd.read_parquet(f"{NV}/pbp_2026_w1_12_pulled_20261201T1507Z.parquet", columns=COLS)]
    for f in sorted(glob.glob(f"{data}/wk13/2026_13_*.parquet")):
        d = pd.read_parquet(f)
        parts.append(d.reindex(columns=COLS))
    p = pd.concat(parts, ignore_index=True)
    p = p[p.season.notna() & p.posteam.notna()]
    p["two_point_attempt"] = p.two_point_attempt.fillna(0)
    p["qb_scramble"] = p.qb_scramble.fillna(0)
    return p


def player_games(p: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    reg = p[p.two_point_attempt != 1]
    tg = reg[(reg.pass_attempt == 1) & (reg.sack != 1) & reg.receiver_player_id.notna()].copy()
    tg["rz"] = (tg.yardline_100 <= 20).astype(int)
    tg["ryds"] = np.where(tg.complete_pass == 1, tg.yards_gained, 0)
    tg["rtd"] = ((tg.touchdown == 1) & (tg.td_player_id == tg.receiver_player_id)).astype(int)
    tg["ay"] = tg.air_yards.fillna(0)
    rec = tg.groupby(["game_id", "posteam", "receiver_player_id"]).agg(
        targets=("ryds", "size"), rec=("complete_pass", "sum"), rec_yds=("ryds", "sum"), rz_tgt=("rz", "sum"),
        rec_td=("rtd", "sum"), air=("ay", "sum"), name_abbr=("receiver_player_name", "first")).reset_index()
    rec = rec.rename(columns={"receiver_player_id": "pid", "posteam": "team"})
    # scrambles count as rushing (nflverse and the books both include them in rushing yards)
    ru = reg[(reg.rush_attempt == 1) & reg.rusher_player_id.notna()].copy()
    ru["rz"] = (ru.yardline_100 <= 10).astype(int)
    ru["rtd"] = ((ru.touchdown == 1) & (ru.td_player_id == ru.rusher_player_id)).astype(int)
    rush = ru.groupby(["game_id", "posteam", "rusher_player_id"]).agg(
        carries=("yards_gained", "size"), rush_yds=("yards_gained", "sum"), gl_car=("rz", "sum"),
        rush_td=("rtd", "sum"), name_abbr2=("rusher_player_name", "first")).reset_index()
    rush = rush.rename(columns={"rusher_player_id": "pid", "posteam": "team"})
    pg = rec.merge(rush, on=["game_id", "team", "pid"], how="outer")
    pg["name_abbr"] = pg.name_abbr.fillna(pg.name_abbr2)
    pg = pg.drop(columns="name_abbr2")
    for c in ["targets", "rec", "rec_yds", "rz_tgt", "rec_td", "air", "carries", "rush_yds", "gl_car", "rush_td"]:
        pg[c] = pg[c].fillna(0)
    # team-game totals
    db = reg[(reg.qb_dropback == 1) | (reg.pass_attempt == 1)]
    team = pd.DataFrame({
        "team_targets": tg.groupby(["game_id", "posteam"]).size(),
        "team_carries": ru.groupby(["game_id", "posteam"]).size(),
        "dropbacks": db.groupby(["game_id", "posteam"]).size(),
        "team_rz_tgt": tg.groupby(["game_id", "posteam"]).rz.sum(),
        "team_gl_car": ru.groupby(["game_id", "posteam"]).rz.sum(),
    }).fillna(0).reset_index().rename(columns={"posteam": "team"})
    # starter = passer on the team's first dropback (the QB who finished the game can be a mid-game replacement)
    qb = db[db.passer_player_id.notna()].groupby(["game_id", "posteam"]).head(1)[["game_id", "posteam", "passer_player_id"]]
    qb = qb.rename(
        columns={"posteam": "team", "passer_player_id": "qb_id"})[["game_id", "team", "qb_id"]]
    qbn = db.groupby("passer_player_id").passer_player_name.first()
    team = team.merge(qb, on=["game_id", "team"], how="left")
    team["qb_name"] = team.qb_id.map(qbn)
    pg = pg.merge(team, on=["game_id", "team"], how="left")
    pg["tshare"] = pg.targets / pg.team_targets.where(pg.team_targets > 0)
    pg["cshare"] = pg.carries / pg.team_carries.where(pg.team_carries > 0)
    return pg, team


def names() -> pd.DataFrame:
    rows = []
    for y in (2024, 2025, 2026):
        s = pd.read_parquet(f"{NV}/stats_player_week_{y}.parquet", columns=["player_id", "player_display_name", "position"])
        rows.append(s.rename(columns={"player_id": "pid", "player_display_name": "name"}))
    for f in (f"{NV}/ros_2025.parquet", f"{NV}/ros_2026.parquet", f"{NV}/roster_weekly_2026.parquet"):
        if os.path.exists(f):
            r = pd.read_parquet(f, columns=["gsis_id", "full_name", "position"])
            rows.append(r.rename(columns={"gsis_id": "pid", "full_name": "name"}))
    n = pd.concat(rows).dropna(subset=["pid"]).drop_duplicates("pid")
    return n.set_index("pid")


def games() -> pd.DataFrame:
    g = pd.read_csv(f"{NV}/games.csv")
    g = g[g.season >= 2024]
    t = pd.to_datetime(g.gameday + " " + g.gametime.fillna("13:00")).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    g["kickoff"] = t.values
    return g


def team_env(g: pd.DataFrame) -> pd.DataFrame:
    out = []
    for side, opp in (("home", "away"), ("away", "home")):
        d = g[["game_id", "season", "week", "kickoff", "spread_line", "total_line", "roof", "wind", "temp", "div_game"]].copy()
        d["team"] = g[f"{side}_team"]
        d["opp"] = g[f"{opp}_team"]
        d["home"] = int(side == "home")
        # nflverse spread_line > 0 means the home team is favored by that many points
        fav = g.spread_line if side == "home" else -g.spread_line
        d["team_spread"] = -fav  # negative = favorite (betting convention)
        d["implied_tt"] = g.total_line / 2 + fav / 2
        d["rest"] = g[f"{side}_rest"]
        d["opp_rest"] = g[f"{opp}_rest"]
        d["pts"] = g[f"{side}_score"]
        d["opp_pts"] = g[f"{opp}_score"]
        out.append(d)
    e = pd.concat(out, ignore_index=True)
    e["dome"] = e.roof.isin(["dome", "closed"]).astype(int)
    e["wind"] = np.where(e.dome == 1, 0, e.wind)
    return e


def lines(data: str) -> pd.DataFrame:
    q = pd.read_csv(f"{data}/quotes_props.csv.gz")
    q = q[(q.book == "fanduel") & ~q.alt & q.pregame & q.market.isin(MKT)]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    w = q.pivot_table(index=["game_id", "season", "week", "market", "player", "line", "snapshot_utc"], columns="selection",
                      values="american", aggfunc="first")
    w = w.dropna(subset=["over", "under"]).reset_index().rename(columns={"over": "american_over", "under": "american_under",
                                                                       "snapshot_utc": "snap"})

    def ip(a):
        return np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
    po, pu = ip(w.american_over), ip(w.american_under)
    w["p_over"] = po / (po + pu)
    # per snapshot keep the most balanced line (the main line), then take the first and last snapshot
    w["bal"] = (w.p_over - .5).abs()
    w = w.sort_values(["snap", "bal"]).groupby(["game_id", "market", "player", "snap"]).head(1).sort_values("snap")
    k = ["game_id", "market", "player"]
    op = w.groupby(k).head(1)[k + ["line", "p_over", "snap"]].rename(
        columns={"line": "open_line", "p_over": "open_p_over", "snap": "open_utc"})
    w = w.groupby(k).tail(1).merge(op, on=k, how="left")
    w["n_snaps"] = w.merge(q.groupby(k).snapshot_utc.nunique().rename("n").reset_index(), on=k, how="left").n.values
    w["stat"] = w.market.map(MKT)
    w["nkey"] = w.player.map(norm)
    return w.drop(columns=["bal"])


def prior_features(pg: pd.DataFrame, env: pd.DataFrame) -> pd.DataFrame:
    """Per player-game features from that player's earlier games only (last 8 games, any season)."""
    pg = pg.merge(env[["game_id", "team", "kickoff", "season", "week", "opp"]], on=["game_id", "team"], how="left")
    pg = pg.dropna(subset=["kickoff"]).sort_values("kickoff")
    g = pg.groupby("pid")
    for c in ["targets", "tshare", "cshare", "carries", "rec_yds", "rush_yds", "rec", "rz_tgt", "gl_car", "air"]:
        sh = g[c].shift(1)
        pg[f"{c}_l8"] = sh.groupby(pg.pid).rolling(8, min_periods=1).mean().reset_index(level=0, drop=True)
        pg[f"{c}_l3"] = sh.groupby(pg.pid).rolling(3, min_periods=1).mean().reset_index(level=0, drop=True)
    for c in ["rec_yds", "rush_yds", "rec"]:
        sh = g[c].shift(1)
        pg[f"{c}_med8"] = sh.groupby(pg.pid).rolling(8, min_periods=1).median().reset_index(level=0, drop=True)
        pg[f"{c}_max8"] = sh.groupby(pg.pid).rolling(8, min_periods=1).max().reset_index(level=0, drop=True)
        pg[f"{c}_sd8"] = sh.groupby(pg.pid).rolling(8, min_periods=3).std().reset_index(level=0, drop=True)
    pg["n_prior"] = g.cumcount()
    pg["team_prev"] = g.team.shift(1)
    return pg


def team_context(pg: pd.DataFrame, team: pd.DataFrame, env: pd.DataFrame) -> pd.DataFrame:
    """Vacated volume (teammates out), QB change, team pass-volume trend, opponent defense allowed."""
    team = team.merge(env[["game_id", "team", "kickoff", "season", "opp"]], on=["game_id", "team"]).sort_values("kickoff")
    # QB change: starter differs from the starter of most of this team's earlier games this season
    team["qb_change"] = 0
    team["qb_starts_season"] = 0
    for (s, t), d in team.groupby(["season", "team"]):
        seen = []
        for i, r in d.iterrows():
            if seen:
                mode = pd.Series(seen).mode().iloc[0]
                team.loc[i, "qb_change"] = int(r.qb_id != mode)
                team.loc[i, "qb_starts_season"] = sum(x == r.qb_id for x in seen)
            seen.append(r.qb_id)
    tg = team.groupby("team")
    team["dropbacks_l4"] = tg.dropbacks.shift(1).groupby(team.team).rolling(4, min_periods=1).mean().reset_index(level=0, drop=True)
    # vacated share: teammates with a trailing role who have no target and no carry this game
    pg = pg.sort_values("kickoff")
    roles = pg[["game_id", "team", "pid", "tshare_l3", "cshare_l3", "targets", "carries"]]
    vac = {}
    for (gid, t), d in pg.groupby(["game_id", "team"]):
        vac[(gid, t)] = (0.0, 0.0)
    # players active for this team in any of its previous 3 games
    team_games = team.groupby("team").game_id.apply(list).to_dict()
    idx = {(r.game_id, r.team, r.pid): r for r in roles.itertuples()}
    by_team_game = {k: set(d.pid) for k, d in pg.groupby(["game_id", "team"])}
    out_rows = []
    for t, gl in team_games.items():
        for k, gid in enumerate(gl):
            prev = gl[max(0, k - 3):k]
            cand = set().union(*[by_team_game.get((x, t), set()) for x in prev]) if prev else set()
            now = by_team_game.get((gid, t), set())
            vt = vc = 0.0
            outs = []
            for pid in cand - now:
                last = [idx[(x, t, pid)] for x in prev if (x, t, pid) in idx]
                ts = np.nanmean([r.tshare_l3 if not np.isnan(r.tshare_l3) else 0 for r in last] + [0])
                # use the latest game's own trailing share plus its own share
                r = last[-1]
                own_t = pg.loc[(pg.game_id == r.game_id) & (pg.pid == pid), "tshare"].iloc[0]
                own_c = pg.loc[(pg.game_id == r.game_id) & (pg.pid == pid), "cshare"].iloc[0]
                s_t = np.nanmean([own_t, r.tshare_l3]) if not np.isnan(r.tshare_l3) else own_t
                s_c = np.nanmean([own_c, r.cshare_l3]) if not np.isnan(r.cshare_l3) else own_c
                s_t = 0 if np.isnan(s_t) else s_t
                s_c = 0 if np.isnan(s_c) else s_c
                if s_t >= .12 or s_c >= .25:
                    vt += s_t
                    vc += s_c
                    outs.append(pid)
            out_rows.append({"game_id": gid, "team": t, "vac_tshare": vt, "vac_cshare": vc, "outs": ";".join(outs)})
    vacd = pd.DataFrame(out_rows)
    team = team.merge(vacd, on=["game_id", "team"], how="left")
    return team


def defense_allowed(pg: pd.DataFrame, names_: pd.DataFrame, env: pd.DataFrame) -> pd.DataFrame:
    """Opponent's yards allowed per game to each position group, prior games of that season only, vs league."""
    pg = pg.copy()
    pg["pos"] = pg.pid.map(names_.position)
    pg["grp"] = pg.pos.map({"WR": "WR", "TE": "TE", "RB": "RB", "FB": "RB"})
    pg = pg.merge(env[["game_id", "team", "opp", "kickoff", "season"]], on=["game_id", "team"], how="left", suffixes=("", "_e"))
    a = pg.dropna(subset=["grp"]).groupby(["game_id", "opp", "season", "kickoff", "grp"]).agg(
        rec_yds=("rec_yds", "sum"), rush_yds=("rush_yds", "sum"), carries=("carries", "sum")).reset_index()
    a = a.sort_values("kickoff")
    g = a.groupby(["opp", "season", "grp"])
    for c in ["rec_yds", "rush_yds", "carries"]:
        a[f"allow_{c}"] = g[c].transform(lambda s: s.shift(1).expanding().mean())
    a["allow_n"] = g.cumcount()
    lg = a.groupby(["season", "grp"])[["rec_yds", "rush_yds"]].transform("mean")
    a["d_rec_idx"] = a.allow_rec_yds / lg.rec_yds
    a["d_rush_idx"] = a.allow_rush_yds / lg.rush_yds
    a["d_ypc"] = a.groupby(["opp", "season", "grp"]).rush_yds.transform(lambda s: s.shift(1).expanding().sum()) / \
        a.groupby(["opp", "season", "grp"]).carries.transform(lambda s: s.shift(1).expanding().sum())
    return a[["game_id", "opp", "grp", "d_rec_idx", "d_rush_idx", "d_ypc", "allow_n"]].rename(columns={"opp": "defteam"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    p = load_pbp(a.data)
    pg, team = player_games(p)
    nm = names()
    g = games()
    env = team_env(g)
    pg = prior_features(pg, env)
    team = team_context(pg, team, env)
    dfa = defense_allowed(pg[["game_id", "team", "pid", "rec_yds", "rush_yds", "carries"]], nm, env)
    pg["name"] = pg.pid.map(nm.name).fillna(pg.name_abbr)
    pg["pos"] = pg.pid.map(nm.position)
    pg["grp"] = pg.pos.map({"WR": "WR", "TE": "TE", "RB": "RB", "FB": "RB"})
    pg["nkey"] = pg.name.map(norm)
    pg = pg.merge(team[["game_id", "team", "qb_change", "qb_starts_season", "dropbacks_l4", "vac_tshare", "vac_cshare", "outs"]],
                  on=["game_id", "team"], how="left")
    pg = pg.merge(env.drop(columns=["season", "week", "kickoff", "opp"]), on=["game_id", "team"], how="left")
    pg = pg.merge(dfa.rename(columns={"defteam": "opp"}), on=["game_id", "opp", "grp"], how="left")
    pg.to_parquet(f"{a.out}/player_games.parquet")
    team.to_parquet(f"{a.out}/team_games.parquet")
    w = lines(a.data)
    rows = w.merge(pg, left_on=["game_id", "nkey"], right_on=["game_id", "nkey"], how="left", suffixes=("", "_pg"))
    print("lines", len(w), "joined", rows.pid.notna().sum())
    rows = rows[rows.pid.notna()].copy()
    # FanDuel sometimes lists one player under two spellings (D.J. Moore / DJ Moore): keep one row per player-market
    rows = rows.drop_duplicates(["game_id", "pid", "market"])
    rows["actual"] = rows.apply(lambda r: r[r.stat], axis=1)
    rows.to_parquet(f"{a.out}/rows.parquet")
    print(rows.groupby(["season", "market"]).size())


if __name__ == "__main__":
    main()
