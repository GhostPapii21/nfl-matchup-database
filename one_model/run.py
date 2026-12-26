"""Fire every part in order for one game, check that they agree, and write one breakdown.

    python -m one_model run 2026_16_CIN_IND            read what is saved and write the breakdown
    python -m one_model run 2026_16_CIN_IND --refresh  pull prices and player status and remake the projections first
    python -m one_model run --next 12 --refresh        every game that kicks off in the next 12 hours
    python -m one_model run GAME --as-of 2026-12-25T01:00:00Z   as it would have looked then
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from one_model import contract as C

OUT = "runs/one_model"
NEEDED = ("lineup", "projection")     # without these there is no breakdown to stand on, so no slip either
REFRESH = (                           # the order matters: prices and board first, then the numbers that read them
    ("prices", ["pregame.sportsbooks"], False),
    ("packets", ["pregame.build_packets"], False),
    ("board", ["dashboard.build"], False),
    ("prices into the forecast", ["engines.intelligence.line_results", "update", "--write"], True),
    ("projections", ["engines.intelligence.brain", "run", "--write", "--ideas", "0"], True))


def refresh(jobs=None):
    """Remake the inputs. A price or board pull that fails is reported and the saved one is used; a projection that fails stops the run."""
    log = []
    for name, cmd, must in REFRESH:
        t, extra = time.time(), ["--jobs", str(jobs)] if jobs and "brain" in cmd[0] else []
        try:
            p = subprocess.run([sys.executable, "-W", "ignore", "-m", *cmd, *extra], cwd=C.ROOT, capture_output=True, text=True, timeout=1500)
            ok, tail = p.returncode == 0, (p.stderr or p.stdout).strip().splitlines()[-1:]
        except subprocess.TimeoutExpired:
            ok, tail = False, ["took more than 25 minutes"]
        log.append({"step": name, "ok": ok, "seconds": round(time.time() - t), "note": "" if ok else " ".join(tail)[:300]})
        print(f"{name}: {'done' if ok else 'FAILED'} in {log[-1]['seconds']}s {log[-1]['note']}", flush=True)
        if must and not ok:
            raise SystemExit(f"{name} failed, so the run stops here")
    return log


def agree(ctx):
    """Do the parts tell one story? Every slip leg must rest on the projection of record."""
    bad, row = [], {}
    for r in (ctx.prior["projection"].get("data") or {}).get("rows") or []:
        row[C.who(r["team"], r["player"]), r["market"]] = r["projection"]
    gone = {C.who(p["team"], p["name"]) for p in (ctx.prior["lineup"].get("data") or {}).get("out", [])}
    for s in (ctx.prior["slips"].get("data") or {}).get("slips", []):
        for x in s["legs"]:
            if row.get((x["key"], x["market"])) != x["projection"]:
                bad.append(f"slip leg {x['player']} {x['label']} does not rest on the projection of record")
            if x["key"] in gone:
                bad.append(f"slip leg {x['player']} is out")
    return bad


def run(ctx, parts=None):
    """{'status', 'stages', 'problems'}. A part that breaks is named and the rest still run, except slips, which need the core."""
    problems, timing = [], {}
    for s in C.ORDER:
        t = time.time()
        core = [p for p in NEEDED if ctx.prior.get(p, {}).get("status", "MISSING") == "MISSING"]
        if s == "slips" and (core or problems):
            r = C.result(s, "MISSING", ["No slip: " + (" and ".join(C.TITLE[p].lower() + " is missing" for p in core) or problems[0]) + "."], data={"legs": [], "slips": []}, missing=["a clean run of the parts above"])
        else:
            try:
                build = parts[s] if parts and s in parts else importlib.import_module(f"one_model.{s}").build
                r = build(ctx)
                bad = C.check(r, s, ctx)
            except Exception as e:                      # named in the report, never hidden
                traceback.print_exc()
                r, bad = C.result(s, "MISSING", missing=[f"it broke: {type(e).__name__}: {e}"[:300]]), [f"{s} broke: {type(e).__name__}"]
            problems += bad
        ctx.prior[s], timing[s] = r, round(time.time() - t, 2)
    problems += agree(ctx)
    states = {s: ctx.prior[s]["status"] for s in C.ORDER}
    status = "BLOCKED" if problems or any(states[s] == "MISSING" for s in NEEDED) else "COMPLETE" if all(v == "OK" for v in states.values()) else "INCOMPLETE"
    return {"schema": C.SCHEMA, "game_id": ctx.game_id, "kickoff_utc": ctx.kickoff_utc.isoformat(), "as_of": ctx.as_of.isoformat(), "status": status, "order": list(C.ORDER),
            "states": states, "problems": problems, "seconds": timing, "research_only": True, "projection_ready": False, "stages": {s: ctx.prior[s] for s in C.ORDER}}


def page(d):
    """The breakdown in words, in the order the parts ran."""
    away, home = d["game_id"].split("_")[2:]
    k = C.utc(d["kickoff_utc"])
    o = [f"# {away} at {home}", "", f"Kickoff {k:%Y-%m-%d %H:%MZ}. Run {C.utc(d['as_of']):%Y-%m-%d %H:%MZ}. **{d['status']}.** Research only: nothing here places a bet.", ""]
    miss = [(C.TITLE[s], m) for s in C.ORDER for m in d["stages"][s]["missing"]]
    if d["problems"]:
        o += ["**Stopped on:** " + "; ".join(d["problems"]), ""]
    for n, s in enumerate(C.ORDER, 1):
        r = d["stages"][s]
        o += [f"## {n}. {C.TITLE[s]}", "", *[f"- {x}" for x in r["summary"] or ["Nothing to report."]], ""]
        if s == "edges" and r["data"].get("ranking"):
            o += ["| Player | Projection | Usual | Line | Breakout | Chance | Points up | Points down |", "|---|---|---|---|---|---|---|---|"]
            for x in r["data"]["ranking"][:8]:
                u = "rush" if x["market"] == "rush_yds" else "rec"
                o.append(f"| {x['player']} ({x['team']}) | {x['projection']:g} {u} | {x['usual']:g} | {'' if x['line'] is None else format(x['line'], 'g')} | {x['bar']}+ | {x['shown']:.0%} | {len(x['up'])} | {len(x['down'])} |")
            o.append("")
            for x in r["data"]["ranking"][:3]:
                o += [f"**{x['player']}**", *[f"- For: {t}." for t in x["for"]], *[f"- Against: {t}." for t in x["against"]], ""]
        if s == "slips":
            for x in r["data"].get("slips", []):
                o += [f"**{x['name'].capitalize()}** (research only)", *[f"- {g['player']} {g['label']}: we say {g['ours']:.0%}, the price needs {g['needs']:.0%}. {'; '.join(g['why'][:2])}." for g in x["legs"]], f"- {x['caution']}", ""]
    if miss:
        o += ["## Still missing", "", *[f"- {a}: {b}" for a, b in miss], ""]
    return "\n".join(o)


def record(d):
    """What is saved: everything but the projection rows, which already live in the frozen file."""
    p = d["stages"]["projection"]
    slim = {**p, "data": {k: v for k, v in p["data"].items() if k != "rows"} | {"rows_in": [s["path"] for s in p["sources"]]}}
    return json.dumps({**d, "stages": {**d["stages"], "projection": slim}}, separators=(",", ":"), default=str) + "\n"


def slate(hours, now):
    from ghost6.schedule import catalog
    return sorted((g for g, v in catalog().items() if now < C.utc(v.kickoff_utc) <= now + timedelta(hours=hours)), key=lambda g: catalog()[g].kickoff_utc)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="one_model", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "due"], help="due: print yes when a game kicks off within --next hours")
    ap.add_argument("games", nargs="*")
    ap.add_argument("--next", type=float, metavar="HOURS", help="every game that kicks off within this many hours")
    ap.add_argument("--refresh", action="store_true", help="pull prices and status and remake the projections first")
    ap.add_argument("--as-of", help="use only what was saved before this time")
    ap.add_argument("--jobs", type=int)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    if a.as_of and a.refresh:
        ap.error("--refresh makes new files, so it cannot be used with --as-of")
    now = datetime.now(timezone.utc)
    games = a.games or (slate(a.next, now) if a.next else [])
    if a.cmd == "due":
        print("yes" if games else "no")
        return 0
    if not games:
        print("no game to run")
        return 0
    from ghost6.schedule import catalog
    log = refresh(a.jobs) if a.refresh else []
    worst = 0
    for g in games:
        k = C.utc(catalog()[g].kickoff_utc)
        now = datetime.now(timezone.utc)
        at = C.utc(a.as_of) if a.as_of else min(now, k - timedelta(seconds=1))      # after kickoff the pregame run can only be replayed
        d = run(C.Ctx(g, k, at)) | {"refresh": log, "replayed": now >= k}
        out = C.ROOT / a.out / g
        out.mkdir(parents=True, exist_ok=True)
        (out / "run.json").write_text(record(d))
        (out / "BREAKDOWN.md").write_text(page(d))
        print(f"{g}: {d['status']}  " + "  ".join(f"{s}={v}" for s, v in d["states"].items()) + f"  {sum(d['seconds'].values()):.0f}s")
        for p in d["problems"]:
            print("  !", p)
        worst = max(worst, d["status"] == "BLOCKED")
    return int(worst)
