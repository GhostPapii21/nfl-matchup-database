"""Quarter, half and coaching-state intelligence, point-in-time.

Second-quarter scoring is its own column (``q2_pf`` / ``q2_pa``) and is never folded into the
first-half columns; first half = Q1 + Q2 is computed separately. Second half = Q3 + Q4 (OT kept apart).

No first-half or quarter market lines exist in the repo for any season, so 1H "spreads" and
"totals" here are ``derived_threshold_not_market`` (half the full-game closing line, rounded to
the half point) or caller-supplied hypothetical thresholds. They are not book prices.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from analytics.week_intel import data
from analytics.week_intel.team import _rec

STATES = [(-99, -9, "trailing_9plus"), (-8, -1, "trailing_1to8"), (0, 0, "tied"),
          (1, 8, "leading_1to8"), (9, 99, "leading_9plus")]


def team_quarters(tg: pd.DataFrame) -> pd.DataFrame:
    """Attach per-period points for and against to team-game rows."""
    q = data.quarter_scores()
    me = q.rename(columns={"Q1": "q1_pf", "Q2": "q2_pf", "Q3": "q3_pf", "Q4": "q4_pf", "OT": "ot_pf",
                           "source": "period_source", "source_ref": "period_source_ref"})
    opp = q.rename(columns={"team": "opp", "Q1": "q1_pa", "Q2": "q2_pa", "Q3": "q3_pa", "Q4": "q4_pa",
                            "OT": "ot_pa"}).drop(columns=["source", "source_ref"])
    t = tg.merge(me, on=["game_id", "team"], how="left").merge(opp, on=["game_id", "opp"], how="left")
    t["h1_pf"] = t.q1_pf + t.q2_pf
    t["h1_pa"] = t.q1_pa + t.q2_pa
    t["h2_pf"] = t.q3_pf + t.q4_pf
    t["h2_pa"] = t.q3_pa + t.q4_pa
    t["q2_margin"] = t.q2_pf - t.q2_pa
    t["h1_margin"] = t.h1_pf - t.h1_pa
    t["h2_margin"] = t.h2_pf - t.h2_pa
    t["h1_total"] = t.h1_pf + t.h1_pa
    t["has_periods"] = t.q1_pf.notna() & t.q1_pa.notna()
    return t


def half_line(x):
    if x is None or pd.isna(x):
        return None
    return float(np.sign(x) * np.floor(abs(x) + 0.5) / 2)


def summarize_periods(w: pd.DataFrame, h1_spread_thresholds=(), h1_total_thresholds=()) -> dict:
    w = w[w.has_periods]
    if w.empty:
        return {"n": 0}
    m = lambda c: round(float(w[c].mean()), 2)
    out = {
        "n": int(len(w)), "games": w.game_id.tolist(),
        "period_sources": sorted(w.period_source.dropna().unique().tolist()),
        "q1": {"pf_pg": m("q1_pf"), "pa_pg": m("q1_pa"), "total_pg": round(float((w.q1_pf + w.q1_pa).mean()), 2),
               "won": _rec((w.q1_pf > w.q1_pa).sum(), (w.q1_pf < w.q1_pa).sum(), (w.q1_pf == w.q1_pa).sum()),
               "scored_in": int((w.q1_pf > 0).sum())},
        "q2": {"pf_pg": m("q2_pf"), "pa_pg": m("q2_pa"), "total_pg": round(float((w.q2_pf + w.q2_pa).mean()), 2),
               "margin_pg": m("q2_margin"),
               "won": _rec((w.q2_margin > 0).sum(), (w.q2_margin < 0).sum(), (w.q2_margin == 0).sum()),
               "scored_in": int((w.q2_pf > 0).sum()),
               "note": "Second quarter alone (not cumulative first half)."},
        "first_half": {"pf_pg": m("h1_pf"), "pa_pg": m("h1_pa"), "total_pg": m("h1_total"), "margin_pg": m("h1_margin"),
                       "halftime": _rec((w.h1_margin > 0).sum(), (w.h1_margin < 0).sum(), (w.h1_margin == 0).sum()),
                       "share_of_game_points": round(float(w.h1_total.sum() / max(1, w.game_total.sum())), 3)},
        "second_half": {"pf_pg": m("h2_pf"), "pa_pg": m("h2_pa"), "margin_pg": m("h2_margin"),
                        "won": _rec((w.h2_margin > 0).sum(), (w.h2_margin < 0).sum(), (w.h2_margin == 0).sum()),
                        "adjustment_pg": round(float((w.h2_margin - w.h1_margin).mean()), 2),
                        "adjustment_note": "2H margin minus 1H margin; positive = team outscores its first half after the break"},
        "ot_games": int(((w.ot_pf + w.ot_pa) > 0).sum()),
    }
    by_state = {}
    for name, mask in (("leading", w.h1_margin > 0), ("trailing", w.h1_margin < 0), ("tied", w.h1_margin == 0)):
        s = w[mask]
        by_state[name] = {"n": int(len(s)),
                          "h2_margin_pg": round(float(s.h2_margin.mean()), 2) if len(s) else None,
                          "h2_pf_pg": round(float(s.h2_pf.mean()), 2) if len(s) else None,
                          "h2_pa_pg": round(float(s.h2_pa.mean()), 2) if len(s) else None,
                          "won_game": int((s.margin > 0).sum())}
    out["second_half_by_halftime_state"] = by_state
    # 1H derived thresholds (half of each game's own close) and caller thresholds
    d_sp = w.team_spread.map(half_line)
    d_to = w.total_line.map(half_line)
    v = w.h1_margin + d_sp
    vt = w.h1_total - d_to
    out["first_half_vs_derived_lines"] = {
        "line_kind": "derived_threshold_not_market",
        "method": "each past game's full-game closing spread and total halved, rounded to 0.5",
        "spread": _rec((v > 0).sum(), (v < 0).sum(), (v == 0).sum()),
        "total": {"over": int((vt > 0).sum()), "under": int((vt < 0).sum()), "push": int((vt == 0).sum())},
    }
    out["first_half_thresholds"] = {
        "line_kind": "hypothetical_threshold",
        "spread": [{"team_line": t, "cover": int(((w.h1_margin + t) > 0).sum()), "fail": int(((w.h1_margin + t) < 0).sum()),
                    "push": int(((w.h1_margin + t) == 0).sum()), "n": int(len(w))} for t in h1_spread_thresholds],
        "total": [{"total": t, "over": int((w.h1_total > t).sum()), "under": int((w.h1_total < t).sum()),
                   "push": int((w.h1_total == t).sum()), "n": int(len(w))} for t in h1_total_thresholds],
    }
    return out


def quarter_block(team: str, season: int, as_of, tq: pd.DataFrame, h1_sp=(), h1_to=()) -> dict:
    mine = tq[(tq.team == team) & (tq.avail_ts <= pd.Timestamp(as_of))].sort_values("kickoff_ts")
    reg = mine[(mine.season == season) & (mine.game_type == "REG")]
    return {"windows": {"last5": summarize_periods(mine.tail(5), h1_sp, h1_to),
                        "last10": summarize_periods(mine.tail(10), h1_sp, h1_to),
                        "season": summarize_periods(reg, h1_sp, h1_to)},
            "game_log": [{"game_id": r.game_id, "q1": [r.q1_pf, r.q1_pa], "q2": [r.q2_pf, r.q2_pa],
                          "h1": [r.h1_pf, r.h1_pa], "h2": [r.h2_pf, r.h2_pa], "ot": [r.ot_pf, r.ot_pa],
                          "source": r.period_source}
                         for r in mine.tail(10).itertuples() if r.has_periods]}


# ---------------------------------------------------------------- coaching by score state
def _state(sd: pd.Series) -> pd.Series:
    out = pd.Series(index=sd.index, dtype=object)
    for lo, hi, name in STATES:
        out[(sd >= lo) & (sd <= hi)] = name
    return out


def coaching_frame(p: pd.DataFrame) -> pd.DataFrame:
    p = p[p.posteam.notna() & p.score_differential.notna()].copy()
    p["state"] = _state(p.score_differential)
    gsr = p.game_seconds_remaining
    two_min = ((p.qtr == 2) & (gsr - 1800 <= 120)) | ((p.qtr == 4) & (gsr <= 120))
    early = p.down.isin([1, 2]) & ~two_min & (p.qb_kneel.fillna(0) == 0) & (p.qb_spike.fillna(0) == 0) \
        & p.play_type.isin(["pass", "run"])
    p["early_play"] = early
    p["early_db"] = early & (p.qb_dropback.fillna(0) == 1)
    fourth = (p.down == 4) & p.play_type.isin(["pass", "run", "punt", "field_goal"]) & (p.ydstogo <= 5)
    p["fourth_decision"] = fourth
    p["fourth_go"] = fourth & p.play_type.isin(["pass", "run"])
    return p


def coaching_block(team: str, plays: pd.DataFrame, as_of, last_n_games=None) -> dict:
    p = plays[plays.avail_ts <= pd.Timestamp(as_of)]
    lg = coaching_frame(p)
    mine = lg[lg.posteam == team]
    if last_n_games:
        keep = mine.drop_duplicates("game_id").sort_values("kickoff_ts").game_id.tail(last_n_games)
        mine = mine[mine.game_id.isin(keep)]
    out = {"games": int(mine.game_id.nunique()), "states": {},
           "definitions": {"early_down_pass_rate": "dropbacks / plays on 1st-2nd down, outside the last 2 min of each half, no kneels/spikes",
                           "fourth_go_rate": "go-for-it / (go + punt + FG) on 4th and 5 or less",
                           "state": "offense score differential at the snap"}}
    for _, _, name in STATES:
        s, l = mine[mine.state == name], lg[lg.state == name]
        ep, lp = int(s.early_play.sum()), int(l.early_play.sum())
        fd = int(s.fourth_decision.sum())
        rate = s.early_db.sum() / ep if ep else None
        lrate = l.early_db.sum() / lp if lp else None
        out["states"][name] = {
            "early_down_plays": ep,
            "early_down_pass_rate": round(float(rate), 3) if rate is not None else None,
            "league_early_down_pass_rate": round(float(lrate), 3) if lrate is not None else None,
            "pass_rate_vs_league": round(float(rate - lrate), 3) if rate is not None and lrate is not None else None,
            "fourth_short_decisions": fd,
            "fourth_go_rate": round(float(s.fourth_go.sum() / fd), 3) if fd else None,
        }
    return out
