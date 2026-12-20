"""Team scoring, closing-line ATS / over-under records, splits, opponent adjustment and
hypothetical alternate thresholds, point-in-time.

Two kinds of line appear and are never mixed:
- ``historical_closing_line``: the line each past game actually closed at (nflverse reported close).
- ``hypothetical_threshold``: a number we choose (alt spread / alt total) applied to past results.
  It was not necessarily offered by any book for those games.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from analytics.week_intel import data

KEY_SPREADS = (1.5, 2.5, 3.5, 6.5, 7.5, 10.5)
TOTAL_OFFSETS = (-7, -4, -3, 3, 4, 7)
SHRINK_GAMES = 3.0  # opponent averages shrink toward league mean with this many pseudo-games


def _rec(wins, losses, pushes) -> dict:
    n = wins + losses
    return {"w": int(wins), "l": int(losses), "p": int(pushes),
            "pct": round(wins / n, 3) if n else None}


def ats_flags(margin: pd.Series, team_spread: pd.Series) -> pd.Series:
    """+1 cover, -1 loss, 0 push, NaN no line. team_spread is the team's own line (-3 = favored by 3)."""
    v = margin + team_spread
    return np.sign(v).where(team_spread.notna())


def ou_flags(total: pd.Series, line: pd.Series) -> pd.Series:
    return np.sign(total - line).where(line.notna())


def opponent_adjusted(tg: pd.DataFrame) -> pd.DataFrame:
    """For each team-game: points scored minus what the opponent allowed per game BEFORE that game
    (same season, shrunk to the league mean), and points allowed minus what the opponent scored."""
    tg = tg.sort_values("kickoff_ts").copy()
    out_off, out_def = [], []
    for season, s in tg.groupby("season", sort=False):
        s = s.sort_values("kickoff_ts")
        for _, r in s.iterrows():
            prior = s[s.avail_ts <= r.kickoff_ts]
            lg_pts = prior.pf.mean() if len(prior) else np.nan
            opp = prior[prior.team == r.opp]
            n = len(opp)
            if np.isnan(lg_pts):
                out_off.append(np.nan); out_def.append(np.nan); continue
            opp_allowed = (opp.pa.sum() + SHRINK_GAMES * lg_pts) / (n + SHRINK_GAMES)
            opp_scored = (opp.pf.sum() + SHRINK_GAMES * lg_pts) / (n + SHRINK_GAMES)
            out_off.append(r.pf - opp_allowed)
            out_def.append(r.pa - opp_scored)
    tg["adj_off"] = out_off
    tg["adj_def"] = out_def
    return tg


def summarize(w: pd.DataFrame) -> dict:
    if w.empty:
        return {"n": 0}
    ats = ats_flags(w.margin, w.team_spread)
    ou = ou_flags(w.game_total, w.total_line)
    return {
        "n": int(len(w)),
        "games": w.game_id.tolist(),
        "points_for_pg": round(w.pf.mean(), 2), "points_against_pg": round(w.pa.mean(), 2),
        "game_total_pg": round(w.game_total.mean(), 2), "margin_pg": round(w.margin.mean(), 2),
        "points_for_median": float(w.pf.median()), "points_against_median": float(w.pa.median()),
        "su": _rec((w.margin > 0).sum(), (w.margin < 0).sum(), (w.margin == 0).sum()),
        "closing_spread_avg": round(w.team_spread.mean(), 2) if w.team_spread.notna().any() else None,
        "closing_total_avg": round(w.total_line.mean(), 2) if w.total_line.notna().any() else None,
        "ats": _rec((ats == 1).sum(), (ats == -1).sum(), (ats == 0).sum()),
        "ats_margin_pg": round((w.margin + w.team_spread).mean(), 2) if w.team_spread.notna().any() else None,
        "ou": {"over": int((ou == 1).sum()), "under": int((ou == -1).sum()), "push": int((ou == 0).sum())},
        "total_vs_close_pg": round((w.game_total - w.total_line).mean(), 2) if w.total_line.notna().any() else None,
        "opp_adjusted": {
            "off_pts_vs_opp_allowed_pg": round(w.adj_off.mean(), 2) if w.adj_off.notna().any() else None,
            "def_pts_vs_opp_scored_pg": round(w.adj_def.mean(), 2) if w.adj_def.notna().any() else None,
            "method": f"points minus opponent same-season per-game average known before kickoff, shrunk {SHRINK_GAMES:g} games to league mean",
        },
        "line_kind": "historical_closing_line",
        "line_source": data.LINE_SOURCE,
    }


def thresholds(w: pd.DataFrame, spread_thresholds, total_thresholds) -> dict:
    """Hypothetical alternate lines applied to past results in window ``w``."""
    sp, to = [], []
    for t in spread_thresholds:
        v = w.margin + t
        sp.append({"team_line": t, "cover": int((v > 0).sum()), "fail": int((v < 0).sum()),
                   "push": int((v == 0).sum()), "n": int(len(w))})
    for t in total_thresholds:
        v = w.game_total - t
        to.append({"total": t, "over": int((v > 0).sum()), "under": int((v < 0).sum()),
                   "push": int((v == 0).sum()), "n": int(len(w))})
    return {"line_kind": "hypothetical_threshold",
            "note": "Thresholds applied to final scores. Not lines any book necessarily offered for these games.",
            "spread": sp, "total": to}


def default_thresholds(team_spread, total) -> tuple[list[float], list[float]]:
    sp = set()
    if team_spread is not None and not pd.isna(team_spread):
        sp |= {team_spread, team_spread - 3, team_spread + 3, team_spread - 7, team_spread + 7}
    sp |= {s * k for s in KEY_SPREADS for k in (-1, 1)}
    to = set()
    if total is not None and not pd.isna(total):
        to |= {total} | {total + o for o in TOTAL_OFFSETS}
    return sorted(sp), sorted(to)


def team_block(team: str, season: int, as_of, tg_adj: pd.DataFrame, spread_thresholds, total_thresholds) -> dict:
    mine = tg_adj[(tg_adj.team == team) & (tg_adj.avail_ts <= pd.Timestamp(as_of))].sort_values("kickoff_ts")
    cur = mine[mine.season == season]
    reg_cur = cur[cur.game_type == "REG"]
    windows = {"last5": mine.tail(5), "last10": mine.tail(10), "season": reg_cur}
    block = {"windows": {k: summarize(v) for k, v in windows.items()}}
    block["splits"] = {
        "season_home": summarize(reg_cur[reg_cur.is_home]),
        "season_away": summarize(reg_cur[~reg_cur.is_home]),
        "last10_home": summarize(mine.tail(10)[mine.tail(10).is_home]),
        "last10_away": summarize(mine.tail(10)[~mine.tail(10).is_home]),
        "season_favored": summarize(reg_cur[reg_cur.team_spread < 0]),
        "season_underdog": summarize(reg_cur[reg_cur.team_spread > 0]),
    }
    block["thresholds"] = {k: thresholds(v, spread_thresholds, total_thresholds)
                           for k, v in (("last10", mine.tail(10)), ("season", reg_cur))}
    block["game_log"] = [
        {"game_id": r.game_id, "season": int(r.season), "week": int(r.week), "opp": r.opp,
         "home": bool(r.is_home), "pf": int(r.pf), "pa": int(r.pa), "margin": int(r.margin),
         "game_total": int(r.game_total),
         "closing_team_spread": None if pd.isna(r.team_spread) else float(r.team_spread),
         "closing_total": None if pd.isna(r.total_line) else float(r.total_line),
         "ats": None if pd.isna(r.team_spread) else int(np.sign(r.margin + r.team_spread)),
         "ou": None if pd.isna(r.total_line) else int(np.sign(r.game_total - r.total_line)),
         "adj_off": None if pd.isna(r.adj_off) else round(float(r.adj_off), 2),
         "adj_def": None if pd.isna(r.adj_def) else round(float(r.adj_def), 2),
         "known_at_utc": r.avail_ts.isoformat()}
        for r in mine.tail(10).itertuples()]
    return block
