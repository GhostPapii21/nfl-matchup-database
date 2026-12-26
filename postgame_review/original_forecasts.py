"""Find every game's ORIGINAL pregame forecasts and prove when they were published.

    python -m postgame_review.original_forecasts build --season 2026 [--activity FILE] [--write]
    python -m postgame_review.original_forecasts show --game 2026_15_NE_KC

An original forecast is one that was committed to this repository before kickoff. Four stores hold them:
  packet    pregame/packets/<game>/packet.json   newest version generated AND committed before kickoff (git history)
  snapshot  snapshots/<game>/<lock time>/        locked 100,000-draw simulation (LOCK.json)
  thesis    data/historical/blueprint_ledger/theses/<week>/<game>.*.json
  projection  research/learning_state/brain/frozen/<game>.json   the one-model projection, newest version made AND committed before kickoff

Nothing here re-runs a model or rebuilds a forecast. A file that exists but was not committed before kickoff is listed
as RETROSPECTIVE, never as an original. Forecasts created after the game, proxy lesson tests and counterfactual
diagnostics are separate inventories (see `inventories`), and their counts are never added to the original count.

Publication proof, strongest first:
  GITHUB_PUSH       a push event on main, recorded by GitHub's activity API, contains the commit before kickoff
  GIT_COMMIT_TIME   the commit's own committer time is before kickoff (a clock the committer controls)
The search needs full git history; in a shallow clone it refuses rather than report "not found".
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from ghost6.core import parse_ts

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "historical" / "original_forecasts"
SCHEMA = "original-forecast-inventory/1"
PROJECTIONS = "research/learning_state/brain/frozen"
LEARNED = "research/learning_state/one_model"
THESES = "data/historical/blueprint_ledger/theses"


class ShallowHistory(RuntimeError):
    pass


def _git(root, *args) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def require_full_history(root=ROOT):
    if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise ShallowHistory("SHALLOW_CLONE: original forecasts live in git history; run `git fetch --unshallow --filter=blob:none origin`")


def _commits(root, rel, first_only=False):
    """[(sha, committer time)] that changed the path, newest first."""
    args = ["log", "--format=%H %cI"] + (["--diff-filter=A"] if first_only else []) + ["--", rel]
    return [(ln.split()[0], parse_ts(ln.split()[1])) for ln in _git(root, *args).splitlines() if ln.strip()]


def _load_activity(path):
    """Push events [(time, id, after sha)] oldest first, from GitHub's repository activity API."""
    if not path or not Path(path).exists():
        return []
    rows = [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]
    return sorted((parse_ts(r["timestamp"]), r["id"], r["after"]) for r in rows)


def publication(root, sha, committed, kickoff, activity=()):
    out = {"commit": sha, "committed_at": committed.isoformat(), "proof": "GIT_COMMIT_TIME" if committed < kickoff else "NONE"}
    for at, event_id, after in activity:
        if at < committed:
            continue
        if at >= kickoff:
            break
        if subprocess.run(["git", "merge-base", "--is-ancestor", sha, after], cwd=root, capture_output=True).returncode == 0:
            out.update(proof="GITHUB_PUSH", pushed_at=at.isoformat(), github_activity_id=event_id)
            break
    out["published_before_kickoff"] = out["proof"] != "NONE"
    return out


def locate_packet(game_id, kickoff, root=ROOT, activity=()):
    rel = f"pregame/packets/{game_id}/packet.json"
    commits = _commits(root, rel)
    for sha, at in commits:
        if at >= kickoff:
            continue
        pk = json.loads(_git(root, "show", f"{sha}:{rel}"))
        made = pk.get("generated_utc")
        if not made or parse_ts(made) >= kickoff:
            continue
        players = sum(len(((m or {}).get("player_baselines") or {}).get("players") or []) for m in (pk.get("matchup") or {}).values())
        return {"class": "ORIGINAL_PACKET", "path": rel, "generated_at": made,
                "git_blob": _git(root, "rev-parse", f"{sha}:{rel}").strip(),
                "player_baselines": players, "team_projection": bool((pk.get("team_projection") or {}).get("samplers")),
                "flagged_props": len((((pk.get("books") or {}).get("prop_check") or {}).get("rows")) or []),
                **publication(root, sha, at, kickoff, activity)}
    return {"class": "ORIGINAL_PACKET", "path": rel, "status": "NOT_FOUND",
            "reason": "no version was generated and committed before kickoff" if commits else "no packet was ever committed"}


def locate_projection(game_id, kickoff, root=ROOT, activity=()):
    """The frozen one-model projection. It is rewritten on every pregame run, so the newest version before kickoff is the original."""
    rel = f"{PROJECTIONS}/{game_id}.json"
    commits = _commits(root, rel)
    for sha, at in commits:
        if at >= kickoff:
            continue
        d = json.loads(_git(root, "show", f"{sha}:{rel}"))
        if not d.get("made_at") or parse_ts(d["made_at"]) >= kickoff:
            continue
        return {"class": "ORIGINAL_MODEL_PROJECTION", "path": rel, "generated_at": d["made_at"], "git_blob": _git(root, "rev-parse", f"{sha}:{rel}").strip(),
                "champion": d.get("champion"), "player_projections": len(d.get("players") or []), **publication(root, sha, at, kickoff, activity)}
    return {"class": "ORIGINAL_MODEL_PROJECTION", "path": rel, "status": "NOT_FOUND",
            "reason": "no version was made and committed before kickoff" if commits else "no projection was ever committed"}


def _dated_file(cls, rel, made, kickoff, root, activity, **extra):
    commits = _commits(root, rel, first_only=True)
    if not commits:
        return {"class": cls, "path": rel, "generated_at": made, "status": "UNCOMMITTED", **extra}
    sha, at = commits[-1]
    pub = publication(root, sha, at, kickoff, activity)
    original = pub["published_before_kickoff"] and parse_ts(made) < kickoff
    return {"class": cls if original else "RETROSPECTIVE", "path": rel, "generated_at": made, **pub, **extra}


def locate_snapshots(game_id, kickoff, root=ROOT, activity=()):
    out = []
    for lock in sorted((Path(root) / "snapshots" / game_id).glob("*/LOCK.json")):
        d = json.loads(lock.read_text())
        score = lock.parent / "SCORE.json"
        out.append(_dated_file("ORIGINAL_LOCKED_SNAPSHOT", lock.relative_to(root).as_posix(), d["locked_utc"], kickoff, root,
                               activity, draws=(d.get("sim") or {}).get("n"), graded=score.exists(), scope="team"))
    return out


def locate_theses(game_id, kickoff, root=ROOT, activity=()):
    out = []
    for f in sorted((Path(root) / THESES).glob(f"*/{game_id}.*.json")):
        d = json.loads(f.read_text())
        out.append(_dated_file("ORIGINAL_BLUEPRINT_THESIS", f.relative_to(root).as_posix(), d["created_at"], kickoff, root, activity,
                               thesis=f.name, players=len(d.get("players") or []), edges=len(d.get("edges") or [])))
    return out


def grades_for(game_id, root=ROOT):
    """What has been graded, per original store. Counts come from the grade files, not from file existence."""
    root = Path(root)
    out = {"packet": None, "snapshot_scores": 0, "thesis_rows": 0, "projection": None}
    p = root / LEARNED / game_id / "lessons.json"
    if p.exists():
        d = json.loads(p.read_text())
        out["projection"] = {"made_at": d["projection_made_at"], "graded": d["graded"]["n"], "in_range": d["graded"]["in_range"], "basis": d["graded"]["basis"], "lessons": len(d["lessons"]),
                             "read_back": bool((d.get("memory") or {}).get("read_back"))}
    f = root / "grading" / "results" / f"{game_id}.summary.json"
    if f.exists():
        d = json.loads(f.read_text())
        c = d.get("counts") or {}
        out["packet"] = {"source": d.get("packet_source"), "rows": sum(x["rows"] for x in c.values()),
                         "actual_known": sum(x["actual_known"] for x in c.values()),
                         "player_projections": (c.get("player_projection") or {}).get("rows", 0),
                         "player_projections_graded": (c.get("player_projection") or {}).get("actual_known", 0)}
    out["snapshot_scores"] = len(list((root / "snapshots" / game_id).glob("*/SCORE.json")))
    led = root / "data" / "historical" / "blueprint_ledger" / "mechanism_grades.jsonl"
    if led.exists():
        out["thesis_rows"] = sum(1 for ln in led.open() if f'"game_id": "{game_id}"' in ln)
    return out


def locate(game_id, kickoff, root=ROOT, activity=()):
    kickoff = parse_ts(kickoff) if isinstance(kickoff, str) else kickoff
    found = [locate_packet(game_id, kickoff, root, activity), locate_projection(game_id, kickoff, root, activity), *locate_snapshots(game_id, kickoff, root, activity),
             *locate_theses(game_id, kickoff, root, activity)]
    originals = [f for f in found if f["class"].startswith("ORIGINAL") and f.get("published_before_kickoff")]
    return {"game_id": game_id, "kickoff_utc": kickoff.isoformat(), "originals": originals,
            "retrospective": [f for f in found if f["class"] == "RETROSPECTIVE"],
            "not_found": [f for f in found if f not in originals and f["class"] != "RETROSPECTIVE"]}


def final_games(season, root=ROOT):
    from ghost6.schedule import catalog
    return [g for g in sorted(catalog().values(), key=lambda g: g.kickoff_utc or "") if g.season == season and g.kickoff_utc and g.home_score is not None]


def build(season, activity_path=None, root=ROOT, previous=None, rebuild=False):
    require_full_history(root)
    activity = _load_activity(activity_path)
    old = (previous or {}).get("games", {})
    games = {}
    for g in final_games(season, root):
        # nothing can be published before a kickoff that has passed, so a finished game is searched once
        if g.game_id in old and not rebuild:
            rec = games[g.game_id] = old[g.game_id]
            # a game searched before projections were a recognised class is topped up, not searched again
            if (Path(root) / PROJECTIONS / f"{g.game_id}.json").exists() and "ORIGINAL_MODEL_PROJECTION" not in {o["class"] for k in ("originals", "not_found") for o in rec.get(k, [])}:
                p = locate_projection(g.game_id, parse_ts(g.kickoff_utc), root, activity)
                rec["originals" if p.get("published_before_kickoff") else "not_found"].append(p)
            continue
        rec = locate(g.game_id, g.kickoff_utc, root, activity)
        prior = {(o["path"], o["commit"]): o for o in old.get(g.game_id, {}).get("originals", [])}
        for o in rec["originals"]:       # never downgrade a push proof already recorded
            p = prior.get((o["path"], o["commit"]))
            if p and p["proof"] == "GITHUB_PUSH" and o["proof"] != "GITHUB_PUSH":
                o.update({k: p[k] for k in ("proof", "pushed_at", "github_activity_id")})
        games[g.game_id] = rec
    return {"schema": SCHEMA, "season": season, "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "games": games}


def load_inventory(season, store=None):
    p = Path(store or STORE) / f"{season}.json"
    return json.loads(p.read_text()) if p.exists() else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["build", "show"])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--game")
    ap.add_argument("--activity", help="JSON lines of GitHub push events {id,timestamp,after}")
    ap.add_argument("--rebuild", action="store_true", help="search every game again instead of only new ones")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        inv = load_inventory(int(a.game.split("_")[0])) or {"games": {}}
        print(json.dumps({**inv["games"].get(a.game, {"status": "NOT_IN_INVENTORY"}), "grades": grades_for(a.game)}, indent=1))
        return 0
    try:
        doc = build(a.season, a.activity, previous=load_inventory(a.season), rebuild=a.rebuild)
    except ShallowHistory as exc:
        print(str(exc), file=sys.stderr)
        return 3
    if a.write:
        STORE.mkdir(parents=True, exist_ok=True)
        (STORE / f"{a.season}.json").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    n = {k: sum(o["class"] == k for g in doc["games"].values() for o in g["originals"]) for k in
         ("ORIGINAL_PACKET", "ORIGINAL_LOCKED_SNAPSHOT", "ORIGINAL_BLUEPRINT_THESIS", "ORIGINAL_MODEL_PROJECTION")}
    print(json.dumps({"final_games": len(doc["games"]), "games_with_an_original": sum(bool(g["originals"]) for g in doc["games"].values()), **n}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
