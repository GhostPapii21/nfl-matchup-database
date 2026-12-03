"""Explicit local SIM V7 → Spatial/DOOE adapter. Never enables production."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from personnel.scenario_adapter import PersonnelError, scenario_from_snapshot, verified_frozen_personnel

from .runner import WorkflowError, _GAME_ID, _atomic_create, _canonical, _load_json, _lock_until, _sha, _utc

TRIALS = 100_000
PRIMARY = {"favorite_controls", "competitive", "underdog_chases"}
STAGES = ("sim_v7", "spatial", "dooe")
RECEIPT_SCHEMA = "nfl-research-engine-adapter/1"
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
OUTPUT_SIZE = 64 * 1024 * 1024


def _seal(path: Path, limit: int = OUTPUT_SIZE) -> str:
    import hashlib
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as fp:
        for data in iter(lambda: fp.read(1024 * 1024), b""):
            n += len(data)
            if n > limit:
                raise WorkflowError("ENGINE_ARTIFACT_SIZE", f"engine artifact exceeds {limit} bytes: {path.name}")
            h.update(data)
    if not n:
        raise WorkflowError("ENGINE_ARTIFACT_MISSING", f"empty engine artifact: {path.name}")
    return h.hexdigest()


def _checked_git(root: Path, revision: str) -> None:
    def git(*argv: str) -> str:
        return subprocess.check_output(["git", *argv], cwd=root, text=True, timeout=30).strip()
    if git("rev-parse", "HEAD") != revision:
        raise WorkflowError("ENGINE_REVISION_MISMATCH", "engine checkout is not at requested exact SHA")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise WorkflowError("DIRTY_ENGINE_CHECKOUT", "tracked engine checkout must be clean")


def _check_plan(root: Path, request: dict, personnel: Path) -> tuple[Path, dict]:
    gid = request["game_id"]
    if not _GAME_ID.fullmatch(gid) or not FULL_SHA.fullmatch(request["revision"]):
        raise WorkflowError("ENGINE_PLAN_INVALID", "expected canonical game ID and exact Git SHA")
    if any(not SHA256.fullmatch(request[k]) for k in ("board_sha256", "personnel_sha256")):
        raise WorkflowError("ENGINE_PLAN_INVALID", "board and personnel require exact SHA-256")
    cutoff = date.fromisoformat(request["cutoff"])
    observed = _utc(request["as_of"], field="as-of")
    compared = _utc(request["kickoff_utc"], field="kickoff")
    if not 60 <= request["timeout"] <= 1800 or observed >= compared:
        raise WorkflowError("ENGINE_PLAN_INVALID", "timeout outside 60–1800s or non-pregame cutoff")
    board = root / "dashboard" / "data" / f"{gid}.json"
    doc, raw = _load_json(board, "ENGINE_BOARD_MISSING")
    if _sha(raw) != request["board_sha256"]:
        raise WorkflowError("ENGINE_BOARD_MISMATCH", "board does not match pinned SHA-256")
    g = doc.get("game", {})
    _, _, away, home = gid.split("_")
    if (g.get("game_id", gid) != gid or g.get("away") != away
            or g.get("home") != home or g.get("date") != cutoff.isoformat()):
        raise WorkflowError("ENGINE_BOARD_MISMATCH", "board identities/date disagree with the requested game")
    # The caller supplies an independently checked kickoff. Never use a value
    # derived from completion timestamps or the current clock.
    known = g.get("kickoff_utc") or (doc.get("weather") or {}).get("kickoff_utc")
    local_kickoff = (_utc(known, field="board game kickoff") if known else
                     datetime.strptime(f"{cutoff} {g['kickoff_et']}", "%Y-%m-%d %H:%M")
                     .replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc))
    if local_kickoff != compared:
        raise WorkflowError("ENGINE_BOARD_MISMATCH", "pinned board kickoff disagrees with explicit kickoff")
    gen = _utc(doc.get("generated_utc"), field="board generated_utc")
    if gen > observed or doc.get("result") or g.get("result"):
        raise WorkflowError("ENGINE_BOARD_MISMATCH", "board is later than cutoff or contains results")
    for name, src in (doc.get("sources") or {}).items():
        if isinstance(src, dict) and str(src.get("status", "")).upper().startswith("OK"):
            if _utc(src.get("retrieved_utc"), field=f"board.sources.{name}") > observed:
                raise WorkflowError("ENGINE_BOARD_MISMATCH", f"future board source: {name}")
    supplied, raw = _load_json(personnel, "ENGINE_PERSONNEL_MISSING")
    if _sha(raw) != request["personnel_sha256"] or set(supplied) != {gid}:
        raise WorkflowError("ENGINE_PERSONNEL_MISMATCH", "require exactly one pinned game's scenario")
    scen = supplied[gid]
    if (not isinstance(scen, dict) or not scen.get("label") or not scen.get("evidence")
            or not isinstance(scen.get("workload", {}), dict)
            or not isinstance(scen.get("exclude_add", []), list)):
        raise WorkflowError("ENGINE_PERSONNEL_INVALID", "require an explicit scenario/evidence and validated workload")
    derived = ("ledger_fingerprint", "ledger_as_of", "personnel_scenario_fingerprint", "returning_add")
    if any(key in scen for key in derived):
        raise WorkflowError("ENGINE_PERSONNEL_INVALID", "ledger-derived fields must not be supplied")
    if "ledger_snapshot" in scen:
        document = scen["ledger_snapshot"]
        try:
            return board, scenario_from_snapshot(document, {k: v for k, v in scen.items() if k != "ledger_snapshot"},
                                                {away, home}, request["as_of"], request["kickoff_utc"])
        except (PersonnelError, TypeError, ValueError) as exc:
            raise WorkflowError("ENGINE_PERSONNEL_INVALID", f"invalid canonical ledger: {exc}") from exc
    for pid, workload in (scen.get("workload") or {}).items():
        if (pid in scen.get("exclude_add", []) or not isinstance(workload, dict)
                or any(k not in {"carry_share", "target_share", "carry", "target"}
                       or type(v) not in {float, int} or not 0 <= v <= 1 for k, v in workload.items())
                or all(k in workload for k in ("carry", "carry_share"))
                or all(k in workload for k in ("target", "target_share"))):
            raise WorkflowError("ENGINE_PERSONNEL_INVALID", "conflicting, unavailable or out-of-range workload")
    return board, scen


def _check_contract(root: Path) -> None:
    help_text = subprocess.check_output(
        [sys.executable, "-m", "engines.sim_v7.cli", "run", "--help"],
        cwd=root, stderr=subprocess.STDOUT, timeout=30, text=True)
    if any(flag not in help_text for flag in ("--as-of", "--personnel", "--cutoff")):
        raise WorkflowError("ENGINE_CONTRACT_UNSUPPORTED",
                            "engine revision lacks explicit point-in-time personnel support")


def _argv(stage: str, case: Path, request: dict) -> list[str]:
    gid = request["game_id"]
    base = [sys.executable, "-m"]
    bounds = ["--cutoff", request["cutoff"], "--n", str(TRIALS)]
    if stage == "sim_v7":
        return base + ["engines.sim_v7.cli", "run", "--game", gid, "--out", str(case / stage),
                       "--as-of", request["as_of"], "--personnel", str(case / "personnel.json")] + bounds
    mod = "engines.spatial.slate" if stage == "spatial" else "engines.dooe.slate"
    args = base + [mod, "--games", gid, "--out", str(case / stage), "--frozen", str(case / "sim_v7")] + bounds
    return args + (["--keep", ""] if stage == "dooe" else [])


def _invoke(args: list[str], root: Path, log: Path, timeout: int) -> None:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    with log.open("wb") as fi:
        try:
            subprocess.run(args, cwd=root, env=env, stdout=fi, stderr=subprocess.STDOUT,
                           check=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise WorkflowError("ENGINE_STAGE_TIMEOUT", f"{args[2]} exceeded stage deadline") from exc
        except subprocess.CalledProcessError as exc:
            raise WorkflowError("ENGINE_STAGE_FAILED", f"{args[2]} exit {exc.returncode}; see {log.name}") from exc


def _invariants(value: object) -> bool:
    if isinstance(value, dict):
        return all(not v if k == "excluded_players_modeled" else _invariants(v)
                   for k, v in value.items() if k != "script_frequency")
    return value is not False


def _verify(stage: str, case: Path, request: dict, scen: dict, *, spatial_dir: str = "spatial") -> dict:
    game = request["game_id"]
    suffix = {"sim_v7": "sim_v7", "spatial": "sp", "dooe": "dooe"}[stage]
    f = case / (spatial_dir if stage == "spatial" else stage) / f"{game}.{suffix}.json"
    try:
        digest = _seal(f)
    except OSError as exc:
        raise WorkflowError("ENGINE_ARTIFACT_MISSING", f"{stage} artifact missing") from exc
    # Adapter artifacts can be larger than a single packet; seal gives a hard
    # 64 MiB upper bound. Check after parsing that the bytes stayed unchanged.
    with f.open("rb") as fp:
        raw = fp.read(OUTPUT_SIZE + 1)
    if len(raw) > OUTPUT_SIZE or _sha(raw) != digest:
        raise WorkflowError("ENGINE_ARTIFACT_CHANGED", f"{stage} changed during receipt validation")
    doc = json.loads(raw)
    if _seal(f) != digest:
        raise WorkflowError("ENGINE_ARTIFACT_CHANGED", f"{stage} changed during receipt validation")
    meta = doc.get("meta") or {}
    rows = doc.get("records") or []
    if not rows or any(r.get("game_id") != game or r.get("source_cutoff") != request["cutoff"] for r in rows):
        raise WorkflowError("ENGINE_RECEIPT_INVALID", f"{stage}: wrong game/cutoff or missing records")
    players = {r.get("player_id") for r in rows}
    if players.intersection(scen.get("exclude_add") or []):
        raise WorkflowError("ENGINE_RECEIPT_INVALID", f"{stage}: modeled explicitly unavailable player")
    if stage == "sim_v7":
        g = meta.get("game") or {}
        actual = g.get("personnel_scenario") or {}
        expected_workload = {k: v for k, v in (scen.get("workload") or {}).items() if k not in g.get("exclude", [])}
        if (g.get("board_sha256") != request["board_sha256"] or actual.get("label") != scen["label"]
                or actual.get("workload") != expected_workload
                or actual.get("exclude_add") != sorted(scen.get("exclude_add", []))
                or any(k not in players for k in expected_workload)):
            raise WorkflowError("ENGINE_RECEIPT_INVALID", "SIM V7 did not bind the requested board and personnel")
        if scen.get("ledger_fingerprint"):
            try:
                receipt = verified_frozen_personnel(g)
            except PersonnelError as exc:
                raise WorkflowError("ENGINE_RECEIPT_INVALID", "SIM V7 invalid applied personnel receipt") from exc
            if any(receipt.get(k) != scen[k] for k in
                   ("ledger_fingerprint", "ledger_as_of", "personnel_scenario_fingerprint")):
                raise WorkflowError("ENGINE_RECEIPT_INVALID", "SIM V7 did not use the requested canonical ledger")
        independent = [r for r in rows if r.get("method") in {"mc", "gr"}]
        cells = {(r.get("method"), r.get("scenario")) for r in independent}
        if (cells != {(m, s) for m in ("mc", "gr") for s in PRIMARY}
                or any(r.get("trial_count") != TRIALS or r.get("execution_status") != "OK" for r in independent)):
            raise WorkflowError("ENGINE_RECEIPT_INVALID", "SIM V7 missing a verified 100,000-trial independent cell")
    else:
        frozen_path = case / "sim_v7" / f"{game}.sim_v7.json"
        frozen = _seal(frozen_path)
        if (meta.get("projection_ready") is not False or meta.get("frozen_input_sha256") != frozen
                or any(r.get("trial_count") != TRIALS or r.get("projection_ready") is not False for r in rows)):
            raise WorkflowError("ENGINE_RECEIPT_INVALID", f"{stage}: frozen hash/trial/status mismatch")
        if scen.get("ledger_fingerprint"):
            with frozen_path.open("rb") as fp:
                parent = fp.read(OUTPUT_SIZE + 1)
            if len(parent) > OUTPUT_SIZE or _sha(parent) != frozen:
                raise WorkflowError("ENGINE_ARTIFACT_CHANGED", "SIM V7 changed during personnel cross-check")
            parent_game = json.loads(parent)["meta"]["game"]
            try:
                receipt = verified_frozen_personnel(parent_game)
            except PersonnelError as exc:
                raise WorkflowError("ENGINE_RECEIPT_INVALID", "frozen SIM V7 personnel receipt invalid") from exc
            if (any(receipt.get(k) != scen[k] for k in
                    ("ledger_fingerprint", "ledger_as_of", "personnel_scenario_fingerprint"))
                    or meta.get("personnel_receipt") != receipt):
                raise WorkflowError("ENGINE_RECEIPT_INVALID", f"{stage}: canonical personnel receipt mismatch")
        if stage == "spatial":
            inv = meta.get("invariants")
            if not inv or not _invariants(inv):
                raise WorkflowError("ENGINE_RECEIPT_INVALID", "Spatial invariants missing or failed")
        else:
            per = meta.get("per_variant") or {}
            if not per or any(not x.get("invariants") or not _invariants(x["invariants"]) for x in per.values()):
                raise WorkflowError("ENGINE_RECEIPT_INVALID", "DOOE invariants missing or failed")
            d, _ = _load_json(case / stage / f"{game}.dooe_receipt.json", "ENGINE_RECEIPT_INVALID")
            if d.get("output_sha256") != digest:
                raise WorkflowError("ENGINE_RECEIPT_INVALID", "DOOE runner receipt mismatch")
    return {"stage": stage, "artifact": str(f.relative_to(case)), "sha256": digest,
            "records": len(rows), "projection_ready": False}


def execute(root: Path, out: Path, personnel: Path, request: dict) -> dict:
    root = root.resolve(strict=True)
    personnel = personnel.resolve(strict=True)
    _checked_git(root, request["revision"])
    board, scen = _check_plan(root, request, personnel)
    _check_contract(root)
    key = {"schema": RECEIPT_SCHEMA, **request, "adapter_sha256": _seal(Path(__file__)),
           "trials": TRIALS}
    run_id = _sha(_canonical(key))[:20]
    case = out.resolve() / run_id
    if case.resolve().is_relative_to(root) or case.resolve() != case:
        raise WorkflowError("ENGINE_OUTSIDE_CHECKOUT_REQUIRED", "output must be outside the engine checkout")
    case.mkdir(parents=True, exist_ok=True)
    with (case / ".lock").open("a+") as lock:
        _lock_until(lock)
        frozen_personnel = case / "personnel.json"
        if not frozen_personnel.exists():
            with tempfile.NamedTemporaryFile(dir=case, prefix=".personnel-", delete=False) as file:
                temp = Path(file.name)
            try:
                temp.write_bytes(personnel.read_bytes())
                if _seal(temp) != request["personnel_sha256"]:
                    raise WorkflowError("ENGINE_PERSONNEL_MISMATCH", "personnel changed before snapshot")
                os.link(temp, frozen_personnel)
            finally:
                temp.unlink(missing_ok=True)
        if _seal(frozen_personnel) != request["personnel_sha256"]:
            raise WorkflowError("ENGINE_PERSONNEL_MISMATCH", "frozen personnel is different")
        _atomic_create(case / "plan.json", key)
        receipts = []
        for stage in STAGES:
            finished = case / f"{stage}.receipt.json"
            if not finished.exists():
                attempt = len(list(case.glob(f"{stage}.attempt-*.log"))) + 1
                if attempt > 3:
                    raise WorkflowError("ENGINE_STAGE_ATTEMPTS_EXHAUSTED", f"{stage} reached three attempts")
                # Failed attempts cannot write into the canonical stage directory
                # on retry. Preserve the previous output for diagnosis.
                if (case / stage).exists():
                    (case / stage).rename(case / f"{stage}.failed-{attempt-1}")
                (case / stage).mkdir()
                _invoke(_argv(stage, case, request), root, case / f"{stage}.attempt-{attempt}.log", request["timeout"])
                if _seal(board) != request["board_sha256"] or _seal(frozen_personnel) != request["personnel_sha256"]:
                    raise WorkflowError("ENGINE_PLAN_CHANGED", "board or personnel changed while stage ran")
                _checked_git(root, request["revision"])
                _atomic_create(finished, _verify(stage, case, request, scen))
            now = _verify(stage, case, request, scen)
            prior, _ = _load_json(finished, "ENGINE_RECEIPT_INVALID")
            if now != prior:
                raise WorkflowError("ENGINE_RECEIPT_INVALID", f"{stage} resume receipt changed")
            receipts.append(now)
        result = {"schema": RECEIPT_SCHEMA, "run_id": run_id, "plan": key,
                  "stages": receipts, "research_only": True, "projection_ready": False,
                  "independent_methods": ["mc", "gr", "spatial", "dooe"],
                  "dependent_methods": ["bias"]}
        _atomic_create(case / "engine-manifest.json", result)
        return result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--personnel", type=Path, required=True)
    for arg in ("game-id", "revision", "board-sha256", "personnel-sha256", "cutoff", "as-of", "kickoff-utc"):
        p.add_argument("--" + arg, required=True)
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--execute-local-engines", action="store_true", required=True,
                   help="explicit opt-in; no automatic scheduling or model publication")
    a = vars(p.parse_args(argv))
    try:
        root, out, personnel = (a.pop(k) for k in ("engine_root", "out", "personnel"))
        a.pop("execute_local_engines")
        print(json.dumps(execute(root, out, personnel, a), sort_keys=True))
        return 0
    except (WorkflowError, OSError, TypeError, ValueError, AttributeError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "FAILED", "classification": getattr(exc, "classification", "ENGINE_ADAPTER_ERROR"),
                          "error": str(exc), "projection_ready": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    sys.exit(main())
