"""Candidate inputs for the 80-yard receiver star model, all built from games before the one being predicted.

The star model's rows are research/watch_model_2026-11-16/fit.py `receivers()`. Candidates come from two places:
  * columns already in research/receiver_volatility_2026-11-14/rows.parquet (aDOT, air share, deep rate, 20+ rates...)
  * new, built here from the pregame cache: NGS separation/cushion/YAC over expected (target-weighted, prior weeks of the
    season), opponent pressure and blitz rates, team and opponent pace, team pass EPA, prior 80+ game history.
The pasted challenger models also name man/zone coverage and QB "drive sustainability". Man/zone rates exist only in the
2026 Sharp files (weeks 1-10), too few games to test, so they are NOT tested here. Drive sustainability is tested through
its closest public proxies (team pass EPA per dropback, first-down rate, pace).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
C = ROOT / "pregame" / ".cache"
sys.path.insert(0, str(ROOT / "research" / "watch_model_2026-11-16"))
import fit as F  # noqa: E402  (receivers() builds the star model's rows and base inputs)

BASE = ["l_tgt", "l_yds", "implied", "team_pass", "l_ex", "g80_pg"]


def _team_tables():
    off, dfn = [], []
    for y in range(2022, 2027):
        p = pd.read_parquet(C / f"play_by_play_{y}.parquet", columns=[
            "game_id", "play_id", "week", "season_type", "posteam", "defteam", "pass_attempt", "rush_attempt", "sack", "qb_hit",
            "qb_dropback", "epa", "first_down", "two_point_attempt"])
        p = p[(p.season_type == "REG") & (p.two_point_attempt != 1)]
        f = pd.read_parquet(C / f"ftn_charting_{y}.parquet", columns=["nflverse_game_id", "nflverse_play_id", "n_blitzers"])
        p = p.merge(f, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"], how="left")
        db = p[p.qb_dropback == 1].copy()
        db["pressure"] = ((db.sack == 1) | (db.qb_hit == 1)).astype(int)
        db["blitz"] = (db.n_blitzers.fillna(0) > 0).astype(int)
        db["blitz_known"] = db.n_blitzers.notna().astype(int)
        plays = p[(p.pass_attempt == 1) | (p.rush_attempt == 1) | (p.sack == 1)]
        o = plays.groupby(["game_id", "week", "posteam"]).agg(plays=("play_id", "size")).reset_index()
        o = o.merge(db.groupby(["game_id", "posteam"]).agg(db=("play_id", "size"), epa=("epa", "sum"), fd=("first_down", "sum")).reset_index(),
                    on=["game_id", "posteam"], how="left")
        o["season"] = y
        d = db.groupby(["game_id", "week", "defteam"]).agg(d_db=("play_id", "size"), d_press=("pressure", "sum"),
                                                          d_blitz=("blitz", "sum"), d_known=("blitz_known", "sum")).reset_index()
        d["season"] = y
        off.append(o)
        dfn.append(d)
    return pd.concat(off), pd.concat(dfn)


def _prior(df, team_col, cols):
    """Per-team cumulative sums over earlier weeks of the same season, attached to the row of each game."""
    df = df.sort_values(["season", team_col, "week"]).copy()
    g = df.groupby(["season", team_col])
    for c in cols:
        df["c_" + c] = g[c].cumsum() - df[c]
    df["c_games"] = g.cumcount()
    return df


def _ngs_prior(rows):
    n = pd.read_parquet(C / "ngs_receiving.parquet")
    n = n[(n.week >= 1) & (n.season_type == "REG") & n.player_gsis_id.notna()].copy()
    n = n.rename(columns={"player_gsis_id": "player"})
    for c in ("avg_separation", "avg_cushion", "avg_yac_above_expectation", "percent_share_of_intended_air_yards"):
        n["w_" + c] = n[c] * n.targets
    n = n.sort_values(["season", "player", "week"])
    g = n.groupby(["season", "player"])
    for c in ("targets", "w_avg_separation", "w_avg_cushion", "w_avg_yac_above_expectation", "w_percent_share_of_intended_air_yards"):
        n["cum_" + c] = g[c].cumsum()
    n["wk_end"] = n.week
    keep = ["season", "player", "week"] + [c for c in n.columns if c.startswith("cum_")]
    n = n[keep].rename(columns={"week": "ngs_week"})
    n["season"] = n.season.astype("int64"); n["ngs_week"] = n.ngs_week.astype("int64")
    r = rows.copy(); r["season"] = r.season.astype("int64"); r["week"] = r.week.astype("int64")
    r = r.sort_values("week")
    out = pd.merge_asof(r, n.sort_values("ngs_week"), left_on="week", right_on="ngs_week", by=["season", "player"], allow_exact_matches=False)
    t = out.cum_targets
    out["ngs_sep"] = out.cum_w_avg_separation / t
    out["ngs_cushion"] = out.cum_w_avg_cushion / t
    out["ngs_yac_ae"] = out.cum_w_avg_yac_above_expectation / t
    out["ngs_air_share"] = out.cum_w_percent_share_of_intended_air_yards / t
    out["ngs_n"] = t
    return out.drop(columns=[c for c in out.columns if c.startswith("cum_") or c == "ngs_week"])


def build() -> pd.DataFrame:
    r = F.receivers().reset_index(drop=True)
    off, dfn = _team_tables()
    o = _prior(off, "posteam", ["plays", "db", "epa", "fd"])
    o = o.rename(columns={"posteam": "team"})
    own = o[["season", "week", "team", "c_plays", "c_db", "c_epa", "c_fd", "c_games"]]
    r = r.merge(own, on=["season", "week", "team"], how="left")
    r["own_pace"] = r.c_plays / r.c_games.clip(lower=1)
    r["team_pass_epa"] = r.c_epa / r.c_db.clip(lower=1)
    r["team_fd_rate"] = r.c_fd / r.c_db.clip(lower=1)
    r["team_db_pg"] = r.c_db / r.c_games.clip(lower=1)
    opo = o.rename(columns={"team": "opp"})[["season", "week", "opp", "c_plays", "c_games", "c_db"]].rename(
        columns={"c_plays": "o_plays", "c_games": "o_games", "c_db": "o_db"})
    r = r.merge(opo, on=["season", "week", "opp"], how="left")
    r["opp_pace"] = r.o_plays / r.o_games.clip(lower=1)
    r["game_pace"] = r.own_pace + r.opp_pace
    dd = _prior(dfn, "defteam", ["d_db", "d_press", "d_blitz", "d_known"]).rename(columns={"defteam": "opp"})
    r = r.merge(dd[["season", "week", "opp", "c_d_db", "c_d_press", "c_d_blitz", "c_d_known"]], on=["season", "week", "opp"], how="left")
    r["opp_pressure"] = r.c_d_press / r.c_d_db.clip(lower=1)
    r["opp_blitz"] = np.where(r.c_d_known > 0, r.c_d_blitz / r.c_d_known.clip(lower=1), np.nan)
    r = _ngs_prior(r)
    r["l_adot"] = r.adot
    r["deep_rate_c"] = r.deep_rate
    r["hist80"] = r.big100_prior / r.games_prior.clip(lower=1)           # share of prior games over 100 yards
    r["yds_l3_ratio"] = np.log((r.yds_l3 + 5) / (r.yds_avg + 5))          # recent form vs season
    r["is_te"] = (r.pos == "TE").astype(int)
    outdoor = ~r.roof.isin(["dome", "closed"])
    r["windy"] = (outdoor & (r.wind.fillna(0) >= 15)).astype(int)
    r["cold"] = (outdoor & (r.temp.fillna(60) <= 32)).astype(int)
    r["qb_new"] = r.qb_changed.fillna(0).astype(int)
    # interactions named in the pasted challengers
    r["deep_x_opp20"] = r.deep_rate * r.l_ex                               # deep share vs the defense's 20+ allowance
    r["deep_x_press"] = r.deep_rate * (r.opp_pressure - r.opp_pressure.mean())   # pressure x deep
    r["air_x_opp20"] = r.air_share * r.l_ex
    r["ex20_x_opp20"] = r.ex20_rate * r.l_ex
    r["sep_x_deep"] = (r.ngs_sep - r.ngs_sep.mean()) * r.deep_rate
    return r
