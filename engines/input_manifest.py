"""One input manifest per forecast.

engines/current_inputs.json lists the archived files the current-week engines read. A manifest binds one game, one
forecast time and one board to exact files, weeks and hashes. Anything missing, stale, changed or dated after the
forecast raises InputManifestError. There is no default cutoff and no older roster or play-by-play file to fall back on.

Archived replays (tests and research on finished weeks) say so with ReplayInputs. A protected run refuses them.
"""
from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = Path(__file__).with_name("current_inputs.json")
SCHEMA = "engine-input-manifest/1"
NFLVERSE = "data/historical/nflverse"
SCHEDULE = f"{NFLVERSE}/games.csv"
PLAYERS = "fixtures/players.parquet"
NGS = {"ngs_receiving": "data/ngs/nflverse_ngs_raw/ngs_receiving.csv.gz",
       "ngs_passing": "data/ngs/nflverse_ngs_raw/ngs_passing.csv.gz"}
SHARP = "data/coverage/sharp_coverage_2026.csv"
SHARP_MAX_AGE_DAYS = 7
EASTERN = ZoneInfo("America/New_York")


class InputManifestError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code, self.detail = code, detail
        super().__init__(f"{code}: {detail}")


@dataclass(frozen=True)
class ReplayInputs:
    """Inputs for replaying a finished week. Labelled in every output and refused by protected runs."""
    label: str
    cutoff: str
    roster_path: str | None = None


WEEK12_REPLAY = ReplayInputs("week-12 archived replay", "2026-11-24",
                             f"{NFLVERSE}/roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet")


def registry() -> dict:
    try:
        doc = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputManifestError("REGISTRY_UNREADABLE", f"{REGISTRY.name}: {exc}") from exc
    if doc.get("schema") != "current-inputs/1" or not doc.get("inputs"):
        raise InputManifestError("REGISTRY_UNREADABLE", "unexpected schema")
    return doc


def registered(name: str) -> str:
    try:
        return registry()["inputs"][name]["path"]
    except KeyError as exc:
        raise InputManifestError("INPUT_NOT_REGISTERED", name) from exc


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_sha256(doc) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def aware(raw, code: str) -> datetime:
    """A UTC time from an ISO string that carries its own zone."""
    try:
        value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError as exc:
        raise InputManifestError(code, f"{raw!r} is not an ISO timestamp") from exc
    if value.tzinfo is None:
        raise InputManifestError(code, f"{raw!r} needs a timezone-aware timestamp")
    return value.astimezone(timezone.utc)


def board_kickoff(board: dict) -> tuple[datetime, str]:
    """(kickoff in UTC, where it came from).

    Indoor boards carry no weather timestamp, only the game date and Eastern wall-clock time. Both are checked when
    both exist, so a wrong clock refuses instead of quietly winning.
    """
    game = board.get("game") or {}
    raw = (board.get("weather") or {}).get("kickoff_utc")
    weather = aware(raw, "KICKOFF_INVALID") if raw else None
    wall = None
    if game.get("date") and game.get("kickoff_et"):
        try:
            wall = datetime.strptime(f"{game['date']} {game['kickoff_et']}", "%Y-%m-%d %H:%M").replace(
                tzinfo=EASTERN).astimezone(timezone.utc)
        except ValueError as exc:
            raise InputManifestError("KICKOFF_INVALID", f"{game['date']} {game['kickoff_et']}") from exc
    if weather and wall and weather != wall:
        raise InputManifestError("KICKOFF_CONFLICT", f"weather {weather.isoformat()} vs game {wall.isoformat()}")
    if weather:
        return weather, "weather.kickoff_utc"
    if wall:
        return wall, "game.date + game.kickoff_et (America/New_York)"
    raise InputManifestError("KICKOFF_MISSING", "board has no kickoff time")


def input_week(board: dict) -> int:
    """Last week a forecast for this board may use: the week before the game."""
    game = board.get("game") or {}
    week = game.get("week")
    if week is None:
        parts = str(game.get("game_id") or "").split("_")
        week = parts[1] if len(parts) == 4 else None
    try:
        return int(week) - 1
    except (TypeError, ValueError) as exc:
        raise InputManifestError("WEEK_MISSING", "board has no game week") from exc


def _file(repo: Path, rel: str) -> Path:
    path = (repo / rel).resolve()
    if not path.is_relative_to(repo.resolve()):
        raise InputManifestError("INPUT_PATH_INVALID", rel)
    if not path.is_file():
        raise InputManifestError("INPUT_MISSING", rel)
    return path


def _sidecar(path: Path, rel: str) -> dict:
    try:
        return json.loads(path.with_suffix(".provenance.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputManifestError("PROVENANCE_MISSING", rel) from exc


def scheduled_games(repo: Path, season: int, through_week: int) -> set[str]:
    with _file(repo, SCHEDULE).open(newline="", encoding="utf-8") as f:
        return {r["game_id"] for r in csv.DictReader(f)
                if r["season"] == str(season) and r["game_type"] == "REG" and int(r["week"]) <= through_week}


def pbp_entry(rel: str, *, repo, season: int, week: int, cutoff: str, as_of: str, schedule: set[str] | None) -> dict:
    repo = Path(repo)
    path = _file(repo, rel)
    side, digest = _sidecar(path, rel), sha256_file(path)
    if side.get("sha256") != digest or side.get("file") != rel:
        raise InputManifestError("INPUT_HASH_MISMATCH", rel)
    if aware(side.get("pulled_utc"), "INPUT_TIMESTAMP_INVALID") > aware(as_of, "AS_OF_INVALID"):
        raise InputManifestError("INPUT_AFTER_AS_OF", f"{rel} was pulled {side['pulled_utc']}")
    p = pd.read_parquet(path, columns=["season", "week", "game_id", "game_date", "season_type"])
    p = p[(p.season == season) & (p.season_type == "REG")]
    used = p[p.game_date.astype(str) < cutoff]
    latest = int(used.week.max()) if len(used) else 0
    if latest < week - 1:
        raise InputManifestError("PBP_WEEK_STALE", f"{rel} gives week {latest} before {cutoff}; week {week - 1} is required")
    missing = sorted((schedule or set()) - set(used.game_id))
    if missing:
        raise InputManifestError("PBP_GAMES_MISSING", ", ".join(missing[:8]))
    return {"path": rel, "sha256": digest, "season": season, "latest_week": latest, "required_week": week - 1,
            "games_used": int(used.game_id.nunique()), "missing_games": [],
            "max_game_date_used": str(used.game_date.max()), "pulled_utc": side["pulled_utc"], "freshness": "CURRENT"}


def find_roster(sha256: str | None, *, repo=ROOT, season: int = 2026, not_after: datetime | None = None) -> str:
    """Archived roster whose bytes match the board's roster hash. No match refuses; a near miss is never used."""
    repo, late = Path(repo), []
    for side in sorted((repo / NFLVERSE).glob(f"roster_weekly_{season}*.provenance.json")):
        try:
            doc = json.loads(side.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rel = doc.get("file")
        if not sha256 or doc.get("sha256") != sha256 or not rel or not (repo / rel).is_file():
            continue
        if not_after is not None and aware(doc.get("pulled_utc"), "INPUT_TIMESTAMP_INVALID") > not_after:
            late.append(rel)
            continue
        return rel
    if late:
        raise InputManifestError("ROSTER_AFTER_BOARD", f"{late[0]} was archived after the board read its roster")
    raise InputManifestError("ROSTER_NOT_ARCHIVED", f"no archived roster has the board's hash {str(sha256)[:12]}")


def _roster_entry(board: dict, rel: str | None, *, repo: Path, as_of: str) -> dict:
    source = (board.get("sources") or {}).get("rosters") or {}
    retrieved = aware(source.get("retrieved_utc"), "INPUT_TIMESTAMP_INVALID")
    if retrieved > aware(as_of, "AS_OF_INVALID"):
        raise InputManifestError("INPUT_AFTER_AS_OF", "board roster was read after the forecast time")
    rel = rel or find_roster(source.get("sha256"), repo=repo, season=int(board["game"]["season"]), not_after=retrieved)
    path = _file(repo, rel)
    side, digest = _sidecar(path, rel), sha256_file(path)
    if digest != source.get("sha256") or digest != side.get("sha256"):
        raise InputManifestError("INPUT_HASH_MISMATCH", rel)
    week = int(board["game"]["week"])
    latest = int(pd.read_parquet(path, columns=["week"]).query("week <= @week").week.max())
    if latest < week - 1:
        raise InputManifestError("ROSTER_WEEK_STALE", f"{rel} stops at week {latest}")
    return {"path": rel, "sha256": digest, "latest_week": latest, "required_week": week - 1,
            "pulled_utc": side.get("pulled_utc"), "board_retrieved_utc": source["retrieved_utc"], "freshness": "CURRENT"}


def _context_entries(repo: Path, season: int, week: int, as_of: str) -> dict:
    """Charting that may lag. The lag is written down so nobody reads it as current."""
    out = {}
    for name, rel in NGS.items():
        path = _file(repo, rel)
        d = pd.read_csv(path, usecols=["season", "week"])
        latest = d[(d.season == season) & (d.week < week)].week.max()
        latest = int(latest) if pd.notna(latest) else 0
        out[name] = {"path": rel, "sha256": sha256_file(path), "latest_week": latest, "required_week": week - 1,
                     "freshness": "CURRENT" if latest >= week - 1 else "STALE"}
    path = _file(repo, SHARP)
    d = pd.read_csv(path)
    pulled = max(aware(x, "INPUT_TIMESTAMP_INVALID") for x in d.pulled_utc)
    when = aware(as_of, "AS_OF_INVALID")
    if pulled > when:
        raise InputManifestError("INPUT_AFTER_AS_OF", f"{SHARP} was pulled {pulled.isoformat()}")
    out["sharp_coverage"] = {"path": SHARP, "sha256": sha256_file(path), "pulled_utc": pulled.isoformat(),
                             "source_updated": str(d.source_updated.iloc[0]),
                             "freshness": "CURRENT" if when - pulled <= timedelta(days=SHARP_MAX_AGE_DAYS) else "STALE"}
    return out


def build_for_game(board: dict, *, as_of: str | None, cutoff: str | None = None, roster_snapshot: str | None = None,
                   pbp_2026: str | None = None, repo=ROOT) -> dict:
    repo, game = Path(repo), board.get("game") or {}
    when = aware(as_of, "AS_OF_INVALID")
    kickoff, kickoff_source = board_kickoff(board)
    if when >= kickoff:
        raise InputManifestError("AS_OF_NOT_PREGAME", f"{when.isoformat()} is not before kickoff {kickoff.isoformat()}")
    game_day = kickoff.astimezone(EASTERN).date().isoformat()
    cutoff = cutoff or game_day
    try:
        datetime.strptime(cutoff, "%Y-%m-%d")
    except ValueError as exc:
        raise InputManifestError("CUTOFF_INVALID", cutoff) from exc
    if cutoff > game_day:
        raise InputManifestError("CUTOFF_AFTER_GAME", f"{cutoff} is after {game_day}")
    season, week = int(game["season"]), input_week(board) + 1
    inputs = {}
    for name in ("pbp_2024", "pbp_2025"):
        entry = dict(registry()["inputs"][name])
        if sha256_file(_file(repo, entry["path"])) != entry["sha256"]:
            raise InputManifestError("INPUT_HASH_MISMATCH", entry["path"])
        inputs[name] = entry
    inputs["pbp_2026"] = pbp_entry(pbp_2026 or registered("pbp_2026"), repo=repo, season=season, week=week,
                                   cutoff=cutoff, as_of=as_of, schedule=scheduled_games(repo, season, week - 1))
    inputs["roster"] = _roster_entry(board, roster_snapshot, repo=repo, as_of=as_of)
    inputs["players"] = {"path": PLAYERS, "sha256": sha256_file(_file(repo, PLAYERS))}
    inputs |= _context_entries(repo, season, week, as_of)
    doc = {"schema": SCHEMA, "mode": "CURRENT_WEEK", "game_id": game["game_id"], "season": season, "week": week,
           "as_of": when.isoformat(), "cutoff": cutoff, "kickoff_utc": kickoff.isoformat(),
           "kickoff_source": kickoff_source, "board_sha256": canonical_sha256(board), "inputs": inputs,
           "projection_ready": False}
    return doc | {"manifest_sha256": canonical_sha256(doc)}


def validate(doc: dict, *, repo=ROOT, game_id: str, as_of: str | None, board: dict | None = None) -> dict:
    """Re-check a saved manifest against this game, time, board and the bytes on disk."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or not doc.get("inputs"):
        raise InputManifestError("MANIFEST_SCHEMA_INVALID", str((doc or {}).get("schema") if isinstance(doc, dict) else type(doc)))
    if doc.get("manifest_sha256") != canonical_sha256({k: v for k, v in doc.items() if k != "manifest_sha256"}):
        raise InputManifestError("MANIFEST_DIGEST_MISMATCH", "the manifest was edited after it was built")
    if doc.get("game_id") != game_id:
        raise InputManifestError("MANIFEST_GAME_MISMATCH", f"{doc.get('game_id')} is not {game_id}")
    if aware(as_of, "AS_OF_INVALID") != aware(doc["as_of"], "AS_OF_INVALID"):
        raise InputManifestError("MANIFEST_AS_OF_MISMATCH", f"{doc['as_of']} is not {as_of}")
    if board is not None and canonical_sha256(board) != doc["board_sha256"]:
        raise InputManifestError("MANIFEST_BOARD_MISMATCH", "the board changed after the manifest was built")
    for name, entry in doc["inputs"].items():
        if sha256_file(_file(Path(repo), entry["path"])) != entry["sha256"]:
            raise InputManifestError("INPUT_HASH_MISMATCH", f"{name}: {entry['path']}")
    return doc


def load(path, game_id: str) -> dict:
    """Read one manifest file, or <game_id>.input_manifest.json from a directory."""
    if not path:
        raise InputManifestError("INPUT_MANIFEST_REQUIRED",
                                 "build one with python3 -m tools.build_input_manifest and pass --input-manifest")
    path = Path(path)
    path = path / f"{game_id}.input_manifest.json" if path.is_dir() else path
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputManifestError("INPUT_MANIFEST_REQUIRED", f"cannot read {path}: {exc}") from exc
