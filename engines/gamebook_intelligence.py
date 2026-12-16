"""Walk-forward lessons from official 2026 game books.

Rushing, receiving, tight end, and defense rows come from the parsed book.
Weather uses the book's printed conditions and is not treated as a pregame
feature. YouTube highlight notes are joined only as postgame film: every
indexed clip in the current archive was published after its own kickoff, so
film text never enters a forecast.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engines.autonomous_learning import digest
from engines.gradient_adapt import fit
from engines.learning_memory import (
    HOLDOUT_FRACTION,
    MAX_SHIFT,
    MIN_HOLDOUT,
    MIN_SUPPORT,
    MIN_WEEKS,
    SHRINK_K,
    TRACK_SIGNALS,
    append_lesson,
)
from engines.learning_quarantine import domain_ready

GAMEBOOK_ROOT = Path("data/gamebooks/2026")
FILM_PATH = Path("research/film_learning_2026/w01_w12_evidence.json")
CANON = {"LA": "LAR", "WAS": "WSH", "ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU"}
CLOCK_RE = re.compile(r"(First|Second|Third|Fourth) Quarter\s*[–-]\s*(\d{1,2}:\d{2})")
QUARTER_NAME = {"First": 1, "Second": 2, "Third": 3, "Fourth": 4}
ADVERSE_WORDS = ("rain", "snow", "shower", "storm", "precip", "sleet")
VOLUME = {
    "prior_rush_ypc_above_league": 5,
    "prior_rec_ypt_above_league": 3,
    "prior_receptions_per_target_above_league": 3,
    "prior_te_ypt_above_league": 2,
    "prior_te_receptions_per_target_above_league": 2,
    "prior_team_sacks_above_league": 0,
    "official_book_adverse_weather": 0,
    "named_tackler_on_pass_20_40": 0,
    "short_gain_tackler_limits_explosives": 0,
    "prior_highlight_blown_or_missed_tackle": 0,
    "receiver_yards_leak_persists": 0,
    "receiver_yards_strength_persists": 0,
    "tight_end_yards_leak_persists": 0,
    "tight_end_yards_strength_persists": 0,
    "outside_receiver_leak_persists": 0,
    "outside_receiver_strength_persists": 0,
    "number_one_receiver_leak_persists": 0,
    "number_one_receiver_strength_persists": 0,
    "receiving_back_leak_persists": 0,
    "receiving_back_strength_persists": 0,
    "rush_yards_leak_persists": 0,
    "rush_yards_strength_persists": 0,
    "outside_runner_leak_persists": 0,
    "outside_runner_strength_persists": 0,
    "outside_receiving_back_leak_persists": 0,
    "outside_receiving_back_strength_persists": 0,
    "inside_runner_leak_persists": 0,
    "inside_runner_strength_persists": 0,
    "inside_receiving_back_leak_persists": 0,
    "inside_receiving_back_strength_persists": 0,
    "pass_left_leak_persists": 0,
    "pass_left_strength_persists": 0,
    "pass_middle_leak_persists": 0,
    "pass_middle_strength_persists": 0,
    "pass_right_leak_persists": 0,
    "pass_right_strength_persists": 0,
    "rush_left_leak_persists": 0,
    "rush_left_strength_persists": 0,
    "rush_middle_leak_persists": 0,
    "rush_middle_strength_persists": 0,
    "rush_right_leak_persists": 0,
    "rush_right_strength_persists": 0,
    "soft_defense_receiver_clears_average": 0,
    "soft_defense_tight_end_clears_average": 0,
    "soft_defense_back_clears_average": 0,
}
DEFENSIVE = {"CB", "S", "FS", "SS", "LB", "ILB", "OLB", "MLB", "DE", "DT", "NT", "DL", "DB", "EDGE"}
PASS_RESULT = re.compile(r"\bpass\b.*? for (-?\d+) yards?(?: \(([^)]+)\))?", re.I)
RECEIVER_NAME = re.compile(r" to ([A-Z]\.[A-Za-z'\-]+)")
TACKLER_NAME = re.compile(r"[A-Z]\.[A-Za-z'\-]+")
BLOWN_WORDS = ("blown coverage", "blown communication", "completely uncovered", "coverage bust")
TACKLE_WORDS = ("missed tackle", "broken tackle", "broken tackles")
NOT_PREGAME = {"official_book_adverse_weather"}


def canon(code):
    return CANON.get(code, code)


def _f(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def _rows(path):
    with Path(path).open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if rows and "scope" in rows[0]:
        rows = [row for row in rows if row.get("scope") in ("", "final")]
    return rows


def _stamp(week, date_iso):
    if date_iso:
        return datetime.fromisoformat(date_iso).replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT17:00:00Z")
    kick = datetime(2026, 9, 7, 17, 0, tzinfo=timezone.utc) + timedelta(days=7 * (int(week) - 1))
    return kick.strftime("%Y-%m-%dT%H:%M:%SZ")


def _plus(stamp, hours):
    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00")) + timedelta(hours=hours)
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def adverse_weather(meta):
    text = " ".join(
        meta.get(key) or ""
        for key in ("roof", "game_weather", "outdoor_weather", "wind_printed", "temp_printed")
    ).lower()
    if any(token in text for token in ("dome", "indoor", "closed roof", "retractable closed")):
        return False
    if any(word in text for word in ADVERSE_WORDS):
        return True
    wind = re.search(r"(\d+)\s*mph", text)
    return bool(wind and int(wind.group(1)) >= 15)


def _clocks(pbp_rows):
    found = set()
    quarters = set()
    for row in pbp_rows:
        quarter = row.get("quarter") or ""
        clock = (row.get("clock") or "").strip()
        if quarter.isdigit():
            quarters.add(int(quarter))
            if clock:
                found.add((int(quarter), clock.lstrip("0")))
    return found, quarters


def _pass_tackles(pbp_rows, visitor, home, positions):
    counts = {}
    explosive_by_position = {"WR": 0, "TE": 0, "other": 0}
    named = 0
    band = 0
    for row in pbp_rows:
        description = row.get("description") or ""
        found = PASS_RESULT.search(description)
        if not found:
            continue
        yards = int(found.group(1))
        if yards < 0:
            continue
        offense = row.get("offense_team") or ""
        if offense == visitor:
            defense = home
        elif offense == home:
            defense = visitor
        else:
            continue
        tacklers = TACKLER_NAME.findall(found.group(2) or "")
        receiver = RECEIVER_NAME.search(description)
        receiver_name = receiver.group(1) if receiver else ""
        position = positions.get((offense, receiver_name), "")
        if 20 <= yards <= 40:
            band += 1
            explosive_by_position[position if position in ("WR", "TE") else "other"] += 1
            if tacklers:
                named += 1
        for name in tacklers:
            bucket = counts.setdefault((defense, name), {"explosive": 0, "short": 0})
            if 20 <= yards <= 40:
                bucket["explosive"] += 1
            elif yards <= 9:
                bucket["short"] += 1
    return counts, {"band_20_40": band, "named_tackler_20_40": named, "by_receiver_position": explosive_by_position}


def gamebook_source_digest(root):
    """Bind new research receipts to the parsed gamebook inventory."""
    root = Path(root)
    files = sorted(root.glob("wk*/2026_*/parsed/*.csv"))
    if not files:
        raise ValueError("no parsed gamebook sources")
    return digest([[p.relative_to(root).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()]
                   for p in files])


def load_gamebooks(root):
    root = Path(root)
    games = []
    players = []
    for week_dir in sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("wk")):
        for game_dir in sorted(p for p in week_dir.iterdir() if p.is_dir() and p.name.startswith("2026_")):
            parsed = game_dir / "parsed"
            meta_rows = _rows(parsed / "game_meta.csv")
            meta = meta_rows[0]
            week = int(meta["week_supplied"] or game_dir.name.split("_")[1])
            gid = game_dir.name
            away, home = gid.split("_")[2], gid.split("_")[3]
            pbp = _rows(parsed / "play_by_play.csv")
            clocks, quarters = _clocks(pbp)
            complete = {1, 2, 3, 4} <= quarters
            positions = {}
            for row in _rows(parsed / "lineups.csv"):
                positions[(row["team_abbr"], row["player"])] = row["position"]
            kickoff = _stamp(week, meta.get("date_iso"))
            tackles, explosive_meta = _pass_tackles(pbp, meta["visitor_abbr"], meta["home_abbr"], positions)
            games.append({
                "week": week,
                "game_id": gid,
                "away": canon(away),
                "home": canon(home),
                "kickoff": kickoff,
                "quarters": sorted(quarters),
                "quarters_complete": complete,
                "clocks": clocks,
                "adverse": adverse_weather(meta),
                "weather_text": meta.get("game_weather") or "",
                "wind_text": meta.get("wind_printed") or "",
                "explosive": explosive_meta,
                "book_dir": str(game_dir),
            })
            if not complete:
                continue
            for row in _rows(parsed / "rushing.csv"):
                if row.get("is_total") == "true":
                    continue
                position = positions.get((row["team_abbr"], row["player"]))
                if position not in ("RB", "HB", "FB"):
                    continue
                attempts = _f(row["att"])
                yards = _f(row["yds"])
                players.append(_player(week, gid, row, "rusher", yards, attempts, yards, attempts, kickoff))
            for row in _rows(parsed / "receiving.csv"):
                if row.get("is_total") == "true":
                    continue
                position = positions.get((row["team_abbr"], row["player"]))
                if position not in ("WR", "TE"):
                    continue
                role = "tight_end" if position == "TE" else "receiver"
                targets = _f(row["tar"])
                yards = _f(row["yds"])
                catches = _f(row["rec"])
                players.append(_player(week, gid, row, role, yards, targets, yards, targets, kickoff, stat_name="yards"))
                players.append(_player(week, gid, row, role, catches, targets, catches, targets, kickoff, stat_name="catches"))
            sack_by_team = {}
            for row in _rows(parsed / "defense.csv"):
                if row.get("is_total") == "true":
                    continue
                sack_by_team[row["team_abbr"]] = sack_by_team.get(row["team_abbr"], 0.0) + _f(row["sk"])
            pass_by_team = {}
            for row in _rows(parsed / "passing.csv"):
                if row.get("is_total") == "true":
                    continue
                pass_by_team[row["team_abbr"]] = pass_by_team.get(row["team_abbr"], 0.0) + _f(row["yds"])
            for team, sacks in sack_by_team.items():
                players.append({
                    "week": week, "game_id": gid, "player_id": team, "player_name": team,
                    "role": "defense", "stat_name": "sacks", "stat": sacks, "volume": 1.0,
                    "rate_numer": sacks, "rate_denom": 1.0, "kickoff": kickoff, "adverse": games[-1]["adverse"],
                })
            for team, yards in pass_by_team.items():
                players.append({
                    "week": week, "game_id": gid, "player_id": team, "player_name": team,
                    "role": "weather", "stat_name": "pass_yards", "stat": yards, "volume": 1.0,
                    "rate_numer": 1.0 if games[-1]["adverse"] else 0.0, "rate_denom": 1.0,
                    "kickoff": kickoff, "adverse": games[-1]["adverse"],
                })
            for (team, player), position in positions.items():
                if position not in DEFENSIVE:
                    continue
                bucket = tackles.get((team, player), {"explosive": 0, "short": 0})
                players.append({
                    "week": week, "game_id": gid, "player_id": f"{team}:{player}", "player_name": player,
                    "role": "defense", "stat_name": "explosive_20_40", "stat": float(bucket["explosive"]),
                    "volume": 1.0, "rate_numer": float(bucket["explosive"]), "rate_denom": 1.0,
                    "kickoff": kickoff, "adverse": False, "team": team,
                })
                players.append({
                    "week": week, "game_id": gid, "player_id": f"{team}:{player}", "player_name": player,
                    "role": "defense", "stat_name": "limited_short", "stat": float(bucket["explosive"]),
                    "volume": 1.0, "rate_numer": float(bucket["short"]), "rate_denom": 1.0,
                    "kickoff": kickoff, "adverse": False, "team": team,
                })
    return games, players


def _player(week, gid, row, role, stat, volume, numer, denom, kickoff, stat_name="yards"):
    return {
        "week": week,
        "game_id": gid,
        "player_id": f"{row['team_abbr']}:{row['player']}",
        "player_name": row["player"],
        "role": role,
        "stat_name": stat_name,
        "stat": stat,
        "volume": volume,
        "rate_numer": numer,
        "rate_denom": denom,
        "kickoff": kickoff,
        "adverse": False,
    }


def _collapse(rows):
    grouped = {}
    for row in rows:
        key = (row["game_id"], row["player_id"], row.get("stat_name"))
        item = grouped.get(key)
        if item is None:
            grouped[key] = dict(row)
            continue
        item["stat"] += row["stat"]
        item["volume"] += row["volume"]
        item["rate_numer"] += row["rate_numer"]
        item["rate_denom"] += row["rate_denom"]
    return list(grouped.values())


def score_signal(rows, signal_id):
    spec = TRACK_SIGNALS[signal_id]
    minimum = VOLUME[signal_id]
    ordered = sorted(_collapse(rows), key=lambda row: (row["week"], row["game_id"], row["player_id"]))
    weeks = sorted({row["week"] for row in ordered})
    if len(weeks) < 3:
        return []
    hold_weeks = set(weeks[-max(1, int(round(len(weeks) * HOLDOUT_FRACTION))):])
    by_week = {}
    for row in ordered:
        by_week.setdefault(row["week"], []).append(row)
    seen = []
    scored = []
    weather = signal_id == "official_book_adverse_weather"
    for week in weeks:
        current = by_week[week]
        if len(seen) >= MIN_SUPPORT:
            league_values = [item["rate_numer"] / item["rate_denom"] for item in seen if item["rate_denom"] > 0]
            if league_values:
                league_rate = sum(league_values) / len(league_values)
                previous = {}
                for item in seen:
                    previous.setdefault(item["player_id"], []).append(item)
                for game in current:
                    prior = previous.get(game["player_id"]) or []
                    if not prior or game["volume"] < minimum:
                        continue
                    denom = sum(item["rate_denom"] for item in prior)
                    if denom <= 0:
                        continue
                    if weather:
                        prior_rate = 1.0 if game["adverse"] else 0.0
                    else:
                        prior_rate = sum(item["rate_numer"] for item in prior) / denom
                    line = sum(item["stat"] for item in prior) / len(prior)
                    if game["stat"] == line:
                        continue
                    signal = prior_rate - league_rate
                    n = len(prior)
                    shrink = n / (n + SHRINK_K)
                    shift = max(-MAX_SHIFT, min(MAX_SHIFT, shrink * spec["direction"] * signal))
                    y = 1 if game["stat"] > line else 0
                    kickoff = game["kickoff"]
                    scored.append({
                        "player_id": game["player_id"],
                        "week": week,
                        "game_id": game["game_id"],
                        "split": "holdout" if week in hold_weeks else "train",
                        "applicable": signal > 0,
                        "y": y,
                        # Outcome-only audit evidence, not passed into any forecast feature.
                        "revision_outcomes": {r["game_id"]: r["stat"] for r in [*prior, game]},
                        "baseline_p": 0.5,
                        "shift": shift,
                        "brier_baseline": (0.5 - y) ** 2,
                        "brier_candidate": (max(0.02, min(0.98, 0.5 + shift)) - y) ** 2,
                        "features": {
                            "signal_id": signal_id,
                            "prior_n": n,
                            "prior_rate": prior_rate,
                            "league_rate": league_rate,
                            "observed_at": _plus(kickoff, -26),
                            "source_hash": digest(sorted(item["game_id"] + ":" + item["player_id"] for item in prior)),
                            "same_game_film": False,
                        },
                        "forecast_at": _plus(kickoff, -2),
                        "kickoff": kickoff,
                        "engine": spec["engine"],
                        "subject_role": spec["role"],
                        "pregame_safe": not weather,
                        "time_basis": "official_gamebook_date_17z_proxy_not_parsed_local_kickoff",
                    })
        seen.extend(current)
    return scored


def gate_signal(rows, signal_id, source_sha):
    spec = TRACK_SIGNALS[signal_id]
    train = [row for row in rows if row["split"] == "train" and row["applicable"]]
    hold = [row for row in rows if row["split"] == "holdout" and row["applicable"]]
    full_hold = [row for row in rows if row["split"] == "holdout"]
    if not train:
        if not rows:
            return None
        evidence = {
            "signal_id": signal_id,
            "subject_id": "LEAGUE",
            "support_n": 0,
            "oppose_n": 0,
            "source_game_ids": [],
            "reason": "no_applicable_train_rows",
            "source_sha256": source_sha,
        }
        created = rows[-1]["kickoff"]
        return {
            "lesson_id": digest({"evidence": evidence, "status": "quarantined"}),
            "evidence_hash": digest(evidence),
            "engine": spec["engine"],
            "subject_role": spec["role"],
            "subject_id": "LEAGUE",
            "signal_id": signal_id,
            "situation": signal_id,
            "claim": spec["claim"],
            "direction": spec["direction"],
            "support_n": 0,
            "oppose_n": 0,
            "week_span": len({row["week"] for row in rows}),
            "source_game_ids": [],
            "evidence_as_of": created,
            "weight": 0.0,
            "gradient_weight": 0.0,
            "gradient_reason": "no_applicable_train_rows",
            "shrink_k": SHRINK_K,
            "status": "quarantined",
            "holdout_improved": False,
            "holdout_n": len(hold),
            "holdout_brier_candidate": None,
            "holdout_brier_baseline": None,
            "supersedes": None,
            "time_basis": "official_gamebook_date_17z_proxy_not_parsed_local_kickoff",
            "pregame_safe": signal_id not in NOT_PREGAME,
            "film_used_as_pregame_feature": False,
            "projection_ready": False,
            "created_at": created,
        }
    support = sum(1 for row in train if (row["y"] == 0 if spec["direction"] < 0 else row["y"] == 1))
    oppose = len(train) - support
    weeks = sorted({row["week"] for row in train})
    hold_ok = len(hold) >= MIN_HOLDOUT and bool(full_hold)
    hold_c = sum(row["brier_candidate"] for row in hold) / len(hold) if hold else None
    hold_b = sum(row["brier_baseline"] for row in hold) / len(hold) if hold else None
    full_c = sum(row["brier_candidate"] for row in full_hold) / len(full_hold) if full_hold else None
    full_b = sum(row["brier_baseline"] for row in full_hold) / len(full_hold) if full_hold else None
    brier_improved = bool(
        hold_ok
        and hold_c < hold_b
        and full_c <= full_b
        and len(train) >= MIN_SUPPORT
        and len(weeks) >= MIN_WEEKS
    )
    weight = max(-MAX_SHIFT, min(MAX_SHIFT, sum(row["shift"] for row in train) / len(train)))
    gradient_rows = [row for row in rows if row["applicable"]]
    gradient_train = [{"x": row["features"]["prior_rate"] - row["features"]["league_rate"], "y": row["y"], "baseline": 0.5} for row in gradient_rows if row["split"] == "train"]
    gradient_hold = [{"x": row["features"]["prior_rate"] - row["features"]["league_rate"], "y": row["y"], "baseline": 0.5} for row in gradient_rows if row["split"] == "holdout"]
    fitted = fit(spec["engine"], spec["role"], gradient_train, gradient_hold)
    improved = domain_ready(
        brier_improved=brier_improved,
        support_n=support,
        oppose_n=oppose,
        pregame_safe=signal_id not in NOT_PREGAME,
    )
    evidence_as_of = _plus(max(row["kickoff"] for row in train), 4)
    evidence = {
        "signal_id": signal_id,
        "subject_id": "LEAGUE",
        "support_n": support,
        "oppose_n": oppose,
        "source_game_ids": sorted({row["game_id"] for row in train}),
        "holdout_brier_candidate": None if hold_c is None else round(hold_c, 6),
        "holdout_brier_baseline": None if hold_b is None else round(hold_b, 6),
        "gradient_weight": round(fitted["weight"], 6),
        "gradient_reason": fitted["reason"],
        "source_sha256": source_sha,
    }
    status = "active" if improved else "quarantined"
    return {
        "lesson_id": digest({"evidence": evidence, "status": status}),
        "evidence_hash": digest(evidence),
        "engine": spec["engine"],
        "subject_role": spec["role"],
        "subject_id": "LEAGUE",
        "signal_id": signal_id,
        "situation": signal_id,
        "claim": spec["claim"],
        "direction": spec["direction"],
        "support_n": support,
        "oppose_n": oppose,
        "week_span": len(weeks),
        "source_game_ids": evidence["source_game_ids"],
        "evidence_as_of": evidence_as_of,
        "weight": round(weight, 6),
        "gradient_weight": evidence["gradient_weight"],
        "gradient_reason": fitted["reason"],
        "shrink_k": SHRINK_K,
        "status": status,
        "holdout_improved": improved,
        "holdout_n": len(hold),
        "holdout_brier_candidate": evidence["holdout_brier_candidate"],
        "holdout_brier_baseline": evidence["holdout_brier_baseline"],
        "supersedes": None,
        "time_basis": "official_gamebook_date_17z_proxy_not_parsed_local_kickoff",
        "pregame_safe": signal_id not in NOT_PREGAME,
        "film_used_as_pregame_feature": False,
        "projection_ready": False,
        "created_at": evidence_as_of,
    }


def highlight_next_week(games, players, film_path):
    """Use an observed highlight note only on the defender's next game."""
    path = Path(film_path)
    empty = {
        "observed_blown_or_missed_lines": 0,
        "lines_naming_a_lineup_defender": 0,
        "defender_weeks_named": 0,
        "broken_tackle_counts_of_3_or_4": 0,
        "not_in_source": "Official books and highlight notes do not record a count of 3 or 4 broken tackles, so that count was not learned.",
        "same_game_highlights_used_as_forecast_input": False,
    }
    if not path.exists():
        return [], empty
    document = json.loads(path.read_text())
    index = {(int(row["week"]), canon(row["away"]), canon(row["home"])): row for row in document["rows"]}
    roster = {}
    for row in players:
        if row.get("stat_name") != "explosive_20_40":
            continue
        surname = row["player_name"].split(".")[-1]
        if len(surname) < 5:
            continue
        roster.setdefault(row["game_id"], []).append((surname.lower(), row["player_id"]))
    events = {}
    blown_lines = 0
    named_lines = 0
    for game in games:
        film = index.get((game["week"], game["away"], game["home"]))
        if film is None or film["published_at"] < film["kickoff"]:
            continue
        for line in (film.get("analysis") or "").splitlines():
            low = line.lower()
            if "inferred" in low or "unknown" in low:
                continue
            if not any(word in low for word in BLOWN_WORDS + TACKLE_WORDS):
                continue
            blown_lines += 1
            hits = []
            for surname, player_id in roster.get(game["game_id"], []):
                if re.search(r"\b" + re.escape(surname) + r"\b", low):
                    hits.append(player_id)
            if not hits:
                continue
            named_lines += 1
            for player_id in hits:
                key = (game["week"], player_id)
                events[key] = events.get(key, 0) + 1
    built = []
    for row in players:
        if row.get("stat_name") != "explosive_20_40":
            continue
        built.append({
            **row,
            "stat_name": "highlight_next",
            "rate_numer": float(events.get((row["week"] - 1, row["player_id"]), 0)),
        })
    empty.update({
        "observed_blown_or_missed_lines": blown_lines,
        "lines_naming_a_lineup_defender": named_lines,
        "defender_weeks_named": len(events),
    })
    return built, empty


def reconcile_film(games, film_path):
    path = Path(film_path)
    if not path.exists():
        return {"film_rows": 0, "matched_games": 0, "published_after_kickoff": 0, "used_as_pregame_feature": False}
    document = json.loads(path.read_text())
    index = {(int(row["week"]), canon(row["away"]), canon(row["home"])): row for row in document["rows"]}
    matched = 0
    after = 0
    claims = 0
    hits = 0
    for game in games:
        film = index.get((game["week"], game["away"], game["home"]))
        if film is None:
            continue
        matched += 1
        if film["published_at"] > game["kickoff"] or film["published_at"] >= film["kickoff"]:
            after += 1
        for quarter, clock in CLOCK_RE.findall(film.get("analysis") or ""):
            claims += 1
            hits += (QUARTER_NAME[quarter], clock.lstrip("0")) in game["clocks"]
    return {
        "availability": document.get("availability"),
        "film_rows": len(document["rows"]),
        "matched_games": matched,
        "unmatched_film_rows": len(document["rows"]) - matched,
        "gamebook_games": len(games),
        "published_after_own_kickoff": after,
        "clock_claims": claims,
        "clock_matches": hits,
        "used_as_pregame_feature": False,
        "reason": "indexed highlight notes are postgame; they are reconciled to the book and are not forecast inputs",
        "projection_ready": False,
    }


def load_source_revisions(path):
    """Versioned evidence for book outcomes that changed after grading (see data/gamebooks/source_revisions).

    Only entries whose verdict is corrected_outcome_confirmed count: the legacy parser reproduced the
    historical grade, the current parser gives the corrected outcome, and an independent source agrees.
    Returns {forecast identity: entry}. A missing file means no revision is honoured (strict).
    """
    path = Path(path)
    if not path.exists():
        return {}
    document = json.loads(path.read_text())
    if document.get("schema") != "gamebook-source-revision/1" or document.get("historical_grades_mutated") is not False:
        raise ValueError(f"unrecognised source revision registry: {path}")
    entries = {}
    seen = set()
    for entry in document["entries"]:
        identity = entry["forecast_identity"]
        if identity in seen:
            raise ValueError("duplicate source revision identity: " + identity)
        seen.add(identity)
        if entry.get("verdict") == "corrected_outcome_confirmed":
            entries[identity] = dict(entry, revision_id=document["revision_id"])
    return entries


def _preserved_conflict(doc, row, signal_id, revisions):
    """True when this row's forecast is already graded the other way and the change is a verified revision.

    The historical grade is left as written. Any conflict without a matching verified revision is
    returned as False so closed_loop still raises immutable grade mutation.
    """
    if not revisions:
        return False
    from engines.learning_memory import forecast_identity, graded_forecast
    identity = forecast_identity(engine=row["engine"], subject_role=row["subject_role"], subject_id=row["player_id"],
                                 situation=signal_id, forecast_at=row["forecast_at"], kickoff=row["kickoff"])
    found = graded_forecast(doc, identity)
    if found is None or found[0]["outcome"] == row["y"]:
        return False
    entry = revisions.get(identity)
    if entry is None:
        return False
    grade, diagnosis, receipt = found
    values = entry.get("values") or []
    evidence = {v["game_id"]: v["book_final"] for v in values}
    if (entry.get("historical_outcome") != grade["outcome"]
            or entry.get("corrected_outcome") != row["y"]
            or entry.get("independent_outcome_nflverse") != row["y"]
            or entry.get("historical_outcome_reproduced_by_legacy_parser") is not True
            or entry.get("game_id") != row["game_id"]
            or entry.get("recall_id") != grade["recall_id"]
            or not receipt or receipt.get("recall_id") != grade["recall_id"]
            or entry.get("historical_forecast_hash") != grade["forecast_hash"]
            or not diagnosis or diagnosis.get("forecast_hash") != grade["forecast_hash"]
            or len(values) < 2 or len(values) != len(evidence)
            or not all(v["book_final"] == v["nflverse"] for v in values)
            or evidence != row.get("revision_outcomes")):
        raise ValueError("source revision does not match the ledger or the rebuilt book: " + identity)
    return True


def grade_learned_rows(doc, scored, revisions=None):
    """Recall and grade book rows. Weather and same-game film never become a forecast.

    revisions: verified source revisions (load_source_revisions). A forecast graded before a verified
    book correction keeps its historical grade and is not re-graded; everything else grades as before.
    """
    from engines.learning_memory import closed_loop, recall

    graded = 0
    applied = 0
    skipped_weather = 0
    preserved = []
    for signal_id, rows in scored.items():
        for row in rows:
            if row["features"].get("same_game_film"):
                raise ValueError("same-game film cannot enter a forecast")
            if not row["pregame_safe"] or signal_id in NOT_PREGAME:
                skipped_weather += 1
                continue
            if _preserved_conflict(doc, row, signal_id, revisions):
                preserved.append({"game_id": row["game_id"], "subject_id": row["player_id"], "signal_id": signal_id})
                continue
            receipt = recall(
                doc,
                engine=row["engine"],
                subject_role=row["subject_role"],
                subject_id=row["player_id"],
                situation=signal_id,
                forecast_at=row["forecast_at"],
                kickoff=row["kickoff"],
                features=row["features"],
                reuse_graded=True,
            )
            if receipt["silent_bypass"] is not False:
                raise ValueError("silent lesson bypass")
            forecast = {
                "game_id": row["game_id"],
                "market_id": f"{signal_id}|{row['engine']}|{row['player_id']}|{row['game_id']}",
                "kickoff": row["kickoff"],
                "forecast_at": row["forecast_at"],
                "p": row["baseline_p"],
                "baseline_p": row["baseline_p"],
                "features": [row["features"]],
                "quotes": [],
                "lesson_recall": receipt,
                "subject_role": row["subject_role"],
                "subject_id": row["player_id"],
                "engine": row["engine"],
                "time_basis": row["time_basis"],
            }
            result = {"observed_at": _plus(row["kickoff"], 4), "outcome": row["y"], "forecast_hash": ""}
            out = closed_loop(doc, forecast, result)
            graded += 1
            applied += int(out["shift"] != 0)
    return {
        "graded_pregame_rows": graded,
        "applied_shifts": applied,
        "weather_rows_not_forecast": skipped_weather,
        "historical_grades_preserved_after_verified_revision": len(preserved),
        "film_used_as_pregame_feature": False,
        "projection_ready": False,
    }


_COVERAGE_WORDS = ("blown coverage", "blown communication", "completely uncovered", "coverage bust", "uncovered")
_NOT_PASS = ("punt", "illegal formation", "a-gap", "a-gaps", "offensive tackle uncovered")
_NAME = re.compile(r"\b([A-Z][a-z]{3,}(?:-[A-Z][a-z]+)?)\b")
_STOP = {
    "Coverage", "Breakdown", "Observed", "Touchdown", "Explosive", "Play", "Route", "Result",
    "Tactics", "Concept", "Defense", "Offense", "Secondary", "First", "Second", "Third", "Fourth",
    "Zone", "Man", "Deep", "Left", "Right", "Red", "Goal", "Exact", "Multiple", "Jets", "Notes",
}


def coverage_checks(games, film_path):
    """Postgame only. A highlight line is checked against the book and is not a forecast input."""
    path = Path(film_path)
    if not path.exists():
        return []
    document = json.loads(path.read_text())
    index = {(int(row["week"]), canon(row["away"]), canon(row["home"])): row for row in document["rows"]}
    books = {}
    for game in games:
        book = Path(game["book_dir"]) / "parsed" / "play_by_play.csv"
        if book.exists():
            books[(game["week"], game["away"], game["home"])] = _rows(book)
    checks = []
    for game in games:
        film = index.get((game["week"], game["away"], game["home"]))
        if film is None:
            continue
        plays = books.get((game["week"], game["away"], game["home"]), [])
        for line in (film.get("analysis") or "").splitlines():
            low = line.lower()
            if not any(word in low for word in _COVERAGE_WORDS):
                continue
            kind = "not_pass_coverage" if any(word in low for word in _NOT_PASS) else "pass_coverage_claim"
            names = [name for name in _NAME.findall(line) if name not in _STOP]
            matched = []
            for name in names:
                hits = [row for row in plays if name.lower() in (row.get("description") or "").lower() and "pass" in (row.get("description") or "").lower()]
                if not hits:
                    continue
                td = any("TOUCHDOWN" in (row.get("description") or "") for row in hits)
                tackler = any("(" in (row.get("description") or "") and name.lower() not in (row.get("description") or "").split("(")[-1].lower() for row in hits)
                matched.append({"name": name, "plays": len(hits), "touchdown": td, "book_names_a_tackler": tackler})
            checks.append({
                "week": game["week"],
                "away": game["away"],
                "home": game["home"],
                "kind": kind,
                "inferred_or_unknown": "inferred" in low or "unknown" in low,
                "line": line.strip()[:240],
                "book_matches": matched,
                "pregame_feature": False,
            })
    return checks


def learn_gamebooks(doc, root, film_path, source_sha="gamebooks", revisions=None, *, grading_only=False):
    games, players = load_gamebooks(root)
    populations = {
        "prior_rush_ypc_above_league": [row for row in players if row["role"] == "rusher" and row["stat_name"] == "yards"],
        "prior_rec_ypt_above_league": [row for row in players if row["role"] == "receiver" and row["stat_name"] == "yards"],
        "prior_receptions_per_target_above_league": [row for row in players if row["role"] == "receiver" and row["stat_name"] == "catches"],
        "prior_te_ypt_above_league": [row for row in players if row["role"] == "tight_end" and row["stat_name"] == "yards"],
        "prior_te_receptions_per_target_above_league": [row for row in players if row["role"] == "tight_end" and row["stat_name"] == "catches"],
        "prior_team_sacks_above_league": [row for row in players if row["role"] == "defense" and row["stat_name"] == "sacks"],
        "official_book_adverse_weather": [row for row in players if row["role"] == "weather"],
        "named_tackler_on_pass_20_40": [row for row in players if row.get("stat_name") == "explosive_20_40"],
        "short_gain_tackler_limits_explosives": [row for row in players if row.get("stat_name") == "limited_short"],
    }
    highlight_rows, highlight_summary = highlight_next_week(games, players, film_path)
    populations["prior_highlight_blown_or_missed_tackle"] = highlight_rows
    lessons = []
    scored = {}
    for signal_id, population in populations.items():
        rows = score_signal(population, signal_id)
        scored[signal_id] = rows
        lesson = gate_signal(rows, signal_id, source_sha)
        if lesson is not None and not grading_only:
            lessons.append(append_lesson(doc, lesson))
    if grading_only:
        before = len(doc["grades"])
        grading = grade_learned_rows(doc, scored, revisions)
        for grade in doc["grades"][before:]:
            grade.update({"gamebook_source_inventory_sha256": source_sha,
                          "research_only": True,
                          "production_acceptance_eligible": False})
        weeks = {}
        for game in games:
            week = str(game["week"])
            weeks[week] = weeks.get(week, 0) + 1
        return {
            "status": "RESEARCH_ONLY_GRADING_WITHOUT_LESSON_PROMOTION",
            "gamebook_games": len(games),
            "weeks": weeks,
            "rows_scored": {key: len(val) for key, val in scored.items()},
            "grading": grading,
            "lessons": [],
            "film": {"same_game_highlights_used_as_forecast_input": False,
                     "broken_tackle_counts_of_3_or_4": 0},
            "projection_ready": False,
        }
    film = reconcile_film(games, film_path)
    film.update(highlight_summary)
    film["explosive_passes_20_40"] = sum(game.get("explosive", {}).get("band_20_40", 0) for game in games)
    film["explosive_passes_20_40_with_named_tackler"] = sum(game.get("explosive", {}).get("named_tackler_20_40", 0) for game in games)
    receiver_positions = {"WR": 0, "TE": 0, "other": 0}
    for game in games:
        for key, value in game.get("explosive", {}).get("by_receiver_position", {}).items():
            receiver_positions[key] = receiver_positions.get(key, 0) + value
    film["explosive_20_40_by_receiver_position"] = receiver_positions
    checks = coverage_checks(games, film_path)
    doc["film_summary"] = film
    doc["coverage_checks"] = checks
    grading = grade_learned_rows(doc, scored, revisions)
    from engines.big_game_study import study_big_games, summary_for_ledger
    big_games = summary_for_ledger(study_big_games(root))
    doc["big_game_study"] = big_games
    from engines.player_tier_study import study_rows, summary_for_ledger as tier_summary
    from engines.big_game_study import load_performances
    _tier_games, tier_rows = load_performances(root)
    player_tiers = tier_summary(study_rows(tier_rows))
    doc["player_tier_study"] = player_tiers
    from engines.team_identity import engrain
    identity = engrain(doc, root, source_sha=source_sha)
    from engines.clearance_study import engrain_clearance
    clearance = engrain_clearance(doc, root)
    if str(root).rstrip("/").endswith("data/gamebooks/2026"):
        from engines.defense_rankings import engrain as engrain_rankings
        engrain_rankings(doc, root)
        from engines.forecast_accuracy import engrain as engrain_accuracy
        engrain_accuracy(doc, root)
        from engines.positional_memory import engrain as engrain_positions
        engrain_positions(doc, root)
    weeks = {}
    for game in games:
        weeks[str(game["week"])] = weeks.get(str(game["week"]), 0) + 1
    return {
        "status": "RESEARCH_ONLY",
        "gamebook_games": len(games),
        "games_with_q1_through_q4": sum(1 for game in games if game["quarters_complete"]),
        "games_excluded_incomplete_quarters": sum(1 for game in games if not game["quarters_complete"]),
        "weeks": weeks,
        "rows_scored": {key: len(value) for key, value in scored.items()},
        "lessons": [
            {
                "signal_id": lesson["signal_id"],
                "role": lesson["subject_role"],
                "engine": lesson["engine"],
                "status": lesson["status"],
                "weight": lesson["weight"],
                "gradient_weight": lesson["gradient_weight"],
                "gradient_reason": lesson["gradient_reason"],
                "holdout_brier_candidate": lesson["holdout_brier_candidate"],
                "holdout_brier_baseline": lesson["holdout_brier_baseline"],
                "pregame_safe": lesson["pregame_safe"],
                "projection_ready": False,
            }
            for lesson in lessons
        ],
        "film": film,
        "coverage_checks": len(checks),
        "grading": grading,
        "big_games": big_games,
        "player_tiers": player_tiers,
        "team_identity": {
            "teams": len(identity["teams"]),
            "active_signals": identity["active_signals"],
            "projection_ready": False,
        },
        "clearance": {
            "positions": {key: value.get("cleared_rate") for key, value in clearance["positions"].items()},
            "projection_ready": False,
        },
        "time_basis": "official_gamebook_date_17z_proxy_not_parsed_local_kickoff",
        "production_weight_changed": False,
        "projection_ready": False,
    }
