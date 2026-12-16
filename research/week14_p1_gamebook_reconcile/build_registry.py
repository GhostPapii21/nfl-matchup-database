"""Build the versioned evidence registry for the 202 game-book source conflicts. Research only.

Every conflict is a forecast that the native ledger already graded from the game books and that the
rebuilt books now settle the other way. This script proves, row by row:

1. cause: re-running the scorer with the parser as it was at e45f449c (no scope filter, so the
   "final", "first_half" and "overtime" rows of one game were summed) reproduces the historical outcome;
2. correction: the current parser (scope == "final", added in 67cc2216) gives the new outcome;
3. independent check: the nflverse weekly player file, a separate public source, gives the same
   per-game values as the final-scope book for the game and every prior game in the trailing mean,
   and the same outcome.

Nothing here edits a grade. The registry is read by engines.gamebook_intelligence so the learning
cycle can keep the historical grade, record the corrected outcome next to it, and keep grading new
games. production_weight stays 0 and projection_ready stays false.

    python3 research/week14_p1_gamebook_reconcile/build_registry.py \
        --ledger <data/learning-state ledger.json> --nflverse <stats_player_week_2026.csv> \
        --out data/gamebooks/source_revisions/2026_gamebook_scope_v2.json
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os  # noqa: E402
os.chdir(ROOT)  # engines.gamebook_intelligence.GAMEBOOK_ROOT is repo-relative

import pandas as pd  # noqa: E402

import engines.gamebook_intelligence as gi  # noqa: E402
from engines.learning_memory import forecast_identity, graded_forecast, load  # noqa: E402

REVISION_ID = "gamebook-scope-final-only-v2"
SIGNALS = {
    "prior_rush_ypc_above_league": ("rusher", "yards", "rushing_yards"),
    "prior_rec_ypt_above_league": ("receiver", "yards", "receiving_yards"),
    "prior_receptions_per_target_above_league": ("receiver", "catches", "receptions"),
    "prior_te_ypt_above_league": ("tight_end", "yards", "receiving_yards"),
    "prior_te_receptions_per_target_above_league": ("tight_end", "catches", "receptions"),
    "prior_team_sacks_above_league": ("defense", "sacks", "def_sacks"),
}
TEAM = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX", "BLT": "BAL", "HST": "HOU", "ARZ": "ARI", "CLV": "CLE"}
SUFFIX = (" Jr.", " Sr.", " III", " II", " IV")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _old_rows(path):  # the parser at e45f449c: every scope row kept
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def _scored(players):
    out = {}
    for signal, (role, stat, _col) in SIGNALS.items():
        pop = [r for r in players if r["role"] == role and r["stat_name"] == stat]
        out[signal] = {(r["game_id"], r["player_id"]): r for r in gi.score_signal(pop, signal)}
    return out


def _strip(name):
    for s in SUFFIX:
        name = name.replace(s, "")
    return name.strip().lower()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--nflverse", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ledger-commit", default="")
    args = ap.parse_args(argv)
    doc = load(args.ledger)
    current_games, current = gi.load_gamebooks(gi.GAMEBOOK_ROOT)
    new = _scored(current)
    keep = gi._rows
    gi._rows = _old_rows
    try:
        _g, legacy_players = gi.load_gamebooks(gi.GAMEBOOK_ROOT)
    finally:
        gi._rows = keep
    old = _scored(legacy_players)
    nv = pd.read_csv(args.nflverse, low_memory=False)
    nv["T"] = nv["team"].map(lambda t: TEAM.get(t, t))
    book = collections.defaultdict(float)
    history = collections.defaultdict(set)
    for r in current:
        book[(r["role"], r["stat_name"], r["game_id"], r["player_id"])] += r["stat"]
        history[(r["role"], r["stat_name"], r["player_id"])].add((r["week"], r["game_id"]))

    def nv_value(week, team, name, role, col):
        sub = nv[(nv["week"] == week) & (nv["T"] == team)]
        if role == "defense":
            return float(sub[col].fillna(0).sum()) if len(sub) else None
        pre, _, last = name.partition(".")
        hit = sub[sub["player_display_name"].fillna("").map(
            lambda n: n.lower().startswith(pre.lower()) and _strip((n.split(" ", 1) + [""])[1]) == _strip(last))]
        return float(hit.iloc[0][col] or 0) if len(hit) == 1 else None

    entries, verdicts = [], collections.Counter()
    for signal, rows in new.items():
        role, stat, col = SIGNALS[signal]
        for key, row in sorted(rows.items()):
            ident = forecast_identity(engine=row["engine"], subject_role=row["subject_role"], subject_id=row["player_id"],
                                      situation=signal, forecast_at=row["forecast_at"], kickoff=row["kickoff"])
            found = graded_forecast(doc, ident)
            if found is None or found[0]["outcome"] == row["y"]:
                continue
            team_code, _, name = row["player_id"].partition(":")
            team = TEAM.get(team_code, team_code)
            games = sorted(w_g for w_g in history[(role, stat, row["player_id"])] if w_g[0] <= row["week"])
            values = []
            for week, gid in games:
                values.append({"week": week, "game_id": gid, "book_final": book[(role, stat, gid, row["player_id"])],
                               "nflverse": nv_value(week, team, name or team_code, role, col)})
            legacy = old[signal].get(key)
            cause = legacy is not None and legacy["y"] == found[0]["outcome"]
            if any(v["nflverse"] is None for v in values):
                verdict, independent = "unverified_no_unique_nflverse_match", None
            else:
                prior = [v["nflverse"] for v in values[:-1]]
                line = sum(prior) / len(prior)
                cur = values[-1]["nflverse"]
                independent = None if cur == line else int(cur > line)
                agree = all(abs(v["nflverse"] - v["book_final"]) < 1e-9 for v in values)
                verdict = ("corrected_outcome_confirmed" if independent == row["y"] and agree and cause
                           else "unresolved_evidence_disagrees")
            verdicts[verdict] += 1
            entries.append({
                "forecast_identity": ident,
                "recall_id": found[0]["recall_id"],
                "historical_forecast_hash": found[0]["forecast_hash"],
                "signal": signal, "engine": row["engine"], "subject_role": row["subject_role"],
                "subject_id": row["player_id"], "game_id": row["game_id"], "week": row["week"],
                "forecast_at": row["forecast_at"], "kickoff": row["kickoff"],
                "historical_outcome": found[0]["outcome"],
                "historical_outcome_reproduced_by_legacy_parser": cause,
                "corrected_outcome": row["y"],
                "independent_outcome_nflverse": independent,
                "values": values,
                "verdict": verdict,
            })
    registry = {
        "schema": "gamebook-source-revision/1",
        "revision_id": REVISION_ID,
        "research_only": True,
        "projection_ready": False,
        "production_weight": 0.0,
        "historical_grades_mutated": False,
        "cause": ("The first game-book learner (commit e45f449c, 2026-12-08T12:15Z) read every row of each parsed "
                  "box-score table, so a player's final, first_half and overtime rows were summed into one game. "
                  "Commit 67cc2216 (12 minutes later) kept scope == 'final' only. Grades written before the fix "
                  "settled 'beat his own trailing average' on the double-counted totals."),
        "rule": ("Historical grade stays as written. The corrected outcome is recorded here and the learning cycle "
                 "skips re-grading the forecast instead of raising. Only entries with verdict "
                 "corrected_outcome_confirmed are honoured; any other conflict still raises immutable grade mutation."),
        "evidence": {
            "ledger_sha256": sha(args.ledger), "ledger_commit": args.ledger_commit,
            "nflverse_file_sha256": sha(args.nflverse),
            "nflverse_url": "https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_2026.csv",
            "gamebook_games": len(current_games),
            "legacy_parser_commit": "e45f449c", "fixed_parser_commit": "67cc2216",
        },
        "counts": {"conflicts": len(entries), **dict(sorted(verdicts.items()))},
        "entries": entries,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(registry, indent=1, sort_keys=True) + "\n")
    print(json.dumps(registry["counts"]))


if __name__ == "__main__":
    main()
