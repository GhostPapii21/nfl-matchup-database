"""Summarize role-ledger defensive allowances, with separate retrospective/pregame windows."""
import argparse
import csv
import json
import hashlib
from collections import defaultdict
from pathlib import Path

BUCKETS = ("WR1", "WR2", "WR3", "WR4+", "TE1", "TE2", "TE3+", "RB1", "RB2", "RB3+")
METRICS = ("targets", "receptions", "rec_yards", "explosive_rec", "third_down_targets", "left", "middle", "right")
GAMES = {"WAS": 6, "DAL": 10, "MIN": 11, "SEA": 12, "NYG": 13, "LA": 14, "LAC": 15}


def bucket(role):
    return role if role in BUCKETS else role[:2] + {"WR": "4+", "TE": "3+", "RB": "3+"}[role[:2]]


def summarize(rows):
    out = {}
    for role in BUCKETS:
        subset = [r for r in rows if bucket(r["role"]) == role]
        n = len({r["game_id"] for r in subset})
        totals = {k: sum(float(r[k]) for r in subset) for k in METRICS}
        t = totals["targets"]
        out[role] = {
            "games": n, "totals": totals,
            "yards_per_game": round(totals["rec_yards"] / n, 3) if n else None,
            "yards_per_target": round(totals["rec_yards"] / t, 3) if t else None,
            "catch_rate": round(totals["receptions"] / t, 3) if t else None,
        }
    return out


def build(rows):
    result = {
        "schema": "defense-role-audit/1",
        "source": "research/defense_role_cards/role_lines_2026.csv",
        "definitions": {
            "roles": "Earlier games in the same season target-share ranks among active weekly roster; RB ranks use carries plus targets. Proxies, not verified depth-chart or alignment.",
            "direction": "left/middle/right are target directions, not receiver alignments.",
            "limitations": "Unadjusted role allowances; source snapshot may include later corrections. No route, coverage or slot/outside assignment is established.",
            "retrospective": "Weeks 1–14 inclusive, descriptive only.",
            "pregame": "Weeks strictly before the SF matchup, excluding that game and later weeks.",
        },
        "defenses": {},
    }
    for defense, week in GAMES.items():
        views = {}
        for label, end in (("pregame", week - 1), ("week1_14_retrospective", 14)):
            eligible = [r for r in rows if 1 <= int(r["week"]) <= end]
            selected = [r for r in eligible if r["defteam"] == defense]
            profile = summarize(selected)
            league = summarize(eligible)
            for role in BUCKETS:
                a, b = profile[role]["yards_per_target"], league[role]["yards_per_target"]
                profile[role]["yards_per_target_vs_league"] = round(a - b, 3) if a is not None and b is not None else None
            views[label] = {
                "through_week": end,
                "games": len({r["game_id"] for r in selected}),
                "weeks": sorted({int(r["week"]) for r in selected}),
                "roles": profile,
                "league_roles": league,
            }
        result["defenses"][defense] = views
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="research/defense_role_cards/role_lines_2026.csv")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    with open(args.source, newline="") as f:
        report = build(list(csv.DictReader(f)))
    report["source_sha256"] = hashlib.sha256(Path(args.source).read_bytes()).hexdigest()
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n")
