"""Prove the learning state survives restarts and crosses between GitHub Actions and Render.

Each environment, right after `persist_learning_state.sh restore`, runs `check` (did the other
environment's last write come back?) and, before `save`, runs `mark` (record what I am about to
save: ledger lesson count + hash, game-state count + hash). Because both read and write the same
branch (data/learning-state), a marker written by Render and read back by GitHub proves
Render->GitHub continuity, and the reverse.

    python -m tools.verify_durable_store check --env github
    python -m tools.verify_durable_store mark --env github
    python -m tools.verify_durable_store stalled            # final games the executor has not learned from

`check` exits 0 even when continuity is unproven (it reports UNPROVEN with the reason), so a
missing token never breaks the learning run; the report is what is wrong.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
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


def snapshot():
    led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {}
    st = json.loads(STATES.read_text()) if STATES.exists() else {}
    return {"ledger_lessons": len(led.get("lessons", [])), "ledger_grades": len(led.get("grades", [])), "ledger_hash": _hash(LEDGER),
            "games_tracked": len(st.get("games", {})), "game_states_hash": _hash(STATES)}


def load():
    return json.loads(CONT.read_text()) if CONT.exists() else {"marks": []}


def mark(env):
    doc = load()
    doc["marks"] = (doc["marks"] + [{"env": env, "at": _now(), "run": os.environ.get("GITHUB_RUN_ID") or os.environ.get("RENDER_INSTANCE_ID"), **snapshot()}])[-100:]
    CONT.parent.mkdir(parents=True, exist_ok=True)
    CONT.write_text(json.dumps(doc, indent=1) + "\n")
    return doc["marks"][-1]


def check(env, token_present=None):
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
    return out


def stalled(hours=3):
    st = json.loads(STATES.read_text()) if STATES.exists() else {"games": {}}
    cut = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [{"game_id": gid, "state": g["state"], "final_detected_at": g.get("final_detected_at"), "last_error": g.get("last_error")}
            for gid, g in st.get("games", {}).items()
            if g.get("final_detected_at") and g["final_detected_at"] < cut and g["state"] not in ("STATS_LEARNING_COMPLETE", "LEARNING_CYCLE_COMPLETE")]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["mark", "check", "stalled"])
    ap.add_argument("--env", choices=["github", "render", "local"], default="local")
    a = ap.parse_args(argv)
    if a.cmd == "mark":
        print(json.dumps(mark(a.env)))
    elif a.cmd == "check":
        print(json.dumps(check(a.env), indent=1))
    else:
        s = stalled()
        print(json.dumps({"stalled": s, "alert": bool(s)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
