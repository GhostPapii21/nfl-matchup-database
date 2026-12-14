"""Join the latest pregame blueprint thesis to a final ESPN box score.

A thesis created at or after kickoff is ignored. A box-score name is used only
when one player on that team matches. A stat from another team is not borrowed.
"""
from __future__ import annotations

import gzip
import json
from datetime import datetime
from pathlib import Path

SUFFIXES = {"ii", "iii", "iv", "jr", "sr"}

QUEUE = {
    "Carnell Tate": "C.Tate",
    "Amon-Ra St. Brown": "A.St. Brown",
    "Jameson Williams": "J.Williams",
    "Zay Flowers": "Z.Flowers",
    "Nico Collins": "N.Collins",
    "Chuba Hubbard": "C.Hubbard",
    "James Cook": "J.Cook",
    "Matthew Golden": "M.Golden",
    "Jaxon Smith-Njigba": "J.Smith-Njigba",
    "Cade Otton": "C.Otton",
    "DeVonta Smith": "D.Smith",
    "Josh Downs": "J.Downs",
    "Emeka Egbuka": "E.Egbuka",
    "Bijan Robinson": "B.Robinson",
    "Derrick Henry": "D.Henry",
    "Khalil Shakir": "K.Shakir",
    "Mark Andrews": "M.Andrews",
}


def parse_stamp(value: str) -> datetime:
    return datetime.fromisoformat(str(value).replace(" ", "T"))


def thesis_key(name: str):
    if isinstance(name, str) and len(name) > 2 and name[1] == ".":
        return name[0].lower(), " ".join(name[2:].replace(".", "").split()).lower()
    return None


def box_key(display: str):
    parts = str(display).replace(".", "").split()
    while parts and parts[-1].lower() in SUFFIXES:
        parts.pop()
    if len(parts) < 2:
        return None
    return parts[0][0].lower(), " ".join(parts[1:]).lower()


def latest_pregame_theses(directory: Path) -> dict:
    latest = {}
    for path in sorted(directory.glob("*.json")):
        doc = json.loads(path.read_text())
        if parse_stamp(doc["created_at"]) >= parse_stamp(doc["kickoff_ts"]):
            continue
        current = latest.get(doc["game_id"])
        if current is None or doc["created_at"] > current["created_at"]:
            root = Path(__file__).resolve().parents[2]
            try:
                doc["_path"] = str(path.resolve().relative_to(root))
            except ValueError:
                doc["_path"] = path.name
            latest[doc["game_id"]] = doc
    return latest


def read_box(path: Path) -> dict:
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as handle:
        return json.load(handle)


def final_players(box: dict) -> tuple[str, dict]:
    status = box["header"]["competitions"][0]["status"]["type"]["name"]
    found = {}
    if status != "STATUS_FINAL":
        return status, found
    for side in box["boxscore"]["players"]:
        team = side["team"]["abbreviation"]
        for group in side["statistics"]:
            labels = group.get("labels") or []
            for athlete in group.get("athletes") or []:
                display = athlete["athlete"]["displayName"]
                key = box_key(display)
                slot = found.setdefault((team, key), {"name": display, "team": team, "groups": {}})
                stats = athlete.get("stats") or []
                slot["groups"][group["name"]] = {
                    labels[index]: stats[index] for index in range(min(len(labels), len(stats)))
                }
                if slot["name"] != display:
                    slot["ambiguous_display"] = True
    return status, found


def _num(text):
    if text is None or text == "":
        return None
    try:
        return float(str(text).split("-")[0])
    except ValueError:
        return None


def market_rows(player: dict, box_row: dict | None) -> list:
    rows = []
    mapping = (
        ("receiving_yards", "rec_yds", "receiving", "YDS"),
        ("receptions", "receptions", "receiving", "REC"),
        ("rushing_yards", "rush_yds", "rushing", "YDS"),
    )
    for market, forecast_key, group, label in mapping:
        forecast = player.get(forecast_key) or {}
        mean = forecast.get("mean")
        if mean is None:
            continue
        actual = None if box_row is None else _num((box_row["groups"].get(group) or {}).get(label))
        low, high = forecast.get("p25"), forecast.get("p75")
        covered = None
        if actual is not None and low is not None and high is not None:
            covered = low <= actual <= high
        rows.append({
            "market": market,
            "forecast": mean,
            "p25": low,
            "p50": forecast.get("p50"),
            "p75": high,
            "actual": actual,
            "error": None if actual is None else round(mean - actual, 2),
            "inside_p25_p75": covered,
        })
    return rows


def grade_queue(theses: dict, boxes: dict) -> list:
    report = []
    for full, short in QUEUE.items():
        hits = []
        for game_id, doc in theses.items():
            for player in doc["players"]:
                if player["name"] != short:
                    continue
                status, people = boxes.get(game_id, ("missing", {}))
                matched = [row for (team, key), row in people.items() if team == player["team"] and key == thesis_key(short)]
                box_row = matched[0] if len(matched) == 1 and not matched[0].get("ambiguous_display") else None
                hits.append({
                    "game_id": game_id,
                    "thesis_name": player["name"],
                    "gsis": player.get("gsis"),
                    "team": player["team"],
                    "position": player["pos"],
                    "forecast_at": doc["created_at"],
                    "kickoff_at": doc["kickoff_ts"],
                    "thesis": doc.get("_path"),
                    "box_status": status,
                    "matched_name": None if box_row is None else box_row["name"],
                    "match_count": len(matched),
                    "markets": market_rows(player, box_row),
                    "targets_forecast": (player.get("targets") or {}).get("mean"),
                    "targets_actual": None if box_row is None else _num((box_row["groups"].get("receiving") or {}).get("TGTS")),
                })
        graded = [hit for hit in hits if hit["match_count"] == 1 and any(row["actual"] is not None for row in hit["markets"])]
        report.append({
            "player": full,
            "graded": bool(graded),
            "rows": hits,
            "reason": None if graded else "No unique final box-score player on the thesis team matched this pregame name.",
        })
    return report
