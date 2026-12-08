"""Extend the PR #188 matchup field dashboard from one game to a whole slate, with a data-provenance panel per game.

Reuses heatmap_page.bundle() and heatmap_template.html unchanged; this module only loops games, adds the provenance
labels and writes a slate index. Every element is labelled with exactly one of:
  VERIFIED_CHARTING    play-level charting of the current season that names who covered whom / routes run
                       (no free source publishes it: count is reported, and today it is 0)
  HISTORICAL_CHARTING  measured charting from earlier seasons (nflverse pbp_participation targeted routes and coverage,
                       2025; FTN 2023-24), used as prior-season profiles
  INFERRED_ENCOUNTER   defender encounter probabilities inferred from credited pass defenders x snap mix (never
                       assignments); the 'unknown' share is shown
  UNAVAILABLE          not published anywhere free (routes run, alignment, press/off, 2026 play-level coverage, ...),
                       or no engine feed for the game. Never filled in.

  python -m engines.spatial.slate_dashboard --profiles runs/eq_vwx/profiles_2026-12-06 --cases runs/eq_vwx/case \
      --season 2026 --week 13 --day sunday --out research/eq_vwx_2026-12-02/dashboard
"""
from __future__ import annotations

import argparse
import ast
import json
import os
from datetime import datetime

import pandas as pd

from . import heatmap_page as HP
from .data import REPO

UNAVAILABLE_ALWAYS = ["routes run (untargeted)", "receiver alignment (slot/outside/inline)", "motion per player",
                      "press/off and coverage assignments", "2026 play-level coverage (man/zone, shell)",
                      "2026 measured pressure (NGS)", "time to pressure / blocker matchups", "spy"]


def _games(season, week, day):
    g = pd.read_csv(os.path.join(REPO, "data/historical/nflverse/games.csv"))
    g = g[(g.season == season) & (g.week == week)]
    if day:
        g = g[g.weekday.str.lower() == day.lower()]
    return g.sort_values(["gametime", "game_id"])


def provenance(b: dict, rr: pd.DataFrame) -> dict:
    players = []
    for p in b["players"]:
        enc = p["encounters"]
        enc = ast.literal_eval(enc) if isinstance(enc, str) else (enc or [])
        unk = sum(e["prob"] for e in enc if e.get("basis") == "unknown")
        hist = rr[(rr.rid == p["id"]) & (rr.window == "prior_season")]
        n_hist = int(hist.att.sum()) if len(hist) else 0
        players.append({"id": p["id"], "name": p["name"], "team": p["team"], "pos": p["pos"],
                        "VERIFIED_CHARTING": 0,
                        "HISTORICAL_CHARTING": {"prior_season_charted_targets": n_hist,
                                                "label": "HISTORICAL_CHARTING" if n_hist else "UNAVAILABLE (no prior-season charted targets)"},
                        "INFERRED_ENCOUNTER": {"credited_share": round(1 - unk, 3), "unknown_share": round(unk, 3)},
                        "UNAVAILABLE": ["routes run", "alignment", "coverage assignment"]})
    n = len(players)
    return {"players": players,
            "summary": {"players": n, "verified_charting_items": 0,
                        "players_with_historical_charting": sum(1 for x in players if x["HISTORICAL_CHARTING"]["prior_season_charted_targets"] > 0),
                        "mean_inferred_encounter_unknown_share": round(sum(x["INFERRED_ENCOUNTER"]["unknown_share"] for x in players) / max(n, 1), 3),
                        "unavailable_everywhere": UNAVAILABLE_ALWAYS}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--day", default="sunday")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    rr = pd.read_csv(os.path.join(a.profiles, "receiver_routes.csv.gz"))
    tmpl = open(HP.TEMPLATE).read()
    index = []
    for g in _games(a.season, a.week, a.day).itertuples():
        case = os.path.join(a.cases, f"{g.game_id}.case_study.json")
        row = {"game_id": g.game_id, "kickoff_et": f"{g.gameday} {g.gametime}", "away": g.away_team, "home": g.home_team}
        if not os.path.exists(case):
            row.update(status="UNAVAILABLE", reason="no engine feed / case study for this game (fail closed)")
            index.append(row)
            continue
        b = HP.bundle(a.profiles, case, [g.home_team, g.away_team])
        prov = provenance(b, rr)
        b["provenance"] = prov
        b["sources"]["provenance_labels"] = "VERIFIED_CHARTING / HISTORICAL_CHARTING / INFERRED_ENCOUNTER / UNAVAILABLE (see provenance)"
        js = json.dumps(b, separators=(",", ":"), default=str)
        banner = ("<div style='font:13px sans-serif;background:#222;color:#eee;padding:8px'>"
                  f"<b>{g.away_team} at {g.home_team}</b> · research only, projection_ready=false · "
                  f"VERIFIED charting items: 0 · HISTORICAL charting: {prov['summary']['players_with_historical_charting']}/{prov['summary']['players']} players "
                  f"(2025 targeted routes/coverage) · INFERRED encounters: mean unknown share {prov['summary']['mean_inferred_encounter_unknown_share']:.0%} · "
                  f"UNAVAILABLE: {', '.join(UNAVAILABLE_ALWAYS[:4])}, …</div>")
        html = tmpl.replace("/*__DATA__*/null", js).replace("<body>", "<body>" + banner, 1)
        fn = f"{g.game_id}.matchup_field.html"
        open(os.path.join(a.out, fn), "w").write(html)
        json.dump(prov, open(os.path.join(a.out, f"{g.game_id}.provenance.json"), "w"), indent=1)
        row.update(status="BUILT", page=fn, **prov["summary"])
        row.pop("unavailable_everywhere", None)
        index.append(row)
    json.dump({"season": a.season, "week": a.week, "day": a.day, "built": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
               "games": index, "unavailable_everywhere": UNAVAILABLE_ALWAYS}, open(os.path.join(a.out, "slate_index.json"), "w"), indent=1)
    rows = "".join(
        f"<tr><td>{r['kickoff_et']}</td><td>{r['away']} at {r['home']}</td><td>{r['status']}</td>"
        + (f"<td><a href='{r['page']}'>field</a></td><td>0</td><td>{r['players_with_historical_charting']}/{r['players']}</td><td>{r['mean_inferred_encounter_unknown_share']:.0%} unknown</td>"
           if r["status"] == "BUILT" else f"<td colspan=4>{r['reason']}</td>") + "</tr>" for r in index)
    open(os.path.join(a.out, "index.html"), "w").write(
        "<html><head><meta charset='utf-8'><title>Week %d %s matchup fields</title></head><body style='font:14px sans-serif'>"
        "<h3>Week %d %s matchup fields (research only, projection_ready=false)</h3>"
        "<table border=1 cellpadding=4><tr><th>Kickoff (ET)</th><th>Game</th><th>Status</th><th>Page</th><th>Verified charting</th>"
        "<th>Historical charting (players)</th><th>Inferred encounters</th></tr>%s</table>"
        "<p>UNAVAILABLE everywhere (no free source): %s</p></body></html>" % (a.week, a.day, a.week, a.day, rows, "; ".join(UNAVAILABLE_ALWAYS)))
    print(json.dumps(index, indent=1))


if __name__ == "__main__":
    main()
