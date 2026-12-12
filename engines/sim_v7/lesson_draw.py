"""Put an applied lesson into the draw.

Only a lesson the recall marks applied can move a number. A quarantined
lesson stays out. The shift is the registered cap, at most 0.03. It replaces
one points factor on the offense facing that defense. It is not stacked on a
second copy of the same lesson. projection_ready stays false.
"""
from __future__ import annotations

import json
import os

from engines.learning_memory import MAX_SHIFT, authorized_shift, load, recall

CARD = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "..", "research", "team_identity_2026_w01_w12.json"))
OBSERVED_AT = "2026-12-01T00:00:00Z"


def _cards(path=CARD):
    doc = json.load(open(path))
    return {row["team"]: row for row in doc.get("teams") or []}


def features_for(card):
    """Pregame rates from the published team card. Strength uses yards kept off the board."""
    out = {}
    for bucket, strength in (("strengths", True), ("weaknesses", False)):
        for row in card.get(bucket) or []:
            if row.get("lesson_status") != "active":
                continue
            yards = float(row["yards_per_game"])
            league = float(row["league_yards_per_game"])
            out[row["signal_id"]] = {
                "signal_id": row["signal_id"],
                "prior_n": int(card["games"]),
                "prior_rate": -yards if strength else yards,
                "league_rate": -league if strength else league,
                "observed_at": OBSERVED_AT,
                "source_hash": "team_identity_2026_w01_w12",
                "same_game_film": False,
            }
    return out


def recall_defenses(game_id, forecast_at, kickoff, ledger_path, card_path=CARD, *,
                     require_validated_activation=False):
    doc = load(ledger_path)
    cards = _cards(card_path)
    receipts = {}
    features = {}
    for team, card in cards.items():
        if team not in game_id.split("_"):
            continue
        feat = features_for(card)
        receipt = recall(
            doc,
            engine="defense",
            subject_role="defense",
            subject_id=team,
            situation=None,
            forecast_at=forecast_at,
            kickoff=kickoff,
            features=feat,
            require_validated_activation=require_validated_activation,
        )
        receipts[team] = receipt
        features[team] = feat
    return doc, receipts, features


def draw_for(receipts, features):
    """Map each defense to the lessons recall marked applied.

    inside_rb_shift stays the one inside-back factor the points path already
    uses. memory_shift is every applied lesson, still capped at 0.03.
    A quarantined lesson is not in the receipt as applied, so it stays out.
    """
    out = {}
    for team, receipt in receipts.items():
        shift = 0.0
        memory = 0.0
        applied = []
        memory_applied = []
        for row in receipt.get("lessons") or []:
            if row["disposition"] != "applied":
                continue
            piece = authorized_shift(row, features[team][row["signal_id"]])
            memory += piece
            memory_applied.append(row["signal_id"])
            if row["signal_id"] != "inside_receiving_back_strength_persists":
                continue
            shift += piece
            applied.append(row["signal_id"])
        shift = max(-MAX_SHIFT, min(MAX_SHIFT, shift))
        memory = max(-MAX_SHIFT, min(MAX_SHIFT, memory))
        out[team] = {
            "inside_rb_shift": shift,
            "applied": applied,
            "memory_shift": memory,
            "memory_applied": memory_applied,
            "production_weight": memory,
            "production_weight_changed": memory != 0.0,
            "projection_ready": False,
        }
    return out


def points_factor(plan, shift):
    """Shrink the offense's points by the rush share of a strength that allows fewer yards."""
    if not shift:
        return 1.0
    share = float(plan["ra"]) / max(float(plan["ra"]) + float(plan["pa"]), 1.0)
    return 1.0 - max(0.0, shift) * share
