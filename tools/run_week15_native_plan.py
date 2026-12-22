"""Bounded research-only dispatch for the explicit Week 15 Render plan."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GID = re.compile(r"2026_15_[A-Z0-9]{2,3}_[A-Z0-9]{2,3}")
HEX = re.compile(r"[a-f0-9]{64}")


def now():
    return datetime.now(timezone.utc)


def timestamp(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if not t.utcoffset() == timedelta(0):
        raise ValueError("plan clocks must be timezone-explicit UTC")
    return t


def load_plan(path, digest, root=ROOT):
    if not HEX.fullmatch(digest):
        raise ValueError("independent SHA-256 plan pin required")
    with path.open("rb") as f:
        raw = f.read(65537)
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("plan missing or changed from the authorized pin")
    plan = json.loads(raw)
    stage = plan.get("stage")
    if plan.get("schema") != "ghost6-week15-native-plan/1" or stage not in {"pregame_research", "postinactive_research"}:
        raise ValueError("explicit supported native research plan stage required")
    games = plan["games"]
    if not isinstance(games, list) or not 1 <= len(games) <= 13:
        raise ValueError("require 1–13 explicitly authorized games")
    from sunday.kickoff import nfl_official_kickoff
    seen = set()
    for g in games:
        game = g["game"]
        if not GID.fullmatch(game) or game in seen:
            raise ValueError("invalid or duplicate game")
        seen.add(game)
        k = timestamp(g["kickoff_utc"])
        t = timestamp(g["forecast_at"])
        captured = nfl_official_kickoff(root, game, root / "data/schedule/nfl_official_schedule_2026_15.json")
        if captured["status"] != "OK" or captured["kickoff_utc"] != k or t >= k:
            raise ValueError(f"{game}: kickoff or forecast time mismatch")
        b = root / "dashboard" / "data" / f"{game}.json"
        if hashlib.sha256(b.read_bytes()).hexdigest() != g["board_sha256"]:
            raise ValueError(f"{game}: board differs from reviewed input")
        if type(g["n"]) is not int or not (1 <= g["n"] <= 1000 or g["n"] == 100_000):
            raise ValueError("use explicit bounded smoke or the full 100,000 trial budget")
        if type(g["timeout_seconds"]) is not int or not 10 <= g["timeout_seconds"] <= 900:
            raise ValueError("game wall-time limit must be 10–900 seconds")
        details = g.get("postinactive")
        if stage == "postinactive_research":
            from tools.week15_native_sim import prepare_postinactive
            if not isinstance(details, dict):
                raise ValueError(f"{game}: missing independently pinned post-inactive inputs")
            details = dict(details)
            for field in ("official_path", "roster_path"):
                if field in details:
                    details[field] = str((root / details[field]).resolve())
            prepare_postinactive(game, details, forecast_at=g["forecast_at"],
                                 kickoff=g["kickoff_utc"], now=now(), timeout=g["timeout_seconds"])
            g["postinactive"] = details
        elif "postinactive" in g:
            raise ValueError("inactive evidence is not accepted outside explicit postinactive_research")
    return sorted(games, key=lambda g: (timestamp(g["kickoff_utc"]), g["game"]))


def market_sidecar(game, out, root=ROOT, *, kickoff_utc):
    """Audit an existing capture without collecting, endorsing or changing a quote."""
    path = root / "pregame" / "direct_lines" / f"{game}.json"
    if not path.is_file():
        return "MISSING_CAPTURE"
    try:
        from pregame.sportsbooks import TEAMS
        away, home = game.split("_")[-2:]
        event = {"game_id": game, "kickoff_utc": kickoff_utc, "home": home,
                 "teams": {team: TEAMS[team] for team in (away, home)}}
        # The plan loader independently matched this kickoff to the official schedule.
        # Book event IDs remain unknown unless independently authenticated.
        game_dir = out / game
        game_dir.mkdir(exist_ok=True)
        event_path = game_dir / "market_event.json"
        with event_path.open("x") as stream:
            json.dump({game: event}, stream)
        proc = subprocess.run(
            ["node", "tools/market_coverage_audit.mjs", now().isoformat(), str(event_path), str(path)],
            cwd=root, capture_output=True, text=True, timeout=15, check=True,
        )
        records = json.loads(proc.stdout)
        if len(records) != 1 or records[0].get("game_id") != game:
            return "INVALID_MARKET_RECEIPT"
        # Do not create the game directory before the native runner does.
        target = out / game / "market_audit.json"
        target.parent.mkdir(exist_ok=True)
        with target.open("x") as f:
            json.dump(records[0], f, sort_keys=True, allow_nan=False)
            f.write("\n")
        return "COLLECTED_UNVERIFIED"
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, AttributeError):
        return "MARKET_AUDIT_UNAVAILABLE"


def archive_sidecar(item, out, root=ROOT):
    """Publish only artifacts named by the native receipt; never logs or state."""
    if os.getenv("NATIVE_ARCHIVE_ENABLE") != "1":
        return {"status": "NOT_ENABLED"}
    rel = item.get("receipt_path")
    if not rel:
        return {"status": "MISSING_NATIVE_RECEIPT"}
    try:
        receipt_bytes = (out / rel).read_bytes()
        receipt = json.loads(receipt_bytes)
        files = [{"path": rel, "sha256": hashlib.sha256(receipt_bytes).hexdigest()}]
        for stage in receipt["stages"].values():
            if stage["status"] == "EXECUTED":
                files.append({k: stage[k] for k in ("path", "sha256")})
        recall = receipt.get("ghost6_recall")
        if recall and recall.get("path"):
            files.append({k: recall[k] for k in ("path", "sha256")})
        gid = item["game_id"]
        run_id = gid + "-" + files[0]["sha256"][:24]
        manifest = {"schema": "nfl-native-run-archive/1", "run_id": run_id,
                    "native_receipt": rel, "files": files}
        raw = (json.dumps(manifest, sort_keys=True) + "\n").encode()
        manifest_path = f"{gid}/archive_transport_input.json"
        with (out / manifest_path).open("xb") as f:
            f.write(raw)
        p = subprocess.run([sys.executable, "-m", "tools.archive_native_run",
                            "--run-id", run_id, "--artifact-root", str(out),
                            "--manifest", manifest_path, "--manifest-sha256",
                            hashlib.sha256(raw).hexdigest()], cwd=root, check=False,
                           capture_output=True, text=True, timeout=90)
        result = json.loads(p.stdout)
        if p.returncode == 0 and result.get("status") == "ARCHIVED" and result.get("run_id") == run_id:
            return {k: result[k] for k in ("status", "branch", "commit", "run_id", "manifest_sha256")}
        return {"status": "ARCHIVE_REFUSED"}
    except (OSError, subprocess.SubprocessError, KeyError, ValueError, TypeError, AttributeError):
        return {"status": "ARCHIVE_UNVERIFIED"}


def verify_native_receipt(out, g, receipt):
    """Bind a child receipt to the reviewed game and the artifacts actually written."""
    from tools.week15_native_sim import SCHEMA, accepted_full

    gid = g["game"]
    if (receipt.get("schema") != SCHEMA or receipt.get("game_id") != gid
            or receipt.get("trials_requested") != g["n"]
            or timestamp(receipt["forecast_at"]) != timestamp(g["forecast_at"])
            or timestamp(receipt["kickoff_utc"]) != timestamp(g["kickoff_utc"])
            or receipt.get("board_sha256") != g["board_sha256"]
            or receipt.get("research_only") is not True
            or receipt.get("projection_ready") is not False):
        raise ValueError("native receipt does not match the reviewed plan")
    if receipt.get("accepted") is not True:
        return False
    if not accepted_full(receipt):
        raise ValueError("native receipt lacks full trial, recall, or stage evidence")
    for row in [*receipt["stages"].values(), receipt["ghost6_recall"]]:
        relative = Path(row["path"])
        artifact = out / relative
        if (not relative.parts or relative.parts[0] != gid or ".." in relative.parts
                or artifact.resolve() != artifact or not artifact.is_file()):
            raise ValueError("missing or misplaced native acceptance artifact")
        with artifact.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != row["sha256"]:
            raise ValueError("native acceptance artifact hash mismatch")
    return True


def dispatch(games, out, root=ROOT, *, invoke=subprocess.run, clock=now):
    # Process group is killed by GNU timeout so the launcher's engine children
    # cannot keep running after the game's wall limit.
    out = out.resolve()
    if out.is_relative_to(root.resolve()):
        raise ValueError("native output needs an external, retained directory")
    out.mkdir(parents=True, exist_ok=False)
    reports = []
    for g in games:
        gid = g["game"]
        start = timestamp(g["kickoff_utc"])
        at = clock()
        budget = g["timeout_seconds"]
        item = {"game_id": gid, "trials_requested": g["n"], "status": "REFUSED"}
        if timestamp(g["forecast_at"]) > at or at + timedelta(seconds=budget + 120) >= start:
            item["reason"] = "forecast clock not due or insufficient pre-kickoff wall-time"
        else:
            board = root / "dashboard" / "data" / f"{gid}.json"
            if hashlib.sha256(board.read_bytes()).hexdigest() != g["board_sha256"]:
                item["reason"] = "board changed after plan verification"
                reports.append(item)
                continue
            args = ["timeout", "--signal=TERM", "--kill-after=5s", str(budget), sys.executable, "-m",
                    "tools.week15_native_sim", "--game", gid, "--out", str(out),
                    "--cutoff", g["cutoff"], "--forecast-at", g["forecast_at"], "--n", str(g["n"]),
                    "--timeout", str(budget)]
            if "postinactive" in g:
                args += ["--postinactive-research", json.dumps(g["postinactive"], sort_keys=True)]
            if g.get("restore_overlay") is True:
                args.append("--allow-restored-state")
            try:
                p = invoke(args, cwd=root, check=False)
                item["returncode"] = p.returncode
                receipt_path = out / gid / "native_receipt.json"
                if receipt_path.is_file():
                    if receipt_path.resolve() != receipt_path:
                        raise ValueError("native receipt path mismatch")
                    receipt = json.loads(receipt_path.read_bytes())
                    # Still retain a valid same-game refusal for diagnosis even
                    # if it failed before writing the board or kickoff fields.
                    from tools.week15_native_sim import SCHEMA
                    if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA or receipt.get("game_id") != gid:
                        raise ValueError("native receipt schema or game mismatch")
                    item["accepted"] = (receipt.get("accepted") is True and p.returncode == 0
                                        and g["n"] == 100_000 and clock() < start
                                        and verify_native_receipt(out, g, receipt))
                    item["status"] = "RECEIPT_WRITTEN"
                    item["receipt_path"] = str(receipt_path.relative_to(out))
                else:
                    item["reason"] = "native runner produced no receipt"
            except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
                item["reason"] = str(exc)
        reports.append(item)
    from tools.native_sim_diagnostics import sidecar as simulation_diagnostics
    kickoffs = {game["game"]: game["kickoff_utc"] for game in games}
    for item in reports:
        item["market_sidecar"] = market_sidecar(item["game_id"], out, root, kickoff_utc=kickoffs[item["game_id"]])
        item["simulation_diagnostics"] = simulation_diagnostics(item["game_id"], out)
        item["archive"] = archive_sidecar(item, out, root)
    report = {"schema": "ghost6-week15-native-plan-result/1", "research_only": True,
              "projection_ready": False, "games": reports}
    with (out / "native_plan_receipt.json").open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", required=True, type=Path)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    try:
        result = dispatch(load_plan(a.plan, a.plan_sha256), a.out)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc), "projection_ready": False}))
        return 2
    print(json.dumps(result))
    return 0 if all(g.get("accepted") and g["archive"]["status"] in ("ARCHIVED", "NOT_ENABLED")
                    for g in result["games"]) else 2


if __name__ == "__main__":
    sys.exit(main())
