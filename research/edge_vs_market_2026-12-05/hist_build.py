"""2024-25 FanDuel receiving props (pre-kickoff Odds API historical snapshots already saved in the repo) joined to
outcomes and the same volume-first model as features.py. Closing-ish lines only (one snapshot per game, ~15 min
before kickoff), so no CLV here. Output: hist_rows.csv.

Source: data/historical/odds_canonical/blitz_v2/raw_oddsapi/*_{2024,2025}_*.json (FanDuel player_reception_yds,
player_receptions). Outcomes and walk-forward features: nflverse stats_player_week_{2024,2025} plus snap counts
(a player with snaps and no stats row = 0 targets). Only weeks before the game feed the model; season-to-date only.
"""
import glob, json
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NV = ROOT / "data/historical/nflverse"
RAW = ROOT / "data/historical/odds_canonical/blitz_v2/raw_oddsapi"
K_TGT, CATCH_SHIFT, CATCH_SHAPE, N_SIM = 13.1, 2.0, 1.6, 20000
rng = np.random.default_rng(7)
MK = {"player_reception_yds": "receiving_yards", "player_receptions": "receptions"}
TEAM = {"Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF", "Carolina Panthers": "CAR",
        "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL", "Denver Broncos": "DEN",
        "Detroit Lions": "DET", "Green Bay Packers": "GB", "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
        "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LA", "Miami Dolphins": "MIA",
        "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG", "New York Jets": "NYJ",
        "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA",
        "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS"}
def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())

# ---------- lines ----------
q = []
for f in glob.glob(str(RAW / "*_202[45]_*.json")):
    d = json.load(open(f)); g = d.get("data")
    if not isinstance(g, dict) or d["timestamp"] >= g["commence_time"]: continue
    for b in g.get("bookmakers", []):
        if b["key"] != "fanduel": continue
        for m in b["markets"]:
            if m["key"] not in MK: continue
            for o in m["outcomes"]:
                q.append(dict(season=int(g["commence_time"][:4]) - (g["commence_time"][5:7] < "06"), kickoff=g["commence_time"], snap=d["timestamp"],
                              home=TEAM.get(g["home_team"]), away=TEAM.get(g["away_team"]), market=MK[m["key"]], player_norm=norm(o["description"]),
                              side=o["name"], line=float(o["point"]), price=float(o["price"])))
q = pd.DataFrame(q).drop_duplicates(["kickoff", "home", "player_norm", "market", "line", "side"], keep="last")
w = q.pivot_table(index=["season", "kickoff", "snap", "home", "away", "market", "player_norm", "line"], columns="side", values="price").dropna().reset_index()
def imp(a): return 100 / (a + 100) if a > 0 else -a / (-a + 100)
w["p_over_nv"] = w.Over.map(imp) / (w.Over.map(imp) + w.Under.map(imp))
w["d"] = (w.p_over_nv - .5).abs()
w = w.sort_values("d").drop_duplicates(["kickoff", "home", "player_norm", "market"]).drop(columns="d")
w = w.rename(columns={"Over": "over", "Under": "under"})

# ---------- player-game outcomes / history ----------
stats, played = [], []
for y in (2024, 2025):
    s = pd.read_parquet(NV / f"stats_player_week_{y}.parquet")
    stats.append(s[s.season_type == "REG"][["season", "week", "game_id", "player_id", "player_display_name", "position", "team", "opponent_team",
                                            "targets", "receptions", "receiving_yards"]])
    sn = pd.read_parquet(NV / ("snap_counts_2024.parquet" if y == 2024 else "snaps_2025.parquet"))
    sn = sn[(sn.game_type == "REG") & (sn.offense_snaps > 0)]
    played.append(sn[["season", "week", "game_id", "player", "team"]])
st = pd.concat(stats); pl = pd.concat(played)
st["nm"] = st.player_display_name.map(norm); pl["nm"] = pl.player.map(norm)
pl = pl.merge(st[["season", "week", "nm", "team", "player_id", "position"]], on=["season", "week", "nm", "team"], how="left")
ids = st.drop_duplicates(["season", "nm", "team"]).set_index(["season", "nm", "team"]).player_id
pl["player_id"] = pl.player_id.fillna(pd.Series([ids.get((a, b, c)) for a, b, c in zip(pl.season, pl.nm, pl.team)], index=pl.index))
pg = pl.dropna(subset=["player_id"]).merge(st[["season", "week", "player_id", "targets", "receptions", "receiving_yards"]],
                                            on=["season", "week", "player_id"], how="left").fillna({"targets": 0, "receptions": 0, "receiving_yards": 0})
pg = pd.concat([pg, st.merge(pg[["season", "week", "player_id"]], how="left", indicator=True).query("_merge=='left_only'").drop(columns="_merge")])
pg = pg.drop_duplicates(["season", "week", "player_id"]).rename(columns={"receptions": "rec", "receiving_yds": "yds", "receiving_yards": "yds"})
pg = pg.sort_values(["player_id", "season", "week"])
pos = st.drop_duplicates("player_id").set_index("player_id").position.to_dict()
pri = st[st.position.isin(["WR", "TE", "RB"])].groupby("position")[["targets", "receptions", "receiving_yards"]].sum()
CR = (pri.receptions / pri.targets).to_dict(); YPC = (pri.receiving_yards / pri.receptions).to_dict()

games = pd.read_csv(NV / "games.csv")[["game_id", "season", "week", "home_team", "away_team", "gameday", "game_type"]]
games = games[games.season.isin([2024, 2025]) & (games.game_type == "REG")]
w["gameday_et"] = pd.to_datetime(w.kickoff).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
w = w.merge(games, left_on=["season", "home", "away"], right_on=["season", "home_team", "away_team"], how="inner")
w = w[(w.gameday == w.gameday_et)]

# name -> player_id among that game's two teams
key = st.drop_duplicates(["season", "week", "team", "nm"])
def resolve(r):
    c = key[(key.season == r.season) & (key.week <= r.week) & key.team.isin([r.home, r.away]) & (key.nm == r.player_norm)]
    u = c.player_id.unique()
    return u[0] if len(u) == 1 else None
w["player_id"] = [resolve(r) for r in w.itertuples()]

cache = {}
def sim(pid, season, week):
    k = (pid, season, week)
    if k in cache: return cache[k]
    h = pg[(pg.player_id == pid) & (pg.season == season) & (pg.week < week)]
    if len(h) < 2: cache[k] = None; return None
    p = pos.get(pid, "WR"); p = p if p in CR else "WR"
    mu_t = 0.6 * h.targets.mean() + 0.4 * h.targets.tail(3).mean()
    cr = (h.rec.sum() + 20 * CR[p]) / (h.targets.sum() + 20)
    ypc = (h.yds.sum() + 15 * YPC[p]) / (h.rec.sum() + 15)
    T = rng.negative_binomial(K_TGT, K_TGT / (K_TGT + mu_t), N_SIM); R = rng.binomial(T, cr)
    Y = rng.gamma(np.maximum(CATCH_SHAPE * R, 1e-9), (ypc + CATCH_SHIFT) / CATCH_SHAPE) * (R > 0) - CATCH_SHIFT * R
    out = dict(vf_tgt=mu_t, vf_rec=R.mean(), vf_yds=Y.mean(), med_yds=h.yds.median(), med_rec=h.rec.median(), szn_yds=h.yds.mean(),
               tgt_trend=h.targets.tail(3).mean() - h.targets.mean(), n_games=len(h), cr=cr, R=R, Y=Y)
    cache[k] = out; return out

rows = []
for r in w.itertuples(index=False):
    d = r._asdict()
    if r.player_id:
        s = sim(r.player_id, r.season, r.week)
        if s:
            X = s["R"] if r.market == "receptions" else s["Y"]
            d["vf_p"] = float((X > r.line).mean())
            d.update({k: v for k, v in s.items() if k not in ("R", "Y")})
        a = pg[(pg.player_id == r.player_id) & (pg.season == r.season) & (pg.week == r.week)]
        if len(a): d["act_tgt"], d["act_rec"], d["act_yds"] = a.targets.iloc[0], a.rec.iloc[0], a.yds.iloc[0]
    rows.append(d)
df = pd.DataFrame(rows)
df["actual"] = np.where(df.market == "receptions", df.act_rec, df.act_yds)
df["mins_to_ko"] = (pd.to_datetime(df.kickoff) - pd.to_datetime(df.snap)).dt.total_seconds() / 60
df.to_csv(HERE / "hist_rows.csv", index=False)
print(len(df), "lines;", df.game_id.nunique(), "games;", df.player_id.notna().sum(), "resolved;", df.vf_p.notna().sum(), "modelled;",
      df.actual.notna().sum(), "settled;", df.groupby("season").game_id.nunique().to_dict(), "median mins to KO", df.mins_to_ko.median())
