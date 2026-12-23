"""Prove the learning state survives restarts and crosses between GitHub Actions and Render.

Each environment, right after `persist_learning_state.sh restore`, runs `check` (did the other
environment's last write come back?) and, before `save`, runs `mark` (record what I am about to
save: ledger lesson count + hash, game-state count + hash). Because both read and write the same
branch (data/learning-state), a marker written by Render and read back by GitHub proves
Render->GitHub continuity, and the reverse.

    python -m tools.verify_durable_store check --env github
    python -m tools.verify_durable_store mark --env github
    python -m tools.verify_durable_store stalled            # final games the executor has not learned from

`check` always reports an explicit acceptance gate: `continuity_gate` is PASS only when this
environment both restored its own earlier save and read the other environment's save; anything
else is FAIL (with the UNPROVEN/FAIL reasons). The verdict is also stored in continuity.json as
`last_check`, and postgame receipts read it, so no receipt claims a complete learning cycle or
production readiness while continuity is unproven. `check --strict` exits 1 when the gate is not
PASS (the workflows run it as its own visible step so statistical grading still proceeds).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONT = ROOT / "research" / "learning_state" / "continuity.json"
LEDGER = ROOT / "research" / "learning_memory" / "ledger.json"
STATES = ROOT / "research" / "learning_state" / "game_states.json"


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16] if Path(path).exists() else None


def original_grade_telemetry(ledger):
    """Fingerprint the original-grade inventory separately from proxy grades.

    Values here are observations only. The historical continuity gate is
    count-based and does not prove identical grade inventory or durable replay.
    """
    key = "original_forecast_grades"
    result = {key + "_count": None, key + "_sha256": None, key + "_status": "MISSING"}
    if key not in ledger:
        return result
    rows = ledger[key]
    if not isinstance(rows, list):
        return result | {key + "_status": "MALFORMED"}
    seen = set()
    for row in rows:
        ident = row.get("grade_id") if isinstance(row, dict) else None
        if (not isinstance(ident, str) or not re.fullmatch(r"[a-f0-9]{64}", ident)
                or not isinstance(row.get("content_hash"), str)
                or not re.fullmatch(r"[a-f0-9]{64}", row["content_hash"])):
            return result | {key + "_status": "MALFORMED"}
        if ident in seen:
            return result | {key + "_status": "DUPLICATE"}
        seen.add(ident)
    try:
        normalized = json.dumps(sorted(rows, key=lambda row: row["grade_id"]),
                                sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        return result | {key + "_status": "MALFORMED"}
    return {key + "_count": len(rows), key + "_sha256": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
            key + "_status": "OK" if rows else "EMPTY"}


def snapshot():
    led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {}
    st = json.loads(STATES.read_text()) if STATES.exists() else {}
    return {"ledger_lessons": len(led.get("lessons", [])), "ledger_grades": len(led.get("grades", [])), "ledger_hash": _hash(LEDGER),
            "games_tracked": len(st.get("games", {})), "game_states_hash": _hash(STATES),
            **original_grade_telemetry(led)}


def load():
    return json.loads(CONT.read_text()) if CONT.exists() else {"marks": []}


def mark(env):
    doc = load()
    doc["marks"] = (doc["marks"] + [{"env": env, "at": _now(), "run": os.environ.get("GITHUB_RUN_ID") or os.environ.get("RENDER_INSTANCE_ID"), **snapshot()}])[-100:]
    CONT.parent.mkdir(parents=True, exist_ok=True)
    CONT.write_text(json.dumps(doc, indent=1) + "\n")
    return doc["marks"][-1]


def check(env, token_present=None, record=False):
    token_present = bool(os.environ.get("LEARNING_STATE_TOKEN")) if token_present is None else token_present
    doc = load()
    other = "render" if env == "github" else "github"
    mine = [m for m in doc["marks"] if m["env"] == env]
    theirs = [m for m in doc["marks"] if m["env"] == other]
    snap = snapshot()
    out = {"env": env, "at": _now(), "token_present": token_present, "now": snap}
    if not token_present:
        out["restart_persistence"] = "UNPROVEN: LEARNING_STATE_TOKEN is not set here, nothing was restored"
    elif mine:
        last = mine[-1]
        same = last["ledger_lessons"] <= snap["ledger_lessons"] and last["games_tracked"] <= snap["games_tracked"]
        out["restart_persistence"] = ("PASS" if same else "FAIL") + f": my last save {last['at']} had {last['ledger_lessons']} lessons / {last['games_tracked']} games; restored {snap['ledger_lessons']} / {snap['games_tracked']}"
    else:
        out["restart_persistence"] = "UNPROVEN: no earlier save from this environment yet"
    out[f"{other}_to_{env}"] = (f"PASS: read {other}'s save from {theirs[-1]['at']} ({theirs[-1]['ledger_lessons']} lessons, {theirs[-1]['games_tracked']} games)"
                                if theirs else f"UNPROVEN: no save from {other} has reached this environment")
    out["continuity_gate"] = "PASS" if gate_passes(out) else "FAIL"
    out["production_ready"] = out["continuity_gate"] == "PASS"
    if record:
        doc["last_check"] = {k: out[k] for k in ("env", "at", "token_present", "restart_persistence", f"{other}_to_{env}", "continuity_gate")}
        CONT.parent.mkdir(parents=True, exist_ok=True)
        CONT.write_text(json.dumps(doc, indent=1) + "\n")
    return out


def gate_passes(report):
    keys = [k for k in report if k == "restart_persistence" or "_to_" in k]
    return bool(keys) and all(str(report[k]).startswith("PASS") for k in keys)


def last_gate():
    """The most recent recorded check, or an explicit FAIL when continuity was never checked."""
    return load().get("last_check") or {"continuity_gate": "FAIL", "restart_persistence": "UNPROVEN: never checked"}


def stalled(hours=3):
    st = json.loads(STATES.read_text()) if STATES.exists() else {"games": {}}
    cut = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [{"game_id": gid, "state": g["state"], "final_detected_at": g.get("final_detected_at"), "last_error": g.get("last_error")}
            for gid, g in st.get("games", {}).items()
            if g.get("final_detected_at") and g["final_detected_at"] < cut and g["state"] not in ("STATS_LEARNING_COMPLETE", "LEARNING_CYCLE_COMPLETE", "RESULTS_COMPLETE_FORECASTS_UNGRADED")]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["mark", "check", "stalled"])
    ap.add_argument("--env", choices=["github", "render", "local"], default="local")
    ap.add_argument("--strict", action="store_true", help="exit 1 unless the continuity gate is PASS")
    a = ap.parse_args(argv)
    if a.cmd == "mark":
        print(json.dumps(mark(a.env)))
    elif a.cmd == "check":
        out = check(a.env, record=True)
        print(json.dumps(out, indent=1))
        if out["continuity_gate"] != "PASS":
            print(f"::error title=Durable store continuity {out['continuity_gate']}::learning state continuity is unproven; "
                  "no complete learning cycle or production readiness is claimed")
            if a.strict:
                return 1
    else:
        s = stalled()
        print(json.dumps({"stalled": s, "alert": bool(s)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
