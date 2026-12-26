"""Thirteen separate completion gates for one finished game's learning, and the backlog over every finished game.

    python -m postgame_review.learning_gates show --game 2026_15_NE_KC
    python -m postgame_review.learning_gates backlog [--gate FILM_ANALYZED] [--status BLOCKED] [--write]

"Statistics were ingested" used to be reported as "learning complete", even with zero graded forecasts. Each gate now has
its own status, evidence and next action, and no gate is inferred from another:

  COMPLETE        the evidence exists and was checked
  PARTIAL         some of it exists; the reason says what is missing
  PENDING         expected later (or not looked at yet); the pipeline will retry
  BLOCKED         cannot proceed without something named in `needs`
  FAILED          it ran and went wrong
  NOT_APPLICABLE  there is nothing to do for this game (for example, no forecast was ever published)

`learning_complete` is true only when every gate is COMPLETE or NOT_APPLICABLE.
Lesson gates read the durable learning ledger. A stored lesson is not an applied lesson, and an applied lesson is not an
effective one: gates 8 to 13 are measured from recall and grade records of LATER games.
"""
from __future__ import annotations

import argparse
import glob
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = ("FINAL_GAME_DETECTED", "OFFICIAL_RESULTS_INGESTED", "GAMEBOOK_INGESTED", "ORIGINAL_FORECASTS_LOCATED",
         "ORIGINAL_FORECASTS_GRADED", "STATISTICAL_MECHANISMS_GENERATED", "FILM_ANALYZED", "LESSONS_GENERATED",
         "LESSONS_VALIDATED", "LESSONS_PERSISTED", "LESSONS_RECALLED", "LESSONS_NUMERICALLY_APPLIED", "EFFECTIVENESS_MEASURED")
STATUSES = ("COMPLETE", "PARTIAL", "PENDING", "BLOCKED", "FAILED", "NOT_APPLICABLE")
DONE = ("COMPLETE", "NOT_APPLICABLE")
SCHEMA = "learning-gates/1"


def gate(status, reason, **evidence):
    assert status in STATUSES
    return {"status": status, "reason": reason, **evidence}


# ---------------------------------------------------------------- ledger index (one pass for all games)
def ledger_index(doc):
    """What each lesson later did. Only forecasts made after a lesson's own evidence date can recall it."""
    lessons = {x["lesson_id"]: x for x in doc.get("lessons", [])}
    by_game = defaultdict(set)
    for lid, x in lessons.items():
        for gid in x.get("source_game_ids") or []:
            by_game[gid].add(lid)
    recalled, applied = defaultdict(set), defaultdict(set)
    scored = defaultdict(lambda: [0, 0.0])
    recalls = {r["recall_id"]: r for r in doc.get("recalls", [])}
    for g in doc.get("grades", []):
        for row in (recalls.get(g.get("recall_id")) or {}).get("lessons") or []:
            recalled[row["lesson_id"]].add(g["game_id"])
        moved = abs(float(g.get("shift") or 0)) > 0
        for lid in g.get("lesson_ids_applied") or []:
            if moved:
                applied[lid].add(g["game_id"])
                scored[lid][0] += 1
                scored[lid][1] += float(g.get("brier_delta") or 0)
    return {"lessons": lessons, "by_game": by_game, "recalled": recalled, "applied": applied, "scored": scored,
            "available": bool(doc)}


def load_ledger(root=None):
    p = Path(root or ROOT) / "research" / "learning_memory" / "ledger.json"
    return json.loads(p.read_text()) if p.exists() else {}


_INDEX = {}


def cached_index(root=None):
    """The ledger index, rebuilt only when the ledger file changes (receipts are written many times per run)."""
    p = Path(root or ROOT) / "research" / "learning_memory" / "ledger.json"
    key = (str(p), p.stat().st_mtime_ns if p.exists() else 0)
    if key not in _INDEX:
        _INDEX.clear()
        _INDEX[key] = ledger_index(load_ledger(root))
    return _INDEX[key]


def forecasts_settled(report):
    """Every located original has been graded, or it is proven that none was ever published."""
    g = report["gates"]["ORIGINAL_FORECASTS_GRADED"]
    return g["status"] in DONE or bool(g.get("settled"))


def _kick(games, gid):
    g = games.get(gid)
    return (g.kickoff_utc if g else None) or ""


def evaluate(game_id, state, index, inventory=None, games=None, continuity="FAIL", root=None):
    """All thirteen gates for one game. `state` is its entry in game_states.json (or {})."""
    from . import original_forecasts as OF
    root = Path(root or ROOT)
    season, week, *_ = game_id.split("_")
    wk = f"wk{int(week):02d}"
    out = {}
    out["FINAL_GAME_DETECTED"] = (gate("COMPLETE", "final status recorded", source=state.get("final_source")) if state.get("final_source")
                                  else gate("PENDING", "no final status recorded for this game"))
    pbp = root / "data/historical/pbp_log" / season / wk
    have_pbp = bool(glob.glob(str(pbp / f"{game_id}.*.parquet"))) or (pbp / f"{wk}.nflverse.parquet").exists()
    out["OFFICIAL_RESULTS_INGESTED"] = gate("COMPLETE", "play-by-play stored") if have_pbp else gate("PENDING", "no play-by-play stored yet")
    book = (root / "data/gamebooks" / season / wk / game_id).exists()
    out["GAMEBOOK_INGESTED"] = (gate("COMPLETE", "official game book stored") if book else
                                gate("PENDING", (state.get("gamebook") or {}).get("status") or "official game book not stored yet"))

    # 4-5: originals
    rec = ((inventory or {}).get("games") or {}).get(game_id)
    graded = OF.grades_for(game_id, root)
    if rec is None:
        out["ORIGINAL_FORECASTS_LOCATED"] = gate("PENDING", "not in the original-forecast inventory yet; it is rebuilt by nfl-season-data",
                                                 next_action="python -m postgame_review.original_forecasts build --write")
        out["ORIGINAL_FORECASTS_GRADED"] = (gate("PARTIAL", "a pregame packet was graded, but the inventory has not confirmed its publication", graded=graded)
                                            if graded["packet"] else gate("PENDING", "originals not located yet"))
    else:
        orig = rec["originals"]
        kinds = {k: [o for o in orig if o["class"] == k] for k in ("ORIGINAL_PACKET", "ORIGINAL_LOCKED_SNAPSHOT", "ORIGINAL_BLUEPRINT_THESIS", "ORIGINAL_MODEL_PROJECTION")}
        counts = {k: len(v) for k, v in kinds.items()}
        if not orig:
            why = "no forecast for this game was committed before kickoff; nothing can be graded as an original"
            out["ORIGINAL_FORECASTS_LOCATED"] = gate("NOT_APPLICABLE", why, retrospective=len(rec["retrospective"]))
            out["ORIGINAL_FORECASTS_GRADED"] = gate("NOT_APPLICABLE", why)
        else:
            players = any(o.get("player_baselines") or o.get("player_projections") for o in orig)
            out["ORIGINAL_FORECASTS_LOCATED"] = gate("COMPLETE" if players else "PARTIAL",
                                                     "published before kickoff" if players else "only team-level originals exist; no player projection was published",
                                                     counts=counts, proofs=sorted({o["proof"] for o in orig}), retrospective=len(rec["retrospective"]))
            gaps, minor = [], []
            pk = graded["packet"]
            if kinds["ORIGINAL_PACKET"] and not pk:
                gaps.append("packet not graded")
            if pk and pk["rows"] and pk["actual_known"] < pk["rows"]:
                minor.append(f"{pk['rows'] - pk['actual_known']} of {pk['rows']} packet rows have no actual (did not play or no name match)")
            n_lock = counts["ORIGINAL_LOCKED_SNAPSHOT"]
            n_scored = sum((root / o["path"]).with_name("SCORE.json").exists() for o in kinds["ORIGINAL_LOCKED_SNAPSHOT"])
            if n_scored < n_lock:
                gaps.append(f"{n_lock - n_scored} of {n_lock} locked snapshots not scored")
            if counts["ORIGINAL_BLUEPRINT_THESIS"] and not graded["thesis_rows"]:
                gaps.append("blueprint thesis not graded")
            if kinds["ORIGINAL_MODEL_PROJECTION"] and not (graded["projection"] or {}).get("graded"):
                gaps.append("model projection not graded")
            any_graded = bool((graded["projection"] or {}).get("graded") or (pk and pk["actual_known"]) or n_scored or graded["thesis_rows"])
            out["ORIGINAL_FORECASTS_GRADED"] = gate("COMPLETE" if any_graded and not gaps + minor else "PARTIAL" if any_graded else "PENDING",
                                                    "; ".join(gaps + minor) or "every located original is graded", graded=graded,
                                                    settled=any_graded and not gaps)

    bd = root / "research/game_reviews" / f"{season}_{wk}" / f"{game_id}.breakdown.md"
    out["STATISTICAL_MECHANISMS_GENERATED"] = gate("COMPLETE", "breakdown written") if bd.exists() else gate("PENDING", "no postgame breakdown yet")
    film = state.get("film") or {}
    external = (film.get("external") or {}).get("status")
    if film.get("status") == "WATCHED_VERIFIED":
        out["FILM_ANALYZED"] = gate("COMPLETE", "film watched and its comprehension check passed")
    elif external == "EXTERNAL_ANALYST_VERIFIED":
        out["FILM_ANALYZED"] = gate("PARTIAL", "an outside analyst's notes match the official log; the system did not watch the film itself")
    elif film.get("status") == "PENDING_NO_CREDENTIAL":
        out["FILM_ANALYZED"] = gate("BLOCKED", "the film provider has no credential", needs=film.get("missing"),
                                    where="GitHub repository Actions secrets (nfl-final-watch)")
    else:
        out["FILM_ANALYZED"] = gate("PENDING", film.get("status") or "not started")

    # 8-13: lessons whose own evidence includes this game
    ids = sorted(index["by_game"].get(game_id, ()))
    if not index["available"]:
        for name in GATES[7:]:
            out[name] = gate("PENDING", "the durable learning ledger is not restored here")
    elif not ids and (graded["projection"] or {}).get("lessons"):
        n, wait = graded["projection"]["lessons"], "waits for a later game to use a lesson from this one"
        out["LESSONS_GENERATED"] = gate("COMPLETE", f"{n} lessons from grading the model projection", lessons=n, scope="one_model")
        out["LESSONS_VALIDATED"] = gate("PENDING", "one game cannot prove a lesson; each names the result that would kill it", tested=0, active=0, quarantined=n)
        out["LESSONS_PERSISTED"] = (gate("COMPLETE", "written to Ghost6 memory and read back, and the restore check passed") if graded["projection"]["read_back"] and continuity == "PASS" else
                                    gate("PARTIAL", "in Ghost6 memory, but the durable-store restore check is not PASS") if graded["projection"]["read_back"] else gate("PENDING", "not read back from Ghost6 memory yet"))
        out["LESSONS_RECALLED"] = gate("PENDING", wait)
        out["LESSONS_NUMERICALLY_APPLIED"] = gate("NOT_APPLICABLE", "no lesson from this game passed validation, so none may be applied")
        out["EFFECTIVENESS_MEASURED"] = gate("NOT_APPLICABLE", "nothing was applied, so there is nothing to measure")
    elif not ids:
        out["LESSONS_GENERATED"] = gate("PENDING", "no lesson in the ledger uses this game as evidence yet")
        for name in GATES[8:]:
            out[name] = gate("PENDING", "no lesson from this game yet")
    else:
        L = index["lessons"]
        active = [i for i in ids if L[i]["status"] == "active"]
        tested = [i for i in ids if (L[i].get("holdout_n") or 0) > 0]
        out["LESSONS_GENERATED"] = gate("COMPLETE", f"{len(ids)} lesson versions use this game as evidence", lessons=len(ids))
        out["LESSONS_VALIDATED"] = gate("COMPLETE" if len(tested) == len(ids) else "PARTIAL" if tested else "PENDING",
                                        "each lesson was tested on held-out games; only the ones that passed are active",
                                        tested=len(tested), active=len(active), quarantined=len(ids) - len(active))
        out["LESSONS_PERSISTED"] = (gate("COMPLETE", "in the durable ledger and the restore check passed") if continuity == "PASS" else
                                    gate("PARTIAL", "in the ledger, but the durable-store restore check is not PASS"))
        k0 = _kick(games or {}, game_id)
        later = lambda table: sorted({i for i in ids if any(_kick(games or {}, g) > k0 for g in table.get(i, ()))})  # noqa: E731
        rec_ids, app_ids = later(index["recalled"]), later(index["applied"])
        wait = "waits for a later game to use a lesson from this one"
        out["LESSONS_RECALLED"] = gate("COMPLETE", "recalled for later games", lessons=len(rec_ids)) if rec_ids else gate("PENDING", wait)
        out["LESSONS_NUMERICALLY_APPLIED"] = (gate("COMPLETE", "moved a later research forecast by a non-zero amount", lessons=len(app_ids),
                                                   scope="learning-ledger test forecasts, capped at 0.03") if app_ids else
                                              gate("NOT_APPLICABLE", "no lesson from this game passed validation, so none may be applied") if not active
                                              else gate("PENDING", wait))
        n = sum(index["scored"][i][0] for i in app_ids)
        delta = sum(index["scored"][i][1] for i in app_ids) / n if n else None
        out["EFFECTIVENESS_MEASURED"] = (gate("COMPLETE", "measured on later forecasts; whether lessons beat the base rate is judged in research/learning_effectiveness",
                                              forecasts=n, ledger_brier_change_vs_flat_half=round(delta, 6)) if n else
                                         gate(out["LESSONS_NUMERICALLY_APPLIED"]["status"], "nothing was applied, so there is nothing to measure"))
    order = {name: out[name] for name in GATES}
    return {"schema": SCHEMA, "game_id": game_id, "gates": order,
            "learning_complete": all(g["status"] in DONE for g in order.values()),
            "open_gates": [k for k, g in order.items() if g["status"] not in DONE], "projection_ready": False}


def backlog(season=2026, root=None):
    from ghost6.schedule import catalog
    from tools import verify_durable_store as VDS
    from . import original_forecasts as OF
    root = Path(root or ROOT)
    states = root / "research/learning_state/game_states.json"
    st = json.loads(states.read_text())["games"] if states.exists() else {}
    games = catalog()
    index, inv = ledger_index(load_ledger(root)), OF.load_inventory(season)
    cont = VDS.last_gate().get("continuity_gate", "FAIL")
    done = [g for g in sorted(games.values(), key=lambda g: g.kickoff_utc or "") if g.season == season and g.home_score is not None]
    out = {}
    for g in done:
        s = dict(st.get(g.game_id) or {})
        s.setdefault("final_source", "nflverse_schedule_result")
        out[g.game_id] = evaluate(g.game_id, s, index, inv, games, cont, root)
    summary = {name: {s: sum(r["gates"][name]["status"] == s for r in out.values()) for s in STATUSES} for name in GATES}
    summary = {k: {s: n for s, n in v.items() if n} for k, v in summary.items()}
    return {"schema": "learning-backlog/1", "season": season, "finished_games": len(out),
            "games_learning_complete": sum(r["learning_complete"] for r in out.values()), "summary": summary, "games": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["show", "backlog"])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--game")
    ap.add_argument("--gate", choices=GATES)
    ap.add_argument("--status", choices=STATUSES)
    ap.add_argument("--write", action="store_true", help="write research/learning_state/learning_backlog.json")
    a = ap.parse_args(argv)
    doc = backlog(a.season)
    if a.write:
        p = ROOT / "research/learning_state/learning_backlog.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, indent=1) + "\n")
    if a.cmd == "show":
        print(json.dumps(doc["games"].get(a.game, {"game_id": a.game, "status": "NOT_FINISHED_OR_UNKNOWN"}), indent=1))
        return 0
    if a.gate or a.status:
        for gid, r in doc["games"].items():
            for name, g in r["gates"].items():
                if (not a.gate or name == a.gate) and (not a.status or g["status"] == a.status):
                    print(f"{gid:22} {name:34} {g['status']:15} {g['reason']}")
        return 0
    print(json.dumps({k: doc[k] for k in ("finished_games", "games_learning_complete", "summary")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
