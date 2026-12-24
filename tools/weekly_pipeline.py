"""One canonical weekly NFL pipeline entrypoint + bot ownership collision checker.

    python3 -m tools.weekly_pipeline stages
    python3 -m tools.weekly_pipeline plan --slate 2026-12-27 --as-of 2026-12-24T12:00:00+00:00 [--out runs/weekly/2026-12-27]
    python3 -m tools.weekly_pipeline run --slate 2026-12-27 --as-of ... --dry-run
    python3 -m tools.weekly_pipeline run --slate 2026-12-27 --as-of ... --execute [--through primary_sim] [--include-network]
    python3 -m tools.weekly_pipeline check-ownership --bot einstein --branch feat/x --paths tools/a.py evaluation/b.py
    python3 -m tools.weekly_pipeline check-ownership --bot blitz --changed-since origin/main
    python3 -m tools.weekly_pipeline validate-map
    python3 -m tools.weekly_pipeline ownership-table        # markdown table of the map

The five canonical stages (tools/pipeline_ownership.json):
  1 data_refresh           current-week input manifests (tools.build_input_manifest); optional feed checks
  2 injury_weather_lock    hourly rain-intensity weather flags (tools.weather_hourly); optional official inactives
  3 primary_sim            tools/sunday_sim_orchestrator.py with --input-manifest from stage 1 (single primary sim)
  4 correlated_pod_builder research-only pod step; skipped when slips/pod_pricer.py is not on the branch
  5 postgame_auto_grade    grading.grade per game (never --write) + tools.run_learning_cycle

`run` is a dry run unless --execute is given. It stops at the first failing required command (fail closed).
It wraps the existing entrypoints and never edits them. projection_ready stays false.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MAP_PATH = Path(__file__).resolve().parent / "pipeline_ownership.json"
STAGE_IDS = ("data_refresh", "injury_weather_lock", "primary_sim", "correlated_pod_builder", "postgame_auto_grade")
BOTS = ("ghost6", "blitz", "betguru", "einstein", "topshotta", "college_dropout")


def load_map(path: Path = MAP_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _norm(p: str) -> str:
    p = str(p).replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def _matches(path: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if any(ch in pattern for ch in "*?["):
        if "/" not in pattern:                       # e.g. PROTOCOL_FREEZE.json or pregame/*.py
            if pattern.startswith("**/"):
                return fnmatch.fnmatch(PurePosixPath(path).name, pattern[3:])
            return fnmatch.fnmatch(path, pattern)
        if pattern.startswith("**/"):
            return fnmatch.fnmatch(path, pattern[3:]) or fnmatch.fnmatch(PurePosixPath(path).name, pattern[3:])
        return fnmatch.fnmatch(path, pattern)
    return path == pattern or path.startswith(pattern + "/")


def validate_map(m: dict) -> list[str]:
    bad = []
    ids = [s.get("id") for s in sorted(m.get("stages", []), key=lambda s: s.get("order", 0))]
    if tuple(ids) != STAGE_IDS:
        bad.append(f"stages must be exactly {list(STAGE_IDS)} in order, got {ids}")
    if set(m.get("bots", {})) != set(BOTS):
        bad.append(f"bots must be exactly {list(BOTS)}, got {sorted(m.get('bots', {}))}")
    for s in m.get("stages", []):
        if s.get("owner") not in m.get("bots", {}):
            bad.append(f"stage {s.get('id')}: unknown owner {s.get('owner')}")
    claims: dict[str, list[str]] = {}
    prefixes: dict[str, list[str]] = {}
    for bot, b in m.get("bots", {}).items():
        for p in b.get("exclusive_paths", []):
            claims.setdefault(p, []).append(bot)
        for p in b.get("branch_prefixes", []):
            prefixes.setdefault(p, []).append(bot)
        if not b.get("branch_prefixes"):
            bad.append(f"bot {bot}: no branch prefix")
    for p, bots in claims.items():
        if len(bots) > 1:
            bad.append(f"exclusive path {p} claimed by {bots}")
    bots_list = list(m.get("bots", {}).items())
    for i, (b1, d1) in enumerate(bots_list):
        for b2, d2 in bots_list[i + 1:]:
            for p1 in d1.get("exclusive_paths", []):
                for p2 in d2.get("exclusive_paths", []):
                    if p1 != p2 and (p1.startswith(p2) or p2.startswith(p1)) and p1.endswith("/") or p1 != p2 and p2.endswith("/") and p1.startswith(p2):
                        bad.append(f"exclusive paths overlap: {b1}:{p1} vs {b2}:{p2}")
    for p, bots in prefixes.items():
        if len(bots) > 1:
            bad.append(f"branch prefix {p} claimed by {bots}")
    if m.get("projection_ready") is not False:
        bad.append("projection_ready must be false")
    return sorted(set(bad))


def owner_of(path: str, m: dict) -> tuple[str | None, bool]:
    """(owning bot or None, shared?)"""
    path = _norm(path)
    best = None
    for bot, b in m["bots"].items():
        for p in b.get("exclusive_paths", []):
            if _matches(path, p) and (best is None or len(p) > best[1]):
                best = (bot, len(p))
    if best:
        return best[0], False
    for bot, b in m["bots"].items():
        if any(_matches(path, p) for p in b.get("shared_paths", [])):
            return bot, True
    return None, False


def check_ownership(bot: str, paths: list[str], branch: str | None = None, m: dict | None = None) -> dict:
    m = m or load_map()
    bot = bot.lower().replace("-", "_")
    if bot not in m["bots"]:
        return {"ok": False, "bot": bot, "violations": [{"path": None, "reason": f"unknown bot {bot}; known {sorted(m['bots'])}"}]}
    violations, notes = [], []
    for raw in paths:
        p = _norm(raw)
        prot = next((pat for pat in m["protected_paths"] if _matches(p, pat)), None)
        if prot:
            violations.append({"path": p, "reason": f"PROTECTED ({prot}): needs Rico's explicit OK"})
            continue
        owner, shared = owner_of(p, m)
        if owner and owner != bot and not shared:
            violations.append({"path": p, "reason": f"owned by {owner}"})
        elif owner and shared and owner != bot:
            notes.append({"path": p, "note": f"shared path (steward {owner})"})
        elif owner is None:
            notes.append({"path": p, "note": "unowned path: coordinate in the PR"})
    if branch:
        br = branch.replace("refs/heads/", "")
        mine = m["bots"][bot]["branch_prefixes"]
        others = {pre: b2 for b2, d in m["bots"].items() if b2 != bot for pre in d["branch_prefixes"]}
        hit = next((pre for pre in others if br.startswith(pre)), None)
        if hit:
            violations.append({"path": None, "reason": f"branch {br} uses {others[hit]}'s prefix {hit}"})
        elif not any(br.startswith(pre) for pre in mine) and not any(br.startswith(pre) for pre in m.get("shared_branch_prefixes", [])):
            notes.append({"path": None, "note": f"branch {br} has no recognised bot or shared prefix; expected one of {mine}"})
    return {"ok": not violations, "bot": bot, "branch": branch, "checked": len(paths), "violations": violations, "notes": notes}


def changed_since(ref: str) -> list[str]:
    out = subprocess.run(["git", "diff", "--name-only", f"{ref}...HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
    new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True)
    return sorted(set(out.stdout.split()) | set(new.stdout.split()))


# ------------------------------------------------------------------ pipeline
def slate_game_ids(slate: str, boards: Path | None = None) -> list[str]:
    boards = boards or ROOT / "dashboard" / "data"
    ids = []
    for path in sorted(boards.glob("2026_*.json")):
        try:
            if json.loads(path.read_text(encoding="utf-8"))["game"]["date"] == slate:
                ids.append(path.stem)
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return ids


def _fmt(cmd: list[str], ctx: dict) -> list[str]:
    return [c.format(**ctx) for c in cmd]


def build_plan(slate: str, as_of: str, out: str | None = None, n: int = 100_000, include_network: bool = False,
               through: str | None = None, m: dict | None = None, boards: Path | None = None,
               phase: str = "pregame") -> dict:
    """phase="pregame" plans stages 1-4; phase="postgame" plans stage 5 only (grading refuses games that are not final)."""
    if phase not in ("pregame", "postgame", "all"):
        raise SystemExit("--phase must be pregame, postgame or all")
    m = m or load_map()
    if through and through not in STAGE_IDS:
        raise SystemExit(f"--through must be one of {list(STAGE_IDS)}")
    out = out or f"runs/weekly/{slate}"
    games = slate_game_ids(slate, boards)
    ctx = {"slate": slate, "as_of": as_of, "out": out, "n": str(n), "game_id": ""}
    stages = []
    for s in sorted(m["stages"], key=lambda s: s["order"]):
        if through and STAGE_IDS.index(s["id"]) > STAGE_IDS.index(through):
            break
        if phase == "pregame" and s["id"] == "postgame_auto_grade":
            continue
        if phase == "postgame" and s["id"] != "postgame_auto_grade":
            continue
        cmds = []
        base = s["commands"]
        if s["id"] == "postgame_auto_grade":
            for g in games:
                cmds.append({"argv": _fmt(base[0], {**ctx, "game_id": g}), "required": True})
            cmds += [{"argv": _fmt(c, ctx), "required": True} for c in base[1:]]
        else:
            cmds += [{"argv": _fmt(c, ctx), "required": not s.get("optional_when_missing", False),
                      "optional_when_missing": bool(s.get("optional_when_missing"))} for c in base]
        if include_network:
            cmds += [{"argv": _fmt(c, ctx), "required": False, "network": True} for c in s.get("optional_network_commands", [])]
        stages.append({"order": s["order"], "id": s["id"], "owner": s["owner"], "title": s["title"], "commands": cmds,
                       "fail_closed": s.get("fail_closed")})
    problems = []
    if not games:
        problems.append(f"no dashboard boards found for slate {slate}")
    try:
        d = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
        if d.tzinfo is None:
            problems.append("--as-of must carry a UTC offset")
    except ValueError:
        problems.append(f"--as-of is not an ISO timestamp: {as_of}")
    return {"schema": "tools-weekly-pipeline-plan/1", "phase": phase, "slate": slate, "as_of": as_of, "out": out, "trials": n,
            "games": games, "stages": stages, "problems": problems, "include_network": include_network,
            "projection_ready": False}


def _module_file(argv: list[str]) -> Path | None:
    if "-m" in argv:
        mod = argv[argv.index("-m") + 1]
        p = ROOT / (mod.replace(".", "/") + ".py")
        return p
    for a in argv[1:2]:
        if a.endswith(".py"):
            return ROOT / a
    return None


def execute(plan: dict, runner=subprocess.call) -> dict:
    results = []
    failed = False
    for st in plan["stages"]:
        for c in st["commands"]:
            argv = [sys.executable if a == "python3" else a for a in c["argv"]]
            f = _module_file(c["argv"])
            if c.get("optional_when_missing") and f is not None and not f.exists():
                results.append({"stage": st["id"], "argv": c["argv"], "status": "SKIPPED_NOT_ON_BRANCH"})
                continue
            print(f"=== {st['id']}: {' '.join(shlex.quote(a) for a in c['argv'])}")
            rc = runner(argv, cwd=ROOT)
            status = "OK" if rc == 0 else ("FAILED" if c.get("required", True) else "WARN_OPTIONAL_FAILED")
            results.append({"stage": st["id"], "argv": c["argv"], "exit_code": rc, "status": status})
            if status == "FAILED":
                failed = True
                break
        if failed:
            break
    return {"results": results, "failed": failed}


def ownership_table(m: dict) -> str:
    lines = ["| Bot | Branch prefixes | Exclusive paths |", "|---|---|---|"]
    for bot, b in m["bots"].items():
        lines.append(f"| {bot} | {', '.join(b['branch_prefixes'])} | {', '.join(b['exclusive_paths']) or '-'} |")
    lines += ["", "Protected (Rico's OK required): " + ", ".join(m["protected_paths"]), "",
              "| # | Stage | Owner |", "|---|---|---|"]
    for s in sorted(m["stages"], key=lambda s: s["order"]):
        lines.append(f"| {s['order']} | {s['id']} | {s['owner']} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("stages")
    sp.add_parser("validate-map")
    sp.add_parser("ownership-table")
    for name in ("plan", "run"):
        p = sp.add_parser(name)
        p.add_argument("--slate", required=True)
        p.add_argument("--as-of", default=None, help="forecast time with UTC offset (default: now UTC)")
        p.add_argument("--out", default=None)
        p.add_argument("--n", type=int, default=100_000)
        p.add_argument("--through", default=None, choices=STAGE_IDS)
        p.add_argument("--include-network", action="store_true", help="also run optional feed/inactives refresh commands")
        p.add_argument("--phase", default="pregame", choices=("pregame", "postgame", "all"),
                       help="pregame = stages 1-4 (default); postgame = stage 5; all = stages 1-5")
        if name == "run":
            p.add_argument("--dry-run", action="store_true", help="print the plan only (default)")
            p.add_argument("--execute", action="store_true", help="actually run the commands")
            p.add_argument("--receipt", type=Path, default=None)
    c = sp.add_parser("check-ownership")
    c.add_argument("--bot", required=True)
    c.add_argument("--branch", default=None)
    c.add_argument("--paths", nargs="*", default=[])
    c.add_argument("--changed-since", default=None, help="git ref; adds files changed on HEAD since the merge-base")
    a = ap.parse_args(argv)
    m = load_map()
    if a.cmd == "stages":
        print(json.dumps([{k: s[k] for k in ("order", "id", "owner", "title")} for s in m["stages"]], indent=2))
        return 0
    if a.cmd == "validate-map":
        bad = validate_map(m)
        print("\n".join("OWNERSHIP_MAP_VIOLATION " + b for b in bad))
        print(f"OWNERSHIP_MAP={'FAIL' if bad else 'OK'} violations={len(bad)}")
        return 1 if bad else 0
    if a.cmd == "ownership-table":
        print(ownership_table(m))
        return 0
    if a.cmd == "check-ownership":
        paths = list(a.paths) + (changed_since(a.changed_since) if a.changed_since else [])
        res = check_ownership(a.bot, paths, a.branch, m)
        print(json.dumps(res, indent=2))
        print(f"OWNERSHIP={'OK' if res['ok'] else 'COLLISION'} violations={len(res['violations'])}")
        return 0 if res["ok"] else 1
    as_of = a.as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    plan = build_plan(a.slate, as_of, a.out, a.n, a.include_network, a.through, m, phase=a.phase)
    if a.cmd == "plan" or not a.execute or a.dry_run:
        plan["mode"] = "dry-run"
        print(json.dumps(plan, indent=2))
        return 1 if plan["problems"] else 0
    if plan["problems"]:
        print(json.dumps(plan, indent=2))
        print("WEEKLY_PIPELINE=REFUSED " + "; ".join(plan["problems"]))
        return 1
    res = execute(plan)
    receipt = {"schema": "tools-weekly-pipeline-receipt/1", "plan": plan, **res, "projection_ready": False,
               "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if a.receipt:
        a.receipt.parent.mkdir(parents=True, exist_ok=True)
        a.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))
    print("WEEKLY_PIPELINE=" + ("FAILED" if res["failed"] else "OK"))
    return 1 if res["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
