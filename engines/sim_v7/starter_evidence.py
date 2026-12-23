"""Sourced starting-quarterback evidence for one game, kept outside the generated board.

The board lists the depth-chart starter and is rebuilt several times a day, so an edit there does not last. A club can
name a different starter days before the chart changes. data/qb_starter_evidence/<game_id>.json holds those statements
as qb_resolver evidence rows. This module only loads and checks them; qb_resolver still applies the forecast-time
cutoff, roster membership and official-inactive vetoes, and still refuses when the evidence does not settle it.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .personnel_receipts import OFFICIAL_STARTER
from .qb_resolver import QBEvidence, QBResolutionError, evidence_is_valid

SCHEMA = "simv7-qb-starter-evidence/1"
DIR = "data/qb_starter_evidence"
NAMES_STARTER = {"confirmed_starter", "expected_starter", "starter"}


def load(repo, game_id: str) -> tuple[dict[str, list[dict]], dict | None]:
    """({team: evidence rows}, {path, sha256}), or ({}, None) when the game has no file."""
    path = Path(repo) / DIR / f"{game_id}.json"
    if not path.is_file():
        return {}, None
    raw = path.read_bytes()
    try:
        doc = json.loads(raw)
        teams = doc["team_evidence"]
        if doc["schema"] != SCHEMA or doc["game_id"] != game_id or not set(teams) <= set(game_id.split("_")[2:]):
            raise ValueError("schema, game or team does not match the file name")
        for team, rows in teams.items():
            for row in rows:
                if QBEvidence.from_dict(row).team_id != team:
                    raise ValueError(f"{team} row names team {row['team_id']}")
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise QBResolutionError("QB_STARTER_EVIDENCE_INVALID", f"{path.name}: {exc!r}") from exc
    return teams, {"path": f"{DIR}/{path.name}", "sha256": hashlib.sha256(raw).hexdigest()}


def names_other_starter(rows: list[dict], *, team: str, as_of: str, listed_player_id: str) -> bool:
    """True when an official statement known at the forecast time names someone other than the listed quarterback."""
    for row in rows:
        e = QBEvidence.from_dict(row)
        if (e.source_kind in OFFICIAL_STARTER and e.status in NAMES_STARTER and e.player_id != listed_player_id
                and evidence_is_valid(e, team_id=team, as_of=as_of)[0]):
            return True
    return False
