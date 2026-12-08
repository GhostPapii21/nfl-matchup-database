"""When do lines first appear? Walk the git history of pregame/direct_lines/ (every saved pull since 11-16).

python research/rung_disagreement_2026-12-07/open_timing.py --out /tmp/bt/rd

For every game, book and market group, first_seen = the first saved pull that holds it, and prev_pull = the pull just
before (when it was NOT there yet, if that pull covered the slate). The true posting time lies between the two, so the
answer is only as sharp as the pull schedule. Groups: game lines (spread/total/ML), main player props (rec/rush/
receptions/passing/combined), alt ladders, TD scorer.
"""
from __future__ import annotations

import argparse
import json
import subprocess

import pandas as pd

GROUP = {"spread": "game lines", "total": "game lines", "moneyline": "game lines",
         "receiving_yards": "main props", "rushing_yards": "main props", "receptions": "main props",
         "passing_yards": "main props", "rush_rec_yards": "main props",
         "alt_receiving_yards": "alt ladders", "alt_rushing_yards": "alt ladders", "alt_receptions": "alt ladders",
         "alt_passing_yards": "alt ladders", "anytime_td": "TD scorer", "td_2plus": "TD scorer"}


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/rd")
    ap.add_argument("--ref", default="origin/main")
    a = ap.parse_args()
    commits = [l.split() for l in git("log", a.ref, "--format=%H %cI", "--", "pregame/direct_lines/").splitlines()]
    commits = sorted(commits, key=lambda c: c[1])
    seen, seen_mk = {}, {}
    pulls = []
    for h, t in commits:
        files = [f for f in git("ls-tree", "--name-only", h, "pregame/direct_lines/").split()
                 if f.split("/")[-1][:4] == "2026" and f.endswith(".json")]
        try:
            latest = json.loads(git("show", f"{h}:pregame/direct_lines/latest.json"))
            pulled = latest.get("retrieved_utc")
            books_ok = [b for b, v in latest.get("books", {}).items() if str(v.get("status", "")).startswith("OK")]
        except Exception:  # noqa: BLE001
            pulled, books_ok = None, []
        if not pulled or pulled in {p[0] for p in pulls}:
            continue
        pulls.append((pulled, ",".join(books_ok)))
        for f in files:
            try:
                d = json.loads(git("show", f"{h}:{f}"))
            except Exception:  # noqa: BLE001
                continue
            if d.get("retrieved_utc") != pulled:          # file not refreshed by this pull
                continue
            for r in d.get("rows", []):
                g = GROUP.get(r.get("market"))
                if not g:
                    continue
                k = (d["game_id"], r["book"], g)
                if k not in seen:
                    seen[k] = pulled
                km = (d["game_id"], r["book"], r["market"])
                if km not in seen_mk:
                    seen_mk[km] = pulled
    pd.DataFrame([(g, b, m, t) for (g, b, m), t in sorted(seen_mk.items())],
                 columns=["game_id", "book", "market", "first_seen_utc"]).to_csv(f"{a.out}/first_seen_by_market.csv", index=False)
    P = pd.DataFrame(pulls, columns=["pulled_utc", "books_ok"]).sort_values("pulled_utc")
    P.to_csv(f"{a.out}/pulls.csv", index=False)
    S = pd.DataFrame([(g, b, grp, t) for (g, b, grp), t in seen.items()], columns=["game_id", "book", "group", "first_seen_utc"])
    sched = pd.read_csv("data/historical/nflverse/games.csv", usecols=["game_id", "gameday", "gametime"])
    sched["kickoff"] = pd.to_datetime(sched.gameday + " " + sched.gametime).dt.tz_localize("America/New_York")
    S = S.merge(sched[["game_id", "kickoff"]], on="game_id", how="left")
    S["first_seen"] = pd.to_datetime(S.first_seen_utc).dt.tz_convert("America/New_York")
    pt = pd.to_datetime(P.pulled_utc).dt.tz_convert("America/New_York").sort_values().tolist()
    S["prev_pull"] = [max([x for x in pt if x < f], default=pd.NaT) for f in S.first_seen]
    S["hours_before_ko"] = (S.kickoff - S.first_seen).dt.total_seconds() / 3600
    S["first_seen_et"] = S.first_seen.dt.strftime("%a %m-%d %I:%M %p")
    S["prev_pull_et"] = pd.to_datetime(S.prev_pull).dt.strftime("%a %m-%d %I:%M %p")
    S["ko_et"] = S.kickoff.dt.strftime("%a %m-%d %I:%M %p")
    S["week"] = S.game_id.str[5:7].astype(int)
    S = S.sort_values(["week", "kickoff", "game_id", "book", "group"])
    S.drop(columns=["first_seen", "prev_pull", "kickoff"]).to_csv(f"{a.out}/first_seen.csv", index=False)
    # summary: per week, book, group, game-day type: earliest and median first-seen (hours before kickoff)
    S["slot"] = S.ko_et.str[:3].map({"Thu": "Thursday", "Sun": "Sunday", "Mon": "Monday", "Sat": "Saturday",
                                    "Fri": "Friday", "Wed": "Wednesday", "Tue": "Tuesday"})
    summ = S.groupby(["week", "slot", "book", "group"]).agg(
        games=("game_id", "nunique"), median_h_before=("hours_before_ko", "median"),
        earliest_h_before=("hours_before_ko", "max"), latest_h_before=("hours_before_ko", "min")).reset_index()
    summ.to_csv(f"{a.out}/first_seen_summary.csv", index=False)
    pd.set_option("display.width", 250)
    print(len(P), "saved pulls;", len(S), "first-seen rows")
    print(summ[summ.book.isin(["fanduel", "pinnacle", "draftkings", "betmgm"])].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
