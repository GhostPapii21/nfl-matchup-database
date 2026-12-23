"""Sunday breakdown. Memory is recalled before any number moves.

Missing coverage, weather, and film stay quarantined. Nothing here is a pick
and projection_ready stays false.
"""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from engines.learning_memory import MAX_SHIFT, authorized_shift, current_lessons, load, recall
from engines.learning_quarantine import isolate, load_prompt, promote_eligible
from engines.lesson_ledger_union import is_disabled as lesson_is_disabled
from engines.miss_correction import correct_misses

FORECAST_AT = "2026-12-13T15:00:00Z"
OBSERVED_AT = "2026-12-01T00:00:00Z"
SOURCES = (
    "play_by_play",
    "sharp",
    "next_gen_stats",
    "pro_football_reference",
    "nfl_game_book",
    "highlights",
    "coverage_matchup",
    "defensive_coverage",
    "head_to_head",
    "weather",
    "recent_production",
    "game_script",
)
STYLE_TEAM_ALIASES = {"WSH": "WAS", "LAR": "LA"}


def _read_json(path):
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads(path.read_text())
# Week 14 Sunday through Monday night. Times are kickoff UTC from the phase index.
SLATE = (
    ("2026_14_ATL_CLE", "ATL", "CLE", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_CHI_MIA", "CHI", "MIA", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_DEN_NYJ", "DEN", "NYJ", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_HOU_WAS", "HOU", "WSH", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_IND_PHI", "IND", "PHI", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_KC_CIN", "KC", "CIN", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_NO_CAR", "NO", "CAR", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_TB_BAL", "TB", "BAL", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_TEN_DET", "TEN", "DET", "2026-12-13T18:00:00Z", "Sun 1:00"),
    ("2026_14_LAC_LV", "LAC", "LV", "2026-12-13T21:05:00Z", "Sun 4:05"),
    ("2026_14_LA_SF", "LAR", "SF", "2026-12-13T21:25:00Z", "Sun 4:25"),
    ("2026_14_NYG_SEA", "NYG", "SEA", "2026-12-13T21:25:00Z", "Sun 4:25"),
    ("2026_14_BUF_GB", "BUF", "GB", "2026-12-14T01:20:00Z", "Sun 8:20"),
    ("2026_14_PIT_JAX", "PIT", "JAX", "2026-12-15T01:15:00Z", "Mon 8:15"),
)


def source_checklist():
    """Present means the lesson may use it. Quarantined means do not invent it."""
    return {
        "play_by_play": {"state": "present", "note": "Official book play descriptions through week 12 are in memory. This board does not re-parse a new book."},
        "sharp": {"state": "held", "note": "Public Sharp team aggregates are a separate snapshot. They are not joined as a player grade here."},
        "next_gen_stats": {"state": "held", "note": "Chart indexes are measurements. They are not a coverage shell."},
        "pro_football_reference": {"state": "held", "note": "Box scores are not re-queried on this board."},
        "nfl_game_book": {"state": "present", "note": "Game-book lessons already in memory, through week 12."},
        "highlights": {"state": "learned", "note": "He learned that a same-game highlight stays out. A new clip is still to learn, and only for the next game."},
        "coverage_matchup": {"state": "still_to_learn", "note": "He learned not to invent a shell. The 2026 shell itself is still unpublished. Not invented."},
        "defensive_coverage": {"state": "still_to_learn", "note": "No defender-alignment chart is published for this slate."},
        "head_to_head": {"state": "still_to_learn", "note": "No separate head-to-head rate yet. Team rates are what he has."},
        "weather": {"state": "learned", "note": "He learned that printed book weather is not an independent pregame forecast."},
        "recent_production": {"state": "present", "note": "Team-card yards per game, weeks 1 through 12."},
        "game_script": {"state": "present", "note": "A rushing lesson moves the rush share of the points, not the whole game."},
    }


def card_features(card, signal_ids):
    out = {}
    for bucket, strength in (("strengths", True), ("weaknesses", False)):
        for row in card.get(bucket) or []:
            signal_id = row.get("signal_id")
            if not signal_id:
                continue
            reverted = signal_id + "_comes_back"
            if signal_id not in signal_ids and reverted not in signal_ids:
                continue
            yards = float(row["yards_per_game"])
            league = float(row["league_yards_per_game"])
            base = {
                "prior_n": int(card["games"]),
                "prior_rate": -yards if strength else yards,
                "league_rate": -league if strength else league,
                "observed_at": OBSERVED_AT,
                "source_hash": "team_identity_2026_w01_w12",
                "same_game_film": False,
            }
            if signal_id in signal_ids:
                out[signal_id] = {"signal_id": signal_id, **base}
            if reverted in signal_ids:
                out[reverted] = {"signal_id": reverted, **base}
    return out


def _active_ids(doc):
    return {lesson["signal_id"] for lesson in current_lessons(doc)
            if lesson["status"] == "active" and not lesson_is_disabled(lesson)}


def assess_defense(doc, team, card, forecast_at, kickoff):
    features = card_features(card, _active_ids(doc))
    receipt = recall(
        doc,
        engine="defense",
        subject_role="defense",
        subject_id=team,
        situation=None,
        forecast_at=forecast_at,
        kickoff=kickoff,
        features=features,
    )
    if receipt.get("silent_bypass") is not False or not receipt.get("recall_id"):
        raise ValueError("sunday breakdown refused a silent lesson bypass")
    applied = []
    shift = 0.0
    for row in receipt["lessons"]:
        if row["disposition"] != "applied":
            continue
        piece = authorized_shift(row, features[row["signal_id"]])
        shift += piece
        claim = next(lesson["claim"] for lesson in current_lessons(doc) if lesson["lesson_id"] == row["lesson_id"])
        feat = features[row["signal_id"]]
        applied.append({
            "signal_id": row["signal_id"],
            "shift": round(piece, 6),
            "claim": claim,
            "prior_rate": feat["prior_rate"],
            "league_rate": feat["league_rate"],
        })
    shift = max(-MAX_SHIFT, min(MAX_SHIFT, shift))
    return {
        "team": team,
        "recall_id": receipt["recall_id"],
        "memory_hash": receipt["memory_hash"],
        "silent_bypass": False,
        "applied": applied,
        "memory_shift": round(shift, 6),
        "held": sum(row["disposition"] == "held" for row in receipt["lessons"]),
        "rejected": sum(row["disposition"] == "rejected" for row in receipt["lessons"]),
        "projection_ready": False,
    }


def _read(side):
    if not side["applied"]:
        return f"{side['team']} has no Sunday-ready lesson on this defense. What he already learned stays on the record and does not move this number."
    bits = []
    for row in side["applied"]:
        bits.append(
            f"{row['signal_id']} shifts {row['shift']:+.4f}. {row['claim']}"
        )
    return f"{side['team']} memory shift {side['memory_shift']:+.4f}. " + " ".join(bits)


def _style_matchup(style_doc, offense, defense):
    """Summarize measured team-style evidence without shifting projections."""
    if not style_doc:
        return {"status": "unavailable", "reason": "no team-style memory supplied", "projection_effect": "none"}
    teams = style_doc.get("teams", {})
    offense_key = STYLE_TEAM_ALIASES.get(offense, offense)
    defense_key = STYLE_TEAM_ALIASES.get(defense, defense)
    if offense_key not in teams or defense_key not in teams:
        return {"status": "unavailable", "reason": f"team style missing for {offense} or {defense}", "projection_effect": "none"}
    off = teams[offense_key]
    deff = teams[defense_key]
    oi, di = off["offense"], deff["defense"]
    return {
        "status": "descriptive_only",
        "source_window": f"Weeks {style_doc.get('week_start')} through {style_doc.get('week_end')} {style_doc.get('season')}",
        "source_sha256": style_doc.get("source_sha256"),
        "sample_games": {"offense": oi.get("games"), "defense": di.get("games")},
        "offense": {
            "source_team_id": offense_key,
            "pass_rate": oi.get("pass_rate"), "neutral_pass_rate": oi.get("neutral_pass_rate"),
            "shotgun_dropback_rate": oi.get("shotgun_dropback_rate"), "under_center_dropback_rate": oi.get("under_center_dropback_rate"),
            "pass_location_attempt_share": oi.get("pass_location_attempt_share"), "pass_depth_attempt_share": oi.get("pass_depth_attempt_share"),
            "game_script_play_mix": oi.get("script"), "explosive_pass_20plus_rate": oi.get("explosive_pass_20plus", {}).get("per_pass_play"),
            "explosive_rush_10plus_rate": oi.get("explosive_rush_10plus", {}).get("per_rush_play"),
            "quarterbacks": off.get("quarterbacks", [])[:2], "leading_running_backs": off.get("running_backs", [])[:3],
            "leading_receivers": off.get("receivers", [])[:6], "receiver_pairs": off.get("receiver_duos", [])[:5],
            "unavailable": oi.get("not_measured", {}),
        },
        "opposing_defense": {
            "pass_yards_allowed_per_game": di.get("pass_yards_allowed_per_game"), "rush_yards_allowed_per_game": di.get("rush_yards_allowed_per_game"),
            "pass_location_target_record_share": di.get("pass_location_target_record_share"),
            "run_lane_yards_allowed": di.get("run_lane_yards_allowed"),
            "run_location_gap_profile_allowed": di.get("run_location_gap_profile_allowed"),
            "pass_location_profile_allowed": di.get("pass_location_profile_allowed"),
            "positional_receiving_allowed": di.get("positional_receiving_allowed"),
            "explosive_pass_20plus_rate": di.get("explosive_pass_20plus", {}).get("per_pass_play"),
            "explosive_rush_10plus_rate": di.get("explosive_rush_10plus", {}).get("per_rush_play"),
            "sacks_per_dropback_faced": di.get("sacks_per_dropback_faced"), "qb_hits_recorded": di.get("qb_hits_recorded"),
            "early_season_ftn_blitz_context": di.get("early_season_ftn_blitz_context"),
            "unavailable": {"blitz_rate": di.get("blitz_rate_note"), "true_pressure_rate": di.get("pressure_note"), "coverage_shell": di.get("coverage_note")},
        },
        "interpretation_guard": "Observed team-level rates are descriptive, not player-level assignments or causal matchup effects. No projection changes.",
        "projection_effect": "none",
    }


def breakdown_sunday(doc, cards, forecast_at=FORECAST_AT, team_style=None):
    try:
        prompt = load_prompt()
    except FileNotFoundError as exc:
        # The explanation packet may still render, but the missing prompt is
        # visible as a blocker. Mandatory recall below remains fail-closed.
        prompt = {
            "state": "unavailable",
            "path": str(getattr(exc, "filename", "")),
            "error": "required Sunday correlation prompt file is missing",
            "projection_ready": False,
        }
    report = isolate(doc)
    games = []
    for game_id, away, home, kickoff, label in SLATE:
        if forecast_at >= kickoff:
            raise ValueError("sunday forecast is not before kickoff")
        sides = {}
        for team in (away, home):
            card = cards.get(team) or {"games": 0, "strengths": [], "weaknesses": []}
            sides[team] = assess_defense(doc, team, card, forecast_at, kickoff)
        offense_note = []
        for defense, offense in ((home, away), (away, home)):
            shift = sides[defense]["memory_shift"]
            if shift:
                offense_note.append(
                    f"{offense} faces a {defense} memory shift of {shift:+.4f}. Apply it to the rush share, not the whole script."
                )
        games.append({
            "game_id": game_id,
            "label": label,
            "away": away,
            "home": home,
            "kickoff": kickoff,
            "forecast_at": forecast_at,
            "sides": sides,
            "assessment": " ".join([_read(sides[away]), _read(sides[home]), *offense_note])
            or "No applied memory.",
            "team_style_matchups": {
                away: _style_matchup(team_style, away, home),
                home: _style_matchup(team_style, home, away),
            },
            "coverage_invented": False,
            "projection_ready": False,
        })
    return {
        "schema": "sunday-breakdown/1",
        "slate": "2026-12-13",
        "forecast_at": forecast_at,
        "prompt": prompt,
        "quarantine": {
            "in_domain": report["in_domain"],
            "transfer_ready": report["transfer_ready"],
            "quarantined": report["quarantined"],
        },
        "sources": source_checklist(),
        "required_sources": list(SOURCES),
        "team_style_memory": {
            "state": "present_research_only" if team_style else "unavailable",
            "source_window": f"Weeks {team_style.get('week_start')}-{team_style.get('week_end')} {team_style.get('season')}" if team_style else None,
            "source_sha256": team_style.get("source_sha256") if team_style else None,
            "projection_effect": "none",
            "note": "Descriptive, source-hashed team/player tendencies are attached per matchup; unavailable charting fields remain unavailable." if team_style else "No team-style evidence file supplied.",
        },
        "games": games,
        "automatic_recall": True,
        "projection_ready": False,
    }


def prepare(doc, cards, forecast_at=FORECAST_AT, team_style=None):
    """Force-feed transfers, turn proven misses into the other call, then break the slate down."""
    promote_eligible(doc)
    correct_misses(doc)
    return breakdown_sunday(doc, cards, forecast_at, team_style)


def _cards(path):
    document = json.loads(Path(path).read_text())
    return {row["team"]: row for row in document["teams"]}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--identity", required=True)
    parser.add_argument("--team-style", help="Research-only Week 1-13 team style memory JSON")
    parser.add_argument("--out")
    parser.add_argument("--forecast-at", default=FORECAST_AT)
    args = parser.parse_args(argv)
    doc = load(args.ledger)
    team_style = _read_json(args.team_style) if args.team_style else None
    packet = prepare(doc, _cards(args.identity), forecast_at=args.forecast_at, team_style=team_style)
    text = json.dumps(packet, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(json.dumps({
        "games": len(packet["games"]),
        "quarantine": packet["quarantine"],
        "prompt": packet["prompt"].get("sha256"),
        "prompt_state": packet["prompt"].get("state", "available"),
        "projection_ready": False,
    }, sort_keys=True))
    return packet


if __name__ == "__main__":
    main()
