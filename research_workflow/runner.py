"""Idempotent local-packet workflow suitable for a Render cron command.

It inventories one season/week from the repository's existing packet index
and validates point-in-time provenance. A simulation runs only when
require_engine is set and a callable returns a named engine plus a positive
trial count. A checkpoint is not a simulation. projection_ready stays false.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.orchestrator.modules import game_identity, matchup_edges, rain_adjustment
from pipeline.orchestrator.spec import GameCall, ModuleResult

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDEX = ROOT / "pregame" / "packets" / "latest.json"
DEFAULT_OUT = ROOT / "runs" / "research_workflow"
SCHEMA = "nfl-research-workflow/1"
SUPPORTED_STAGES = ("game_identity", "matchup_edges", "rain_adjustment")
UNIMPLEMENTED_STAGES = (
    "official_slate_refresh", "play_by_play_refresh", "weekly_rosters_and_snaps_refresh",
    "injury_and_transaction_refresh", "qb_rb_point_in_time_resolution", "weather_and_roof_refresh",
    "coverage_charting_refresh", "shared_personnel_snapshot", "sim_v7", "spatial", "dooe",
    "execution_evidence_verification", "quantile_archive", "full_readiness_manifest",
)
_GAME_ID = re.compile(r"^\d{4}_\d{2}_[A-Z0-9]+_[A-Z0-9]+$")


class WorkflowError(Exception):
    """An expected fail-closed workflow error with a stable classification."""

    def __init__(self, classification: str, message: str):
        super().__init__(message)
        self.classification = classification


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()


def _utc(value: Any, *, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError("PROVENANCE_MISSING", f"{field} is absent")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise WorkflowError("PROVENANCE_MALFORMED", f"{field} is not ISO-8601: {value!r}") from exc
    if result.tzinfo is None:
        raise WorkflowError("PROVENANCE_MISSING_TIMEZONE", f"{field} has no timezone")
    return result.astimezone(timezone.utc)


def _revision() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _load_json(path: Path, classification: str) -> tuple[dict, bytes]:
    try:
        raw = path.read_bytes()
        value = json.loads(raw)
    except FileNotFoundError as exc:
        raise WorkflowError(classification, f"missing local file: {path}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise WorkflowError(classification, f"cannot read {path}: {type(exc).__name__}: {exc}") from exc
    if not isinstance(value, dict):
        raise WorkflowError("SCHEMA_MISMATCH", f"expected JSON object in {path}")
    return value, raw


def _packet_path(index_path: Path, entry: dict) -> Path:
    raw = entry.get("packet")
    if not isinstance(raw, str) or not raw:
        raise WorkflowError("MISSING_LOCAL_INPUT", "selected game has no packet path in index")
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    try:
        candidate.resolve().relative_to(ROOT.resolve())
    except ValueError as exc:
        raise WorkflowError("INVALID_INPUT_PATH", f"packet path escapes repository: {raw}") from exc
    return candidate


def _validate_packet(packet: dict, entry: dict, season: int, week: int, as_of: datetime) -> None:
    game = packet.get("game")
    if not isinstance(game, dict):
        raise WorkflowError("SCHEMA_MISMATCH", "packet.game must be an object")
    game_id = entry.get("game_id")
    if not isinstance(game_id, str) or not _GAME_ID.fullmatch(game_id):
        raise WorkflowError("SCHEMA_MISMATCH", f"invalid game id: {game_id!r}")
    expected = {"game_id": game_id, "season": season, "week": week}
    mismatches = {key: {"index": expected[key], "packet": game.get(key)}
                  for key in expected if game.get(key) != expected[key]}
    if mismatches:
        raise WorkflowError("GAME_IDENTITY_MISMATCH", json.dumps(mismatches, sort_keys=True))
    for key in ("away", "home", "date", "kickoff_et"):
        if not game.get(key):
            raise WorkflowError("SCHEMA_MISMATCH", f"packet.game.{key} is missing")

    generated = _utc(packet.get("generated_utc"), field="packet.generated_utc")
    if generated > as_of:
        raise WorkflowError("AS_OF_VIOLATION", "packet was generated after requested --as-of")
    source_rows = packet.get("sources")
    if not isinstance(source_rows, dict):
        raise WorkflowError("PROVENANCE_MISSING", "packet.sources is absent or not an object")
    for name, source in source_rows.items():
        if not isinstance(source, dict):
            continue
        status = str(source.get("status") or "").upper()
        if not status.startswith("OK"):
            continue
        retrieved = _utc(source.get("retrieved_utc"), field=f"sources.{name}.retrieved_utc")
        if retrieved > as_of:
            raise WorkflowError("AS_OF_VIOLATION", f"source {name} was retrieved after requested --as-of")


def _atomic_create(path: Path, payload: dict) -> None:
    """Publish a file once. Existing content is accepted only when byte-identical."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, default=str).encode() + b"\n"
    try:
        fd, temp_name = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temp_name, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise WorkflowError("CHECKPOINT_CONFLICT", f"immutable checkpoint differs: {path}")
        finally:
            os.unlink(temp_name)
    except WorkflowError:
        raise
    except OSError as exc:
        raise WorkflowError("CHECKPOINT_WRITE_FAILED", f"{path}: {type(exc).__name__}: {exc}") from exc


def _source_fingerprint() -> dict:
    files = [Path(__file__), Path(__file__).with_name("__main__.py"),
             ROOT / "pipeline" / "orchestrator" / "modules.py",
             ROOT / "pipeline" / "orchestrator" / "spec.py"]
    return {str(path.relative_to(ROOT)): _sha(path.read_bytes()) for path in files}


def _registry():
    """Only packet-pure existing adapters; deliberately excludes cache/network-aware stages."""
    return (
        ("game_identity", "adapter", game_identity, ()),
        ("matchup_edges", "analytical", matchup_edges, ("game_identity",)),
        ("rain_adjustment", "analytical", rain_adjustment, ("game_identity",)),
    )


def _invoke_engine(packet, engine):
    """Call one engine. No named engine and trial count means it did not run."""
    recall = packet.get("lesson_recall")
    if not isinstance(recall, dict) or not recall.get("recall_id"):
        raise WorkflowError("MISSING_LESSON_RECALL", "pregame lesson recall is required before a simulation")
    if engine is None:
        raise WorkflowError("ENGINE_UNAVAILABLE", "no simulation callable was supplied")
    started = datetime.now(timezone.utc)
    output = engine(packet)
    if not isinstance(output, dict):
        raise WorkflowError("ENGINE_OUTPUT_INVALID", "simulation did not return an object")
    trials = output.get("trials")
    engine_id = output.get("engine_id")
    if not isinstance(trials, int) or trials < 1 or not engine_id:
        raise WorkflowError("ENGINE_OUTPUT_INVALID", "simulation did not name an engine and a positive trial count")
    return {
        "engine_invoked": True,
        "engine_id": engine_id,
        "trials": trials,
        "seed": output.get("seed"),
        "summary": {key: value for key, value in output.items() if key != "draws"},
        "started_utc": started.isoformat(),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
    }


def _run_game(game_id: str, packet: dict, as_of_text: str, attempt: int, game_dir: Path,
              engine=None, require_engine: bool = False) -> dict:
    rows: list[dict] = []
    completed: set[str] = set()
    for module_id, execution_class, fn, dependencies in _registry():
        if not set(dependencies) <= completed:
            rows.append({"module_id": module_id, "status": "SKIPPED", "classification": "DEPENDENCY_FAILED"})
            continue
        try:
            result = fn(GameCall(game_id, packet, {}, game_dir / module_id, attempt, module_id, as_of_text))
            if not isinstance(result, ModuleResult):
                raise TypeError(f"expected ModuleResult, got {type(result).__name__}")
            rows.append({"module_id": module_id, "execution_class": execution_class,
                         "status": result.status, "output": result.output or {},
                         "warnings": result.warnings or [], "classification": None})
            if result.status in {"PASS", "PARTIAL", "NOT_APPLICABLE"}:
                completed.add(module_id)
        except Exception as exc:  # one stage/game cannot abort other games
            rows.append({"module_id": module_id, "execution_class": execution_class,
                         "status": "FAILED", "classification": "MODULE_EXCEPTION",
                         "error": f"{type(exc).__name__}: {exc}"})
    failed = [row for row in rows if row["status"] in {"FAILED", "SKIPPED", "BLOCKED"}]
    status = "FAILED" if failed else ("PARTIAL" if any(row["status"] == "PARTIAL" for row in rows) else "PASS")
    receipt = None
    if require_engine and status != "FAILED":
        try:
            receipt = _invoke_engine(packet, engine)
        except WorkflowError as exc:
            return {"game_id": game_id, "attempt": attempt, "status": "FAILED",
                    "classification": exc.classification, "error": str(exc),
                    "modules": rows, "engine_invoked": False,
                    "unsupported_stages": list(UNIMPLEMENTED_STAGES)}
    return {"game_id": game_id, "attempt": attempt, "status": status,
            "classification": "MODULE_EXCEPTION" if failed else None,
            "modules": rows, "engine_invoked": bool(receipt and receipt["engine_invoked"]),
            "engine": receipt,
            "unsupported_stages": list(UNIMPLEMENTED_STAGES)}


def execute(*, season: int, week: int, as_of_text: str, index_path: Path = DEFAULT_INDEX,
            out_dir: Path = DEFAULT_OUT, max_attempts: int = 2, resume: bool = False,
            engine=None, require_engine: bool = False) -> dict:
    as_of = _utc(as_of_text, field="--as-of")
    try:
        index_path = index_path.resolve(strict=True)
        index_path.relative_to(ROOT.resolve())
    except (OSError, ValueError) as exc:
        raise WorkflowError("MISSING_LOCAL_INPUT", f"index must be an existing repository-local file: {exc}") from exc
    index, index_bytes = _load_json(index_path, "MISSING_LOCAL_INPUT")
    if index.get("season") != season or not isinstance(index.get("games"), list):
        raise WorkflowError("SCHEMA_MISMATCH", "packet index season/schema does not match request")
    entries = [row for row in index["games"] if isinstance(row, dict) and row.get("week") == week]
    if not entries:
        raise WorkflowError("NO_MATCHING_GAMES", f"no week {week} games in local index for season {season}")
    entries.sort(key=lambda row: str(row.get("game_id", "")))

    packet_paths: dict[str, Path] = {}
    packet_hashes: dict[str, str] = {}
    input_errors: dict[str, dict] = {}
    for entry in entries:
        game_id = str(entry.get("game_id") or "<missing-game-id>")
        try:
            path = _packet_path(index_path, entry)
            packet, raw = _load_json(path, "MISSING_LOCAL_INPUT")
            _validate_packet(packet, entry, season, week, as_of)
            packet_paths[game_id] = path
            packet_hashes[game_id] = _sha(raw)
        except WorkflowError as exc:
            input_errors[game_id] = {"status": "FAILED", "classification": exc.classification, "error": str(exc)}

    command_fingerprint = {"files": _source_fingerprint(), "revision": _revision()}
    run_seed = {"schema": SCHEMA, "season": season, "week": week, "as_of": as_of.isoformat(),
                "index_sha256": _sha(index_bytes), "packet_sha256": packet_hashes,
                "input_errors": input_errors, "implementation": command_fingerprint,
                "require_engine": require_engine,
                "engine_name": getattr(engine, "__name__", None) if require_engine else None}
    run_id = _sha(_canonical(run_seed))[:20]
    root = out_dir.resolve() / run_id
    root.mkdir(parents=True, exist_ok=True)
    run_record = {**run_seed, "run_id": run_id, "created_at_utc": datetime.now(timezone.utc).isoformat(),
                  "projection_ready": False, "research_only": True,
                  "supported_stages": list(SUPPORTED_STAGES), "engine_invoked": False,
                  "unsupported_stages": list(UNIMPLEMENTED_STAGES)}
    run_record_path = root / "run.json"
    resumed_existing = run_record_path.exists()
    if resumed_existing:
        stored = json.loads(run_record_path.read_text())
        for key, value in run_seed.items():
            if stored.get(key) != value:
                raise WorkflowError("RUN_ID_CONFLICT", f"run directory metadata differs for {key}")
    else:
        _atomic_create(root / "run.json", run_record)

    # Linux Render and local macOS both provide flock. It releases automatically on process death.
    with (root / ".lock").open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        final_path = root / "result.json"
        if final_path.exists():
            return json.loads(final_path.read_text())
        if resumed_existing and not resume:
            raise WorkflowError("RESUME_REQUIRED", f"incomplete run {run_id} exists; pass --resume")
        game_results: list[dict] = []
        for entry in entries:
            game_id = str(entry.get("game_id") or "<missing-game-id>")
            game_dir = root / "games" / game_id
            game_dir.mkdir(parents=True, exist_ok=True)
            existing = sorted(game_dir.glob("attempt-*.json"))
            prior = json.loads(existing[-1].read_text()) if existing else None
            if prior and prior.get("status") in {"PASS", "PARTIAL"}:
                game_results.append(prior)
                continue
            if prior and len(existing) >= max_attempts:
                game_results.append(prior)
                continue
            if game_id in input_errors:
                result = prior or {"game_id": game_id, "attempt": 1,
                                   "status": "FAILED", **input_errors[game_id],
                                   "engine_invoked": False, "unsupported_stages": list(UNIMPLEMENTED_STAGES)}
                if prior is None:
                    _atomic_create(game_dir / "attempt-001.json", result)
            else:
                result = prior or {}
                for attempt in range(len(existing) + 1, max_attempts + 1):
                    try:
                        packet, raw = _load_json(packet_paths[game_id], "MISSING_LOCAL_INPUT")
                        if _sha(raw) != packet_hashes[game_id]:
                            raise WorkflowError("INPUT_CHANGED_DURING_RUN", "packet changed after run identity was computed")
                        _validate_packet(packet, entry, season, week, as_of)
                        result = _run_game(game_id, packet, as_of_text, attempt, game_dir,
                                           engine=engine, require_engine=require_engine)
                        del packet
                    except WorkflowError as exc:
                        result = {"game_id": game_id, "attempt": attempt, "status": "FAILED",
                                  "classification": exc.classification, "error": str(exc),
                                  "engine_invoked": False, "unsupported_stages": list(UNIMPLEMENTED_STAGES)}
                    except Exception as exc:  # unexpected failure remains scoped to this game
                        result = {"game_id": game_id, "attempt": attempt, "status": "FAILED",
                                  "classification": "GAME_EXECUTION_EXCEPTION",
                                  "error": f"{type(exc).__name__}: {exc}", "engine_invoked": False,
                                  "unsupported_stages": list(UNIMPLEMENTED_STAGES)}
                    _atomic_create(game_dir / f"attempt-{attempt:03d}.json", result)
                    if result.get("status") in {"PASS", "PARTIAL"}:
                        break
            game_results.append(result)
        status = "FAILED" if any(g.get("status") == "FAILED" for g in game_results) else (
            "PARTIAL" if any(g.get("status") == "PARTIAL" for g in game_results) else "PASS")
        result = {"schema": SCHEMA, "run_id": run_id, "status": status,
                  "season": season, "week": week, "as_of": as_of.isoformat(),
                  "code_revision": command_fingerprint["revision"],
                  "input_index_sha256": _sha(index_bytes), "packet_sha256": packet_hashes,
                  "games_expected": len(entries), "games_checkpointed": len(game_results),
                  "games": game_results, "projection_ready": False, "research_only": True,
                  "require_engine": require_engine,
                  "engine_invoked": require_engine and bool(game_results) and all(g.get("engine_invoked") for g in game_results),
                  "unsupported_stages": list(UNIMPLEMENTED_STAGES)}
        if len(game_results) == len(entries) and all((root / "games" / str(g.get("game_id")) / f"attempt-{int(g.get('attempt') or 1):03d}.json").exists() for g in game_results):
            _atomic_create(final_path, result)
        return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--week", type=int, required=True)
    parser.add_argument("--as-of", required=True, help="timezone-qualified ISO-8601 timestamp")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX, help="existing local packet index only")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--resume", action="store_true", help="resume an incomplete matching run")
    parser.add_argument("--require-engine", action="store_true",
                        help="fail the game unless a simulation callable returns trials")
    args = parser.parse_args(argv)
    if not 1 <= args.week <= 22 or args.season < 1999 or args.max_attempts < 1:
        parser.error("season/week/max-attempts outside supported bounds")
    try:
        result = execute(season=args.season, week=args.week, as_of_text=args.as_of,
                         index_path=args.index, out_dir=args.out,
                         max_attempts=args.max_attempts, resume=args.resume,
                         require_engine=args.require_engine)
    except WorkflowError as exc:
        print(json.dumps({"status": "FAILED", "classification": exc.classification, "error": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps({"run_id": result["run_id"], "status": result["status"],
                      "games_completed": result["games_checkpointed"], "games_expected": result["games_expected"],
                      "projection_ready": False, "engine_invoked": result["engine_invoked"],
                      "result": str(args.out.resolve() / result["run_id"] / "result.json")}, sort_keys=True))
    return 0 if result["status"] in {"PASS", "PARTIAL"} else 1


if __name__ == "__main__":
    sys.exit(main())
