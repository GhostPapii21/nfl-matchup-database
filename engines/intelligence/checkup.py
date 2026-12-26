"""Is the model healthy, and what is the next job? Reads only; changes nothing.

    python -m engines.intelligence.checkup           # a few seconds
    python -m engines.intelligence.checkup --tests   # also runs the model's tests, side by side

  FAIL  something is wrong. Fix it before trusting a number. Exit 1
  TODO  work that is due. Exit 0
  OK    checked and fine
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import inspect
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from engines.intelligence import brain as B, line_results as L

ROOT = B.ROOT
MISTAKES = Path(__file__).with_name("mistakes.json")
RULES = "b3947f5262edafc7"      # the approved rules, see rules()
OVER = timedelta(hours=5)       # a game this long after kickoff is finished
T = "engines/intelligence/tests/"
SUITES = {                      # separate processes; each builds its own files in its own temporary folder
    "daily model": [T + "test_brain.py"],
    "full run": [T + "test_pipeline.py"],
    "gates and board": [T + f"test_{n}.py" for n in ("board", "learn", "slip_gates", "contract", "reason", "breakouts")],
    "prices, news, slips, math": [T + "test_availability.py", T + "test_line_results.py", T + "test_checkup.py", *(f"{d}/tests" for d in ("rico_slips", "betmath", "wf_backtest", "market_scanner", "model_v1", "postgame_review", "one_model"))],
}


def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def names(items, n=6):
    items = sorted(items)
    return ", ".join(items[:n]) + (f" and {len(items) - n} more" if len(items) > n else "")


def rules():
    """The parts nobody may loosen without the owner: the judge, the contract, the edge and the price window."""
    return hashlib.sha256((inspect.getsource(B.judge) + json.dumps([B.CONTRACT, B.MIN_EDGE, B.LATE.total_seconds(), B.GOAL])).encode()).hexdigest()[:16]


def check_rules():
    return ("OK", "the judge and its rules are unchanged") if rules() == RULES else ("FAIL", "the judge or its rules changed. Only the owner can approve that; then update RULES in checkup.py")


def check_pins(root, kicks, now):
    """Pinned files are untouched, and every finished game is in the play data."""
    pins, out = json.loads((root / "engines/current_inputs.json").read_text())["inputs"], []
    bad = [n for n, p in pins.items() if not (root / p["path"]).is_file() or hashlib.sha256((root / p["path"]).read_bytes()).hexdigest() != p["sha256"]]
    out.append(("FAIL", f"pinned data missing or changed: {names(bad)}") if bad else ("OK", f"{len(pins)} pinned data files are untouched"))
    now_pin = max((p for n, p in pins.items() if n.startswith("pbp_") and n not in bad), key=lambda p: (p["season"], p["latest_week"]), default=None)
    if now_pin:
        have = set(pd.read_parquet(root / now_pin["path"], columns=["game_id"]).game_id)
        gone = [g for g, k in kicks.items() if g.startswith(str(now_pin["season"])) and when(k) + OVER < now and g not in have]
        out.append(("TODO", f"{len(gone)} finished games are not in the pinned play data: {names(gone)}. Pin the new play data, then grade") if gone else ("OK", f"play data has every finished game through week {now_pin['latest_week']}"))
    return out


def pushed_late(root, files):
    """Frozen files whose last commit is after kickoff. files: {game: kickoff}. None when the clone is shallow and has no true dates."""
    late, shallow = [], subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=root, capture_output=True, text=True)
    if shallow.stdout.strip() != "false":
        return None
    for g, k in files.items():
        r = subprocess.run(["git", "log", "-1", "--format=%cI", "--", f"{B.STORE}/frozen/{g}.json"], cwd=root, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip() and when(r.stdout.strip()) >= when(k):
            late.append(g)
    return late


def check_frozen(root, kicks, now, late=pushed_late):
    """Projections were made before kickoff, are sane, and exist for the coming week."""
    bad, seen, old, started = [], {}, [], {}
    for f in sorted((root / B.STORE / "frozen").glob("*.json")):
        d = json.loads(f.read_text())
        g, seen[f.stem] = f.stem, d
        if when(d["made_at"]) >= when(d["kickoff_utc"]):
            bad.append(f"{g} was made after kickoff")
        if d.get("projection_ready") is not False:
            bad.append(f"{g} claims projection_ready")
        odd = [r for r in d["players"] if not r["low"] <= r["projection"] <= r["high"] or r["low"] < 0 and "yds" not in r["market"] or r["q"] != sorted(r["q"]) or not 0 <= r.get("chance", .5) <= 1]
        if odd:
            bad.append(f"{g} has {len(odd)} impossible projections, first {odd[0]['player']} {odd[0]['market']}")
        if when(d["kickoff_utc"]) <= now:
            started[g] = d["kickoff_utc"]
        elif now - when(d["made_at"]) > timedelta(hours=24):
            old.append(g)
    moved = late(root, started)
    bad += [f"{g} was last committed after kickoff" for g in moved or []]
    due = [g for g, k in kicks.items() if now < when(k) < now + timedelta(days=7) and g not in seen]
    out = [("FAIL", "; ".join(bad))] if bad else [("OK", f"{len(seen)} frozen projection files are sane and were made before kickoff")]
    if moved is None and started:
        out.append(("TODO", "this clone is shallow, so nobody checked whether a projection was changed after kickoff. Run git fetch --unshallow"))
    for g, k in sorted(kicks.items(), key=lambda v: when(v[1]), reverse=True):      # the soonest ends up first
        if g in seen and now < when(k) < now + timedelta(hours=24) and when(seen[g]["made_at"]) < when(k) - B.LATE:
            out.insert(0, ("TODO", f"{g} kicks off in {(when(k) - now).total_seconds() / 3600:.1f} hours. Update the lines, run brain.py and push between {when(k) - B.LATE:%H:%M} and {when(k):%H:%M} UTC. Only a price from those two hours counts toward proof"))
    if due:
        out.append(("TODO", f"no projection yet for {names(due)}"))
    if old:
        out.append(("TODO", f"projections more than a day old: {names(old)}"))
    return out


def check_state(root, now):
    """The saved report belongs to today's code and data, and says no more than it can prove."""
    s, out = json.loads((root / B.STORE / "state.json").read_text()), []
    k = B.key(s["champion"]["settings"], root)
    if not (root / B.STORE / "scores" / f"{k}.csv.gz").is_file():
        out.append(("TODO", "the model's code or data changed since the last scores. Run brain.py again before quoting a number"))
    age = now - when(s["at"])
    out.append(("TODO", f"the daily report is {age.total_seconds() / 3600:.0f} hours old") if age > timedelta(hours=26) else ("OK", "the daily report is from the last day"))
    f, t = s["forward"], s["profit"]["together"]
    out.append(("OK", f"accuracy: the 80% range held {s['accuracy']['seasons'][str(B.CHECK)]['range_holds']:.1%} in {B.CHECK}"))
    out.append(("OK", f"profit: {'NOT PROVEN' if not proven(f) else 'proven on frozen picks'}. Past weeks {t['return'][0]:+.1%} ({t['return'][1]:.1%} to {t['return'][2]:.1%}, {t['picks']:,} picks); frozen picks graded: {f.get('value_picks', 0)} of the 1,000 needed"))
    if not s["ideas_left"]:
        ask = s["questions"][0]["question"] if s["questions"] else "no miss repeats in both seasons"
        out.append(("TODO", f"no untested ideas left. Largest lean, clear in 2026 and only the same direction in 2025: {ask} Check that it is clear in both seasons first"))
    return out


def proven(forward):
    return bool(forward.get("return") and forward["return"][1] > 0 and forward.get("value_picks", 0) >= 1000)


def tests_in(path):
    return {n.name for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef)}


def check_mistakes(root, items):
    """Every past mistake still has the test that would catch it, or an open next step."""
    bad = []
    for m in items:
        if m["status"] == "OPEN":
            bad += [] if m.get("next") else [f"{m['id']} is open without a next step"]
        elif not m.get("guard"):
            bad.append(f"{m['id']} has no test")
        for g in m.get("guard", []):
            f, _, name = g.partition("::")
            if not (root / f).is_file() or name not in tests_in(root / f):
                bad.append(f"{m['id']}: its test is gone ({g})")
    still = [m["id"] for m in items if m["status"] == "OPEN"]
    return [("FAIL", "; ".join(bad))] if bad else [("OK", f"{len(items) - len(still)} past mistakes are guarded by a test; still open: {names(still) or 'none'}")]


def run_tests(root, groups):
    """Each group in its own process, at the same time."""
    env, t0, out = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1"}, time.time(), []
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for i, (n, paths) in enumerate(groups.items()):
            log = open(Path(tmp) / f"{i}.log", "w+")
            jobs.append((n, paths, log, subprocess.Popen([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *paths], cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)))
        for n, paths, log, p in jobs:
            code = p.wait()
            log.seek(0)
            lines = log.read().strip().splitlines() or ["no output"]
            broke = [x for x in lines if x.startswith(("FAILED", "ERROR"))]
            out.append(("OK" if code == 0 else "FAIL", f"tests, {n}: {lines[-1]}" + "".join(f"\n        {x}" for x in broke[:10])))
            log.close()
    return out + [("OK", f"tests took {time.time() - t0:.0f} seconds")]


def checkup(root=ROOT, kicks=None, now=None, tests=False):
    root, now = Path(root), now or datetime.now(timezone.utc)
    kicks, items = L.kickoffs() if kicks is None else kicks, json.loads(MISTAKES.read_text())
    out = [check_rules(), *check_pins(root, kicks, now), *check_frozen(root, kicks, now), *check_state(root, now), *check_mistakes(root, items)]
    if tests:
        listed = [p for v in SUITES.values() for p in v]
        more = sorted({g for m in items for g in m.get("guard", []) if not any(g.startswith(p) for p in listed)})
        out += run_tests(root, SUITES | ({"past mistakes": more} if more else {}))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tests", action="store_true", help="also run the model's tests")
    out = checkup(tests=ap.parse_args(argv).tests)
    for level in ("FAIL", "TODO", "OK"):
        for a, text in out:
            if a == level:
                print(f"{a:5} {text}")
    first = next((t for lv in ("FAIL", "TODO") for a, t in out if a == lv), None)
    print(f"\nNext job: {first or 'nothing is overdue. Work on one question from the report'}")
    return int(any(a == "FAIL" for a, _ in out))


if __name__ == "__main__":
    sys.exit(main())
