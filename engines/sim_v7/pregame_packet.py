"""Auditable pregame packet. It records what was considered. It does not invent a scheme.

projection_ready stays false. College evidence is not read.
"""
from __future__ import annotations

import json
import os

from engines.sim_v7.lesson_draw import draw_for, recall_defenses
from engines.sim_v7.lesson_gate import LEDGER, receipt_for_board

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CARD = os.path.join(ROOT, "research", "team_identity_2026_w01_w12.json")


def _board(game_id):
    path = os.path.join(ROOT, "dashboard", "data", f"{game_id}.json")
    with open(path) as handle:
        return json.load(handle)


def _cards():
    with open(CARD) as handle:
        doc = json.load(handle)
    return {row["team"]: row for row in doc["teams"]}


def _people(side):
    injuries = []
    for row in (side.get("offense_injuries") or []) + (side.get("defense_injuries") or []):
        status = row.get("espn") or row.get("game_status")
        if not status:
            continue
        injuries.append({
            "player": row.get("player"),
            "position": row.get("position"),
            "status": status,
            "slot": row.get("starter_slot"),
        })
    qb = side.get("qb") or {}
    season = (qb.get("this_season") or {}).get("all") or {}
    return {
        "quarterback": qb.get("player"),
        "quarterback_id": qb.get("player_id"),
        "dropbacks": season.get("dropbacks"),
        "yards_per_attempt": season.get("yards_per_attempt"),
        "blitzed_rate": (qb.get("this_season") or {}).get("blitzed_rate"),
        "pressure_rate": ((qb.get("this_season") or {}).get("pressured") or {}).get("pressure_rate"),
        "notes": qb.get("notes") or [],
        "injuries": injuries,
    }


def build_packet(game_id, forecast_at, ledger_path=LEDGER):
    board = _board(game_id)
    game = board["game"]
    receipt, when, kickoff = receipt_for_board(game_id, board, forecast_at, ledger_path)
    _doc, defense_receipts, feats = recall_defenses(game_id, when, kickoff, ledger_path)
    draw = draw_for(defense_receipts, feats)
    cards = _cards()
    sides = {}
    for key, side in (board.get("sides") or {}).items():
        team = key.split("_vs_")[0]
        card = cards.get(team) or {}
        active = [row for row in (card.get("strengths") or []) + (card.get("weaknesses") or [])
                  if row.get("lesson_status") == "active"]
        sides[team] = {
            "coach": (game.get("coaches") or {}).get(team),
            "people": _people(side),
            "active_card": [
                {"signal_id": row["signal_id"], "yards_per_game": row["yards_per_game"],
                 "league_yards_per_game": row["league_yards_per_game"]}
                for row in active
            ],
            "coverage_published_for_2026": bool((card.get("coverage") or {}).get("cover_2_cover_3_published")),
            "lesson_counts": _counts(defense_receipts.get(team)),
            "draw": draw.get(team),
            "production_weight": (draw.get(team) or {}).get("production_weight", 0.0),
            "production_weight_changed": bool((draw.get(team) or {}).get("production_weight_changed")),
        }
    packet = {
        "schema": "pregame-intelligence/1",
        "game_id": game_id,
        "away": game.get("away"),
        "home": game.get("home"),
        "kickoff": kickoff,
        "forecast_at": when,
        "coaches": game.get("coaches"),
        "listed_qbs": game.get("listed_qbs"),
        "sides": sides,
        "game_recall": {
            "recall_id": receipt.get("recall_id"),
            "counts": _counts(receipt),
        },
        "college_mixed_in": False,
        "unpublished": [
            "2026 man/zone and coverage shells are not on the board",
            "time-to-throw is last season only, where the board says so",
            "quarantined lessons do not change the draw",
        ],
        "projection_ready": False,
    }
    return packet


def _counts(receipt):
    if not receipt:
        return {"considered": 0, "applied": 0, "held": 0, "rejected": 0}
    rows = receipt.get("lessons") or []
    return {
        "considered": len(rows),
        "applied": sum(row["disposition"] == "applied" for row in rows),
        "held": sum(row["disposition"] == "held" for row in rows),
        "rejected": sum(row["disposition"] == "rejected" for row in rows),
    }


def manifest():
    return {
        "branch": "research/work-learning-integration-20261208",
        "projection_ready": False,
        "college_separated": True,
        "modules": [
            {"name": "learning_memory", "state": "present", "contract": "append-only ledger, projection_ready false"},
            {"name": "mandatory_recall", "state": "present", "contract": "sim_v7, spatial, and DOOE refuse a forecast with no recall"},
            {"name": "lesson_draw", "state": "present", "contract": "only an applied lesson moves points, cap 0.03"},
            {"name": "pregame_packet", "state": "present", "contract": "records considered, applied, held, rejected"},
            {"name": "quarterback_distribution", "state": "partial", "contract": "board stores splits; they are not a new production weight"},
            {"name": "coverage_shells_2026", "state": "blocked", "contract": "not published, not invented"},
        ],
        "merge_order": ["learning memory", "recall gate", "kickoff order", "lesson draw", "pregame packet"],
        "blockers": [
            "35 defense lessons remain quarantined",
            "Render memory was not exercised",
            "Thursday result does not exist yet, so this game cannot be graded",
        ],
    }
