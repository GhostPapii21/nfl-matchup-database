"""Mandatory pregame recall with receipts. No protected path may skip it silently.

Every protected entrypoint (sim_v7 run, Sunday slate engine, slip generator, orchestrators,
GraphQL preflight) calls ``guard`` / ``mandatory_recall`` before it produces anything. The
result is a receipt with one of three states:

* READY          every mandatory source was found, fresh and leak-free.
* RESEARCH_ONLY  something is missing or stale; output must be labeled research-only.
* BLOCKED        the run is unsafe (late forecast, unknown game, leakage, unreadable memory).

Mode: env ``GHOST6_RECALL_MODE``:
* ``research_only`` (default): BLOCKED games are dropped from the run; RESEARCH_ONLY games run
  with the receipt saying so.
* ``block``: any game that is not READY stops the whole run (exit message names the games).
* ``audit``: historical replays; nothing is dropped, receipts still record the state.
In every mode the receipt is written and a one-line status is printed; there is no silent path.

What is recalled for a game (strictly before ``as_of``):
1. native ledger lessons (Ghost6 lesson_version index) for both teams' engines (LEAGUE + team);
2. external research lessons scoped to either team (e.g. Saints defense) with mandatory flags;
3. positional memory snapshot, refused if built from a later week than the game;
4. learning freshness: the latest completed week must be graded in the native ledger;
5. caller-declared inputs (e.g. slip reads dir) must be newer than the previous week's finals.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from ghost6 import schedule
from ghost6.core import ROOT, BlockedError, content_hash, git_last_commit_time, iso, parse_ts, utcnow
from engines.lesson_ledger_union import is_disabled as lesson_is_disabled

PROTECTED_ENTRYPOINTS = {
    "sim_v7.cli.run": "engines/sim_v7/cli.py (protected 100k sim)",
    "sim_v7.cli.simulate_game": "engines/sim_v7/cli.py:simulate_game (shared protected callable)",
    "sim.sunday_slate_engine": "sim/sunday_slate_engine.py (blueprint slate + theses)",
    "rico_slips.generate": "rico_slips/generate.py (slip generator)",
    "tools.sunday_sim_orchestrator": "tools/sunday_sim_orchestrator.py",
    "graphql.recall_preflight": "ghost6 GraphQL recallPreflight (API trigger)",
    "ghost6.jobs.pregame_recall": "scheduled pregame_recall job",
    "analytics.week_intel.build": "analytics/week_intel/build.py (team/quarter/player/defense week intel)",
}
POSITIONAL_MEMORY = ROOT / "research" / "positional_memory_2026.json"
NATIVE_LEDGER = ROOT / "research" / "learning_memory" / "ledger.json"


def trigger_kind() -> str:
    explicit = os.environ.get("GHOST6_TRIGGER")
    if explicit:
        return explicit
    ev = os.environ.get("GITHUB_EVENT_NAME")
    if ev == "schedule":
        return "scheduled"
    if ev in ("workflow_dispatch", "push", "repository_dispatch"):
        return f"actions_{ev}"
    if os.environ.get("RENDER_SERVICE_ID"):
        return "scheduled_render"
    return "manual"


def _check(name, status, mandatory=True, **detail):
    return {"source": name, "status": status, "mandatory": mandatory, **detail}


def _native_lessons(store, game, as_of):
    from ghost6.lessons import ingest_native_ledger, lessons_as_of
    if NATIVE_LEDGER.exists():
        ingest_native_ledger(store)  # idempotent; picks up lessons written since the last run
    rows = lessons_as_of(store, as_of)
    keep = []
    for r in rows:
        les = r["body"]["lesson"]
        if les.get("subject_id") in ("LEAGUE", game.home, game.away):
            keep.append({"lesson_key": r["key"], "lesson_id": les["lesson_id"], "signal_id": les["signal_id"],
                         "engine": les["engine"], "status": les["status"], "weight": les.get("weight"),
                         "available_at": r["available_at"], "version": r["version"],
                         "activation": ("sign_flipped_disabled" if lesson_is_disabled(les)
                                        else "eligible_research" if les["status"] == "active" else "recall_only")})
    return keep


def _external(store, game, as_of):
    from ghost6.intake import external_lessons_for, ingest_reconciled_intakes
    ingest_reconciled_intakes(store)
    out = []
    for rec in external_lessons_for(store, game.teams, as_of):
        b = rec["body"]
        out.append({"lesson_key": rec["key"], "mechanism": b.get("mechanism"), "available_at": rec["available_at"],
                    "mandatory": bool(b.get("mandatory_recall")), "validation_status": b.get("validation_status"),
                    "activation_status": b.get("activation_status"), "numeric_weight": b.get("numeric_weight", 0),
                    "corrected_distinction": b.get("corrected_distinction"), "source_ref": b.get("source_ref"),
                    "supporting_evidence": b.get("supporting_evidence"), "caveats": b.get("caveats"),
                    "source_type": b.get("source_type"), "intake_id": b.get("intake_id"),
                    "teams": b.get("teams", []), "lesson_id": b.get("lesson_id"),
                    "evidence_class": b.get("evidence_class"), "confidence": b.get("confidence"),
                    "rid": rec["rid"]})
    return out



def _postgame_experiences(store, game, as_of):
    """Recall factual prior-game episodes as context, never as lessons or numeric adjustments.

    Both availability and record time must precede the forecast cutoff so a later backfill
    cannot masquerade as information Ghost6 had before kickoff.
    """
    out = []
    for team in game.teams:
        rows = store.query("postgame_experience", key=team, as_of=as_of, known_by=as_of)
        # A rerun of the postgame cycle appends a new version when the evidence changes; recall the
        # newest version per prior game (one episode per game), for the team's five most recent games.
        latest = {}
        for rec in rows:
            gid = rec["body"].get("game_id")
            if gid and gid != game.game_id:
                prev = latest.get(gid)
                if prev is None or (rec["recorded_at"], rec["available_at"]) >= (prev["recorded_at"], prev["available_at"]):
                    latest[gid] = rec
        for rec in sorted(latest.values(), key=lambda r: r["available_at"])[-5:]:
            body = rec["body"]
            out.append({
                "record_id": rec["rid"],
                "game_id": body.get("game_id"),
                "team": team,
                "available_at": rec["available_at"],
                "recorded_at": rec["recorded_at"],
                "evidence_hash": body.get("evidence_hash"),
                "learning_status": body.get("learning_status"),
                "final_source": body.get("final_source"),
                "evidence_gaps": body.get("evidence_gaps", []),
                "activation_status": "episodic_recall_only",
                "numerical_weight": 0,
            })
    return out

def _positional_doc(as_of):
    """The positional snapshot as it stood at ``as_of``: the newest committed version before the
    cutoff when the file is tracked in git (the working copy is rebuilt in place every week, so a
    replay must not judge it by today's file), else the working copy."""
    from ghost6 import pit
    try:
        rel = POSITIONAL_MEMORY.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel = None
    if rel and pit._history(rel):
        doc, prov = pit.pit_json(rel, as_of, time_fields=())
        return doc, prov
    if not POSITIONAL_MEMORY.exists():
        return None, {"reason": "file missing"}
    return json.loads(POSITIONAL_MEMORY.read_text()), {"path": str(POSITIONAL_MEMORY), "time_basis": "working copy (untracked)"}


def _positional(game, as_of):
    doc, prov = _positional_doc(as_of)
    if doc is None:
        return _check("positional_memory", "missing", detail=prov.get("reason"))
    wk = doc.get("as_of_week")
    if wk is None:
        return _check("positional_memory", "missing", detail="no as_of_week")
    if game.season == 2026 and wk > game.week:
        return _check("positional_memory", "leakage_refused", as_of_week=wk, game_week=game.week)
    status = "ok" if game.season != 2026 or wk >= game.week - 1 else "stale"
    defenses = doc.get("defenses") or {}
    return _check("positional_memory", status, as_of_week=wk, game_week=game.week, provenance=prov,
                  defenses_present=[t for t in game.teams if t in defenses], forecast_use=doc.get("forecast_use"))


def _learning_freshness(game, as_of):
    """The last fully-final week before this game must be graded in the native ledger."""
    if not NATIVE_LEDGER.exists():
        return _check("learning_freshness", "missing")
    prior = [g for g in schedule.season_games(game.season) if g.week < game.week and g.result_available_at
             and parse_ts(g.result_available_at) < parse_ts(as_of)]
    if not prior:
        return _check("learning_freshness", "ok", detail="first week of season")
    last_week = max(g.week for g in prior)
    doc = json.loads(NATIVE_LEDGER.read_text())
    graded_weeks = {int(r["game_id"].split("_")[1]) for r in doc.get("grades", [])
                    if str(r.get("game_id", "")).startswith(f"{game.season}_")}
    games_last = {g.game_id for g in prior if g.week == last_week}
    graded_games = {r["game_id"] for r in doc.get("grades", [])} & games_last
    status = "ok" if last_week in graded_weeks and len(graded_games) >= max(1, len(games_last) // 2) else "stale"
    return _check("learning_freshness", status, mandatory=False, last_completed_week=last_week,
                  graded_games_last_week=len(graded_games), games_last_week=len(games_last),
                  latest_graded_week=max(graded_weeks) if graded_weeks else None)


def _inputs(game, as_of, inputs):
    out = []
    prior = [g for g in schedule.season_games(game.season) if g.week == game.week - 1 and g.result_available_at]
    floor = max((parse_ts(g.result_available_at) for g in prior), default=None)
    for name, path in (inputs or {}).items():
        p = Path(path)
        if not p.exists():
            out.append(_check(f"input:{name}", "missing", path=str(path)))
            continue
        rel = str(p.resolve().relative_to(ROOT)) if p.resolve().is_relative_to(ROOT) else None
        committed = git_last_commit_time(rel) if rel else None
        newest = parse_ts(committed) if committed else None
        if newest is None:  # uncommitted local input: use file mtimes (best available, said so)
            import datetime as _dt
            files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
            newest = max((_dt.datetime.fromtimestamp(f.stat().st_mtime, _dt.timezone.utc) for f in files), default=None)
        stale = floor is not None and newest is not None and newest < floor
        leak = newest is not None and newest >= parse_ts(as_of) and committed is not None
        status = "leakage_refused" if leak else ("stale" if stale else "ok")
        out.append(_check(f"input:{name}", status, path=str(path), newest=iso(newest) if newest else None,
                          must_be_after=iso(floor) if floor else None, time_basis="git commit" if committed else "file mtime"))
    return out


def mandatory_recall(game_id: str, as_of=None, *, entrypoint: str, store=None, inputs=None, persist=True) -> dict:
    from ghost6.memory import MemoryStore
    if entrypoint not in PROTECTED_ENTRYPOINTS:
        raise BlockedError(f"unregistered entrypoint {entrypoint!r}: add it to PROTECTED_ENTRYPOINTS")
    as_of = iso(as_of or utcnow())
    checks, blockers = [], []
    g = schedule.game(game_id)
    receipt = {"schema": "ghost6-recall-receipt/1", "game_id": game_id, "as_of": as_of, "entrypoint": entrypoint,
               "trigger": trigger_kind(), "native_lessons": [], "external_lessons": [], "postgame_experiences": []}
    if g is None or not g.kickoff_utc:
        blockers.append("game not in the official schedule (no kickoff)")
    else:
        receipt.update(slot=g.slot, kickoff=g.kickoff_utc, teams=list(g.teams), is_playoff=g.is_playoff)
        if parse_ts(as_of) >= parse_ts(g.kickoff_utc):
            blockers.append(f"late: as_of {as_of} is not before kickoff {g.kickoff_utc}")
    if g is not None and not blockers:
        store = store or MemoryStore()
        try:
            receipt["native_lessons"] = _native_lessons(store, g, as_of)
            checks.append(_check("native_ledger", "ok" if receipt["native_lessons"] else "empty", count=len(receipt["native_lessons"])))
        except Exception as exc:  # noqa: BLE001 - unreadable memory is a blocker, reported, never skipped
            blockers.append(f"native ledger unreadable: {type(exc).__name__}: {exc}")
        try:
            receipt["external_lessons"] = _external(store, g, as_of)
            mand = [e for e in receipt["external_lessons"] if e["mandatory"]]
            checks.append(_check("external_lessons", "ok", mandatory=False, count=len(receipt["external_lessons"]),
                                 mandatory_included=[e["lesson_key"] for e in mand]))
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"external lessons unreadable: {type(exc).__name__}: {exc}")
        try:
            receipt["postgame_experiences"] = _postgame_experiences(store, g, as_of)
            checks.append(_check("postgame_experiences", "ok", mandatory=False,
                                 count=len(receipt["postgame_experiences"])))
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"postgame experiences unreadable: {type(exc).__name__}: {exc}")
        checks.append(_positional(g, as_of))
        checks.append(_learning_freshness(g, as_of))
        checks.extend(_inputs(g, as_of, inputs))
    for c in checks:
        if c["status"] == "leakage_refused":
            blockers.append(f"{c['source']}: evidence from after the cutoff")
    degraded = [c["source"] for c in checks if c["status"] in ("missing", "stale", "empty") and (c["mandatory"] or c["status"] == "stale")]
    for les in receipt["native_lessons"] + receipt["external_lessons"]:
        if parse_ts(les["available_at"]) >= parse_ts(as_of):
            blockers.append(f"lesson {les['lesson_key']} available after cutoff")
    state = "BLOCKED" if blockers else ("RESEARCH_ONLY" if degraded else "READY")
    receipt.update(checks=checks, blockers=blockers, degraded=degraded, state=state, silent_bypass=False,
                   projection_ready=False)
    receipt["receipt_id"] = content_hash({k: v for k, v in receipt.items() if k != "receipt_id"})
    if persist:
        from ghost6.memory import MemoryStore as _MS
        (store or _MS()).put("recall_receipt", f"{game_id}:{entrypoint}", receipt, available_at=as_of)
    return receipt


def default_mode() -> str:
    """Research runs are the default; pytest historical replays are explicitly audit-only."""
    explicit = os.environ.get("GHOST6_RECALL_MODE")
    if explicit:
        return explicit
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return "audit"
    return "research_only"


def guard(entrypoint: str, game_ids, as_of=None, *, inputs=None, out_dir=None, mode=None, store=None) -> list[dict]:
    """CLI helper: recall every game, print one status line each, write receipts, honour the mode."""
    mode = mode or default_mode()
    if store is None and os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("GHOST6_STATE_DIR"):
        # Engine test suites call CLIs that now run the guard; keep their receipts out of the real store.
        import tempfile
        from ghost6.memory import MemoryStore
        store = MemoryStore(tempfile.mkdtemp(prefix="ghost6-test-"))
    receipts = []
    for gid in game_ids:
        try:
            r = mandatory_recall(gid, as_of, entrypoint=entrypoint, inputs=inputs, store=store)
        except Exception as exc:  # noqa: BLE001 - the guard itself failing is reported as BLOCKED
            r = {"game_id": gid, "entrypoint": entrypoint, "state": "BLOCKED", "blockers": [f"recall failed: {exc!r}"],
                 "silent_bypass": False}
        receipts.append(r)
        ext = [e["lesson_key"] for e in r.get("external_lessons", []) if e.get("mandatory")]
        print(f"GHOST6_RECALL {gid} entry={entrypoint} state={r['state']} native={len(r.get('native_lessons', []))} "
              f"external={len(r.get('external_lessons', []))} mandatory={ext} degraded={r.get('degraded', [])} "
              f"blockers={r.get('blockers', [])}", file=sys.stderr, flush=True)
        if out_dir:
            d = Path(out_dir) / "ghost6_recall"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{gid}.json").write_text(json.dumps(r, indent=1, sort_keys=True, default=str) + "\n")
    if mode == "block":
        bad = [r for r in receipts if r["state"] != "READY"]
        if bad:
            raise SystemExit(f"GHOST6_RECALL blocked {len(bad)} game(s): {[r['game_id'] for r in bad]}")
    return receipts


def allowed(receipts, mode=None) -> list[str]:
    """Game ids a protected run may produce output for. BLOCKED games are dropped in every mode
    except the explicit ``audit`` mode used for historical replays (which still writes receipts)."""
    mode = mode or os.environ.get("GHOST6_RECALL_MODE", "research_only")
    return [r["game_id"] for r in receipts if r["state"] != "BLOCKED" or mode == "audit"]
