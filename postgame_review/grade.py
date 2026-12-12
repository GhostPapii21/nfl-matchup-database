"""Step 1 of the loop: grade every pre-game projection against the outcome and the book.

One row per (game, player or team, market). Markets:
  rec_yds, receptions, rush_yds, pass_yds, combined_yds (rush+rec), anytime_td,
  spread (team margin), total (game points).

Projection = sim_v7 mc quantile grid from the walk-forward backtest (cutoff
before the week's first kickoff). Book line = FanDuel main line, last pre-KO
quote (receiving yards, receptions, rushing yards only; we have no saved book
prices for passing yards, anytime TD or combined yards, see README "Data gaps").
Spread/total line = nflverse closing consensus (spread_line / total_line).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import boxscore as B
from . import combined_yards as CY
from . import data as D

PLAYER_MARKETS = ["rec_yds", "receptions", "rush_yds", "pass_yds"]
K = {"rec_yds": 10.0, "receptions": 1.0, "rush_yds": 10.0, "pass_yds": 30.0, "combined_yds": 10.0}
RNG = np.random.default_rng(7)


def qgrid(q):
    return np.linspace(0, 1, len(q))


def q_at(q, p):
    return float(np.interp(p, qgrid(q), q))


def p_ge(q, t):
    """P(X >= t) from a sorted quantile grid (t like 49.5 -> P(X>=50))."""
    q = np.asarray(q, float)
    return float(np.mean(q >= t - 1e-9)) if len(q) > 50 else float(1 - np.interp(t - 1e-9, q, qgrid(q), left=0, right=1))


def _sum_grid(a, b, n=605):
    """Distribution of A+B assuming independence, returned as a quantile grid."""
    s = np.add.outer(np.asarray(a)[::5], np.asarray(b)[::5]).ravel()
    return np.quantile(s, np.linspace(0, 1, n))


def _diff_grid(a, b, n=605):
    s = np.subtract.outer(np.asarray(a)[::5], np.asarray(b)[::5]).ravel()
    return np.quantile(s, np.linspace(0, 1, n))


def engine_rows() -> pd.DataFrame:
    e = D.engines()
    e = e[e.week.notna()].copy()
    e["season"] = e.season.astype(int)
    e["week"] = e.week.astype(int)
    return e


def _box(season):
    return B.player_games(season)


def build(paired_draws: pd.DataFrame | None = None) -> pd.DataFrame:
    """Build player/team grades. Combined yards require paired trial evidence.

    Historical marginal quantile grids do not encode rushing/receiving
    dependence. They are therefore not combined. Supply an immutable paired
    archive (or POSTGAME_PAIRED_DRAWS) to produce combined-yards grades.
    """
    e = engine_rows()
    rows = []
    box = {s: _box(s).drop_duplicates(["game_id", "player_id"]).set_index(["game_id", "player_id"]) for s in (2025, 2026)}
    paired = D.paired_player_draws() if paired_draws is None else paired_draws
    paired_rows = CY.forecast_rows(paired) if paired is not None and len(paired) else pd.DataFrame()
    paired_by_key = {}
    for row in paired_rows.itertuples():
        key = (row.game_id, row.player_id)
        if key in paired_by_key:
            raise ValueError(f"ambiguous paired combined forecast for {key}: multiple executions")
        paired_by_key[key] = row
    keyed = {(r.game_id, r.player_id, r.market): r for r in e.itertuples()}
    players = e[e.market.isin(PLAYER_MARKETS + ["rec_td", "rush_td"])][["season", "week", "game_id", "team", "player_id"]].drop_duplicates(["game_id", "player_id"])
    for p in players.itertuples():
        bx = box[p.season]
        act = bx.loc[(p.game_id, p.player_id)] if (p.game_id, p.player_id) in bx.index else None
        if isinstance(act, pd.DataFrame):
            act = act.iloc[0]

        def actual(col, fallback_mk=None):
            if act is not None:
                return float(act[col])
            r = keyed.get((p.game_id, p.player_id, fallback_mk))
            return float(r.actual) if r is not None and r.actual == r.actual else 0.0
        base = dict(season=p.season, week=p.week, game_id=p.game_id, team=p.team, player_id=p.player_id,
                    opp=None if act is None else act["opp"], played=act is not None)
        for mk in PLAYER_MARKETS:
            r = keyed.get((p.game_id, p.player_id, mk))
            if r is None:
                continue
            q = np.sort(r.mc_q)
            vol_mk = {"rec_yds": "targets", "receptions": "targets", "rush_yds": "rush_att", "pass_yds": "pass_att"}[mk]
            v = keyed.get((p.game_id, p.player_id, vol_mk))
            rows.append({**base, "market": mk, "q": q, "proj_med": q_at(q, .5), "proj_p10": q_at(q, .1),
                         "proj_p90": q_at(q, .9), "proj_mean": float(np.mean(q)),
                         "vol_proj": None if v is None else float(np.median(v.mc_q)),
                         "actual": actual({"rec_yds": "rec_yds", "receptions": "receptions", "rush_yds": "rush_yds",
                                           "pass_yds": "pass_yds"}[mk], mk)})
        paired_row = paired_by_key.get((p.game_id, p.player_id))
        if paired_row is not None and act is not None and np.isfinite([act["rec_yds"], act["rush_yds"]]).all():
            q = np.sort(np.asarray(paired_row.q, dtype=float))
            rows.append({**base, "market": "combined_yds", "q": q, "proj_med": q_at(q, .5), "proj_p10": q_at(q, .1),
                         "proj_p90": q_at(q, .9), "proj_mean": float(np.mean(paired_row.draws)), "vol_proj": None,
                         "actual": float(act["rec_yds"] + act["rush_yds"]), "paired_draws": paired_row.draws,
                         "paired_trial_count": int(paired_row.trial_count), "paired_execution_id": paired_row.execution_id,
                         "forecast_at": paired_row.forecast_at, "source_cutoff": paired_row.source_cutoff,
                         "paired_seed": int(paired_row.seed), "paired_input_hash": paired_row.input_hash,
                         "paired_code_sha": paired_row.code_sha})
        ptd = []
        for mk in ("rec_td", "rush_td"):
            r = keyed.get((p.game_id, p.player_id, mk))
            if r is not None:
                ptd.append(p_ge(np.sort(r.mc_q), 0.5))
        if ptd:
            pa = 1 - np.prod([1 - x for x in ptd])
            rows.append({**base, "market": "anytime_td", "q": None, "proj_med": pa, "proj_p10": None, "proj_p90": None,
                         "proj_mean": pa, "vol_proj": None,
                         "actual": float(act["any_td"]) if act is not None else 0.0})
    G = pd.DataFrame(rows)
    G = G.merge(_lines(), on=["game_id", "player_id", "market"], how="left")
    G = G.drop_duplicates(["game_id", "player_id", "market"]).reset_index(drop=True)
    G = pd.concat([G, team_markets(e)], ignore_index=True)
    return finish(G)


def _lines() -> pd.DataFrame:
    L = D.fd_main_lines()
    nm = D.name_to_id()
    L["player_id"] = [nm.get((s, k)) for s, k in zip(L.season, L.nkey)]
    L = L[L.player_id.notna() & L.mk.notna()]
    out = L.rename(columns={"mk": "market_key"})[["game_id", "player_id", "market_key", "line", "over", "under", "nv_over"]]
    return out.rename(columns={"market_key": "market", "over": "over_price", "under": "under_price"}).assign(line_src="fanduel_main")


def team_markets(e: pd.DataFrame) -> pd.DataFrame:
    tp = e[e.market == "team_points"]
    g = D.games().set_index("game_id")
    rows = []
    for gid, grp in tp.groupby("game_id"):
        if gid not in g.index or len(grp) != 2:
            continue
        gr = g.loc[gid]
        if pd.isna(gr.home_score):
            continue
        h = grp[grp.team == gr.home_team]
        a = grp[grp.team == gr.away_team]
        if h.empty or a.empty:
            continue
        qh, qa = np.sort(h.iloc[0].mc_q), np.sort(a.iloc[0].mc_q)
        base = dict(season=int(gr.season), week=int(gr.week), game_id=gid, played=True)
        m = _diff_grid(qh, qa)
        rows.append({**base, "team": gr.home_team, "opp": gr.away_team, "player_id": gr.home_team, "market": "spread",
                     "q": m, "proj_med": float(np.mean(m)), "proj_p10": q_at(m, .1), "proj_p90": q_at(m, .9),
                     "proj_mean": float(np.mean(m)), "actual": float(gr.home_score - gr.away_score),
                     "line": float(gr.spread_line), "line_src": "nflverse_close", "nv_over": 0.5})
        t = _sum_grid(qh, qa)
        rows.append({**base, "team": gr.home_team, "opp": gr.away_team, "player_id": gid, "market": "total",
                     "q": t, "proj_med": q_at(t, .5), "proj_p10": q_at(t, .1), "proj_p90": q_at(t, .9),
                     "proj_mean": float(np.mean(t)), "actual": float(gr.home_score + gr.away_score),
                     "line": float(gr.total_line), "line_src": "nflverse_close", "nv_over": 0.5})
    return pd.DataFrame(rows)


def finish(G: pd.DataFrame) -> pd.DataFrame:
    G["err"] = G.actual - G.proj_med
    has = G.line.notna()
    G["p_over"] = np.nan
    for i in G.index[has & G.q.notna()]:
        q = G.at[i, "q"]
        G.at[i, "p_over"] = p_ge(q, G.at[i, "line"] + 1e-6)
    if "paired_draws" in G:
        for i in G.index[has & G.paired_draws.notna()]:
            draws = G.at[i, "paired_draws"]
            line = G.at[i, "line"]
            G.at[i, "p_over"] = float(np.mean(draws > line))
            G.at[i, "p_under"] = float(np.mean(draws < line))
            G.at[i, "p_push"] = float(np.mean(draws == line))
        G = G.drop(columns="paired_draws")
    td = has & (G.market == "anytime_td")
    G.loc[td, "p_over"] = G.loc[td, "proj_med"]          # P(scores) vs the book's yes price
    G["over_hit"] = np.where(has, np.where(G.actual > G.line, 1.0, np.where(G.actual < G.line, 0.0, np.nan)), np.nan)
    G["model_side"] = np.where(has, np.where(G.p_over >= .5, "over", "under"), None)
    G["model_side_hit"] = np.where(G.over_hit.notna(), np.where(G.model_side == "over", G.over_hit, 1 - G.over_hit), np.nan)
    # outcome class: did the player blow through the model's range?
    rng = G.proj_p10.notna()
    G["outcome_class"] = "in_range"
    G.loc[rng & (G.actual >= G.proj_p90) & (G.actual > G.proj_med + 1), "outcome_class"] = "breakout"
    G.loc[rng & (G.actual <= G.proj_p10) & (G.actual < G.proj_med - 1), "outcome_class"] = "dud"
    G.loc[G.market == "anytime_td", "outcome_class"] = np.where(G.loc[G.market == "anytime_td", "actual"] > 0, "scored", "no_td")
    return G
