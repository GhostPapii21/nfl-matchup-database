"""Run the research learning cycle. Same command on GitHub Actions and Render.

Downloads the public nflverse weekly player file when --stats is omitted.
A changed file hash is accepted only when nflverse added rows: every forecast this
cycle already graded must still be in the new file with the same outcome. If any
graded row was revised or removed, the cycle stops with SOURCE_DRIFT_NO_PROMOTION
and learns nothing (Rico, Dec 15 2026: "learn new weeks, keep the guard").
Production calibration is hashed before and after and must be unchanged.
"""
from __future__ import annotations

import argparse
import copy
import fcntl
import json
import os
import sys
import urllib.request
from pathlib import Path

from engines.autonomous_learning import digest
from engines.learning_memory import (
    QB_SIGNALS,
    closed_loop,
    constraint_checklist,
    current_lessons,
    forecast_identity,
    graded_forecast,
    graded_index,
    duplicate_report,
    execution_target,
    file_sha256,
    load,
    now_iso,
    recall,
    recurring,
    save,
)
from engines.gamebook_intelligence import FILM_PATH, GAMEBOOK_ROOT, gamebook_source_digest, learn_gamebooks, load_source_revisions
from engines.film_archive import learning_access
from engines.film_analyze import analysis_summary
from engines.film_watch import watch_pending, watch_status
from engines.qb_learning import build_lessons, load_public_qb_rows, score_games, store_lessons
from engines.learning_quarantine import isolate, load_prompt, promote_eligible
from engines.lessons_learned import catalog as learned_catalog
from engines.miss_correction import correct_misses

PUBLIC_URL = "https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_2026.csv"
CALIBRATION = Path("engines/sim_v7/calibration_v7.json")
# Versioned evidence for book outcomes corrected after grading. Historical grades are never rewritten.
SOURCE_REVISIONS = Path("data/gamebooks/source_revisions/2026_gamebook_scope_v2.json")


FILM_MECHANISMS = Path(__file__).resolve().parents[1] / "research" / "film_mechanisms"


def film_governance(root=FILM_MECHANISMS):
    """Rico's film-learning governance (Dec 9 2026; refs NFL-98/99/100). The cycle fails if any of the
    10 required topics, any team, or the DAL vs LA comparison is missing. Shadow only: reads lessons, writes no weight."""
    import subprocess
    check = Path(root) / "tools" / "governance_check.py"
    if not check.exists():
        raise RuntimeError("FILM_GOVERNANCE_MISSING: research/film_mechanisms/tools/governance_check.py not found")
    done = subprocess.run([sys.executable, str(check)], capture_output=True, text=True)
    report = json.loads((Path(root) / "GOVERNANCE_CHECK.json").read_text())
    if done.returncode != 0:
        raise RuntimeError("FILM_GOVERNANCE_FAIL: " + json.dumps({"gaps": report.get("topic_gaps"), "errors": report.get("errors", [])[:5]}))
    return {"pass": True, "lessons": report["lessons"], "per_topic": report["per_topic"], "projection_ready": False}


def download(url, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, dest)
    return dest


def source_revision(doc, by_signal):
    """Compare a new nflverse file with what this ledger already graded from the old one.

    unchanged: graded forecasts whose outcome is the same in the new file.
    revised:   graded forecasts whose outcome changed (nflverse corrected a stat).
    removed:   graded forecasts (QB signals of this cycle) that the new file no longer produces.
    new:       forecasts never graded (games added since the pinned file).
    """
    seen, unchanged, new, revised = set(), 0, 0, []
    for signal_id, rows in by_signal.items():
        for row in rows:
            identity = forecast_identity(engine=row["engine"], subject_role="quarterback", subject_id=row["player_id"],
                                         situation=signal_id, forecast_at=row["forecast_at"], kickoff=row["kickoff"])
            seen.add(identity)
            found = graded_forecast(doc, identity)
            if found is None:
                new += 1
            elif found[0]["outcome"] == row["y"]:
                unchanged += 1
            else:
                revised.append({"game_id": row["game_id"], "subject_id": row["player_id"], "signal": signal_id,
                                "graded": found[0]["outcome"], "now": row["y"]})
    index = graded_index(doc)
    removed = [row["game_id"] for identity, row in index["by_identity"].items()
               if identity not in seen
               and index["recalls"].get(row.get("recall_id"), {}).get("situation") in by_signal]
    return {"unchanged": unchanged, "new": new, "revised": len(revised), "removed": len(removed),
            "examples": {"revised": revised[:5], "removed": removed[:5]}}


def _forecast(row, receipt):
    return {
        "game_id": row["game_id"],
        "market_id": f"{row['engine']}|{row['player_id']}|trailing_mean",
        "kickoff": row["kickoff"],
        "forecast_at": row["forecast_at"],
        "p": row["baseline_p"],
        "baseline_p": row["baseline_p"],
        "features": [row["features"]],
        "quotes": [],
        "lesson_recall": receipt,
        "subject_role": "quarterback",
        "subject_id": row["player_id"],
        "engine": row["engine"],
        "time_basis": row["time_basis"],
    }


def run(ledger_path, stats_path=None, url=PUBLIC_URL):
    """One cycle at a time per ledger: a second runner waits, then reloads what the first saved."""
    ledger_path = Path(ledger_path)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.with_suffix(ledger_path.suffix + ".cycle-lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _run_locked(ledger_path, stats_path, url)


def _run_locked(ledger_path, stats_path, url):
    original_grade_base = None
    if os.environ.get("WEEK14_ORIGINAL_GRADES") == "1":
        from research.week14_p2_native_grading.reconcile_ledger import verify_canonical_restore

        original_grade_base = verify_canonical_restore(
            ledger_path,
            os.environ.get("LEARNING_STATE_REPO", "GhostPapii21/nfl-matchup-database"),
            os.environ.get("LEARNING_STATE_BRANCH", "data/learning-state"),
        )
    doc = load(ledger_path)
    before = {key: len(doc.get(key, [])) for key in ("lessons", "grades", "diagnoses", "recalls")}
    calibration_before = file_sha256(CALIBRATION) if CALIBRATION.exists() else None
    if stats_path is None:
        stats_path = ledger_path.parent / "cache" / "stats_player_week_2026.csv"
        download(url, stats_path)
    stats_path = Path(stats_path)
    source_sha = file_sha256(stats_path)
    pinned = doc.get("source_sha256")
    games = load_public_qb_rows(stats_path)
    by_signal = {signal_id: score_games(games, signal_id)[0] for signal_id in QB_SIGNALS}
    if pinned and pinned != source_sha:
        revision = source_revision(doc, by_signal)
        if revision["revised"] or revision["removed"]:
            receipt = {
                "status": "SOURCE_DRIFT_NO_PROMOTION",
                "executor": execution_target(),
                "source_sha256": source_sha,
                "pinned_sha256": pinned,
                "revision": revision,
                "projection_ready": False,
                "ran_at": now_iso(),
            }
            print(json.dumps(receipt, sort_keys=True))
            return receipt
        doc.setdefault("source_history", []).append({
            "from_sha256": pinned, "to_sha256": source_sha, "accepted_at": now_iso(),
            "rule": "append_only_new_rows", **{k: revision[k] for k in ("unchanged", "new")},
        })
    lessons, _scored = build_lessons(games, source_sha, per_player=True)
    store_lessons(doc, lessons)
    doc["source_sha256"] = source_sha
    doc["source_url"] = PUBLIC_URL
    silent = 0
    graded_n = 0
    already_graded = 0
    for signal_id, rows in by_signal.items():
        for row in rows:
            receipt = recall(
                doc,
                engine=row["engine"],
                subject_role="quarterback",
                subject_id=row["player_id"],
                situation=signal_id,
                forecast_at=row["forecast_at"],
                kickoff=row["kickoff"],
                features=row["features"],
                reuse_graded=True,
            )
            if receipt["silent_bypass"] is not False:
                silent += 1
            forecast = _forecast(row, receipt)
            result = {"observed_at": _after(row["kickoff"]), "outcome": row["y"], "forecast_hash": ""}
            out = closed_loop(doc, forecast, result)
            graded_n += 1
            already_graded += int(bool(out.get("already_graded")))
    if GAMEBOOK_ROOT.exists():
        # Same guard as the nflverse file: books re-parsed or backfilled after grading can change the
        # outcome of a forecast already graded. Learn on a copy; if any graded outcome would change,
        # keep the ledger as it was for game books and say so (QB learning above still counts).
        trial = copy.deepcopy(doc)
        revisions = load_source_revisions(SOURCE_REVISIONS)
        try:
            gamebooks = learn_gamebooks(trial, GAMEBOOK_ROOT, FILM_PATH, source_sha=gamebook_source_digest(GAMEBOOK_ROOT),
                                        revisions=revisions, grading_only=True)
        except ValueError as exc:
            if "immutable grade mutation" not in str(exc):
                raise
            gamebooks = {
                "status": "GAMEBOOK_SOURCE_REVISED_NO_PROMOTION",
                "reason": "a game book changed after its forecasts were graded; game-book learning skipped",
                "projection_ready": False,
                "film": {"same_game_highlights_used_as_forecast_input": False, "broken_tackle_counts_of_3_or_4": 0},
            }
        else:
            if revisions:
                gamebooks["source_revision"] = {
                    "registry": str(SOURCE_REVISIONS),
                    "registry_sha256": file_sha256(SOURCE_REVISIONS),
                    "verified_revisions": len(revisions),
                    "historical_grades_mutated": False,
                }
                history = trial.setdefault("source_revisions", [])
                record = {"registry_sha256": gamebooks["source_revision"]["registry_sha256"],
                          "revision_ids": sorted({e["revision_id"] for e in revisions.values()}),
                          "verified_revisions": len(revisions), "historical_grades_mutated": False}
                if not any(r.get("registry_sha256") == record["registry_sha256"] for r in history):
                    history.append(dict(record, accepted_at=now_iso()))
            doc.clear()
            doc.update(trial)
    else:
        gamebooks = {
            "status": "GAMEBOOKS_ABSENT",
            "projection_ready": False,
            "film": {"same_game_highlights_used_as_forecast_input": False, "broken_tackle_counts_of_3_or_4": 0},
        }
    try:
        film_gov = film_governance()
    except RuntimeError as exc:
        film_gov = {
            "pass": False,
            "quarantined": True,
            "reason": str(exc),
            "projection_ready": False,
        }
    calibration_after = file_sha256(CALIBRATION) if CALIBRATION.exists() else None
    leakage = 0
    by_recall_id = {item["recall_id"]: item for item in doc["recalls"]}
    for row in doc["grades"]:
        receipt = by_recall_id[row["recall_id"]]
        for lesson in receipt["lessons"]:
            if lesson["disposition"] == "applied" and lesson["evidence_as_of"] > receipt["forecast_at"]:
                leakage += 1
    meta = {
        "used_future_weeks": False,
        "calibration_unchanged": calibration_before == calibration_after,
        "projection_ready": False,
        "leakage_violations": leakage,
        "silent_bypass_count": silent,
        "unrecalled_forecasts": 0 if graded_n else 1,
    }
    prompt = load_prompt()
    transferred = promote_eligible(doc)
    reversions = correct_misses(doc)
    checks = constraint_checklist(doc, meta)
    if not checks["passed"]:
        raise RuntimeError("constraint checklist failed: " + json.dumps(checks, sort_keys=True))
    quarantine = isolate(doc)
    active = sorted({row["signal_id"] for row in current_lessons(doc) if row["status"] == "active"})
    quarantined = sorted(row["signal_id"] + ":" + row["subject_id"] for row in current_lessons(doc) if row["status"] == "quarantined")
    learned = learned_catalog(doc)
    receipt = {
        "status": "RESEARCH_ONLY",
        "executor": execution_target(),
        "source_sha256": source_sha,
        "source_url": PUBLIC_URL,
        "qb_rows": len(games),
        "graded": graded_n,
        "active_signals": active,
        "quarantined": quarantined,
        "transferred": [row["signal_id"] for row in transferred],
        "called_the_other_way": [row["signal_id"] for row in reversions],
        "quarantine": {
            "in_domain": quarantine["in_domain"],
            "transfer_ready": quarantine["transfer_ready"],
            "quarantined": quarantine["quarantined"],
        },
        "learning_prompt": prompt,
        "learned": {
            "learned_count": learned["learned_count"],
            "ready_for_sunday": learned["ready_for_sunday"],
            "still_to_learn": learned["still_to_learn_count"],
            "new_lessons_blocked": False,
        },
        "recurring": recurring(doc),
        "checklist": checks,
        "time_basis": "week_index_proxy_not_official_kickoff",
        "market_prices": "not_in_public_player_file_baseline_is_trailing_mean",
        "roles_in_memory": sorted({row["subject_role"] for row in current_lessons(doc)}),
        "gamebooks": gamebooks,
        "film_archive": learning_access(),
        "film_watch": _film_watch(),
        "film_analysis": analysis_summary(),
        "film_learning_governance": film_gov,
        "film_used_as_pregame_feature": False,
        "projection_ready": False,
        "ran_at": now_iso(),
        "ledger_hash": digest({"lessons": sorted(row["lesson_id"] for row in doc["lessons"]), "grades": len(doc["grades"])}),
        "persistence": {
            "identity": "learning-identity/1",
            "already_graded": already_graded,
            "added": {key: len(doc.get(key, [])) - n for key, n in before.items()},
            "totals": {key: len(doc.get(key, [])) for key in before},
            "logical_duplicates": duplicate_report(doc),
        },
        # Gaps stay explicit. This cycle never records a market lock: the public
        # player file has no book prices or alternate ladders.
        "data_gaps": {
            "book_prices": "absent_from_public_player_file",
            "alternate_ladders": "absent_from_public_player_file",
            "market_lock_recorded": False,
        },
    }
    if original_grade_base is not None:
        from research.week14_p2_native_grading.reconcile_ledger import append_original_forecast_grades

        receipt["original_forecast_grades"] = {
            **append_original_forecast_grades(doc),
            "restored_state_commit": original_grade_base,
        }
    save(ledger_path, doc)
    print(json.dumps(receipt, sort_keys=True))
    return receipt


def _film_watch():
    # FILM_WATCH=1 makes this cycle watch the next unwatched highlights.
    # The default limit is 1 so a scheduled run cannot download the whole archive.
    if os.environ.get("FILM_WATCH") != "1":
        return watch_status()
    limit = int(os.environ.get("FILM_WATCH_LIMIT", "1"))
    return watch_pending(limit)


def _after(kickoff):
    # Four hours after the week-index proxy. Not an official final whistle.
    from datetime import datetime, timedelta
    from engines.autonomous_learning import stamp
    return (stamp(kickoff) + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--stats")
    parser.add_argument("--url", default=PUBLIC_URL)
    args = parser.parse_args(argv)
    try:
        run(args.ledger, args.stats, args.url)
    except (RuntimeError, ValueError) as exc:       # integrity checks raise ValueError; both mean "do not save this"
        print(f"LEARNING_CYCLE_FAILED {type(exc).__name__}: {exc}", file=sys.stderr)
        return 6
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
