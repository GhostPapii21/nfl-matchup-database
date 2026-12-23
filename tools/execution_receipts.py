"""Component-level execution receipts, so a run that half worked can never look like a run that worked.

    python -m tools.execution_receipts run --component learning_cycle --certifies --retries 1 \
        --output research/learning_memory/ledger.json -- python -m tools.run_learning_cycle ...
    python -m tools.execution_receipts skip --component dual_boards --reason "no slate"
    python -m tools.execution_receipts finish [--exit-code N]

`run` executes the command (output streams through), retries a bounded number of times, appends one receipt and
returns the command's own exit code. `finish` writes the certification verdict for the run. Nothing here can grant
certification: it only reports ELIGIBLE when every component marked --certifies completed, and projection_ready is
always false. Receipts live in research/learning_state/execution_receipts/, which
tools/persist_learning_state.sh saves to the durable branch.

Command lines are never stored (they could carry a credential); only the component name, exit code and paths are.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = Path("research/learning_state/execution_receipts")
SCHEMA = "ghost6-execution-receipts/1"
STATUSES = ("COMPLETE", "FAILED", "TIMED_OUT", "SKIPPED", "NOT_REACHED")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_id():
    rid = os.environ.get("GHOST6_RUN_ID") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}", rid):
        raise ValueError("GHOST6_RUN_ID must be a plain identifier")
    return rid


def environment():
    if os.environ.get("RENDER") or os.environ.get("RENDER_SERVICE_ID"):
        return "render"
    return "github_actions" if os.environ.get("GITHUB_ACTIONS") else "local"


def commit():
    for key in ("RENDER_GIT_COMMIT", "GITHUB_SHA"):
        if os.environ.get(key):
            return os.environ[key]
    p = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return p.stdout.strip() or None


def path(root=None):
    return Path(root or ROOT) / DIR / f"{run_id()}.json"


def load(root=None):
    p = path(root)
    if p.exists():
        return json.loads(p.read_text())
    return {"schema": SCHEMA, "run_id": run_id(), "environment": environment(), "tested_commit": commit(),
            "started_at": now(), "finished_at": None, "certification": "NOT_FINISHED", "blockers": [],
            "projection_ready": False, "components": []}


def store(doc, root=None):
    p = path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1) + "\n")
    tmp.replace(p)
    return p


def digest(rel, root=None):
    """Identity of a file, or of a directory listing with contents."""
    if not rel:
        return None
    p = Path(rel) if Path(rel).is_absolute() else Path(root or ROOT) / rel
    if p.is_file():
        return hashlib.sha256(p.read_bytes()).hexdigest()
    if p.is_dir():
        h = hashlib.sha256()
        for f in sorted(x for x in p.rglob("*") if x.is_file()):
            h.update(f.relative_to(p).as_posix().encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
        return h.hexdigest()
    return None


def record(component, status, *, reason=None, certifies=False, attempts=1, max_attempts=1, exit_code=None,
           input_path=None, input_sha256=None, output=None, seconds=None, root=None):
    if status not in STATUSES:
        raise ValueError("unknown execution status " + str(status))
    if status != "COMPLETE" and not reason:
        raise ValueError("a component that did not complete must say why")
    doc = load(root)
    out_sha = digest(output, root)
    if status == "COMPLETE" and output and out_sha is None:
        status, reason = "FAILED", "command succeeded but its declared output does not exist"
    row = {"component": component, "status": status, "failure_reason": reason, "exit_code": exit_code,
           "input_path": input_path, "input_sha256": input_sha256, "output_location": output, "output_sha256": out_sha,
           "recorded_at": now(), "seconds": seconds, "tested_commit": doc["tested_commit"],
           "retry": {"attempts": attempts, "max_attempts": max_attempts, "exhausted": status != "COMPLETE" and attempts >= max_attempts},
           "required_for_certification": bool(certifies), "certification_eligible": status == "COMPLETE"}
    doc["components"].append(row)
    store(doc, root)
    return row


def run(component, command, *, certifies=False, retries=0, timeout=None, output=None, input_path=None,
        wait=5, root=None, meanings=None):
    before = digest(input_path, root)
    t0, code, status, reason = time.time(), None, "FAILED", None
    for attempt in range(1, retries + 2):
        try:
            code = subprocess.run(command, timeout=timeout).returncode
            status, reason = ("COMPLETE", None) if code == 0 else ("FAILED", (meanings or {}).get(str(code)) or f"exit code {code}")
        except subprocess.TimeoutExpired:
            code, status, reason = 124, "TIMED_OUT", f"no result within {timeout} s"
        except OSError as exc:
            code, status, reason = 127, "FAILED", type(exc).__name__
        if status == "COMPLETE":
            break
        if attempt <= retries:
            print(f"EXECUTION_RETRY component={component} attempt={attempt} {reason}", flush=True)
            time.sleep(wait * attempt)
    row = record(component, status, reason=reason, certifies=certifies, attempts=attempt, max_attempts=retries + 1,
                 exit_code=code, input_path=input_path, input_sha256=before, output=output,
                 seconds=round(time.time() - t0, 1), root=root)
    print(f"EXECUTION_RECEIPT component={component} status={row['status']} attempts={attempt}", flush=True)
    return code if code else (0 if row["status"] == "COMPLETE" else 1)


def finish(exit_code=0, expected=(), root=None):
    """Close the run. Later rows win, so a component that recovered on a second call counts as recovered."""
    doc = load(root)
    latest = {r["component"]: r for r in doc["components"]}
    for name in expected:
        if name not in latest:
            record(name, "NOT_REACHED", reason="the run ended before this component", certifies=True, root=root)
    doc = load(root)
    latest = {r["component"]: r for r in doc["components"]}
    blockers = [f"{n}: {r['status']}" + (f" ({r['failure_reason']})" if r["failure_reason"] else "")
                for n, r in latest.items() if r["required_for_certification"] and not r["certification_eligible"]]
    if exit_code:
        blockers.append(f"run exit code {exit_code}")
    if not any(r["required_for_certification"] for r in latest.values()):
        blockers.append("no component required for certification was recorded")
    doc.update(finished_at=now(), blockers=blockers, exit_code=exit_code, projection_ready=False,
               certification="BLOCKED" if blockers else "ELIGIBLE")
    store(doc, root)
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--component", required=True)
    r.add_argument("--certifies", action="store_true", help="the run cannot be certified unless this completes")
    r.add_argument("--retries", type=int, default=0, choices=range(0, 4))
    r.add_argument("--timeout", type=int)
    r.add_argument("--input")
    r.add_argument("--output")
    r.add_argument("--exit-meaning", action="append", default=[], metavar="CODE=TEXT", help="what a known exit code means")
    r.add_argument("command", nargs=argparse.REMAINDER)
    s = sub.add_parser("skip")
    s.add_argument("--component", required=True)
    s.add_argument("--reason", required=True)
    f = sub.add_parser("finish")
    f.add_argument("--exit-code", type=int, default=0)
    f.add_argument("--expect", action="append", default=[])
    a = ap.parse_args(argv)
    if a.cmd == "run":
        command = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not command:
            ap.error("run needs a command after --")
        return run(a.component, command, certifies=a.certifies, retries=a.retries, timeout=a.timeout,
                   output=a.output, input_path=a.input, meanings=dict(m.split("=", 1) for m in a.exit_meaning))
    if a.cmd == "skip":
        record(a.component, "SKIPPED", reason=a.reason)
        return 0
    doc = finish(a.exit_code, a.expect)
    print(f"PRODUCTION_CERTIFICATION={doc['certification']} run={doc['run_id']} blockers={json.dumps(doc['blockers'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
