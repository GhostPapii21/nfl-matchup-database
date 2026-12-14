"""Service layer: one Python interface over Ghost6 intelligence, used by GraphQL resolvers and
directly by internal consumers (sim, slip generator, Grok's challengers). Network GraphQL is
not required for in-process callers.

Every historical read takes ``as_of`` and returns only evidence available strictly before it.
Missing evidence is ``None`` plus an entry in ``unavailable`` with the reason; nothing is
filled from a later file. Every section carries provenance and a content hash.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

from ghost6 import schedule
from ghost6.core import ROOT, Ghost6Error, LeakageError, content_hash, iso, parse_ts, utcnow
from ghost6.pit import pit_json

NATIVE_LEDGER = ROOT / "research" / "learning_memory" / "ledger.json"


class NotFound(Ghost6Error):
    code = "NOT_FOUND"


def _game(gid):
    g = schedule.game(gid)
    if g is None:
        raise NotFound(f"unknown game {gid}")
    return g


def _store(store=None):
    from ghost6.memory import MemoryStore
    return store or MemoryStore()


class Sections:
    """Collects typed sections with provenance; records why a section is unavailable."""

    def __init__(self, as_of):
        self.as_of = iso(as_of)
        self.unavailable = []
        self.sources = []
        self.newest = None

    def add(self, name, value, prov=None, reason=None):
        if value is None:
            self.unavailable.append({"field": name, "reason": reason or (prov or {}).get("reason") or "no evidence"})
            return None
        if prov:
            self.sources.append({"field": name, **{k: v for k, v in prov.items() if k != "internal_stamps"}})
            t = prov.get("committed_at") or prov.get("available_at")
            if t and (self.newest is None or parse_ts(t) > parse_ts(self.newest)):
                self.newest = iso(t)
        return value

    def freshness(self, max_age_hours=36):
        stale = self.newest is None or (parse_ts(self.as_of) - parse_ts(self.newest)).total_seconds() > max_age_hours * 3600
        return {"asOf": self.as_of, "newestEvidenceAt": self.newest, "servedAt": iso(utcnow()), "stale": stale,
                "staleReason": None if not stale else ("no dated evidence" if self.newest is None
                                                       else f"newest evidence older than {max_age_hours}h before asOf")}


def board_at(gid, as_of):
    return pit_json(f"dashboard/data/{gid}.json", as_of)


def _assert_pit(obj, as_of, path="$"):
    """Final leakage guard: any availableAt / available_at value in a payload must precede as_of."""
    cut = parse_ts(as_of)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("availableAt", "available_at") and v:
                if parse_ts(v) >= cut:
                    raise LeakageError(f"{path}.{k}={v} is not before asOf {iso(cut)}")
            else:
                _assert_pit(v, as_of, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _assert_pit(v, as_of, f"{path}[{i}]")


def game_intelligence(gid, as_of, store=None) -> dict:
    g = _game(gid)
    as_of = iso(as_of)
    S = Sections(as_of)
    board, prov = board_at(gid, as_of)
    S.add("board", board, prov)
    ctx = (board or {}).get("context") or {}
    sides = (board or {}).get("sides") or {}
    teams = (board or {}).get("teams") or {}

    def team_side(t):
        opp = g.home if t == g.away else g.away
        side = sides.get(f"{t}_vs_{opp}")
        return side if isinstance(side, dict) else None

    def per_team(fn, name):
        out = []
        for t in g.teams:
            c = team_side(t)
            v = fn(t, c) if c is not None else None
            if v is not None and any(x is not None for x in v.values()):
                out.append({"team": t, **v})
        return S.add(name, out or None, prov if out else None,
                     reason=None if out else (prov.get("reason") if board is None else f"board has no {name}"))

    qbs = per_team(lambda t, c: {"starter": c.get("qb"), "quarterbacks": c.get("quarterbacks"),
                                 "backupContext": (c.get("opportunity") or {}).get("backup_qb")} if c.get("qb") or c.get("quarterbacks") else None,
                   "quarterbackProfiles")
    off = []
    dfn = []
    for t in g.teams:
        opp = g.home if t == g.away else g.away
        side = sides.get(f"{t}_vs_{opp}")
        if isinstance(side, dict):
            off.append({"team": t, "produced": side.get("offense_produced"), "rank": side.get("offense_rank"),
                        "passZones": (side.get("pass_zones") or {}).get("offense") if isinstance(side.get("pass_zones"), dict) else None,
                        "rushingLanes": side.get("run_game_by_direction"), "byGame": side.get("offense_by_game")})
            dfn.append({"team": opp, "allowed": side.get("defense_allowed"), "rank": side.get("defense_rank"),
                        "rushingLanesAllowed": side.get("run_defense_by_direction"),
                        "topLinesAllowed": side.get("top_lines_allowed"),
                        "passZonesAllowed": (side.get("pass_zones") or {}).get("defense") if isinstance(side.get("pass_zones"), dict) else None,
                        "coverage": side.get("coverage_profile"), "defenders": side.get("defenders"),
                        "restDays": (ctx.get(opp) or {}).get("rest_days") if isinstance(ctx.get(opp), dict) else None})
    S.add("offensiveIdentity", off or None, prov if off else None, reason=None if off else "board has no sides")
    S.add("defensiveIdentity", dfn or None, prov if dfn else None, reason=None if dfn else "board has no sides")
    compat = [{"offense": s.get("offense"), "defense": s.get("defense"), "edges": s.get("edges")}
              for s in sides.values() if isinstance(s, dict) and s.get("edges")]
    S.add("matchupCompatibility", compat or None, prov if compat else None)
    injuries = per_team(lambda t, c: {"offense": c.get("offense_injuries"), "defense": c.get("defense_injuries"),
                                      "returning": c.get("returning"), "defenseReturning": c.get("defense_returning"),
                                      "unitsHurt": c.get("offense_units_hurt"), "officialInactives": c.get("official_inactives")},
                        "injuryContext")
    roles = per_team(lambda t, c: {"receivers": (c.get("roles") or {}).get("receivers")} if c.get("roles") else None,
                     "receiverRoleHierarchy")
    personnel = [{"team": t, "rosterMoves": v.get("roster_moves"), "depthChart": v.get("depth_chart")}
                 for t, v in teams.items() if isinstance(v, dict)]
    S.add("personnelChanges", personnel or None, prov if personnel else None)
    weather = (board or {}).get("weather")
    if weather and weather.get("retrieved_utc") and parse_ts(weather["retrieved_utc"]) >= parse_ts(as_of):
        weather = None
    S.add("weather", weather, prov if weather else None, reason=None if weather else "no weather retrieved before asOf")
    for missing in ("contractIncentives", "coachingTendencies", "playerSituationalTrust"):
        S.add(missing, None, reason="no structured source on main (see orphaned-intelligence manifest)")
    rl = relevant_lessons(gid, as_of, store=store)
    out = {
        "game": g.to_dict(),
        "asOf": as_of,
        "quarterbackProfiles": qbs,
        "offensiveIdentity": off or None,
        "defensiveIdentity": dfn or None,
        "matchupCompatibility": compat or None,
        "injuryContext": injuries,
        "receiverRoleHierarchy": roles,
        "personnelChanges": personnel or None,
        "weather": weather,
        "applicableLessons": rl["native"],
        "externalLessons": rl["external"],
    }
    comp_fields = ["board", "quarterbackProfiles", "offensiveIdentity", "defensiveIdentity", "injuryContext",
                   "weather", "receiverRoleHierarchy", "personnelChanges", "matchupCompatibility"]
    missing = {u["field"] for u in S.unavailable}
    present = [f for f in comp_fields if f not in missing]
    out["evidenceCompleteness"] = {"present": present, "missing": [f for f in comp_fields if f in missing],
                                   "score": round(len(present) / len(comp_fields), 3),
                                   "lessonsRecalled": len(rl["native"]) + len(rl["external"])}
    out["unavailable"] = S.unavailable
    out["provenance"] = S.sources
    out["freshness"] = S.freshness()
    out["contentHash"] = content_hash({k: v for k, v in out.items() if k not in ("freshness",)})
    _assert_pit(out, as_of)
    return out


def relevant_lessons(gid, as_of, store=None) -> dict:
    from ghost6.intake import external_lessons_for
    from ghost6.lessons import NATIVE_LEDGER as NL, ingest_native_ledger, lessons_as_of, recall_index, verify_lesson
    g = _game(gid)
    st = _store(store)
    if NL.exists():
        ingest_native_ledger(st)
    ridx = {}
    if NL.exists():
        ridx = recall_index(json.loads(NL.read_text()))
    native = []
    for r in lessons_as_of(st, as_of):
        les = r["body"]["lesson"]
        if les.get("subject_id") not in ("LEAGUE", g.home, g.away):
            continue
        v = verify_lesson(les, ridx)
        native.append({"lessonId": r["key"], "nativeLessonId": les["lesson_id"], "mechanism": les.get("claim"),
                       "signalId": les.get("signal_id"), "engine": les.get("engine"),
                       "supportingEvidence": {"supportN": les.get("support_n"), "holdoutN": les.get("holdout_n"),
                                              "holdoutImproved": les.get("holdout_improved"),
                                              "sourceGames": len(les.get("source_game_ids") or [])},
                       "counterexamples": {"count": les.get("oppose_n"), "identified": None},
                       "applicability": {"subject": les.get("subject_id"), "role": les.get("subject_role"),
                                         "situation": les.get("situation")},
                       "confidence": les.get("weight"), "validationStatus": les.get("status"),
                       "activationStatus": "eligible_research" if les.get("status") == "active" else "recall_only",
                       "version": r["version"], "versions": r["versions"], "availableAt": r["available_at"],
                       "verification": {"passed": v["passed"], "of": v["of"], "missing": v["missing"], "notes": v["notes"]},
                       "provenance": {"source": "native_learning_ledger", "rid": r["rid"]}})
    external = []
    for rec in external_lessons_for(st, g.teams, as_of):
        b = rec["body"]
        external.append({"lessonId": rec["key"], "mechanism": b.get("mechanism"),
                         "supportingEvidence": b.get("supporting_evidence"), "counterexamples": b.get("counterexamples"),
                         "applicability": b.get("applicability") or {"teams": b.get("teams")},
                         "confidence": None, "confidenceLabel": b.get("confidence"),
                         "validationStatus": b.get("validation_status"),
                         "activationStatus": b.get("activation_status"), "mandatory": bool(b.get("mandatory_recall")),
                         "correctedDistinction": b.get("corrected_distinction"), "numericWeight": b.get("numeric_weight", 0),
                         "availableAt": rec["available_at"],
                         "provenance": {"source": "external_research_intake", "sourceRef": b.get("source_ref"), "rid": rec["rid"]}})
    out = {"native": native, "external": external}
    _assert_pit(out, as_of)
    return out


def frozen_forecasts(gid, as_of) -> list[dict]:
    g = _game(gid)
    cut = min(parse_ts(as_of), parse_ts(g.kickoff_utc)) if g.kickoff_utc else parse_ts(as_of)
    out = []
    pattern = str(ROOT / f"data/historical/blueprint_ledger/theses/{g.season}_wk{g.week:02d}/{gid}.*.json")
    for f in sorted(glob.glob(pattern)):
        doc = json.loads(Path(f).read_text())
        created = doc.get("created_at")
        if not created or parse_ts(created) >= cut:
            continue
        out.append({"forecastId": content_hash({"file": Path(f).name, "created": created})[:24], "engine": "blueprint_thesis",
                    "createdAt": iso(created), "availableAt": iso(created), "maxDataTs": doc.get("max_data_ts"),
                    "kickoff": g.kickoff_utc, "teams": doc.get("teams"), "edges": doc.get("edges"), "players": doc.get("players"),
                    "provenance": {"path": str(Path(f).relative_to(ROOT)), "contentHash": content_hash(doc)}})
    return out


def forecast_grades(gid, as_of) -> list[dict]:
    g = _game(gid)
    if not g.result_available_at or parse_ts(as_of) <= parse_ts(g.result_available_at):
        return []  # the result did not exist yet
    if not NATIVE_LEDGER.exists():
        return []
    doc = json.loads(NATIVE_LEDGER.read_text())
    return [{"forecastHash": r["forecast_hash"], "engine": r["engine"], "subjectId": r["subject_id"], "p": r.get("p"),
             "baselineP": r.get("baseline_p"), "outcome": r.get("outcome"), "brierDelta": r.get("brier_delta"),
             "logLossDelta": r.get("logloss_delta"), "recallId": r.get("recall_id"),
             "availableAt": g.result_available_at} for r in doc.get("grades", []) if r.get("game_id") == gid]


def learning_status(gid, store=None) -> dict:
    g = _game(gid)
    s, w = g.season, g.week
    pbp = ROOT / f"data/historical/pbp_log/{s}/wk{w:02d}/{gid}.nflverse.parquet"
    book = ROOT / f"data/gamebooks/{s}/wk{w:02d}/{gid}"
    graded_native = 0
    lessons_from_game = 0
    if NATIVE_LEDGER.exists():
        doc = json.loads(NATIVE_LEDGER.read_text())
        graded_native = sum(1 for r in doc.get("grades", []) if r.get("game_id") == gid)
        lessons_from_game = sum(1 for les in doc.get("lessons", []) if gid in (les.get("source_game_ids") or []))
    gb_results = ROOT / f"grading/results/{gid}.jsonl"
    film_verified = sorted((ROOT / "research" / "film_intake").glob(f"{s}_wk{w:02d}/{gid}.verified.json"))
    film = json.loads(film_verified[0].read_text()) if film_verified else None
    st = _store(store)
    receipts = st.query("recall_receipt", key=None)
    pre = [r for r in receipts if r["body"].get("game_id") == gid and g.kickoff_utc
           and parse_ts(r["available_at"]) < parse_ts(g.kickoff_utc)]
    final = g.home_score is not None
    status = {
        "gameId": gid, "isFinal": final,
        "playByPlayReconciled": pbp.exists() and book.exists(),
        "playByPlayAvailable": pbp.exists(), "gamebookParsed": book.exists(),
        "forecastsGraded": graded_native > 0, "nativeGrades": graded_native,
        "gamebookGraderResults": gb_results.exists(),
        "filmAnalyzed": bool(film and film.get("visual_input_processed_by_ghost6") is True),
        "externalFilmAnalysisAvailable": bool(film and film.get("status") == "EXTERNAL_ANALYST_VERIFIED"),
        "filmSource": (film or {}).get("film_source"),
        "comprehensionVerified": bool(film and film.get("status") == "EXTERNAL_ANALYST_VERIFIED" and (film.get("exam") or {}).get("passed") is True),
        "lessonsPersisted": lessons_from_game > 0, "lessonsCitingGame": lessons_from_game,
        "recallVerified": bool(pre), "pregameRecallReceipts": len(pre),
    }
    blockers = []
    if final:
        if not status["playByPlayAvailable"]:
            blockers.append("nflverse play-by-play not logged for this game")
        if not status["gamebookParsed"]:
            blockers.append("official gamebook not parsed")
        if not status["forecastsGraded"]:
            blockers.append("native learning ledger has no grades for this game (learning cycle not run for its week)")
        if not status["filmAnalyzed"]:
            blockers.append("no film: YOUTUBE_API_KEY/GEMINI_API_KEY not configured and no verified external notes")
    if not status["recallVerified"]:
        blockers.append("no Ghost6 pregame recall receipt recorded before kickoff")
    status["outstandingBlockers"] = blockers
    return status


def market_prices(gid, as_of) -> dict | None:
    board, prov = board_at(gid, as_of)
    if board is None:
        return None
    books = board.get("books") or {}
    ret = books.get("retrieved_utc") or books.get("book_retrieved_utc")
    try:
        if ret and parse_ts(ret) >= parse_ts(as_of):
            return None
    except (ValueError, TypeError):
        pass
    return {"gameId": gid, "retrievedAt": ret, "status": books.get("status"), "source": books.get("source"),
            "markets": books.get("markets"), "consensus": board.get("market"), "provenance": prov}


def simulation_runs(gid, as_of) -> list[dict]:
    """Saved sim outputs for a game whose own generation stamp is before as_of."""
    out = []
    for f in sorted(glob.glob(str(ROOT / "runs" / "**" / f"{gid}*.json"), recursive=True))[:200]:
        try:
            doc = json.loads(Path(f).read_text())
        except (OSError, json.JSONDecodeError):
            continue
        meta = doc.get("meta") if isinstance(doc, dict) else None
        stamp = (meta or {}).get("generated_utc") or (meta or {}).get("created_at") or (doc.get("created_at") if isinstance(doc, dict) else None)
        try:
            if not stamp or parse_ts(stamp) >= parse_ts(as_of):
                continue
        except ValueError:
            continue
        out.append({"path": str(Path(f).relative_to(ROOT)), "createdAt": iso(stamp), "availableAt": iso(stamp),
                    "engine": (meta or {}).get("engine") or (meta or {}).get("version"),
                    "trials": (meta or {}).get("n") or (meta or {}).get("trials"),
                    "records": len(doc.get("records") or []) if isinstance(doc, dict) else None,
                    "contentHash": content_hash(meta or {})})
    return out


def model_calibration() -> list[dict]:
    out = []
    for p in ("sim/calibration_dev.json", "sim/backtest_heldout_wk10_13.json", "sim/blend_weights.json"):
        f = ROOT / p
        if f.exists():
            out.append({"path": p, "contentHash": content_hash(json.loads(f.read_text())), "document": json.loads(f.read_text())})
    return out
