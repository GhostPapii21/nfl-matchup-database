"""Point-in-time receiver archetypes and defense-matchup features (2026 season).

Everything for game week W uses only 2026 regular-season games from weeks < W.
  receiver_table(W)  -> one row per receiver (gsis_id) with profile stats and an archetype
  defense_table(W)   -> one row per defense with pass/receiver yards allowed, by depth lane
  db_outs(team, W)   -> fresh absences of regular starting CB/S and LB that game (snap counts; wk13 uses the injury report)
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NV = ROOT / "data" / "historical" / "nflverse"
PBP = NV / "pbp_2026_w1_12_pulled_20261201T1507Z.parquet"
SNAPS = NV / "snaps_2026_w1_12_pulled_20261201T1507Z.parquet"
ROSTER = NV / "roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet"

MIN_TGT = 12          # targets before a receiver gets an archetype
DEEP_AIR = 15         # air yards for a "deep" target
SHORT_AIR = 10        # air yards under this = short/intermediate-short lane
EXPLOSIVE = 20        # yards on the play for an explosive catch

ARCHETYPES = {
    "ALPHA": "Volume alpha: 24%+ target share and 7+ targets a game. Yards come from volume.",
    "DEEP": "Deep / boom-bust: average depth of target 12.5+ or a third of targets 15+ air yards. Fewer catches, bigger plays, swingy.",
    "SHORT": "Short / YAC possession: average depth 7.5 or less (slants, flats, screens, most tight ends). High catch rate, yards after the catch.",
    "MID": "Intermediate No. 2/3: everything else. Moderate depth and volume.",
}


@lru_cache(None)
def pbp() -> pd.DataFrame:
    cols = ["game_id", "week", "posteam", "defteam", "pass_attempt", "sack", "two_point_attempt", "receiver_player_id",
            "receiver_player_name", "air_yards", "yards_gained", "complete_pass", "yards_after_catch", "pass_location",
            "passing_yards", "season_type"]
    p = pd.read_parquet(PBP, columns=cols)
    p = p[(p.season_type == "REG") & (p.pass_attempt == 1) & (p.sack == 0) & (p.two_point_attempt != 1)].copy()
    p["rec_yds"] = np.where(p.complete_pass == 1, p.yards_gained.fillna(0), 0.0)
    return p


@lru_cache(None)
def positions() -> dict:
    r = pd.read_parquet(ROSTER, columns=["gsis_id", "position", "week"])
    return r.sort_values("week").drop_duplicates("gsis_id", keep="last").set_index("gsis_id").position.to_dict()


@lru_cache(None)
def _roster_teams() -> dict:
    r = pd.read_parquet(ROSTER, columns=["gsis_id", "team", "week"])
    return {(a, int(w)): t for a, t, w in r.itertuples(index=False)}


def roster_team(gsis_id: str, week: int):
    rt = _roster_teams()
    for w in range(week, 0, -1):
        if (gsis_id, w) in rt:
            return rt[(gsis_id, w)]
    return None


def archetype(r) -> str:
    if r.tshare >= 0.24 and r.tgt_pg >= 7:
        return "ALPHA"
    if r.adot >= 12.5 or r.deep_share >= 1 / 3:
        return "DEEP"
    if r.adot <= 7.5:
        return "SHORT"
    return "MID"


@lru_cache(None)
def receiver_table(week: int) -> pd.DataFrame:
    p = pbp()
    p = p[p.week < week]
    t = p[p.receiver_player_id.notna()]
    team_tgts = t.groupby(["game_id", "posteam"]).size().rename("team_tgts")
    g = t.groupby(["receiver_player_id", "game_id", "posteam"]).agg(
        tgts=("air_yards", "size"), yds=("rec_yds", "sum"), rec=("complete_pass", "sum")).reset_index().join(team_tgts, on=["game_id", "posteam"])
    pg = g.groupby("receiver_player_id").agg(games=("game_id", "nunique"), tgts=("tgts", "sum"), team_tgts=("team_tgts", "sum"),
                                             ypg=("yds", "mean"), rec_pg=("rec", "mean"), sd_g=("yds", "std"), med_g=("yds", "median"),
                                             team=("posteam", "last"))
    a = t.groupby("receiver_player_id").agg(
        adot=("air_yards", "mean"), deep_share=("air_yards", lambda s: (s >= DEEP_AIR).mean()),
        short_share=("air_yards", lambda s: (s < 5).mean()), catch_rate=("complete_pass", "mean"),
        yds=("rec_yds", "sum"), mid_share=("pass_location", lambda s: (s == "middle").mean()),
        name=("receiver_player_name", "last"))
    rec = t[t.complete_pass == 1].groupby("receiver_player_id").agg(
        yac=("yards_after_catch", "mean"), expl_yds=("rec_yds", lambda s: s[s >= EXPLOSIVE].sum()))
    df = pg.join(a).join(rec)
    df = df[df.tgts >= MIN_TGT].copy()
    df["tgt_pg"] = df.tgts / df.games
    df["tshare"] = df.tgts / df.team_tgts
    df["ypt"] = df.yds / df.tgts
    df["cv"] = df.sd_g / df.ypg.clip(lower=1)
    df["expl_dep"] = df.expl_yds / df.yds.clip(lower=1)
    df["pos"] = df.index.map(positions())
    df = df[df.pos.isin(["WR", "TE", "RB"])]
    df["archetype"] = df.apply(archetype, axis=1)
    df.loc[df.pos == "RB", "archetype"] = "RB"   # RBs come later
    df.index.name = "gsis_id"
    return df


@lru_cache(None)
def defense_table(week: int) -> pd.DataFrame:
    p = pbp()
    p = p[p.week < week]
    pos = positions()
    t = p[p.receiver_player_id.notna()].copy()
    t["rpos"] = t.receiver_player_id.map(pos)
    wrte = t[t.rpos.isin(["WR", "TE"])]
    games = p.groupby("defteam").game_id.nunique()
    out = pd.DataFrame({"games": games})
    out["pass_yds_pg"] = p.groupby("defteam").passing_yards.sum() / games
    out["wrte_yds_pg"] = wrte.groupby("defteam").rec_yds.sum() / games
    out["ypt"] = wrte.groupby("defteam").rec_yds.mean()
    out["ypt_deep"] = wrte[wrte.air_yards >= DEEP_AIR].groupby("defteam").rec_yds.mean()
    out["ypt_short"] = wrte[wrte.air_yards < SHORT_AIR].groupby("defteam").rec_yds.mean()
    out["expl_rate"] = wrte.assign(e=wrte.rec_yds >= EXPLOSIVE).groupby("defteam").e.mean()
    out["yac"] = wrte[wrte.complete_pass == 1].groupby("defteam").yards_after_catch.mean()
    out["catch_allowed"] = wrte.groupby("defteam").complete_pass.mean()
    # league-relative z-scores (higher = softer defense)
    for c in ["pass_yds_pg", "wrte_yds_pg", "ypt", "ypt_deep", "ypt_short", "expl_rate", "yac"]:
        out[c + "_z"] = (out[c] - out[c].mean()) / out[c].std()
    out.index.name = "team"
    return out


LANE = {"DEEP": ["ypt_deep_z", "expl_rate_z"], "SHORT": ["ypt_short_z", "yac_z"],
        "ALPHA": ["wrte_yds_pg_z", "ypt_z"], "MID": ["ypt_z", "ypt_short_z"]}


def lane_z(arch: str, d: pd.Series) -> float:
    """How soft the defense is in the lane this archetype lives in (average of two z-scores)."""
    cols = LANE.get(arch, ["ypt_z", "wrte_yds_pg_z"])
    return float(np.nanmean([d[c] for c in cols]))


# --- secondary / LB absences ---------------------------------------------------------------
DB = {"CB", "S", "FS", "SS", "DB"}
LB = {"LB", "ILB", "OLB", "MLB"}


@lru_cache(None)
def snaps() -> pd.DataFrame:
    s = pd.read_parquet(SNAPS, columns=["game_id", "week", "player", "pfr_player_id", "position", "team", "defense_pct"])
    return s[s.game_type == "REG"] if "game_type" in s else s


def regular_starters(team: str, week: int) -> pd.DataFrame:
    """CB/S/LB who played 60%+ of defensive snaps in at least 2 of the team's last 3 games before `week`."""
    s = snaps()
    s = s[(s.team == team) & (s.week < week)]
    last3 = sorted(s.week.unique())[-3:]
    s = s[s.week.isin(last3) & (s.position.isin(DB | LB))]
    k = s[s.defense_pct >= 0.6].groupby(["pfr_player_id", "player", "position"]).size().reset_index(name="n")
    return k[k.n >= 2]


def db_outs_from_snaps(team: str, week: int) -> dict:
    st = regular_starters(team, week)
    s = snaps()
    played = set(s[(s.team == team) & (s.week == week) & (s.defense_pct > 0)].pfr_player_id)
    if not played:   # bye / missing
        return {"db_out": np.nan, "lb_out": np.nan, "out_names": ""}
    miss = st[~st.pfr_player_id.isin(played)]
    return {"db_out": int(miss.position.isin(DB).sum()), "lb_out": int(miss.position.isin(LB).sum()),
            "out_names": ", ".join(f"{r.player} ({r.position})" for r in miss.itertuples())}


def coverage() -> pd.DataFrame:
    """Sharp man/zone + MOFO snapshot (2026-12-01). Season-to-date, NOT point-in-time for earlier weeks."""
    f = sorted((ROOT / "data" / "coverage").glob("sharp_coverage_*.csv"))[-1]
    c = pd.read_csv(f)
    return c.set_index(c.columns[0] if "team" not in c.columns else "team")


# --- player coverage splits (2024-2025 NGS participation; 2026 has no play-level coverage) ----------
PBP_PRIOR = {2024: Path("/tmp/dl/pbp/play_by_play_2024.parquet"), 2025: Path("/tmp/dl/pbp/play_by_play_2025.parquet")}
SINGLE_HIGH = {"COVER_0", "COVER_1", "COVER_3"}
TWO_HIGH = {"COVER_2", "COVER_4", "COVER_6", "2_MAN"}
K_SHRINK = 40   # targets of prior pulled toward the player's own overall yds/target


SPLITS_CSV = Path(__file__).resolve().parent / "coverage_splits_2024_25.csv"


@lru_cache(None)
def coverage_splits() -> pd.DataFrame:
    if SPLITS_CSV.exists() and not all(p.exists() for p in PBP_PRIOR.values()):
        return pd.read_csv(SPLITS_CSV, index_col="gsis_id")
    return _coverage_splits()


def _coverage_splits() -> pd.DataFrame:
    """Per receiver (gsis): yds/target vs man, zone, single-high, two-high (2024-25), shrunk toward his overall yds/target.
    Edges are in yds/target: man_edge = man - zone, high1_edge = single-high - two-high."""
    rows = []
    for yr, path in PBP_PRIOR.items():
        if not path.exists():
            continue
        b = pd.read_parquet(path, columns=["game_id", "play_id", "receiver_player_id", "yards_gained", "complete_pass",
                                           "pass_attempt", "sack", "season_type"])
        b = b[(b.season_type == "REG") & (b.pass_attempt == 1) & (b.sack == 0) & b.receiver_player_id.notna()]
        pt = pd.read_parquet(NV / "charting" / f"participation_{yr}.parquet",
                             columns=["nflverse_game_id", "play_id", "defense_man_zone_type", "defense_coverage_type"])
        m = b.merge(pt, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "play_id"])
        m["y"] = np.where(m.complete_pass == 1, m.yards_gained, 0.0)
        rows.append(m[["receiver_player_id", "y", "defense_man_zone_type", "defense_coverage_type"]])
    if not rows:
        return pd.DataFrame()
    m = pd.concat(rows)
    allp = m.groupby("receiver_player_id").y.agg(["mean", "size"]).rename(columns={"mean": "ypt_all", "size": "n_all"})

    def shr(mask, name):
        g = m[mask].groupby("receiver_player_id").y.agg(["sum", "size"])
        g = g.join(allp)
        return ((g["sum"] + K_SHRINK * g.ypt_all) / (g["size"] + K_SHRINK)).rename(name), g["size"].rename("n_" + name)

    parts = [allp]
    for mask, name in [(m.defense_man_zone_type == "MAN_COVERAGE", "man"), (m.defense_man_zone_type == "ZONE_COVERAGE", "zone"),
                       (m.defense_coverage_type.isin(SINGLE_HIGH), "high1"), (m.defense_coverage_type.isin(TWO_HIGH), "high2")]:
        parts.extend(shr(mask, name))
    out = pd.concat(parts, axis=1)
    out = out[out.n_all >= 30]
    out["man_edge"] = out.man - out.zone
    out["high1_edge"] = out.high1 - out.high2
    out.index.name = "gsis_id"
    return out


LG_MAN, LG_MOFC = None, None


def coverage_fit(gsis: str, opp: str) -> dict:
    """How much the opponent's coverage mix suits this receiver, in yds/target (positive = suits him).
    = man_edge * (opp man share - league) + high1_edge * (opp single-high share - league)."""
    cs, cov = coverage_splits(), coverage()
    if gsis not in cs.index or opp not in cov.index:
        return {"man_edge": np.nan, "high1_edge": np.nan, "cov_fit": np.nan}
    s = cs.loc[gsis]
    man_dev = (cov.loc[opp, "man_pct"] - cov.man_pct.mean()) / 100
    mofc_dev = (cov.loc[opp, "mofc_pct"] - cov.mofc_pct.mean()) / 100
    return {"man_edge": float(s.man_edge), "high1_edge": float(s.high1_edge),
            "cov_fit": float(s.man_edge * man_dev + s.high1_edge * mofc_dev)}


# --- game context: total, implied team total, roof ------------------------------------------
@lru_cache(None)
def games() -> pd.DataFrame:
    g = pd.read_csv(NV / "games.csv")
    return g[g.season == 2026].set_index("game_id")


def game_context(gid: str, team: str) -> dict:
    g = games()
    if gid not in g.index:
        return {}
    r = g.loc[gid]
    sp = r.spread_line if team == r.home_team else -r.spread_line   # points this team is favored by
    return {"total_line": float(r.total_line), "team_fav": float(sp), "implied_tt": float(r.total_line / 2 + sp / 2),
            "dome": int(r.roof in ("dome", "closed"))}


# --- what the defense allows by position (receptions too) -------------------------------------
@lru_cache(None)
def defense_by_pos(week: int) -> pd.DataFrame:
    p = pbp()
    p = p[p.week < week]
    pos = positions()
    t = p[p.receiver_player_id.notna()].copy()
    t["rpos"] = t.receiver_player_id.map(pos)
    games_ = p.groupby("defteam").game_id.nunique()
    out = {}
    for ps in ["WR", "TE", "RB"]:
        s = t[t.rpos == ps]
        out[f"{ps.lower()}_yds_pg"] = s.groupby("defteam").rec_yds.sum() / games_
        out[f"{ps.lower()}_rec_pg"] = s.groupby("defteam").complete_pass.sum() / games_
        out[f"{ps.lower()}_tgt_pg"] = s.groupby("defteam").size() / games_
    out = pd.DataFrame(out)
    out["pass_att_pg"] = p.groupby("defteam").size() / games_
    for c in list(out.columns):
        out[c + "_rank"] = out[c].rank(ascending=False).astype(int)   # 1 = allows the most
    return out


@lru_cache(None)
def player_games(week: int) -> pd.DataFrame:
    p = pbp()
    t = p[(p.week < week) & p.receiver_player_id.notna()]
    return t.groupby(["receiver_player_id", "week"]).agg(tgts=("air_yards", "size"), rec=("complete_pass", "sum"),
                                                         yds=("rec_yds", "sum")).reset_index()


def last_n(gsis: str, week: int, n: int = 3) -> str:
    g = player_games(week)
    g = g[g.receiver_player_id == gsis].sort_values("week").tail(n)
    return "; ".join(f"wk{int(r.week)} {int(r.tgts)} tgt {int(r.rec)} rec {int(r.yds)} yds" for r in g.itertuples()) or "none"
