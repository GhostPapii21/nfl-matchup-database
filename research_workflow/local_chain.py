"""Run a pinned local packet handoff; explicitly execute or re-audit research engines."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import engine_adapter as engines
from . import runner

SCHEMA = "nfl-research-local-chain/1"
SHARED = ("game", "generated_utc", "market", "books", "weather", "sources",
          "team_projection", "phase_ledger")


def execute(root, out, packet_path, personnel, request, *, packet_sha256, reuse=None, pins=None):
    """The packet is never an engine CLI argument. Require corroborated inputs."""
    root = root.resolve(strict=True)
    out = out.resolve()
    if out.is_relative_to(root):
        raise runner.WorkflowError("CHAIN_OUTSIDE_CHECKOUT_REQUIRED",
                                   "all workflow output must be outside the engine checkout")
    engines._checked_git(root, request["revision"])
    board_path, scenario = engines._check_plan(root, request, personnel)
    packet, raw = runner._load_json(packet_path, "CHAIN_PACKET_MISSING")
    if runner._sha(raw) != packet_sha256:
        raise runner.WorkflowError("CHAIN_PACKET_MISMATCH", "packet digest does not match explicit pin")
    board, board_raw = runner._load_json(board_path, "ENGINE_BOARD_MISSING")
    if runner._sha(board_raw) != request["board_sha256"]:
        raise runner.WorkflowError("CHAIN_BOARD_MISMATCH", "board changed while reading")
    gid = request["game_id"]
    season, week, *_ = gid.split("_")
    as_of = runner._utc(request["as_of"], field="chain as-of")
    runner._validate_packet(packet, {"game_id": gid}, int(season), int(week), as_of)
    if (any(key not in packet or key not in board or packet[key] != board[key] for key in SHARED)
            or runner._utc(board.get("board_built_utc"), field="board built") > as_of):
        raise runner.WorkflowError("CHAIN_BOARD_MISMATCH",
                                   "packet and engine board disagree on mirrored fields or pregame provenance")
    game = packet["game"]
    kickoff = datetime.strptime(f'{game["date"]} {game["kickoff_et"]}', "%Y-%m-%d %H:%M")
    if kickoff.replace(tzinfo=ZoneInfo("America/New_York")) != runner._utc(request["kickoff_utc"], field="chain kickoff"):
        raise runner.WorkflowError("CHAIN_KICKOFF_MISMATCH", "packet disagrees with explicit kickoff")
    if reuse is not None and (set(pins or {}) != {*engines.STAGES, "dooe_receipt"}
                              or any(not engines.SHA256.fullmatch(x) for x in pins.values())):
        raise runner.WorkflowError("CHAIN_ARTIFACT_PINS_REQUIRED", "re-audit requires four explicit artifact hashes")
    if reuse is None and pins is not None:
        raise runner.WorkflowError("CHAIN_PLAN_INVALID", "artifact pins are only for re-audit mode")
    mode = "verify_existing" if reuse is not None else "execute_explicit"
    plan = {"schema": SCHEMA, "mode": mode, "request": request, "packet_sha256": packet_sha256,
            "artifact_pins": pins, "chain_code_sha256": engines._seal(Path(__file__))}
    run_id = runner._sha(runner._canonical(plan))[:20]
    case = out / "chains" / run_id
    if case.resolve() != case:
        raise runner.WorkflowError("INVALID_INPUT_PATH", "chain output must not redirect through a symlink")
    case.mkdir(parents=True, exist_ok=True)
    with (case / ".lock").open("a+") as lock:
        runner._lock_until(lock)
        runner._atomic_create(case / "plan.json", plan)
        packet_receipt = case / "packet.receipt.json"
        if packet_receipt.exists():
            checkpoint, _ = runner._load_json(packet_receipt, "CHECKPOINT_CORRUPT")
            # Packet adapters are pure and inexpensive: re-run to validate checkpoint contents.
            actual = runner._run_game(gid, packet, request["as_of"], 1, case)
            if checkpoint != actual:
                raise runner.WorkflowError("CHECKPOINT_CORRUPT", "packet adapters disagree with sealed checkpoint")
        else:
            checkpoint = runner._run_game(gid, packet, request["as_of"], 1, case)
            if checkpoint["status"] not in {"PASS", "PARTIAL"}:
                raise runner.WorkflowError("CHAIN_PACKET_FAILED", "packet adapter did not return usable research output")
            runner._atomic_create(packet_receipt, checkpoint)
        if reuse is None:
            receipt = engines.execute(root, out / "engines", personnel, request)
            stages = receipt["stages"]
            engine_run_id = receipt["run_id"]
        else:
            stages = [engines._verify(stage, reuse, request, scenario, spatial_dir="sp")
                      for stage in engines.STAGES]
            dooe_receipt = reuse / "dooe" / f"{gid}.dooe_receipt.json"
            if ({stage["stage"]: stage["sha256"] for stage in stages} |
                    {"dooe_receipt": engines._seal(dooe_receipt)}) != pins:
                raise runner.WorkflowError("CHAIN_ARTIFACT_MISMATCH", "re-audited artifacts differ from explicit pins")
            engine_run_id = None
        if (engines._seal(packet_path) != packet_sha256 or
                engines._seal(board_path) != request["board_sha256"] or
                engines._seal(personnel) != request["personnel_sha256"]):
            raise runner.WorkflowError("CHAIN_INPUT_CHANGED", "a pinned input changed while running")
        engines._checked_git(root, request["revision"])
        result = {"schema": SCHEMA, "run_id": run_id, "mode": mode, "plan": plan,
                  "packet_receipt_sha256": engines._seal(packet_receipt),
                  "packet_status": checkpoint["status"], "mirrored_board_fields": list(SHARED),
                  "freshness_or_independent_lineage_verified": False,
                  "engine_run_id": engine_run_id, "engine_stages": stages,
                  "producer_revision_attested": reuse is None,
                  "independent_methods": ["mc", "gr", "spatial", "dooe"],
                  "dependent_methods": ["bias"], "research_only": True, "projection_ready": False}
        runner._atomic_create(case / "chain.receipt.json", result)
        return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("engine-root", "out", "packet", "personnel", "plan"):
        p.add_argument("--" + name, type=Path, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--execute-local-engines", action="store_true")
    mode.add_argument("--re-audit-engine-case", type=Path)
    a = p.parse_args(argv)
    try:
        plan, _ = runner._load_json(a.plan, "CHAIN_PLAN_MISSING")
        kwargs = {"packet_sha256": plan["packet_sha256"], "reuse": a.re_audit_engine_case,
                  "pins": plan.get("artifact_pins")}
        print(json.dumps(execute(a.engine_root, a.out, a.packet, a.personnel, plan["engine"], **kwargs),
                         sort_keys=True))
        return 0
    except (runner.WorkflowError, OSError, ValueError, KeyError, TypeError, AttributeError,
            subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "FAILED", "projection_ready": False, "error": str(exc),
                          "classification": getattr(exc, "classification", "CHAIN_ERROR")}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
