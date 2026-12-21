"""Grade frozen slips from several models (Claude, Grok, ChatGPT, ...) on the same game(s) with ESPN box scores.

Input CSV, one row per leg (see rico_slips/data/model_slips_2026-12-21_NE_KC.csv):
    model, slip_id, frozen_utc, game (AWAY_HOME), player, team, market, threshold, side, fd_odds, our_prob
markets: receptions, rec_yds, rush_yds, pass_yds, rush_rec_yds, td_anytime (threshold 1),
         moneyline (player = team abbr), spread (threshold = that team's line, e.g. -10.5),
         total (player = "game").
"over" hits when actual >= threshold (thresholds are written as FanDuel's "X+" number, e.g. 60 for 60+).

    python -m rico_slips.grade_model_slips --csv rico_slips/data/model_slips_2026-12-21_NE_KC.csv --date 20261221 [--refresh]

Writes <csv stem>_graded.csv and prints legs hit / slips cashed per model. A leg whose player has no box-score
line (inactive) is graded "void", as FanDuel does; a slip with a void leg is graded on its remaining legs.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from rico_slips.boxscore import fetch_day, final_flags, norm_name, player_stats


def _team_points(summary: dict) -> dict[str, float]:
    out = {}
    comp = summary.get("header", {}).get("competitions", [{}])[0]
    for c in comp.get("competitors", []):
        out[c["team"]["abbreviation"]] = float(c.get("score", 0) or 0)
    return out


def grade_leg(leg, summary) -> tuple[str, float | None]:
    m, side, thr = leg.market, str(leg.side).lower(), float(leg.threshold)
    if m in ("moneyline", "spread", "total"):
        pts = _team_points(summary)
        if m == "total":
            actual = sum(pts.values())
        else:
            mine = pts.get(leg.team, 0.0)
            other = sum(v for k, v in pts.items() if k != leg.team)
            actual = mine - other
            if m == "moneyline":
                return ("hit" if actual > 0 else "miss"), actual
            actual = actual + thr                   # spread: team margin + line > 0 covers
            return ("hit" if actual > 0 else "push" if actual == 0 else "miss"), actual
    else:
        st = player_stats(summary).get(norm_name(leg.player))
        if st is None:
            return "void", None
        actual = float(st["td"] if m == "td_anytime" else st[m])
    if side == "over":
        return ("hit" if actual >= thr else "miss"), actual
    return ("hit" if actual < thr else "miss"), actual


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--date", required=True, help="YYYYMMDD (ET game date)")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    legs = pd.read_csv(a.csv)
    games = fetch_day(a.date, a.refresh)
    final = final_flags(games)
    res, act = [], []
    for leg in legs.itertuples():
        g = games.get(leg.game)
        if g is None:
            res.append("not_started"); act.append(None); continue
        r, v = grade_leg(leg, g)
        res.append(r if final.get(leg.game) else f"{r} (live)"); act.append(v)
    legs["result"], legs["actual"] = res, act
    out = Path(a.csv).with_name(Path(a.csv).stem + "_graded.csv")
    legs.to_csv(out, index=False)
    print(legs[["model", "slip_id", "player", "market", "threshold", "side", "actual", "result"]].to_string(index=False))
    print()
    for model, g in legs.groupby("model"):
        live = g[~g.result.isin(["void", "push"])]
        slips = live.groupby("slip_id").result.apply(lambda s: all(x == "hit" for x in s))
        print(f"{model}: legs {int((live.result == 'hit').sum())}/{len(live)}, slips cashed {int(slips.sum())}/{len(slips)}")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
