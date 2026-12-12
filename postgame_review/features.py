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


# ---------------------------------------------------------------- PFR contact / tackling / coverage (opt-in)
# Built from Pro Football Reference advanced stats (postgame_review.pfr_adv). Every value for a game in week w
# uses only games from weeks before w (rolling sums are shifted one game). They are NOT in GROUPS, so the
# production learner and live reads do not change unless a caller passes groups=GROUPS | PFR_GROUPS.
PFR_GROUPS = {
    "pfr_contact": ["f_yaco", "f_brk"],               # player: yards after contact per carry, broken tackles per touch
    "pfr_tackling": ["f_def_mt", "f_def_yaco"],       # opponent: missed-tackle rate, yards after contact allowed per carry
    "pfr_coverage": ["f_def_cov", "f_def_cov_active"],  # opponent: coverage yds/target (team; defenders who played)
}
PFR_MARKETS = {
    "pfr_contact": {"f_yaco": ("rush_yds", "combined_yds"), "f_brk": ("rush_yds", "combined_yds", "rec_yds", "receptions")},
    "pfr_tackling": {"f_def_mt": ("rush_yds", "combined_yds", "rec_yds"), "f_def_yaco": ("rush_yds", "combined_yds")},
    "pfr_coverage": {"f_def_cov": ("rec_yds", "receptions", "pass_yds"), "f_def_cov_active": ("rec_yds", "receptions", "pass_yds")},
}


def _roll_prior(df, by, cols, n):
    """Sum of each col over the previous n rows within `by` (rows sorted by ord), excluding the current row."""
    df = df.sort_values(by + ["ord"]) if isinstance(by, list) else df
    g = df.groupby(by)
    return pd.DataFrame({c: g[c].transform(lambda x: x.shift(1).rolling(n, min_periods=1).sum()) for c in cols}, index=df.index).fillna(0)


def pfr_features(A: pd.DataFrame, seasons=(2024, 2025, 2026), first_season_for_league=2024) -> pd.DataFrame:
    """Add the PFR feature columns to A (rows keyed by game_id, player_id, team, opp, market, ord)."""
    from . import pfr_adv as P
    A = A.copy()
    off = pd.concat([P.offense_games(s) for s in seasons], ignore_index=True).dropna(subset=["gsis_id"])
    off = off.groupby(["game_id", "season", "week", "team", "opp", "gsis_id"], as_index=False)[
        ["carries", "ybc", "yaco", "rush_brk", "rec_brk"]].sum(min_count=1).fillna(0)
    from . import pbp_log as PL
    box = []
    for s in seasons:
        pp = PL.load_season(s, columns=["game_id", "receiver_player_id", "complete_pass"])
        box.append(pp[pp.complete_pass == 1].groupby(["game_id", "receiver_player_id"]).size().rename("receptions").reset_index()
                   .rename(columns={"receiver_player_id": "player_id"}))
    box = pd.concat(box, ignore_index=True)
    off = off.merge(box.rename(columns={"player_id": "gsis_id"}), on=["game_id", "gsis_id"], how="left").fillna({"receptions": 0})
    off["ord"] = order(off.season, off.week)
    off["brk"] = off.rush_brk + off.rec_brk
    off["touch"] = off.carries + off.receptions
    lg0 = off[off.season == first_season_for_league]
    lg_yaco = lg0.yaco.sum() / max(lg0.carries.sum(), 1)
    lg_brk = lg0.brk.sum() / max(lg0.touch.sum(), 1)
    off = off.sort_values(["gsis_id", "ord"])
    r = _roll_prior(off, "gsis_id", ["yaco", "carries", "brk", "touch"], 12)
    off["f_yaco"] = (r.yaco + 25 * lg_yaco) / (r.carries + 25) - lg_yaco
    off["f_brk"] = ((r.brk + 40 * lg_brk) / (r.touch + 40) - lg_brk) * 100   # broken tackles per 100 touches vs league
    A = A.merge(off[["game_id", "gsis_id", "f_yaco", "f_brk"]].rename(columns={"gsis_id": "player_id"}),
                on=["game_id", "player_id"], how="left")

    # opponent tackling: missed-tackle rate and yards after contact allowed, rolling 6 games before this one
    dteam = pd.concat([P.team_defense_games(s) for s in seasons], ignore_index=True)
    ya = off.groupby(["game_id", "opp"], as_index=False)[["yaco", "carries"]].sum().rename(columns={"opp": "team"})
    dteam = dteam.merge(ya, on=["game_id", "team"], how="left").fillna({"yaco": 0, "carries": 0})
    dteam["ord"] = order(dteam.season, dteam.week)
    l0 = dteam[dteam.season == first_season_for_league]
    lg_mt = l0.missed_tackles.sum() / max((l0.missed_tackles + l0.tackles).sum(), 1)
    lg_cov = l0.cov_yds.sum() / max(l0.cov_tgt.sum(), 1)
    dteam = dteam.sort_values(["team", "ord"])
    r = _roll_prior(dteam, "team", ["missed_tackles", "tackles", "yaco", "carries", "cov_yds", "cov_tgt"], 6)
    dteam["f_def_mt"] = ((r.missed_tackles + 60 * lg_mt) / (r.missed_tackles + r.tackles + 60) - lg_mt) * 100
    dteam["f_def_yaco"] = (r.yaco + 60 * lg_yaco) / (r.carries + 60) - lg_yaco
    dteam["f_def_cov"] = (r.cov_yds + 60 * lg_cov) / (r.cov_tgt + 60) - lg_cov

    # coverage of the defenders who actually played this game (their own prior yds/target, last 16 games)
    dd = pd.concat([P.defense_games(s) for s in seasons], ignore_index=True)
    dd["ord"] = order(dd.season, dd.week)
    dd = dd.sort_values(["pfr_player_id", "ord"])
    rd = _roll_prior(dd, "pfr_player_id", ["cov_yds", "cov_tgt"], 16)
    dd["p_yds"], dd["p_tgt"] = rd.cov_yds, rd.cov_tgt
    act = dd.groupby(["game_id", "team"], as_index=False)[["p_yds", "p_tgt"]].sum()
    act["f_def_cov_active"] = (act.p_yds + 60 * lg_cov) / (act.p_tgt + 60) - lg_cov
    dteam = dteam.merge(act[["game_id", "team", "f_def_cov_active"]], on=["game_id", "team"], how="left")
    A = A.merge(dteam[["game_id", "team", "f_def_mt", "f_def_yaco", "f_def_cov", "f_def_cov_active"]].rename(columns={"team": "opp"}),
                on=["game_id", "opp"], how="left")
    for grp in PFR_MARKETS.values():
        for c, mks in grp.items():
            A[c] = np.where(A.market.isin(mks), A[c].astype(float), np.nan)
    cols = [c for g in PFR_GROUPS.values() for c in g]
    A[cols] = A[cols].astype(float).fillna(0.0)
    return A
