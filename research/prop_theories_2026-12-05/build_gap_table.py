"""Season average / median vs FanDuel line table (Rico's "Grok table"), rebuilt point-in-time.

One row per FanDuel receiving-yards or receptions line, 2026 weeks 8-12 (wk13-16 lockbox never loaded):
  wk8-9  rec yds only: FanDuel alt-over ladder (Odds API, T-90m), the rung priced nearest even = the line, over price only.
  wk10-12 rec yds + receptions: FanDuel two-sided main line, early (open) and last pre-kick (close) snapshot
          (edge-vs-market rows.csv, built from pregame/direct_lines git history in PR #208).
Features use only games before the bet's week. "Why was the line low" flags are computed for every row.
Inputs: nflverse 2026 pbp/snaps/rosters (pull w1_12_20261201), games.csv, nflverse injuries_2026 (pass path as argv[1]).
Output: gap_table.csv
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NV = ROOT / "data/historical/nflverse"
PULL = "w1_12_pulled_20261201T1507Z"
EVM = Path(sys.argv[2] if len(sys.argv) > 2 else "/mnt/project-files/edge-vs-market-2026-12-05/rows.csv")
INJ = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/injuries_2026.parquet")
MAX_WEEK = 12

# ---------- player-game table ----------
pbp = pd.read_parquet(NV / f"pbp_2026_{PULL}.parquet", columns=["game_id", "week", "season_type", "posteam", "defteam", "receiver_player_id",
      "complete_pass", "receiving_yards", "play_type", "two_point_attempt", "passer_player_id", "pass_attempt"])
pbp = pbp[(pbp.season_type == "REG") & (pbp.week <= MAX_WEEK)]
tg = pbp[(pbp.play_type == "pass") & (pbp.two_point_attempt == 0) & pbp.receiver_player_id.notna()]
pg = tg.groupby(["game_id", "week", "receiver_player_id"]).agg(targets=("complete_pass", "size"), rec=("complete_pass", "sum"),
      yds=("receiving_yards", lambda x: x.fillna(0).sum())).reset_index().rename(columns={"receiver_player_id": "gsis_id"})
team_t = tg.groupby(["game_id", "posteam"]).size().rename("team_tgt").reset_index().rename(columns={"posteam": "team"})
ros = pd.read_parquet(NV / f"roster_weekly_2026_{PULL}.parquet")
snaps = pd.read_parquet(NV / f"snaps_2026_{PULL}.parquet")
snaps = snaps[(snaps.game_type == "REG") & (snaps.offense_snaps > 0) & (snaps.week <= MAX_WEEK)]
pfr2g = ros.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
snaps["gsis_id"] = snaps.pfr_player_id.map(pfr2g)
played = snaps.dropna(subset=["gsis_id"])[["game_id", "week", "team", "gsis_id", "offense_pct"]].drop_duplicates(["game_id", "gsis_id"])
pg = played.merge(pg, on=["game_id", "week", "gsis_id"], how="left").fillna({"targets": 0, "rec": 0, "yds": 0})
pg = pg.merge(team_t, on=["game_id", "team"], how="left")
pg["tshare"] = pg.targets / pg.team_tgt
pos = ros.drop_duplicates("gsis_id", keep="last").set_index("gsis_id").position.to_dict()
pg["pos"] = pg.gsis_id.map(pos)
pg = pg.sort_values(["gsis_id", "week"])

games = pd.read_csv(NV / "games.csv"); games = games[(games.season == 2026) & (games.week <= MAX_WEEK)]
team_games = pd.concat([games[["game_id", "week", "home_team"]].rename(columns={"home_team": "team"}),
                        games[["game_id", "week", "away_team"]].rename(columns={"away_team": "team"})])
opp = {**{(r.game_id, r.home_team): r.away_team for r in games.itertuples()}, **{(r.game_id, r.away_team): r.home_team for r in games.itertuples()}}
# implied team total: spread_line is home margin
imp = {}
for r in games.itertuples():
    if pd.notna(r.total_line) and pd.notna(r.spread_line):
        imp[(r.game_id, r.home_team)] = (r.total_line + r.spread_line) / 2
        imp[(r.game_id, r.away_team)] = (r.total_line - r.spread_line) / 2

# defense: receiving yards / receptions allowed to WR and TE per game
tgp = tg.assign(pos=tg.receiver_player_id.map(pos))
tgp["pg"] = np.where(tgp.pos == "TE", "TE", np.where(tgp.pos == "WR", "WR", "RB"))
dal = tgp.groupby(["game_id", "week", "defteam", "pg"]).agg(yds=("receiving_yards", lambda x: x.fillna(0).sum()), rec=("complete_pass", "sum")).reset_index()
def def_rank(team, w, grp, col):
    d = dal[(dal.week < w) & (dal.pg == grp)]
    per = d.groupby("defteam")[col].sum() / d.groupby("defteam").game_id.nunique()
    rk = per.rank(ascending=True)  # 1 = fewest allowed = toughest
    return rk.get(team, np.nan), per.get(team, np.nan), per.mean()

# QBs: game starter = most pass attempts; team primary = most frequent starter in prior weeks
qa = pbp[pbp.passer_player_id.notna()].groupby(["game_id", "week", "posteam", "passer_player_id"]).size().rename("n").reset_index()
starter = qa.sort_values("n").drop_duplicates(["game_id", "posteam"], keep="last").rename(columns={"posteam": "team", "passer_player_id": "qb"})

inj = pd.read_parquet(INJ); inj = inj[(inj.season == 2026) & (inj.week <= MAX_WEEK)]
inj_status = inj.set_index(["gsis_id", "week"]).report_status.to_dict()
prac = inj.set_index(["gsis_id", "week"]).practice_status.to_dict()

def features(pid, team, gid, w):
    h = pg[(pg.gsis_id == pid) & (pg.week < w)]
    if len(h) < 3: return None
    p = pos.get(pid, "WR"); grp = p if p in ("WR", "TE") else "RB"
    l3 = h.tail(3)
    f = dict(n_games=len(h), szn_yds=h.yds.mean(), med_yds=h.yds.median(), szn_rec=h.rec.mean(), med_rec=h.rec.median(),
             l3_yds=l3.yds.mean(), l3_rec=l3.rec.mean(), szn_tgt=h.targets.mean(), l3_tgt=l3.targets.mean(),
             szn_snap=h.offense_pct.mean(), l3_snap=l3.offense_pct.mean(), szn_tshare=h.tshare.mean(), l3_tshare=l3.tshare.mean(),
             max_yds=h.yds.max(), last_week=h.week.max())
    o = opp.get((gid, team))
    f["opp"] = o
    f["def_rank_yds"], f["def_allow_yds"], f["lg_allow_yds"] = def_rank(o, w, grp, "yds")
    f["def_rank_rec"], _, _ = def_rank(o, w, grp, "rec")
    f["implied_tt"] = imp.get((gid, team), np.nan)
    # team games before w that the player missed (no offensive snaps)
    tgw = team_games[(team_games.team == team) & (team_games.week < w)].week
    f["missed_last"] = int(len(tgw) > 0 and tgw.max() not in set(h.week))
    f["inj_status"] = inj_status.get((pid, w)); f["prac_status"] = prac.get((pid, w))
    # QB change: this game's starter vs the QB who started most of the games this player played
    st = starter[starter.team == team]
    cur = st[st.game_id == gid].qb
    prior = st[st.game_id.isin(h.game_id)].qb
    f["qb_change"] = int(len(cur) > 0 and len(prior) > 0 and cur.iloc[0] != prior.mode().iloc[0])
    # target competition returning: a teammate WR/TE with >=15% season share who missed >=1 of the player's last 3 games and plays now
    tm = pg[(pg.team == team) & (pg.week < w) & (pg.gsis_id != pid) & pg.pos.isin(["WR", "TE"])]
    sh = tm.groupby("gsis_id").tshare.mean(); big = sh[sh >= 0.15].index
    now = set(pg[(pg.game_id == gid)].gsis_id)
    back = [b for b in big if b in now and not set(l3.game_id) <= set(tm[tm.gsis_id == b].game_id)]
    f["comp_returns"] = int(len(back) > 0)
    return f

# ---------- lines ----------
rows = []
ev = pd.read_csv(EVM)
ev = ev[ev.week <= MAX_WEEK]
for r in ev.itertuples():
    rows.append(dict(game_id=r.game_id, week=r.week, gsis_id=r.gsis_id, player=r.player_norm, market=r.market, src="fd_main_2sided",
                     line=r.line_c, over=r.over_c, under=r.under_c, line_o=r.line_o, over_o=r.over_o, under_o=r.under_o,
                     hours_to_ko_o=r.hours_to_ko_o))
lad = pd.read_csv(ROOT / "data/odds_history/alt_ladders_wk8_9/backtest/graded_rungs.csv")
lad = lad[(lad.market == "rec") & (lad.week <= 9)]
lad["d"] = (lad.be - 0.53).abs()
for r in lad.sort_values("d").drop_duplicates(["game_id", "gsis_id"]).itertuples():
    rows.append(dict(game_id=r.game_id, week=r.week, gsis_id=r.gsis_id, player=r.player, market="receiving_yards", src="fd_alt_nearest_even",
                     line=r.rung, over=r.price, under=np.nan))
L = pd.DataFrame(rows).dropna(subset=["gsis_id"])

out = []
for r in L.itertuples(index=False):
    a = pg[(pg.gsis_id == r.gsis_id) & (pg.game_id == r.game_id)]
    if a.empty: continue                       # did not play: bet voids
    team = a.team.iloc[0]
    f = features(r.gsis_id, team, r.game_id, r.week)
    if f is None: continue
    d = r._asdict(); d.update(f); d["team"] = team; d["pos"] = pos.get(r.gsis_id)
    d["actual"] = a.rec.iloc[0] if r.market == "receptions" else a.yds.iloc[0]
    d["act_tgt"] = a.targets.iloc[0]; d["act_snap"] = a.offense_pct.iloc[0]
    out.append(d)
D = pd.DataFrame(out)
D.to_csv(HERE / "gap_table.csv", index=False)
print(len(D), "rows;", D.groupby(["week", "market"]).size().to_dict())
