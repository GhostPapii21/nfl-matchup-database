"""Machine-readable health report + markdown dashboard for Ghost6 operations.

    python -m ghost6 health --out research/ghost6_state/health

Every number links to the artifact it was computed from (``evidence`` fields). Credentials are
reported as configured / not configured only; values are never read into the report.
"""
from __future__ import annotations

import json
import os
import platform
import time
from pathlib import Path

from ghost6 import GRAPHQL_SCHEMA_VERSION, SCHEMA_VERSION, VERSION, schedule
from ghost6.core import ROOT, content_hash, execution_target, git_head, git_last_commit_time, iso, parse_ts, utcnow, writer_id

CREDENTIALS = ("ODDS_API_KEY", "YOUTUBE_API_KEY", "GEMINI_API_KEY", "LEARNING_STATE_TOKEN", "XAI_API_KEY")
FRESHNESS = {  # artifact -> max age in hours during the season before it is called stale
    "research/learning_memory/ledger.json": 7 * 24,
    "research/positional_memory_2026.json": 7 * 24,
    "data/historical/pbp_log/coverage.json": 3 * 24,
    "dashboard/data": 3 * 24,
    "data/odds_history": 7 * 24,
}


def _credential_state():
    out = {}
    for k in CREDENTIALS:
        v = os.environ.get(k)
        out[k] = "not_configured" if not v else ("placeholder" if len(v) < 8 else "configured")
    return out


def _stale(now):
    rows = []
    for path, hours in FRESHNESS.items():
        last = git_last_commit_time(path)
        age = None if not last else round((now - parse_ts(last)).total_seconds() / 3600, 1)
        rows.append({"artifact": path, "last_committed_at": last, "age_hours": age, "max_age_hours": hours,
                     "stale": last is None or age > hours})
    return rows


def _week_status(now, store):
    from ghost6 import services
    games = [g for g in schedule.catalog().values() if g.season == now.year or g.season == now.year - 1]
    current = [g for g in games if g.kickoff_utc and abs((parse_ts(g.kickoff_utc) - now).days) <= 8]
    out = {"awaiting_research": [], "awaiting_grading": [], "awaiting_film": [], "awaiting_recall": [], "complete": []}
    for g in sorted(current, key=lambda x: x.kickoff_utc):
        if parse_ts(g.kickoff_utc) > now:
            if not services.frozen_forecasts(g.game_id, iso(now)):
                out["awaiting_research"].append(g.game_id)
            if not [r for r in store.query("recall_receipt") if r["body"].get("game_id") == g.game_id]:
                out["awaiting_recall"].append(g.game_id)
            continue
        st = services.learning_status(g.game_id, store)
        if st["isFinal"] and not st["forecastsGraded"]:
            out["awaiting_grading"].append(g.game_id)
        if st["isFinal"] and not st["filmAnalyzed"]:
            out["awaiting_film"].append(g.game_id)
        if st["isFinal"] and st["forecastsGraded"] and st["filmAnalyzed"]:
            out["complete"].append(g.game_id)
    return out


def _learning_counts():
    p = ROOT / "research/learning_memory/ledger.json"
    if not p.exists():
        return None
    doc = json.loads(p.read_text())
    applied = sum(1 for rc in doc.get("recalls", []) for r in rc.get("lessons", []) if r["disposition"] == "applied")
    weeks = sorted({int(g["game_id"].split("_")[1]) for g in doc.get("grades", []) if g.get("game_id", "").startswith("2026_")})
    return {"lessons_persisted": len(doc.get("lessons", [])), "recall_receipts": len(doc.get("recalls", [])),
            "lesson_applications": applied, "grades": len(doc.get("grades", [])), "weeks_graded_2026": weeks,
            "evidence": "research/learning_memory/ledger.json"}


def _graphql_probe(store):
    from ghost6.gql.api import execute_one
    probes = {
        "schemaVersion": "{ schemaVersion }",
        "game": '{ game(gameId: "2026_15_NO_TB") { gameId kickoffUtc slot } }',
        "relevantLessons": '{ relevantLessons(gameId: "2026_15_NO_TB", asOf: "2026-12-20T12:00:00Z", first: 3) { totalCount } }',
        "learningStatus": '{ learningStatus(gameId: "2026_14_NO_CAR") { gameId outstandingBlockers } }',
    }
    out = {}
    for name, q in probes.items():
        t0 = time.perf_counter()
        res = execute_one({"query": q}, {"principal": "health", "roles": {"reader"}, "store": store, "cache": {}})
        out[name] = {"ok": not res.get("errors"), "ms": round((time.perf_counter() - t0) * 1000, 1),
                     "error": (res.get("errors") or [{}])[0].get("message")}
    return out


def operational_status(store=None) -> dict:
    from ghost6.continuity import status as continuity_status
    from ghost6.jobs import JobQueue
    from ghost6.memory import MemoryStore
    store = store or MemoryStore()
    now = utcnow()
    v = store.verify()
    jobs = [s for s in JobQueue(store).all_states() if s]
    sdl = (Path(__file__).parent / "gql" / "schema.graphql").read_text()
    return {
        "generatedAt": iso(now),
        "deployment": {"ghost6": VERSION, "memorySchema": SCHEMA_VERSION, "graphqlSchema": GRAPHQL_SCHEMA_VERSION,
                       "graphqlSdlHash": content_hash(sdl), "gitHead": git_head(), "executionTarget": execution_target(),
                       "writer": writer_id(), "python": platform.python_version()},
        "memory": {"ok": v["ok"], "records": store.counts(), "journalDigest": v["journal_digest"],
                   "problems": len(v["line_problems"]), "tornSidecars": v["torn_sidecars"],
                   "evidence": str(store.root.relative_to(ROOT)) if store.root.is_relative_to(ROOT) else str(store.root)},
        "jobs": [{"key": s["key"], "kind": s.get("kind"), "gameId": s.get("game_id"), "status": s["status"],
                  "attempts": s["attempts"], "lastError": (s["errors"] or [None])[-1]} for s in jobs],
        "readiness": {"credentials": _credential_state(), "learning": _learning_counts()},
        "providers": {"stale_data": _stale(now)},
        "continuity": continuity_status(store),
    }


def health_report(store=None, *, probe_graphql=True) -> dict:
    from ghost6.lessons import verification_report
    from ghost6.memory import MemoryStore
    from ghost6.registry import manifest
    store = store or MemoryStore()
    now = utcnow()
    op = operational_status(store)
    ver = verification_report()
    man = manifest()
    rep = {
        "schema": "ghost6-health/1",
        **op,
        "games": _week_status(now, store),
        "lessonVerification": {"lessons": ver["counts"]["lessons"], "fullyVerified": ver["lessons_fully_verified"],
                               "missingFieldCounts": ver["missing_field_counts"], "duplicates": ver["duplicates"],
                               "evidence": ver["ledger"], "ledgerSha256": ver["ledger_sha256"]},
        "orphanedIntelligence": [r["artifactId"] for r in man if r["orphaned"]],
        "branchOnlyIntelligence": [r["artifactId"] for r in man if r["exists"] is False],
        "graphql": _graphql_probe(store) if probe_graphql else None,
    }
    blockers = []
    if op["continuity"]["verdict"] != "VERIFIED":
        blockers.append("GitHub<->Render continuity unverified: " + "; ".join(op["continuity"]["detail"]))
    for k, s in op["readiness"]["credentials"].items():
        if s != "configured":
            blockers.append(f"{k} {s} in this environment")
    if not op["memory"]["ok"]:
        blockers.append("memory integrity check failed")
    if rep["games"]["awaiting_grading"]:
        blockers.append(f"{len(rep['games']['awaiting_grading'])} final games not graded in the native ledger")
    rep["productionReady"] = False
    rep["blockers"] = blockers
    return rep


def to_markdown(rep: dict) -> str:
    g = rep["games"]
    lines = [f"# Ghost6 health ({rep['generatedAt']})", "",
             f"Deployment: ghost6 {rep['deployment']['ghost6']}, {rep['deployment']['graphqlSchema']}, "
             f"git {str(rep['deployment']['gitHead'])[:10]}, target {rep['deployment']['executionTarget']}.", "",
             "## Games", "",
             f"- Awaiting research (no frozen forecast yet): {len(g['awaiting_research'])} {g['awaiting_research']}",
             f"- Awaiting recall receipt: {len(g['awaiting_recall'])}",
             f"- Awaiting grading (final, not in native ledger): {len(g['awaiting_grading'])} {g['awaiting_grading']}",
             f"- Awaiting film: {len(g['awaiting_film'])}",
             f"- Learning complete: {len(g['complete'])}", "",
             "## Learning memory", ""]
    lc = rep["readiness"].get("learning") or {}
    lines += [f"- Lessons persisted {lc.get('lessons_persisted')}, recall receipts {lc.get('recall_receipts')}, "
              f"applications {lc.get('lesson_applications')}, weeks graded {lc.get('weeks_graded_2026')} "
              f"(evidence `{lc.get('evidence')}`)",
              f"- Lessons fully verified on all 14 fields: {rep['lessonVerification']['fullyVerified']} of "
              f"{rep['lessonVerification']['lessons']}; missing: {rep['lessonVerification']['missingFieldCounts']}",
              f"- Ghost6 memory ok={rep['memory']['ok']} records={rep['memory']['records']}", "",
              "## Continuity", "", f"- Verdict: **{rep['continuity']['verdict']}**; " + "; ".join(rep['continuity']['detail']),
              f"- State branch `{rep['continuity']['state_branch']}` exists: {rep['continuity']['state_branch_exists']}", "",
              "## Jobs", ""]
    by = {}
    for j in rep["jobs"]:
        by[j["status"]] = by.get(j["status"], 0) + 1
    lines += [f"- {by or 'no jobs recorded'}", "", "## Stale data", ""]
    for s in rep["providers"]["stale_data"]:
        lines.append(f"- `{s['artifact']}` last commit {s['last_committed_at']} ({s['age_hours']} h){' STALE' if s['stale'] else ''}")
    lines += ["", "## GraphQL probes", ""]
    for k, v in (rep.get("graphql") or {}).items():
        lines.append(f"- {k}: {'ok' if v['ok'] else 'FAIL ' + str(v['error'])} ({v['ms']} ms)")
    lines += ["", "## Orphaned intelligence", "", f"- {rep['orphanedIntelligence']}",
              f"- Only on unmerged branches: {rep['branchOnlyIntelligence']}", "",
              "## Production readiness: NOT READY", ""] + [f"- {b}" for b in rep["blockers"]]
    return "\n".join(lines) + "\n"
