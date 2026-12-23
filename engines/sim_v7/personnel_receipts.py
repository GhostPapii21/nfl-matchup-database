"""What is actually known about who plays: one actives receipt and one quarterback receipt per team.

Reads the archived club inactives captures. A capture counts only when it was published and retrieved before the
forecast time, names the right game, and lists players with positions. The free-text fallback parser has listed
available players as inactive, so its rows are shown as UNVERIFIED_PARSE and never remove anyone.
"""
from __future__ import annotations

import json
import re
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

from engines.input_manifest import InputManifestError, aware
from .qb_resolver import QBResolutionError

INACTIVES_DIR = "phase15/inactives"
DUE_BEFORE_KICKOFF = timedelta(minutes=90)
EARLIEST_BEFORE_KICKOFF = timedelta(hours=6)
OFFICIAL_STARTER = {"official_nfl_starter_announcement", "official_team_starter_announcement", "official_coach_statement"}
ALIASES = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}


def _norm(name) -> str:
    s = re.sub(r"[^a-z ]", "", str(name).lower().replace("-", " "))
    return " ".join(w for w in s.split() if w not in {"jr", "sr", "ii", "iii", "iv", "v"})


def _captures(folder: Path, game_id: str, as_of):
    """Newest first, only what had been retrieved by the forecast time."""
    found = []
    for path in (folder / game_id).glob("*.json"):
        raw = path.read_bytes()
        try:
            doc = json.loads(raw)
            when = aware(doc.get("retrieved_utc"), "INACTIVES_TIMESTAMP_INVALID")
        except (InputManifestError, ValueError):
            continue
        if doc.get("game_id") == game_id and when <= as_of:
            found.append((when, path.name, sha256(raw).hexdigest(), doc))
    return sorted(found, key=lambda x: x[:2], reverse=True)


def _read_team(team: str, rows, captures: list, *, as_of, kickoff) -> dict:
    absent = {"status": "PENDING_NOT_YET_DUE" if as_of < kickoff - DUE_BEFORE_KICKOFF else "MISSING",
              "due_utc": (kickoff - DUE_BEFORE_KICKOFF).isoformat()}
    for _, name, digest, doc in captures:
        entry = next((v for k, v in (doc.get("teams") or {}).items() if ALIASES.get(k, k) == team), None)
        if not entry or entry.get("status") != "OK" or not entry.get("players"):
            continue
        receipt = {"source": entry.get("source"), "source_url": entry.get("url"),
                   "published_utc": entry.get("published_utc"), "retrieved_utc": doc["retrieved_utc"],
                   "file": name, "file_sha256": digest, "listed": [p.get("name") for p in entry["players"]]}
        try:
            published = aware(entry.get("published_utc"), "INACTIVES_TIMESTAMP_INVALID")
            listed_kickoff = aware(doc.get("kickoff_utc"), "INACTIVES_TIMESTAMP_INVALID")
        except InputManifestError:
            return receipt | {"status": "INVALID_TIMESTAMP"}
        if listed_kickoff != kickoff:
            return receipt | {"status": "KICKOFF_CONFLICT"}
        if published > as_of or published >= kickoff:
            continue
        if published < kickoff - EARLIEST_BEFORE_KICKOFF:
            return receipt | {"status": "STALE_LIST"}
        if any(not p.get("pos") for p in entry["players"]):
            return receipt | {"status": "UNVERIFIED_PARSE"}
        roster = rows[rows.team == team]
        out, unmatched = [], []
        for p in entry["players"]:
            hit = roster[roster.full_name.map(_norm) == _norm(p.get("name"))]
            if len(hit) == 1:
                out.append(str(hit.gsis_id.iloc[0]))
            else:
                unmatched.append(p.get("name"))
        if unmatched:
            return receipt | {"status": "UNMATCHED_NAMES", "unmatched": unmatched}
        members = roster[roster.status.isin(["ACT", "INA"])].gsis_id.astype(str)
        return receipt | {"status": "CONFIRMED", "inactive_player_ids": sorted(out),
                          "active_player_ids": sorted(set(members) - set(out))}
    return absent


def read_actives(game_id: str, teams, rows, *, as_of, kickoff, inactives_dir) -> dict:
    as_of, kickoff = aware(as_of, "AS_OF_INVALID"), aware(kickoff, "KICKOFF_INVALID")
    captures = _captures(Path(inactives_dir), game_id, as_of)
    return {t: _read_team(t, rows, captures, as_of=as_of, kickoff=kickoff) for t in teams}


def _quarterback(resolution: dict | None, actives: dict) -> dict:
    r = resolution or {}
    pid = r.get("selected_player_id") or r.get("starter_player_id") or r.get("player_id")
    out = {"player_id": pid, "player_name": r.get("starter_name") or r.get("player_name"),
           "resolution_status": r.get("status")}
    if not pid:
        return out | {"status": "UNRESOLVED"}
    if pid in actives.get("inactive_player_ids", ()):
        return out | {"status": "REFUSED_OFFICIALLY_INACTIVE", "source_url": actives.get("source_url")}
    if r.get("selected_mode") == "conditional":
        return out | {"status": "CONDITIONAL_SCENARIO"}
    for e in r.get("evidence") or []:
        if isinstance(e, dict) and e.get("player_id") == pid and e.get("source_kind") in OFFICIAL_STARTER:
            return out | {"status": "CONFIRMED_OFFICIAL", "source_url": e.get("source_url"),
                          "published_utc": e.get("published_at")}
    if r.get("status") == "LISTED_QB_ELIGIBLE":
        return out | {"status": "LISTED_NOT_ANNOUNCED"}
    return out | {"status": "SOURCED_NOT_OFFICIAL"}


def build(game_id: str, teams, rows, qb_resolution: dict, *, as_of, kickoff, inactives_dir, actives=None) -> dict:
    actives = actives or read_actives(game_id, teams, rows, as_of=as_of, kickoff=kickoff, inactives_dir=inactives_dir)
    return {"schema": "personnel-receipts/1", "game_id": game_id, "as_of": aware(as_of, "AS_OF_INVALID").isoformat(),
            "kickoff_utc": aware(kickoff, "KICKOFF_INVALID").isoformat(), "projection_ready": False,
            "teams": {t: {"actives": actives[t], "quarterback": _quarterback(qb_resolution.get(t), actives[t])}
                      for t in teams}}


def require_usable(doc: dict) -> dict:
    for team, row in doc["teams"].items():
        if row["quarterback"]["status"] == "REFUSED_OFFICIALLY_INACTIVE":
            raise QBResolutionError("QB_OFFICIALLY_INACTIVE",
                                    f"{team}: {row['quarterback']['player_name']} is on the official inactive list", row)
    return doc
