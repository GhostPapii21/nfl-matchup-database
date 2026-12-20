"""Research-only orchestration of the existing native SIM V7, Spatial and DOOE CLIs."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

SCHEMA = "nfl-week15-native-orchestration/1"
ROOT = Path(__file__).resolve().parents[1]
SUFFIX = {"sim_v7": "sim_v7", "spatial": "sp", "dooe": "dooe"}
PRIMARY = {"favorite_controls", "competitive", "underdog_chases"}


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def command(stage, game, dest, frozen, *, n, cutoff, forecast_at, seed, personnel_path=None):
    base = [sys.executable, "-m"]
    flags = ["--cutoff", cutoff, "--n", str(n), "--seed", str(seed), "--out", str(dest)]
    if stage == "sim_v7":
        return base + ["engines.sim_v7.cli", "run", "--game", game, "--as-of", forecast_at] + flags + (["--personnel", str(personnel_path)] if personnel_path else [])
    mod = "engines.spatial.slate" if stage == "spatial" else "engines.dooe.slate"
    return base + [mod, "--games", game, "--frozen", str(frozen), "--forecast-at", forecast_at] + flags + (
        ["--keep", ""] if stage == "dooe" else [])


POST_FIELDS = {"roster_path", "roster_sha256", "official_path", "official_sha256"}


def prepare_postinactive(game, evidence, *, forecast_at, kickoff, now, timeout):
    from tools.run_week15_native_plan import timestamp
    from personnel.official_inactives_bridge import build
    if not isinstance(evidence, dict) or set(evidence) != POST_FIELDS:
        raise ValueError("both independently pinned post-inactive input paths and hashes required")
    for field, value in evidence.items():
        if not isinstance(value, str) or not value or (
            field.endswith("_sha256") and not re.fullmatch(r"[a-f0-9]{64}", value)
        ):
            raise ValueError("invalid post-inactive input path or SHA-256")
    start, at = timestamp(kickoff), timestamp(forecast_at)
    if (now.utcoffset() != timedelta(0) or
            not timedelta(minutes=15) < start - now <= timedelta(minutes=95)
            or not start - timedelta(minutes=95) <= at <= now
            or timedelta(seconds=timeout + 120) >= start - now):
        raise ValueError("invalid actual post-inactive clock or insufficient kickoff runway")
    payload = build(game=game, as_of=forecast_at, kickoff=kickoff, **evidence)
    snapshot = payload[game]["ledger_snapshot"]
    marker = evidence["official_sha256"]
    ids = sorted(p["player_id"] for p in snapshot["players"] if any(
        row["evidence_id"] == f"{marker}:{p['player_id']}:game_day_inactive"
        and row["source_sha256"] == marker and row["value"] is True
        for row in p["evidence"]))
    if not ids:
        raise ValueError("no official stable inactive IDs in generated snapshot")
    return payload, {"official_inactive_ids": ids, "ledger_fingerprint": snapshot["fingerprint"],
                     "official_record_sha256": marker, "bound_roster_sha256": evidence["roster_sha256"]}


def verify_postinactive_cfg(cfg, expected):
    if ((cfg.get("personnel_scenario") or {}).get("ledger_fingerprint") != expected["ledger_fingerprint"]
            or not set(expected["official_inactive_ids"]) <= set(cfg.get("exclude", ()))):
        raise ValueError("frozen SIM configuration did not apply pinned roster fingerprint and official stable IDs")


def collect_ghost6(game, game_out, out, forecast_at, kickoff):
    """Return separately verified Ghost6 pre-model recall, even on SIM refusal."""
    from engines.autonomous_learning import stamp

    path = game_out / "sim_v7" / "ghost6_recall" / f"{game}.json"
    if not path.is_file():
        return {"status": "MISSING"}
    try:
        from ghost6.core import content_hash
        doc, sha = read(path)
        rid = doc["receipt_id"]
        if (doc.get("schema") != "ghost6-recall-receipt/1" or doc.get("game_id") != game
                or doc.get("entrypoint") != "sim_v7.cli.run" or doc.get("projection_ready") is not False
                or doc.get("silent_bypass") is not False or stamp(doc["as_of"]) != stamp(forecast_at)
                or stamp(doc["kickoff"]) != stamp(kickoff) or not doc.get("state")
                or rid != content_hash({k: v for k, v in doc.items() if k != "receipt_id"})):
            raise ValueError("Ghost6 receipt scope, cutoff, readiness or digest mismatch")
        return {"status": "VERIFIED", "path": str(path.relative_to(out.resolve())), "sha256": sha,
                "state": doc["state"], "game_id": game, "entrypoint": doc["entrypoint"], "receipt_id": rid,
                "teams": doc.get("teams"), "degraded": doc.get("degraded"), "blockers": doc.get("blockers")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as exc:
        return {"status": "REFUSED", "reason": str(exc)}


def accepted_full(receipt):
    native = receipt.get("sim_v7_acceptance") or {}
    cells = native.get("primary_cells") or []
    wanted = {(m, s) for m in ("mc", "gr", "bias") for s in PRIMARY}
    evidenced = {(r["method"], r["scenario"]) for r in cells
                 if r.get("status") == "OK" and r.get("trial_count") == 100_000}
    return (receipt.get("completed_before_kickoff") is True
            and (receipt.get("ghost6_recall") or {}).get("status") == "VERIFIED"
            and receipt.get("trials_requested") == 100_000
            and set(receipt["stages"]) == set(SUFFIX)
            and all(r.get("status") == "EXECUTED" and r.get("recall_verified") is True
                    for r in receipt["stages"].values())
            and native.get("status") == "EXECUTED"
            and len(cells) == len(wanted) and evidenced == wanted)


RESTORED_FILES = frozenset({
    "research/learning_memory/ledger.json",
    "learning/lessons_store/lessons_shadow.json",
    "learning/lessons_store/registry_fits.json",
    "research/learning_state/continuity.json",
    "research/learning_state/game_states.json",
    "research/ghost6_state/health/HEALTH.md",
    "research/ghost6_state/health/health.json",
})
RESTORED_RECORD = re.compile(
    r"research/(?:learning_state/receipts/20[0-9]{2}_[0-9]{2}_[A-Z0-9]{2,3}_[A-Z0-9]{2,3}\.json"
    r"|ghost6_state/journal/[a-z0-9_-]+/20[0-9]{2}-[0-9]{2}\.jsonl)\Z"
)


def state_hashes(allow):
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=no"],
        cwd=ROOT, text=True, timeout=15)
    paths = set()
    for entry in filter(None, dirty.split("\0")):
        status, path = entry[:2], entry[3:]
        if (not allow or status not in {" M", "M ", "MM"}
                or (path not in RESTORED_FILES and not RESTORED_RECORD.fullmatch(path))):
            raise ValueError("tracked source or non-allowlisted data changed; refusing dispatch")
        paths.add(path)
    if allow:
        # These are the only individually named restore outputs. Record their
        # absence too, so a file appearing mid-run cannot alter the source.
        paths |= RESTORED_FILES
    hashes = {}
    for name in sorted(paths):
        path = ROOT / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("restored state must be an ordinary file")
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    return hashes


def run(game, out, *, n, cutoff, forecast_at, seed, timeout, allow_restored_state=False, postinactive_research=None):
    from engines.autonomous_learning import stamp

    if not re.fullmatch(r"2026_15_[A-Z0-9]{2,3}_[A-Z0-9]{2,3}", game) or not 1 <= n <= 100_000:
        raise ValueError("require one canonical Week 15 game and 1–100000 trials")
    cutoff = date.fromisoformat(cutoff).isoformat()
    as_of = stamp(forecast_at)
    if as_of > datetime.now(timezone.utc):
        raise ValueError("forecast clock is in the future")
    if date.fromisoformat(cutoff) > as_of.astimezone(ZoneInfo("America/New_York")).date():
        raise ValueError("model cutoff exceeds the pregame forecast day")
    game_out = out.resolve() / game
    if game_out.is_relative_to(ROOT):
        raise ValueError("output directory must be outside the source checkout")
    game_out.mkdir(parents=True)
    started = datetime.now(timezone.utc)
    receipt = {"schema": SCHEMA, "run_started_utc": started.isoformat(), "game_id": game, "source_cutoff": cutoff, "forecast_at": forecast_at,
               "orchestrator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "trials_requested": n, "accepted": False, "research_only": True, "projection_ready": False,
               "status": "REFUSED", "stages": {}}
    frozen = None
    native_recall = None
    try:
        receipt["code_revision"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=15).strip()
        if not re.fullmatch(r"[0-9a-f]{40}", receipt["code_revision"]):
            raise ValueError("require exact tracked source revision")
        recorded_state = receipt["restored_state_sha256"] = state_hashes(allow_restored_state)
        receipt["allow_restored_state"] = allow_restored_state

        def assert_state():
            if state_hashes(allow_restored_state) != recorded_state:
                raise ValueError("restored state changed during native orchestration")

        from sunday.kickoff import nfl_official_kickoff
        from engines.sim_v7.lesson_gate import validate_operational_board
        schedule = ROOT / "data/schedule/nfl_official_schedule_2026_15.json"
        official = nfl_official_kickoff(ROOT, game, schedule)
        if (official["status"] != "OK" or not official.get("pregame_capture")
                or stamp(official["as_of"]) > as_of or stamp(official["retrieved_utc"]) > as_of
                or official["kickoff_utc"] <= as_of):
            raise ValueError("missing, late, or unauthenticated Week 15 kickoff evidence")
        kickoff = official["kickoff_utc"].isoformat()
        board, board_sha = read(ROOT / "dashboard" / "data" / f"{game}.json")
        validate_operational_board(board, repo=ROOT, game_id=game, forecast_at=forecast_at, kickoff=kickoff)
        receipt.update(board_sha256=board_sha, kickoff_utc=kickoff, official_kickoff_source=official["source"])
        personnel_path = None
        if postinactive_research is not None:
            payload, expected = prepare_postinactive(
                game, postinactive_research, forecast_at=forecast_at, kickoff=kickoff,
                now=datetime.now(timezone.utc), timeout=timeout)
            personnel_path = game_out / "postinactive_personnel.json"
            with personnel_path.open("x") as f:
                json.dump(payload, f, sort_keys=True, allow_nan=False)
                f.write("\n")
            expected["scenario_sha256"] = hashlib.sha256(personnel_path.read_bytes()).hexdigest()
            receipt["postinactive_research"] = expected
        for stage, suffix in SUFFIX.items():
            dest = game_out / stage
            artifact = dest / f"{game}.{suffix}.json"
            row = receipt["stages"][stage] = {"status": "REFUSED"}
            if stage != "sim_v7" and frozen is None:
                row["reason"] = "No verified native frozen SIM V7 input"
                continue
            dest.mkdir()
            try:
                assert_state()
                if personnel_path is not None and stage != "sim_v7":
                    raw = (game_out / "sim_v7" / f"{game}.sim_v7.json").read_bytes()
                    if hashlib.sha256(raw).hexdigest() != frozen:
                        raise ValueError("verified post-inactive frozen SIM input changed")
                with (dest / "native.log").open("xb") as log:
                    subprocess.run(command(stage, game, dest, game_out / "sim_v7", n=n, cutoff=cutoff,
                                           forecast_at=forecast_at, seed=seed, personnel_path=personnel_path), cwd=ROOT, timeout=timeout,
                                   check=True, stdout=log, stderr=subprocess.STDOUT)
                assert_state()
                doc, sha = read(artifact)
                meta, records = doc["meta"], doc["records"]
                recall = meta["lesson_recall"]
                if (not records or any(r.get("game_id") != game or r.get("source_cutoff") != cutoff
                                       or r.get("projection_ready") is True for r in records)
                        or meta.get("projection_ready") is True or recall.get("subject_id") != game
                        or stamp(recall["forecast_at"]) != as_of or stamp(recall["kickoff"]) != stamp(kickoff)):
                    raise ValueError("artifact scope, cutoff or recall mismatch")
                if stage == "sim_v7":
                    from engines.sim_v7.cli import acceptance_receipt
                    from engines.sim_v7.frozen_recall import verify_frozen_recall
                    _, frozen_sha, checked = verify_frozen_recall(
                        game, artifact, repo=ROOT, forecast_at=forecast_at, source_cutoff=cutoff)
                    if frozen_sha != sha or checked != recall or meta["game"].get("board_sha256") != board_sha:
                        raise ValueError("native frozen output changed during verification")
                    if personnel_path is not None:
                        if hashlib.sha256(personnel_path.read_bytes()).hexdigest() != expected["scenario_sha256"]:
                            raise ValueError("post-inactive scenario changed during native execution")
                        verify_postinactive_cfg(meta["game"], expected)
                        expected["applied_verified"] = True
                    strict = receipt["sim_v7_acceptance"] = acceptance_receipt(doc, n_required=n)
                    cells = strict["primary_cells"]
                    ok = {(c["method"], c["scenario"]) for c in cells
                          if c["status"] == "OK" and c["trial_count"] == n}
                    if not {(m, s) for m in ("mc", "gr") for s in PRIMARY} <= ok:
                        raise ValueError("native MC/GR cell evidence incomplete")
                    frozen, native_recall = sha, recall
                    row["trial_evidence"] = cells
                else:
                    if (meta.get("frozen_input_sha256") != frozen or recall != native_recall
                            or any(r.get("trial_count") != n or r.get("projection_ready") is not False
                                   for r in records)):
                        raise ValueError("downstream trial count, frozen hash, or recall does not match")
                    if stage == "dooe":
                        supplemental, _ = read(dest / f"{game}.dooe_receipt.json")
                        if supplemental.get("output_sha256") != sha:
                            raise ValueError("DOOE native receipt output hash mismatch")
                    row["trials_reported"] = n
                row.update(status="EXECUTED", path=str(artifact.relative_to(out.resolve())), sha256=sha,
                           recall_id=recall["recall_id"], recall_verified=True)
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as exc:
                row["reason"] = str(exc)
        receipt["ghost6_recall"] = collect_ghost6(game, game_out, out, forecast_at, kickoff)
        assert_state()
        success = all(r["status"] == "EXECUTED" for r in receipt["stages"].values())
        receipt["status"] = "EXECUTED_RESEARCH_ONLY" if success else "PARTIAL" if any(
            r["status"] == "EXECUTED" for r in receipt["stages"].values()) else "REFUSED"
        receipt["completed_before_kickoff"] = datetime.now(timezone.utc) < official["kickoff_utc"]
        receipt["accepted"] = accepted_full(receipt)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as exc:
        receipt["reason"] = str(exc)
    receipt["run_completed_utc"] = datetime.now(timezone.utc).isoformat()
    with (game_out / "native_receipt.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    return receipt


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--forecast-at", required=True)
    p.add_argument("--cutoff", required=True)
    p.add_argument("--n", type=int, default=100_000)
    p.add_argument("--seed", type=int, default=20261220)
    p.add_argument("--timeout", type=int, default=1200)
    p.add_argument("--allow-restored-state", action="store_true",
                   help="allow only audited restored state files; pin and recheck their hashes")
    p.add_argument("--postinactive-research", type=str,
                   help="explicit research only: JSON of both pinned evidence paths and SHA-256s")
    try:
        a = p.parse_args(argv)
        if a.postinactive_research is not None:
            a.postinactive_research = json.loads(a.postinactive_research)
            if not isinstance(a.postinactive_research, dict):
                p.error("postinactive research inputs must be a JSON object")
        report = run(**vars(a))
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    print(json.dumps(report, sort_keys=True))
    return 0 if report["accepted"] or (report["trials_requested"] < 100_000 and
                                        report["status"] == "EXECUTED_RESEARCH_ONLY") else 2


if __name__ == "__main__":
    sys.exit(main())
