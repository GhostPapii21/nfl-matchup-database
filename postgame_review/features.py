"""Step 3: turn the history of graded + attributed results into PRE-GAME features.

Rule: a feature for a game in week w may only use
  (a) attributions/results from weeks strictly before w, or
  (b) facts known before kickoff of that game (spread/total close, starting QB
      from the point-in-time depth snapshot, inactive teammates, weather).

(b) caveats, stated plainly: inactive teammates are inferred from "no snaps in
this game" (an inactive or a scratch; known ~90 min pre-KO in practice), and
weather is the game-record weather (a forecast proxy). Both are checked in
leakage tests and named in the README.

Feature groups (each one is something the loop "learned" from its own misses):
  player_bias  - shrunk mean of this player's past residuals in this market
  role_trend   - shrunk mean of past volume residuals + last-game snap trend
  defense_bias - shrunk mean of residuals other players posted vs this defense
  team_bias    - shrunk mean of residuals for this team's players in this market
  script       - expected margin and total (closing line)
  absent       - recent target/carry share of teammates not playing
  qb_change    - starting QB (pre-game depth snapshot) differs from last game's passer
  weather      - wind >= 15 mph, rain/snow, temp <= 32
  zone_fit     - receiver's past target zones x defense's past yards/target in those zones
  market_gap   - log ratio of book line to engine median (lets the loop learn when to trust the book)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import boxscore as B
from . import data as D
from .attribute import order

K = {"rec_yds": 10.0, "receptions": 1.0, "rush_yds": 10.0, "pass_yds": 30.0, "combined_yds": 10.0}
GROUPS = {
    "player_bias": ["f_player_resid", "f_player_n"],
    "role_trend": ["f_vol_resid", "f_snap_trend"],
    "defense_bias": ["f_def_resid"],
    "team_bias": ["f_team_resid"],
    "script": ["f_exp_margin", "f_total_line"],
    "absent": ["f_absent"],
    "qb_change": ["f_qb_change"],
    "weather": ["f_wind", "f_precip", "f_cold"],
    "zone_fit": ["f_zone_fit"],
    "market_gap": ["f_line_gap", "f_has_line"],
}


def residual(A: pd.DataFrame) -> pd.Series:
    k = A.market.map(K)
    y = np.log((A.actual.clip(lower=0) + k) / (A.proj_med.clip(lower=0) + k))
    y = y.where(A.market.isin(K.keys()))
    y = y.where(A.market != "anytime_td", A.actual - A.proj_med)
    return y.where(A.played.astype(bool) | A.market.isin(["spread", "total"]))


def _shrunk_prior(df, by, val, k, window=None):
    """Mean of val over earlier weeks within `by`, shrunk toward 0 with k pseudo-rows.

    Aggregates to week level first so rows from the same week never see each other.
    """
    wk = df.groupby(by + ["ord"]).agg(s=(val, "sum"), n=(val, "count")).reset_index().sort_values(by + ["ord"])
    g = wk.groupby(by)
    if window:
        wk["cs"] = g.s.transform(lambda x: x.shift(1).rolling(window, min_periods=1).sum())
        wk["cn"] = g.n.transform(lambda x: x.shift(1).rolling(window, min_periods=1).sum())
    else:
        wk["cs"] = g.s.transform(lambda x: x.shift(1).cumsum())
        wk["cn"] = g.n.transform(lambda x: x.shift(1).cumsum())
    wk = wk.fillna({"cs": 0, "cn": 0})
    wk["v"] = wk.cs / (wk.cn + k)
    return df[by + ["ord"]].merge(wk[by + ["ord", "v", "cn"]], on=by + ["ord"], how="left")


def qb_change_pregame(A: pd.DataFrame) -> pd.Series:
    """1 if the team's QB1 in the last depth snapshot before kickoff != last game's main passer."""
    snaps = D.qb1_snapshots()
    out = []
    by_team = {t: g for t, g in snaps.groupby(["season", "team"])}
    for r in A[["season", "team", "gameday", "prev_qb"]].itertuples(index=False):
        g = by_team.get((r.season, r.team))
        if g is None or not isinstance(r.gameday, str) or not isinstance(r.prev_qb, str):
            out.append(0); continue
        ko = pd.Timestamp(r.gameday, tz="UTC")
        s = g[g.dt < ko]
        out.append(int(len(s) > 0 and s.gsis_id.iloc[-1] != r.prev_qb))
    return pd.Series(out, index=A.index)


def zone_fit(A: pd.DataFrame) -> pd.Series:
    pg = pd.concat([B.player_games(s) for s in (2025, 2026)]).drop_duplicates(["game_id", "player_id"])
    pg["ord"] = order(pg.season, pg.week)
    zc = [f"tz_{z}" for z in B.ZONES]
    pg = pg.sort_values(["player_id", "ord"])
    mix = pg.groupby("player_id")[zc].transform(lambda x: x.shift(1).rolling(6, min_periods=1).sum())
    mix = mix.div(mix.sum(axis=1).replace(0, np.nan), axis=0)
    mix[["game_id", "player_id"]] = pg[["game_id", "player_id"]]
    dg = pd.concat([B.defense_games(s) for s in (2025, 2026)])
    dg["ord"] = order(dg.season, dg.week)
    dg = dg.sort_values(["team", "ord"])
    lg = {}
    rel = pd.DataFrame(index=dg.index)
    for z in B.ZONES:
        y = dg.groupby("team")[f"zy_{z}"].transform(lambda x: x.shift(1).rolling(6, min_periods=2).sum())
        n = dg.groupby("team")[f"zn_{z}"].transform(lambda x: x.shift(1).rolling(6, min_periods=2).sum())
        lg[z] = dg[f"zy_{z}"].sum() / max(dg[f"zn_{z}"].sum(), 1)
        rel[z] = ((y + 5 * lg[z]) / (n + 5)) / lg[z] - 1  # shrunk yards/target vs league
    rel[["game_id", "opp"]] = dg[["game_id", "team"]]
    M = A[["game_id", "player_id", "opp"]].merge(mix, on=["game_id", "player_id"], how="left").merge(rel, on=["game_id", "opp"], how="left")
    fit = sum(M[f"tz_{z}"].fillna(0) * M[z].fillna(0) for z in B.ZONES)
    return pd.Series(fit.values, index=A.index)


def build(A: pd.DataFrame) -> pd.DataFrame:
    A = A.copy()
    A["ord"] = order(A.season, A.week)
    A["y"] = residual(A)
    k = A.market.map(K).fillna(1.0)
    A["vol_y"] = np.log((A.vol_act + 1) / (A.vol_proj.astype(float) + 1))
    pos = B.snap_share(2025)[["player_id", "snap_pos"]]
    pos = pd.concat([pos, B.snap_share(2026)[["player_id", "snap_pos"]]]).drop_duplicates("player_id", keep="last")
    A = A.merge(pos, on="player_id", how="left")
    A["posg"] = A.snap_pos.fillna("UNK").replace({"FB": "RB"})

    p = _shrunk_prior(A, ["player_id", "market"], "y", 3.0, window=8)
    A["f_player_resid"], A["f_player_n"] = p.v.values, np.log1p(p.cn.values)
    A["f_vol_resid"] = _shrunk_prior(A, ["player_id", "market"], "vol_y", 3.0, window=6).v.values
    A["f_def_resid"] = _shrunk_prior(A, ["opp", "market", "posg"], "y", 15.0, window=6).v.values
    A["f_team_resid"] = _shrunk_prior(A, ["team", "market"], "y", 15.0, window=6).v.values

    hb = pd.concat([B.player_games(s) for s in (2025, 2026)]).drop_duplicates(["game_id", "player_id"])
    hb["ord"] = order(hb.season, hb.week)
    hb = hb.sort_values(["player_id", "ord"])
    g = hb.groupby("player_id").snap_pct
    hb["f_snap_trend"] = g.shift(1) - g.transform(lambda x: x.shift(2).rolling(3, min_periods=1).mean())
    A = A.merge(hb[["game_id", "player_id", "f_snap_trend"]], on=["game_id", "player_id"], how="left")

    A["f_exp_margin"] = A.exp_margin
    A["f_total_line"] = A.total_line - 45
    A["f_absent"] = np.where(A.market == "rush_yds", A.absent_car_share, A.absent_tgt_share)
    tg = pd.concat([B.team_games(s) for s in (2025, 2026)])
    tg["ord"] = order(tg.season, tg.week)
    tg = tg.sort_values(["team", "ord"])
    tg["prev_qb"] = tg.groupby("team").qb_id.shift(1)
    A = A.drop(columns=[c for c in ("gameday", "prev_qb") if c in A]).merge(
        tg[["game_id", "team", "gameday", "prev_qb"]], on=["game_id", "team"], how="left")
    A["f_qb_change"] = qb_change_pregame(A)
    A["f_wind"] = (A.wind.fillna(0) >= 15).astype(int)
    A["f_precip"] = A.precip.fillna(0).astype(int)
    A["f_cold"] = (A.temp.fillna(60) <= 32).astype(int)
    A["f_zone_fit"] = np.where(A.market.isin(["rec_yds", "receptions"]), zone_fit(A), 0.0)
    has = A.line.notna() & A.market.isin(K.keys())
    A["f_line_gap"] = np.where(has, np.log((A.line + k) / (A.proj_med.clip(lower=0) + k)), 0.0)
    A["f_has_line"] = has.astype(int)
    fcols = [c for g in GROUPS.values() for c in g]
    A[fcols] = A[fcols].astype(float).fillna(0.0)
    return A
