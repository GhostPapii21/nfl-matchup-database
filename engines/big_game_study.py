"""Tag weeks 1-12 high-production games from the official books.

Soft or hard defense is the opponent's prior yards allowed, not the current
game. Weather is the printed book. Defensive injury reports are only used
where the file actually has an Out or Doubtful status. Nothing here is a
pregame film feature, and nothing is projection ready.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

from engines.gamebook_intelligence import CANON, adverse_weather, canon

GAMEBOOK_ROOT = Path("data/gamebooks/2026")
INJURY_PATH = Path("research/public_data/injuries_2026.csv")
OUT_PATH = Path("research/big_games_2026_w01_w12.json")
DEFENSIVE = {"CB", "S", "FS", "SS", "LB", "ILB", "OLB", "MLB", "DE", "DT", "NT", "DL", "DB", "EDGE"}
SKILL = {"WR", "TE", "RB", "HB", "FB"}
INJURY_TEAM = {"ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU", "LA": "LAR", "WSH": "WAS"}


def _f(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def _final(rows):
    return [row for row in rows if row.get("scope", "final") in ("", "final") and row.get("is_total") != "true"]


def tag_line(position, rec_yards, receptions, rush_yards):
    tags = []
    if position in ("WR", "TE", "UNK"):
        if rec_yards >= 100:
            tags.append("receiving_100")
        elif rec_yards >= 80:
            tags.append("receiving_80")
        if receptions >= 10:
            tags.append("receptions_10")
        elif receptions >= 8:
            tags.append("receptions_8")
    if position in ("RB", "HB", "FB"):
        if rush_yards >= 100:
            tags.append("rushing_100")
        elif rush_yards >= 80:
            tags.append("rushing_80")
        if rush_yards >= 50 and rec_yards >= 50:
            tags.append("rush_plus_receiving_50")
        elif rush_yards >= 50 and rec_yards >= 30:
            tags.append("rush_plus_receiving_30")
    return tags


def _injury_team(code):
    return INJURY_TEAM.get(code, CANON.get(code, code))


def _rows(path):
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def _final(rows):
    return [row for row in rows if row.get("scope", "final") in ("", "final") and row.get("is_total") != "true"]


def load_injuries(path):
    path = Path(path)
    if not path.exists():
        return {}, set(), "injury file missing"
    counts = defaultdict(int)
    weeks = set()
    for row in _rows(path):
        week = int(row["week"])
        weeks.add(week)
        if row.get("report_status") not in ("Out", "Doubtful"):
            continue
        if row.get("position") not in DEFENSIVE:
            continue
        counts[(week, _injury_team(row["team"]))] += 1
    covered = f"Out/Doubtful defensive report only, weeks {min(weeks)}-{max(weeks)}" if weeks else "no rows"
    return counts, weeks, covered + "; not a confirmed inactive list; weeks outside the file are unmarked"


def load_performances(root):
    root = Path(root)
    games = []
    performances = []
    for week_dir in sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("wk")):
        for game_dir in sorted(p for p in week_dir.iterdir() if p.is_dir() and p.name.startswith("2026_")):
            parsed = game_dir / "parsed"
            meta = _rows(parsed / "game_meta.csv")[0]
            week = int(meta["week_supplied"] or game_dir.name.split("_")[1])
            gid = game_dir.name
            positions = {}
            for row in _rows(parsed / "lineups.csv"):
                positions[(row["team_abbr"], row["player"])] = row["position"]
            adverse = adverse_weather(meta)
            pass_yards = defaultdict(float)
            qb = {}
            for row in _final(_rows(parsed / "passing.csv")):
                yards = _f(row["yds"])
                pass_yards[row["team_abbr"]] += yards
                current = qb.get(row["team_abbr"])
                if current is None or yards > current["yards"]:
                    qb[row["team_abbr"]] = {"player": row["player"], "yards": yards}
            rush_yards = defaultdict(float)
            rush_player = {}
            for row in _final(_rows(parsed / "rushing.csv")):
                yards = _f(row["yds"])
                attempts = _f(row["att"])
                rush_yards[row["team_abbr"]] += yards
                rush_player[(row["team_abbr"], row["player"])] = {"yards": yards, "attempts": attempts}
            rec_player = {}
            for row in _final(_rows(parsed / "receiving.csv")):
                rec_player[(row["team_abbr"], row["player"])] = {
                    "targets": _f(row["tar"]),
                    "receptions": _f(row["rec"]),
                    "yards": _f(row["yds"]),
                    "touchdowns": _f(row.get("td")),
                }
            teams = sorted(set(pass_yards) | set(rush_yards) | {key[0] for key in rec_player})
            games.append({
                "week": week,
                "game_id": gid,
                "away": canon(gid.split("_")[2]),
                "home": canon(gid.split("_")[3]),
                "adverse_weather": adverse,
                "weather_text": meta.get("game_weather") or "",
                "wind_text": meta.get("wind_printed") or "",
                "pass_yards": {canon(team): yards for team, yards in pass_yards.items()},
                "rush_yards": {canon(team): yards for team, yards in rush_yards.items()},
                "teams": [canon(team) for team in teams],
            })
            team_canon = {team: canon(team) for team in teams}
            opponents = {}
            if len(teams) == 2:
                opponents[teams[0]] = teams[1]
                opponents[teams[1]] = teams[0]
            for (team, player), rec in rec_player.items():
                position = positions.get((team, player), "")
                if position not in SKILL:
                    if rec["yards"] < 80 and rec["receptions"] < 8:
                        continue
                    position = "UNK"
                attempts = rush_player.get((team, player), {}).get("attempts", 0.0)
                rush = rush_player.get((team, player), {}).get("yards", 0.0)
                tags = tag_line(position, rec["yards"], rec["receptions"], rush)
                performances.append({
                    "week": week,
                    "game_id": gid,
                    "team": team_canon[team],
                    "team_book": team,
                    "opponent": team_canon.get(opponents.get(team), ""),
                    "player": player,
                    "position": "RB" if position in ("RB", "HB", "FB") else position,
                    "targets": rec["targets"],
                    "receptions": rec["receptions"],
                    "receiving_yards": rec["yards"],
                    "rush_yards": rush,
                    "rush_attempts": attempts,
                    "touchdowns": rec["touchdowns"],
                    "tags": tags,
                    "big": bool(tags),
                    "opportunity": rec["targets"] >= 3 or attempts >= 8,
                    "adverse_weather": adverse,
                    "qb": qb.get(team),
                })
            for (team, player), rush_line in rush_player.items():
                if (team, player) in rec_player:
                    continue
                position = positions.get((team, player), "")
                if position not in ("RB", "HB", "FB"):
                    continue
                yards = rush_line["yards"]
                tags = tag_line(position, 0, 0, yards)
                performances.append({
                    "week": week,
                    "game_id": gid,
                    "team": team_canon[team],
                    "team_book": team,
                    "opponent": team_canon.get(opponents.get(team), ""),
                    "player": player,
                    "position": "RB",
                    "targets": 0,
                    "receptions": 0,
                    "receiving_yards": 0,
                    "rush_yards": yards,
                    "rush_attempts": rush_line["attempts"],
                    "touchdowns": 0,
                    "tags": tags,
                    "big": bool(tags),
                    "opportunity": rush_line["attempts"] >= 8,
                    "adverse_weather": adverse,
                    "qb": qb.get(team),
                })
    return games, performances


def _prior_allowed(games):
    """Team yards allowed before the current week. Current game is not included."""
    order = sorted(games, key=lambda game: (game["week"], game["game_id"]))
    history = defaultdict(list)
    league_pass = []
    league_rush = []
    labeled = {}
    for game in order:
        teams = list(game["pass_yards"])
        for team in teams:
            opponents = [other for other in teams if other != team]
            if len(opponents) != 1:
                continue
            opp = opponents[0]
            prior_pass = history[("pass", opp)]
            prior_rush = history[("rush", opp)]
            label = None
            if len(prior_pass) >= 2 and league_pass:
                opp_pass = sum(prior_pass) / len(prior_pass)
                league = sum(league_pass) / len(league_pass)
                label = "soft" if opp_pass > league else "hard"
            labeled[(game["game_id"], team)] = {
                "pass": label,
                "rush": (
                    "soft" if len(prior_rush) >= 2 and league_rush and (sum(prior_rush) / len(prior_rush)) > (sum(league_rush) / len(league_rush))
                    else "hard" if len(prior_rush) >= 2 and league_rush else None
                ),
            }
        for team, yards in game["pass_yards"].items():
            opponents = [other for other in teams if other != team]
            if len(opponents) != 1:
                continue
            history[("pass", opponents[0])].append(yards)
            league_pass.append(yards)
        for team, yards in game["rush_yards"].items():
            opponents = [other for other in teams if other != team]
            if len(opponents) != 1:
                continue
            history[("rush", opponents[0])].append(yards)
            league_rush.append(yards)
    return labeled


def pattern_status(train_soft, train_hard, hold_soft, hold_hard):
    def rate(pair):
        hits, n = pair
        return None if n < 8 else hits / n
    train_gap = None
    hold_gap = None
    ts, th = rate(train_soft), rate(train_hard)
    hs, hh = rate(hold_soft), rate(hold_hard)
    if ts is not None and th is not None:
        train_gap = ts - th
    if hs is not None and hh is not None:
        hold_gap = hs - hh
    holds = bool(train_gap and hold_gap and train_gap > 0 and hold_gap > 0)
    return {
        "train_soft_hits": train_soft[0],
        "train_soft_n": train_soft[1],
        "train_hard_hits": train_hard[0],
        "train_hard_n": train_hard[1],
        "holdout_soft_hits": hold_soft[0],
        "holdout_soft_n": hold_soft[1],
        "holdout_hard_hits": hold_hard[0],
        "holdout_hard_n": hold_hard[1],
        "train_gap": None if train_gap is None else round(train_gap, 4),
        "holdout_gap": None if hold_gap is None else round(hold_gap, 4),
        "status": "pattern_holds_on_holdout" if holds else "pattern_failed_or_too_small",
        "projection_ready": False,
    }


def _bump(bucket, label, hit):
    if label not in ("soft", "hard"):
        return
    hits, n = bucket[label]
    bucket[label] = (hits + int(hit), n + 1)


def study_big_games(root, injury_path=INJURY_PATH, holdout_weeks=(11, 12)):
    games, performances = load_performances(root)
    labels = _prior_allowed(games)
    injuries, injury_weeks, injury_note = load_injuries(injury_path)
    teammates = defaultdict(list)
    for row in performances:
        if row["receiving_yards"] >= 50 or row["rush_yards"] >= 50:
            teammates[(row["game_id"], row["team"])].append({
                "player": row["player"],
                "position": row["position"],
                "receiving_yards": row["receiving_yards"],
                "rush_yards": row["rush_yards"],
            })
    tagged = []
    buckets = {
        "receiving_80_vs_pass_defense": {"train": {"soft": (0, 0), "hard": (0, 0)}, "holdout": {"soft": (0, 0), "hard": (0, 0)}},
        "rushing_80_vs_rush_defense": {"train": {"soft": (0, 0), "hard": (0, 0)}, "holdout": {"soft": (0, 0), "hard": (0, 0)}},
        "receiving_80_vs_weather": {"train": {"adverse": (0, 0), "other": (0, 0)}, "holdout": {"adverse": (0, 0), "other": (0, 0)}},
        "receiving_80_vs_two_defenders_out": {"train": {"soft": (0, 0), "hard": (0, 0)}, "holdout": {"soft": (0, 0), "hard": (0, 0)}},
    }
    for row in performances:
        split = "holdout" if row["week"] in holdout_weeks else "train"
        defense = labels.get((row["game_id"], row["team"]), {})
        row = dict(row)
        row["pass_defense"] = defense.get("pass")
        row["rush_defense"] = defense.get("rush")
        row["defenders_out_or_doubtful"] = injuries.get((row["week"], row["opponent"]), 0) if row["week"] in injury_weeks else None
        row["injury_covered"] = row["week"] in injury_weeks and bool(row["opponent"])
        if row["opportunity"] and row["position"] in ("WR", "TE", "UNK"):
            hit = "receiving_80" in row["tags"] or "receiving_100" in row["tags"]
            _bump(buckets["receiving_80_vs_pass_defense"][split], row["pass_defense"], hit)
            weather_key = "adverse" if row["adverse_weather"] else "other"
            hits, n = buckets["receiving_80_vs_weather"][split][weather_key]
            buckets["receiving_80_vs_weather"][split][weather_key] = (hits + int(hit), n + 1)
            if row["injury_covered"]:
                label = "soft" if row["defenders_out_or_doubtful"] >= 2 else "hard"
                _bump(buckets["receiving_80_vs_two_defenders_out"][split], label, hit)
        if row["opportunity"] and row["position"] == "RB":
            hit = "rushing_80" in row["tags"] or "rushing_100" in row["tags"]
            _bump(buckets["rushing_80_vs_rush_defense"][split], row["rush_defense"], hit)
        if row["big"]:
            others = [item for item in teammates[(row["game_id"], row["team"])] if item["player"] != row["player"]]
            tagged.append({
                "week": row["week"],
                "game_id": row["game_id"],
                "team": row["team"],
                "opponent": row["opponent"],
                "player": row["player"],
                "position": row["position"],
                "targets": row["targets"],
                "receptions": row["receptions"],
                "receiving_yards": row["receiving_yards"],
                "rush_yards": row["rush_yards"],
                "tags": row["tags"],
                "weather_adverse": row["adverse_weather"],
                "pass_defense_prior": row["pass_defense"],
                "rush_defense_prior": row["rush_defense"],
                "defenders_out_or_doubtful": row["defenders_out_or_doubtful"],
                "injury_covered": row["injury_covered"],
                "quarterback": row["qb"],
                "teammates_over_50": others,
                "film_used_as_pregame_feature": False,
                "projection_ready": False,
            })
    patterns = {}
    for name, bucket in buckets.items():
        if name == "receiving_80_vs_weather":
            patterns[name] = pattern_status(bucket["train"]["adverse"], bucket["train"]["other"], bucket["holdout"]["adverse"], bucket["holdout"]["other"])
            patterns[name]["reading"] = "adverse printed weather versus other weather, not a soft-defense test"
        else:
            patterns[name] = pattern_status(bucket["train"]["soft"], bucket["train"]["hard"], bucket["holdout"]["soft"], bucket["holdout"]["hard"])
    counts = defaultdict(int)
    producers = defaultdict(lambda: {"games": 0, "tags": defaultdict(int), "position": "", "teams": set()})
    for row in tagged:
        for tag in row["tags"]:
            counts[tag] += 1
        item = producers[(row["position"], row["player"])]
        item["games"] += 1
        item["position"] = row["position"]
        item["teams"].add(row["team"])
        for tag in row["tags"]:
            item["tags"][tag] += 1
    consistent = []
    for (position, player), item in producers.items():
        if item["games"] < 3:
            continue
        consistent.append({
            "player": player,
            "position": position,
            "teams": sorted(item["teams"]),
            "big_games": item["games"],
            "tags": dict(item["tags"]),
            "projection_ready": False,
        })
    consistent.sort(key=lambda row: (-row["big_games"], row["player"]))
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "games_in_books": len(games),
        "thresholds": {
            "receiving_yards": [80, 100],
            "receptions": [8, 10],
            "rushing_yards": [80, 100],
            "rush_plus_receiving": [30, 50],
            "rush_minimum_for_receiving_addon": 50,
        },
        "counts": dict(counts),
        "tagged_games": len(tagged),
        "injury_note": injury_note,
        "patterns": patterns,
        "consistent_producers": consistent,
        "games": sorted(tagged, key=lambda row: (row["week"], row["game_id"], row["position"], -row["receiving_yards"], -row["rush_yards"])),
    }


def summary_for_ledger(study):
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "games_in_books": study["games_in_books"],
        "tagged_games": study["tagged_games"],
        "counts": study["counts"],
        "injury_note": study["injury_note"],
        "patterns": study["patterns"],
        "consistent_producers": study["consistent_producers"],
    }


def write_study(root=GAMEBOOK_ROOT, dest=OUT_PATH, injury_path=INJURY_PATH):
    study = study_big_games(root, injury_path)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(study, indent=2, sort_keys=True))
    return study
