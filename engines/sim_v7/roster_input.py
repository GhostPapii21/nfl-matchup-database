"""Bind the native pregame roster to actual archived bytes, not a dashboard label."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import pandas as pd

from engines.asof import kickoff_utc


def _utc(raw: str | None) -> datetime:
    try:
        value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if value.tzinfo is None:
            raise ValueError("timezone missing")
        return value.astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError("roster evidence requires a timezone-aware timestamp") from exc


def board_kickoff(board: dict) -> datetime:
    """The weather block carries the kickoff, and indoor games have none: use the game's own Eastern date and time."""
    game, clock = board.get("game") or {}, (board.get("weather") or {}).get("kickoff_utc")
    if clock is None and game.get("date") and game.get("kickoff_et"):
        clock = kickoff_utc(game["date"], game["kickoff_et"])
    return _utc(clock)


def load_snapshot(path: str, *, repo: str, board: dict, as_of: str | None,
                  teams: set[str], team_aliases: dict) -> tuple[pd.DataFrame, dict]:
    """Read the nominated snapshot; reject inconsistency instead of falling back."""
    root = Path(repo).resolve()
    local = (root / path).resolve()
    if (not local.is_relative_to(root / "data/historical/nflverse") or
            local.suffix != ".parquet"):
        raise ValueError("roster snapshot must be an archived nflverse parquet")
    sidecar = local.with_suffix(".provenance.json").resolve()
    if not sidecar.is_relative_to(root / "data/historical/nflverse"):
        raise ValueError("roster provenance must be an archived nflverse sidecar")
    prov_bytes = sidecar.read_bytes()
    side = json.loads(prov_bytes)
    source = (board.get("sources") or {}).get("rosters") or {}
    published = _utc(side.get("pulled_utc"))
    board_retrieval = _utc(source.get("retrieved_utc"))
    forecast = _utc(as_of)
    kickoff = board_kickoff(board)
    if not (published <= board_retrieval <= forecast < kickoff):
        raise ValueError("roster evidence violates the pregame evidence cutoff")
    rel = local.relative_to(root).as_posix()
    if side.get("file") != rel or side.get("source_url") != source.get("url"):
        raise ValueError("roster snapshot path or publisher conflicts with declared provenance")
    raw = local.read_bytes()
    actual = sha256(raw).hexdigest()
    if actual != side.get("sha256") or actual != source.get("sha256"):
        raise ValueError("roster snapshot SHA256 does not match board and sidecar")
    if source.get("bytes", len(raw)) != len(raw):
        raise ValueError("roster snapshot byte count does not match board")
    rows = pd.read_parquet(BytesIO(raw))
    season, week = int(board["game"]["season"]), int(board["game"]["week"])
    if side.get("season", season) != season or (
            "season" in rows and not rows["season"].eq(season).all()):
        raise ValueError("roster snapshot season does not match game")
    required = {"team", "week", "gsis_id", "full_name", "position", "status"}
    if not required <= set(rows.columns):
        raise ValueError("roster snapshot is missing required player identity columns")
    rows = rows.assign(team=rows.team.map(lambda t: team_aliases.get(t, t)))
    rows = rows[rows.team.isin(teams) & rows.week.le(week) & rows.gsis_id.notna()]
    latest = rows[rows.week.eq(rows.groupby("team").week.transform("max"))]
    week_by_team = {str(k): int(v) for k, v in latest.groupby("team").week.max().items()}
    if set(week_by_team) != teams or min(week_by_team.values()) < (week - 1):
        raise ValueError("roster snapshot does not cover both teams up to the game week")
    if latest.gsis_id.duplicated().any():
        raise ValueError("roster snapshot contains ambiguous team/player identity")
    return latest, {
        "mode": "BOARD_HASH_VERIFIED_SNAPSHOT", "path": rel, "sha256": actual,
        "url": side["source_url"], "retrieved_utc": side["pulled_utc"],
        "board_retrieved_utc": source["retrieved_utc"],
        "provenance_sha256": sha256(prov_bytes).hexdigest(),
        "week_by_team": week_by_team, "membership_only": True,
    }
