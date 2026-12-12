"""Walk-forward test of every causal edge type, with a control group.

For each 2026 week W, the blueprint is rebuilt as of one minute before W's
first kickoff (so it holds only games that ended earlier), the reasoner fires
its edges for each game, and each edge is graded on the subject's actual game
vs the subject's own trailing mean in that blueprint.

Hit rates alone mislead: yardage is right-skewed, so "under his mean" happens
well over 50% of the time for any player. Every edge type is therefore compared
with a CONTROL: the same direction on all eligible subjects in the same games
that did not fire. lift = hit_rate - control_rate.

Split: development = 2025 weeks 5-18 (with --with-2025) + 2026 weeks 5-9
(thresholds were set by reasoning, not fit, but this is where we look);
held-out = 2026 weeks 10-13 (looked at once). An edge type
"holds" only when lift > 0 in both and the held-out one-sided z >= 1.28
(~90%). Everything else gets weight 0 in the reasoner.

Known compromises (stated, not hidden):
- Wind uses the game-time weather string as the forecast stand-in.
- Grading is conditional on the player recording a stat (inactive players
  can't be graded); the schedule's listed starting QB is used.

    python -m reasoning.edge_backtest --with-2025 --out reasoning/edge_reliability.json
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict

import numpy as np
import pandas as pd

from analytics import pit_data as D
from analytics.learning_blueprint import Blueprint, player_games
from reasoning.matchup_reasoner import EDGE_TYPES, reason_game

DEV = range(5, 10)
HELD = range(10, 14)


def game_ctx(row, bp, plays_game: pd.DataFrame | None = None, wind=None, indoor=None) -> dict:
    home, away = D.TEAM_ALIAS.get(row["home_team"], row["home_team"]), D.TEAM_ALIAS.get(row["away_team"],
                                                                                         row["away_team"])
    sl = row.get("spread_line")
    spread_for = {}
    if sl is not None and not pd.isna(sl):
        spread_for = {home: -float(sl), away: float(sl)}
    if plays_game is not None and len(plays_game) and wind is None:
        wind = plays_game.wx_wind.dropna().iloc[0] if plays_game.wx_wind.notna().any() else None
        indoor = bool(plays_game.indoor.iloc[0])
    if indoor is None:
        indoor = str(row.get("roof")) in ("dome", "closed")
    qb_ids = {}
    for team, col in ((home, "home_qb_name"), (away, "away_qb_name")):
        q = bp.team_qb(team, row.get(col) if isinstance(row.get(col), str) else None)
        if q:
            qb_ids[team] = q
    return {"game_id": row["game_id"], "home": home, "away": away, "spread_for": spread_for,
            "wind_mph": wind, "indoor": indoor, "qb_ids": qb_ids, "total": row.get("total_line"),
            "kickoff_ts": row["kickoff_ts"]}


def _baseline(bp, subject, stat):
    if stat == "plays":
        t = bp.recall("team", subject)
        return t.get("plays_per_game") if t else None
    p = bp.layers["players"].get(subject)
    return p["mean"].get(stat) if p else None


def _actual(pg, plays_g, subject, stat):
    if stat == "plays":
        x = plays_g[(plays_g.posteam == subject) & plays_g.play_type.isin(["pass", "run"])]
        return float(len(x)) if len(x) else None
    r = pg[pg.gsis == subject]
    if not len(r):
        return None
    return float(r[stat].iloc[0])


def _controls(bp, ctx, kind, pg, plays_g):
    """Eligible subjects for this edge type in this game (fired or not)."""
    role = EDGE_TYPES[kind][0]
    teams = (ctx["home"], ctx["away"])
    if role == "qb":
        return list(ctx["qb_ids"].values())
    if role == "team":
        return list(teams)
    if role == "receiver":
        return [rid for rid, r in bp.layers["spatial"]["receivers"].items()
                if r["team"] in teams and (r.get("target_share_of_team_att") or 0) >= 0.12]
    if role == "rusher":
        return [g for g, p in bp.layers["players"].items()
                if p["team"] in teams and p.get("pos") == "RB" and (p["last4"]["carries"] or 0) >= 8]
    return []


def run(weeks=range(5, 14), season: int = 2026, summarize_out: bool = True):
    plays = D.plays_season(season)
    g = D.games()
    g = g[(g.season == season) & (g.game_type == "REG")]
    rows = []
    weather = None
    for w in weeks:
        wk = g[g.week == w]
        if wk.empty:
            continue
        as_of = wk.kickoff_ts.min() - pd.Timedelta(minutes=1)
        bp = Blueprint.build(as_of, season=season, with_weather=weather is None)
        if weather is None:
            weather = bp.layers["weather"]     # built at this run's earliest as_of: conservative
        bp.layers["weather"] = weather          # built at the earliest as_of: conservative
        pw = plays[plays.week == w]
        pg = player_games(pw)
        n_edges = 0
        for row in wk.to_dict("records"):
            plays_g = pw[pw.game_id == row["game_id"]]
            if plays_g.empty:
                continue
            ctx = game_ctx(row, bp, plays_g)
            edges = reason_game(bp, ctx, rel={})
            n_edges += len(edges)
            fired = defaultdict(set)
            for e in edges:
                fired[e.kind].add(e.subject)
                base, act = _baseline(bp, e.subject, e.effect_stat), _actual(pg, plays_g, e.subject, e.effect_stat)
                if base is None or act is None or act == base:
                    continue
                rows.append({"season": season, "week": w, "game_id": row["game_id"], "kind": e.kind, "subject": e.subject,
                             "name": e.subject_name, "fired": True, "hit": (act - base) * e.direction > 0,
                             "strength": e.strength, "n": e.n})
            for kind in EDGE_TYPES:
                direction = EDGE_TYPES[kind][2]
                stat = EDGE_TYPES[kind][1]
                for s in _controls(bp, ctx, kind, pg, plays_g):
                    if s in fired[kind]:
                        continue
                    base, act = _baseline(bp, s, stat), _actual(pg, plays_g, s, stat)
                    if base is None or act is None or act == base:
                        continue
                    rows.append({"season": season, "week": w, "game_id": row["game_id"], "kind": kind, "subject": s, "name": s,
                                 "fired": False, "hit": (act - base) * direction > 0, "strength": 0, "n": 0})
        print(f"{season} week {w}: as_of {as_of.isoformat()} edges {n_edges} rows {len(rows)}", flush=True)
    df = pd.DataFrame(rows)
    return summarize(df) if summarize_out else df


def _is_dev(df):
    return (df.season < 2026) | df.week.isin(DEV)


def _split(df):
    f, c = df[df.fired], df[~df.fired]
    if not len(f) or not len(c):
        return {"n": int(len(f)), "hit_rate": float(f.hit.mean()) if len(f) else None,
                "control_n": int(len(c)), "control_rate": float(c.hit.mean()) if len(c) else None, "lift": None,
                "z": None}
    p1, p0 = f.hit.mean(), c.hit.mean()
    se = math.sqrt(p0 * (1 - p0) / len(f) + p0 * (1 - p0) / len(c)) or 1e-9
    return {"n": int(len(f)), "hit_rate": round(float(p1), 3), "control_n": int(len(c)),
            "control_rate": round(float(p0), 3), "lift": round(float(p1 - p0), 3), "z": round(float((p1 - p0) / se), 2)}


def summarize(df: pd.DataFrame) -> dict:
    out = {}
    for kind in EDGE_TYPES:
        k = df[df.kind == kind] if len(df) else df
        dev = _split(k[_is_dev(k)]) if len(k) else {"n": 0}
        held = _split(k[(k.season == 2026) & k.week.isin(HELD)]) if len(k) else {"n": 0}
        if held.get("n", 0) < 20 or dev.get("n", 0) < 20:
            verdict = "too_small"
        elif (dev.get("lift") or 0) > 0 and (held.get("lift") or 0) > 0 and (held.get("z") or 0) >= 1.28:
            verdict = "holds"
        elif (held.get("lift") or 0) <= 0:
            verdict = "fails"
        else:
            verdict = "not_significant"
        lift = dev.get("lift") or 0.0
        n = dev.get("n", 0)
        out[kind] = {"dev": dev, "held_out": held, "held_out_verdict": verdict,
                     # reasoner reads these: hits relative to the control (0.5 + lift)
                     "dev_n": n, "dev_hits": int(round((0.5 + lift) * n)),
                     "held_out_hit_rate": held.get("hit_rate"), "held_out_n": held.get("n", 0)}
    return {"schema": "edge-reliability/2", "dev": "2025 wk5-18 + 2026 wk5-9", "held_out": "2026 wk10-13",
            "edge_types": out, "rows": int(len(df))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--first-week", type=int, default=5)
    ap.add_argument("--last-week", type=int, default=13)
    ap.add_argument("--with-2025", action="store_true", help="add 2025 wk5-18 to the development set")
    a = ap.parse_args(argv)
    frames = []
    if a.with_2025:
        frames.append(run(range(5, 19), season=2025, summarize_out=False))
    frames.append(run(range(a.first_week, a.last_week + 1), season=2026, summarize_out=False))
    df = pd.concat(frames, ignore_index=True)
    df.to_csv(a.out.replace(".json", "_rows.csv"), index=False)
    res = summarize(df)
    json.dump(res, open(a.out, "w"), indent=1, default=str)
    for k, v in res["edge_types"].items():
        print(f"{k:22s} dev n={v['dev'].get('n')} lift={v['dev'].get('lift')}  "
              f"held n={v['held_out'].get('n')} lift={v['held_out'].get('lift')} z={v['held_out'].get('z')} "
              f"-> {v['held_out_verdict']}")


if __name__ == "__main__":
    main()
