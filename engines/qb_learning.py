"""Quarterback walk-forward lessons. Research annotation only.

Pre-registered signals are prior sack rate and prior touchdown rate against the
league prior. Rushing, receiving, tight end, and defensive signals are not
built here. Week timestamps are an index proxy, not official kickoffs.
"""
from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engines.learning_memory import (
    HOLDOUT_FRACTION,
    MAX_SHIFT,
    MIN_HOLDOUT,
    MIN_SUPPORT,
    MIN_WEEKS,
    QB_SIGNALS,
    SHRINK_K,
    append_lesson,
    digest,
)

def _plus_hours(stamp_text, hours):
    parsed = datetime.fromisoformat(stamp_text.replace("Z", "+00:00")) + timedelta(hours=hours)
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


WEEK1 = datetime(2026, 9, 7, 17, 0, tzinfo=timezone.utc)


def week_bounds(week):
    kick = WEEK1 + timedelta(days=7 * (int(week) - 1))
    kickoff = kick.strftime("%Y-%m-%dT%H:%M:%SZ")
    forecast_at = (kick - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    observed_at = (kick - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return observed_at, forecast_at, kickoff


def _rate(numer, denom):
    return float(numer) / float(denom)


def _mean(values):
    values = list(values)
    return sum(values) / len(values)


def score_games(games, signal_id):
    spec = QB_SIGNALS[signal_id]
    ordered = sorted(games, key=lambda game: (int(game["week"]), game["game_id"], game["player_id"]))
    weeks = sorted({int(game["week"]) for game in ordered})
    if len(weeks) < 3:
        raise ValueError("need at least three weeks")
    hold_n = max(1, int(round(len(weeks) * HOLDOUT_FRACTION)))
    hold_weeks = set(weeks[-hold_n:])
    seen = []
    scored = []
    for week in weeks:
        current = [game for game in ordered if int(game["week"]) == week]
        if len(seen) >= 8:
            league_sack = [_rate(game["sacks"], game["attempts"] + game["sacks"]) for game in seen]
            league_td = [_rate(game["passing_tds"], game["attempts"]) for game in seen]
            previous = {}
            for game in seen:
                previous.setdefault(game["player_id"], []).append(game)
            for game in current:
                prior = previous.get(game["player_id"]) or []
                if not prior:
                    continue
                attempts = float(game["attempts"])
                if attempts < 8:
                    continue
                n = len(prior)
                if signal_id == "prior_sack_rate_above_league":
                    prior_rate = _mean(_rate(item["sacks"], item["attempts"] + item["sacks"]) for item in prior)
                    league_rate = _mean(league_sack)
                    actual = float(game["passing_yards"])
                    line = _mean(float(item["passing_yards"]) for item in prior)
                else:
                    prior_rate = _mean(_rate(item["passing_tds"], item["attempts"]) for item in prior)
                    league_rate = _mean(league_td)
                    actual = float(game["passing_tds"])
                    line = _mean(float(item["passing_tds"]) for item in prior)
                if actual == line:
                    continue
                shrink = n / (n + SHRINK_K)
                signal = prior_rate - league_rate
                shift = max(-MAX_SHIFT, min(MAX_SHIFT, shrink * spec["direction"] * signal))
                observed_at, forecast_at, kickoff = week_bounds(week)
                source_ids = sorted(item["game_id"] + ":" + item["player_id"] for item in prior)
                scored.append({
                    "player_id": game["player_id"],
                    "player_name": game["player_name"],
                    "week": week,
                    "game_id": game["game_id"],
                    "split": "holdout" if week in hold_weeks else "train",
                    "applicable": signal > 0,
                    "y": 1 if actual > line else 0,
                    "baseline_p": 0.5,
                    "shift": shift,
                    "brier_baseline": (0.5 - (1 if actual > line else 0)) ** 2,
                    "brier_candidate": (max(0.02, min(0.98, 0.5 + shift)) - (1 if actual > line else 0)) ** 2,
                    "features": {
                        "signal_id": signal_id,
                        "prior_n": n,
                        "prior_rate": prior_rate,
                        "league_rate": league_rate,
                        "observed_at": observed_at,
                        "source_hash": digest(source_ids),
                    },
                    "forecast_at": forecast_at,
                    "kickoff": kickoff,
                    "engine": spec["engine"],
                    "time_basis": "week_index_proxy_not_official_kickoff",
                })
        seen.extend(game for game in current if float(game["attempts"]) >= 8)
    return scored, sorted(hold_weeks)


def _gate(rows, signal_id, subject_id, source_sha256):
    spec = QB_SIGNALS[signal_id]
    scoped = rows if subject_id == "LEAGUE" else [row for row in rows if row["player_id"] == subject_id]
    train = [row for row in scoped if row["split"] == "train" and row["applicable"]]
    hold = [row for row in scoped if row["split"] == "holdout" and row["applicable"]]
    full_hold = [row for row in scoped if row["split"] == "holdout"]
    if not train:
        return None
    support = sum(1 for row in train if (row["y"] == 0 if spec["direction"] < 0 else row["y"] == 1))
    oppose = len(train) - support
    weeks = sorted({row["week"] for row in train})
    hold_ok = len(hold) >= MIN_HOLDOUT and full_hold
    hold_brier_c = sum(row["brier_candidate"] for row in hold) / len(hold) if hold else None
    hold_brier_b = sum(row["brier_baseline"] for row in hold) / len(hold) if hold else None
    full_c = sum(row["brier_candidate"] for row in full_hold) / len(full_hold) if full_hold else None
    full_b = sum(row["brier_baseline"] for row in full_hold) / len(full_hold) if full_hold else None
    improved = bool(
        hold_ok
        and hold_brier_c < hold_brier_b
        and full_c <= full_b
        and len(train) >= MIN_SUPPORT
        and len(weeks) >= MIN_WEEKS
    )
    weight = 0.0
    if train:
        weight = max(-MAX_SHIFT, min(MAX_SHIFT, sum(row["shift"] for row in train) / len(train)))
    evidence = {
        "signal_id": signal_id,
        "subject_id": subject_id,
        "source_game_ids": sorted(row["game_id"] for row in train),
        "support_n": support,
        "oppose_n": oppose,
        "holdout_game_ids": sorted(row["game_id"] for row in hold),
        "holdout_brier_candidate": None if hold_brier_c is None else round(hold_brier_c, 6),
        "holdout_brier_baseline": None if hold_brier_b is None else round(hold_brier_b, 6),
        "source_sha256": source_sha256,
    }
    evidence_hash = digest(evidence)
    status = "active" if improved else "quarantined"
    return {
        "lesson_id": digest({"evidence_hash": evidence_hash, "status": status}),
        "evidence_hash": evidence_hash,
        "engine": spec["engine"],
        "subject_role": "quarterback",
        "subject_id": subject_id,
        "signal_id": signal_id,
        "situation": signal_id,
        "claim": spec["claim"],
        "direction": spec["direction"],
        "support_n": support,
        "oppose_n": oppose,
        "week_span": len(weeks),
        "source_game_ids": evidence["source_game_ids"],
        "evidence_as_of": _plus_hours(max(row["kickoff"] for row in train), 4),
        "weight": round(weight, 6),
        "shrink_k": SHRINK_K,
        "status": status,
        "holdout_improved": improved,
        "holdout_n": len(hold),
        "holdout_brier_candidate": evidence["holdout_brier_candidate"],
        "holdout_brier_baseline": evidence["holdout_brier_baseline"],
        "supersedes": None,
        "time_basis": "week_index_proxy_not_official_kickoff",
        "projection_ready": False,
        "created_at": _plus_hours(max(row["kickoff"] for row in train), 4),
    }


def build_lessons(games, source_sha256, per_player=False):
    lessons = []
    scored = []
    for signal_id in QB_SIGNALS:
        rows, _hold = score_games(games, signal_id)
        scored.extend(rows)
        league = _gate(rows, signal_id, "LEAGUE", source_sha256)
        if league is not None:
            lessons.append(league)
        if per_player:
            for player_id in sorted({row["player_id"] for row in rows}):
                lesson = _gate(rows, signal_id, player_id, source_sha256)
                if lesson is not None and lesson["status"] == "active":
                    lessons.append(lesson)
    return lessons, scored


def store_lessons(doc, lessons):
    stored = []
    for lesson in lessons:
        stored.append(append_lesson(doc, lesson))
    return stored


def load_public_qb_rows(csv_path):
    rows = []
    with Path(csv_path).open(newline="") as handle:
        for raw in csv.DictReader(handle):
            if raw.get("position") != "QB" or raw.get("season_type") != "REG":
                continue
            attempts = float(raw["attempts"] or 0)
            if attempts < 8:
                continue
            rows.append({
                "player_id": raw["player_id"],
                "player_name": raw.get("player_display_name") or raw.get("player_name"),
                "week": int(raw["week"]),
                "game_id": raw["game_id"],
                "attempts": attempts,
                "sacks": float(raw["sacks_suffered"] or 0),
                "passing_yards": float(raw["passing_yards"] or 0),
                "passing_tds": float(raw["passing_tds"] or 0),
            })
    if not rows:
        raise ValueError("no quarterback rows in public stats file")
    return rows
