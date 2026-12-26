"""Start the postgame learning cycle the moment a game is officially final.

The existing play-by-play workflow ran on fixed Sunday/Monday/Thursday times, so Saturday,
holiday, international, flexed and playoff games waited for the next slot, and a crashed step
was silently skipped (continue-on-error). This adds:

- Trigger: ESPN's scoreboard status (STATUS_FINAL + completed) for the current week, checked
  every 20 minutes; nflverse's schedule result is the recovery cross-check on every run.
  `due` is stdlib-only and exits fast, so the workflow installs nothing when nothing is due.
- A per-game state machine in research/learning_state/game_states.json (shared with Render
  through the data/learning-state branch, tools/persist_learning_state.sh):
    GAME_SCHEDULED -> GAME_FINAL_DETECTED -> OFFICIAL_RESULTS_INGESTED -> PROJECTIONS_GRADED
    -> BREAKDOWN_WRITTEN -> MEMORY_UPDATED -> RECEIPT_WRITTEN -> STATS_LEARNING_COMPLETE
    A game whose results are in but whose published pregame forecasts are not graded stops at
    RESULTS_COMPLETE_FORECASTS_UNGRADED instead; the thirteen gates in postgame_review/learning_gates.py say why.
  Film is its own sub-state (FILM_PENDING_* / WATCHED_*): stats learning never waits for film,
  and LEARNING_CYCLE_COMPLETE needs verified film too.
- Each step is idempotent, retried with exponential backoff (10 min x 2^n, capped at 12 h) and
  moved to the dead-letter list after MAX_ATTEMPTS. A lease (owner + expiry) plus a file lock stops
  two workers (GitHub Actions and Render) from grading the same game at once.
- A learning receipt per game (research/learning_state/receipts/<game>.json) whose booleans are set
  only from artifacts that exist on disk.

    python -m postgame_review.final_watch due          # prints due=true|false (for the workflow)
    python -m postgame_review.final_watch run          # advance every due game
    python -m postgame_review.final_watch status       # table of every game's state
    python -m postgame_review.final_watch replay --game 2026_14_NO_CAR   # re-run one game from a final event
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import glob
import json
import os
import socket
import subprocess
import sys
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / "research" / "learning_state"
STATE = STATE_DIR / "game_states.json"
RECEIPTS = STATE_DIR / "receipts"
SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype={st}&week={week}&dates={season}"
ESPN_ABBR = {"WSH": "WAS", "LAR": "LA"}
STEPS = ("OFFICIAL_RESULTS_INGESTED", "PROJECTIONS_GRADED", "BREAKDOWN_WRITTEN", "MEMORY_UPDATED", "RECEIPT_WRITTEN")
UNGRADED = "RESULTS_COMPLETE_FORECASTS_UNGRADED"
STATS_DONE = ("STATS_LEARNING_COMPLETE", UNGRADED)   # results learned; film (and any missing grade) still open
MAX_ATTEMPTS = 8
LEASE_MINUTES = 45


def now():
    return datetime.now(timezone.utc)


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def owner():
    env = "github" if os.environ.get("GITHUB_ACTIONS") else ("render" if os.environ.get("RENDER") else "local")
    return f"{env}:{os.environ.get('GITHUB_RUN_ID') or os.environ.get('RENDER_INSTANCE_ID') or socket.gethostname()}:{os.getpid()}"


@contextmanager
def locked_state(path=STATE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        doc = json.loads(path.read_text()) if path.exists() else {"schema": "game_states_v1", "games": {}, "dead_letter": [], "runs": []}
        yield doc
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, path)


def schedule(season):
    """nflverse schedule rows for the season (stdlib csv, newest pull)."""
    files = sorted(glob.glob(str(ROOT / "data/historical/nflverse" / f"games_{season}_pulled_*.csv")))
    if not files:
        return []
    with open(files[-1], newline="") as fh:
        return [r for r in csv.DictReader(fh) if r.get("season") == str(season)]


def current_week(rows, today=None):
    today = (today or now()).date().isoformat()
    past = [int(r["week"]) for r in rows if r.get("gameday", "9999") <= today]
    return max(past) if past else 1


def espn_finals(season, week, game_type="REG", fetch=None):
    """{game_id: {...}} for games ESPN reports as final. fetch(url) -> dict is injectable for tests."""
    st = 3 if game_type != "REG" else 2
    url = SCOREBOARD.format(st=st, week=week, season=season)
    fetch = fetch or (lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "nfl-final-watch/1"}), timeout=30).read()))
    data = fetch(url)
    out = {}
    for e in data.get("events", []):
        stt = e.get("status", {}).get("type", {})
        comp = (e.get("competitions") or [{}])[0]
        teams = {c.get("homeAway"): ESPN_ABBR.get(c["team"]["abbreviation"], c["team"]["abbreviation"]) for c in comp.get("competitors", [])}
        if not {"home", "away"} <= teams.keys():
            continue
        gid = f"{season}_{int(week):02d}_{teams['away']}_{teams['home']}"
        out[gid] = {"espn_id": e.get("id"), "status": stt.get("name"), "completed": bool(stt.get("completed")),
                    "kickoff": e.get("date"), "detail": stt.get("detail")}
    return out


def _game(doc, gid, **kw):
    g = doc["games"].setdefault(gid, {"state": "GAME_SCHEDULED", "steps": {}, "film": {"status": "NOT_STARTED"}, "history": []})
    g.update(kw)
    return g


def _transition(g, state, note=""):
    if g["state"] != state:
        g["history"].append({"at": iso(now()), "from": g["state"], "to": state, "note": note})
        g["state"] = state


def detect(doc, season, week, finals, sched_rows):
    """Mark newly final games. ESPN is primary; nflverse result is the recovery cross-check."""
    new = []
    for gid, f in finals.items():
        g = _game(doc, gid, espn_id=f["espn_id"], kickoff=f["kickoff"])
        g["espn_status"] = f["status"]
        if f["completed"] and f["status"] == "STATUS_FINAL" and g["state"] in ("GAME_SCHEDULED", "GAME_IN_PROGRESS"):
            g["final_detected_at"] = iso(now())
            g["final_source"] = "espn_scoreboard"
            _transition(g, "GAME_FINAL_DETECTED", f"ESPN {f['detail']}")
            new.append(gid)
        elif f["status"] == "STATUS_IN_PROGRESS" and g["state"] == "GAME_SCHEDULED":
            _transition(g, "GAME_IN_PROGRESS")
    for r in sched_rows:
        if int(r["week"]) > week or not r.get("result"):
            continue
        g = _game(doc, r["game_id"])
        if g["state"] in ("GAME_SCHEDULED", "GAME_IN_PROGRESS"):
            g["final_detected_at"] = iso(now())
            g["final_source"] = "nflverse_schedule_result (recovery)"
            _transition(g, "GAME_FINAL_DETECTED", "recovered from nflverse result")
            new.append(r["game_id"])
    return new


def due_games(doc, at=None):
    at = at or now()
    out = []
    for gid, g in doc["games"].items():
        if g["state"] in ("GAME_SCHEDULED", "GAME_IN_PROGRESS", *STATS_DONE, "LEARNING_CYCLE_COMPLETE", "DEAD_LETTER"):
            film_due = g["state"] in STATS_DONE and not g["film"].get("complete") and (
                g["film"].get("next_retry_at", "") <= iso(at) or _new_intake(gid, g))
            if film_due:
                out.append(gid)
            continue
        if g.get("next_retry_at", "") > iso(at):
            continue
        lease = g.get("lease")
        if lease and lease["expires"] > iso(at) and lease["owner"].split(":")[0] != owner().split(":")[0]:
            continue
        out.append(gid)
    return sorted(out)


def _intake_hash(gid):
    import hashlib
    from engines import film_intake as FI
    h = hashlib.sha256()
    for f in FI.files_for(gid):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:16]


def _new_intake(gid, g):
    """An analyst note added or changed since the last film check makes the game due again right away."""
    from engines import film_intake as FI
    return bool(FI.files_for(gid)) and (g["film"].get("external") or {}).get("intake_hash") != _intake_hash(gid)


def backoff(attempts):
    return timedelta(minutes=min(10 * 2 ** max(attempts - 1, 0), 720))


def _run(cmd):
    p = subprocess.run([sys.executable, "-m", *cmd], cwd=ROOT, capture_output=True, text=True, timeout=1800)
    tail = (p.stdout + p.stderr).strip().splitlines()[-20:]
    return p.returncode == 0, tail


def _exists(rel):
    return (ROOT / rel).exists()


def _projection_grade_manifest(gid, season, week):
    path = ROOT / "research" / "game_reviews" / f"{season}_wk{week:02d}" / f"{gid}.grade.json"
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text())
        if doc.get("game_id") != gid or doc.get("status") not in {"GRADED", "PARTIALLY_GRADED", "NO_FORECAST_ROWS"}:
            return None
        forecast_count = doc.get("forecast_records")
        graded_count = doc.get("graded_records")
        if not isinstance(forecast_count, int) or not isinstance(graded_count, int):
            return None
        if forecast_count < 0 or graded_count < 0 or graded_count > forecast_count:
            return None
        return doc
    except (OSError, ValueError, TypeError):
        return None


def _learning_gates(gid, g, continuity):
    from ghost6.schedule import catalog
    from postgame_review import learning_gates as LG
    from postgame_review import original_forecasts as OF
    return LG.evaluate(gid, g, LG.cached_index(ROOT), OF.load_inventory(int(gid.split("_")[0]), ROOT / OF.STORE.relative_to(OF.ROOT)),
                       catalog(), continuity, ROOT)


def _persist_ghost6_experience(gid, g, receipt_doc):
    """Append a factual postgame episode into Ghost6 memory; never promote it to a lesson."""
    from ghost6.core import content_hash, file_sha256
    from ghost6.memory import MemoryStore

    detected = g.get("final_detected_at")
    if not detected:
        raise ValueError("final detection timestamp missing; refusing undated memory")
    parts = gid.split("_")
    season, week = parts[0], int(parts[1])
    teams = [parts[2], parts[3]] if len(parts) >= 4 else []
    wk = f"{season}_wk{week:02d}"
    artifact_candidates = [
        *glob.glob(str(ROOT / "data/historical/pbp_log" / season / f"wk{week:02d}" / f"{gid}.*.parquet")),
        str(ROOT / "data/historical/pbp_log" / season / f"wk{week:02d}" / f"wk{week:02d}.nflverse.parquet"),
        str(ROOT / "research/game_reviews" / wk / f"{gid}.md"),
        str(ROOT / "research/game_reviews" / wk / f"{gid}.breakdown.md"),
    ]
    book_dir = ROOT / "data/gamebooks" / season / f"wk{week:02d}" / gid
    if book_dir.exists():
        artifact_candidates.extend(str(p) for p in book_dir.rglob("*") if p.is_file())
    artifact_hashes = {}
    for candidate in sorted(set(artifact_candidates)):
        path = Path(candidate)
        if path.is_file():
            artifact_hashes[path.relative_to(ROOT).as_posix()] = file_sha256(path)
    stable_receipt = {k: v for k, v in receipt_doc.items()
                      if k not in {"written_at", "ghost6_memory", "durable_store_detail"}}
    evidence_hash = content_hash({"receipt": stable_receipt, "artifact_hashes": artifact_hashes})
    body = {
        "game_id": gid,
        "teams": teams,
        "final_source": g.get("final_source"),
        "final_detected_at": detected,
        "learning_status": receipt_doc.get("learning_status") or receipt_doc.get("statistical_learning_status"),
        "official_final_verified": receipt_doc.get("official_final_verified"),
        "play_by_play_ingested": receipt_doc.get("play_by_play_ingested"),
        "gamebook_ingested": receipt_doc.get("gamebook_ingested"),
        "projections_graded": receipt_doc.get("projections_graded"),
        "breakdown_written": receipt_doc.get("breakdown_written"),
        "film_status": receipt_doc.get("film_status"),
        "evidence_gaps": receipt_doc.get("outstanding_evidence_gaps", []),
        "evidence_hash": evidence_hash,
        "artifact_hashes": artifact_hashes,
        "activation_status": "episodic_recall_only",
        "numerical_weight": 0,
    }
    store = MemoryStore()
    try:
        writes = [store.put("postgame_experience", team, body, available_at=detected) for team in teams]
        by_team = {team: store.query("postgame_experience", key=team) for team in teams}
        readback = all(any(row["rid"] == write["rid"] for row in by_team[team])
                       for team, write in zip(teams, writes))
        integrity = store.verify()
        if not readback or not integrity.get("ok"):
            raise RuntimeError("Ghost6 episode write/readback or journal integrity check failed")
        return {"status": "PERSISTED_AND_READ_BACK", "record_ids": [w["rid"] for w in writes],
                "evidence_hash": evidence_hash, "journal_digest": integrity.get("journal_digest"),
                "available_at": detected, "activation_status": "episodic_recall_only",
                "numerical_weight": 0}
    finally:
        store.close()


def receipt(gid, g):
    s, w = gid.split("_")[0], int(gid.split("_")[1])
    wk = f"{s}_wk{w:02d}"
    film = g.get("film", {})
    breakdowns = ROOT / "data/historical/postgame_lessons" / f"{wk}_breakdowns.json"
    in_bd = breakdowns.exists() and gid in breakdowns.read_text()
    r = {
        "game_id": gid, "written_at": iso(now()),
        "official_final_verified": g.get("final_source") is not None,
        "final_source": g.get("final_source"),
        "play_by_play_ingested": bool(glob.glob(str(ROOT / "data/historical/pbp_log" / s / f"wk{w:02d}" / f"{gid}.*.parquet"))) or _exists(f"data/historical/pbp_log/{s}/wk{w:02d}/wk{w:02d}.nflverse.parquet"),
        "gamebook_ingested": (ROOT / "data/gamebooks" / s / f"wk{w:02d}" / gid).exists(),
        "projections_graded": False,
        "projection_review_complete": False,
        "forecast_records_available": 0,
        "forecast_records_graded": 0,
        "breakdown_written": _exists(f"research/game_reviews/{wk}/{gid}.breakdown.md") and in_bd,
        "defense_role_cards_updated": _exists(f"research/defense_role_cards/cards_{s}_wk{w:02d}.json"),
        "usage_reliance_updated": _exists(f"research/usage_reliance/reliance_{s}_wk{w:02d}.json"),
        "official_video_discovered": bool(film.get("video")),
        "visual_video_processing_completed": bool(film.get("visual_input_processed")),
        "film_comprehension_verified": film.get("status") == "WATCHED_VERIFIED",
        "film_status": film.get("status"), "film_missing_credentials": film.get("missing"),
        "external_analyst_film": (film.get("external") or {}).get("status"),
        "external_analyst_film_verified": (film.get("external") or {}).get("status") == "EXTERNAL_ANALYST_VERIFIED",
        "native_ledger_cycle": "runs in tools.run_learning_cycle (daily cron); not claimed here",
        "numeric_adaptations_promoted": False,
    }
    grade = _projection_grade_manifest(gid, s, w)
    if grade is not None:
        r["forecast_records_available"] = grade["forecast_records"]
        r["forecast_records_graded"] = grade["graded_records"]
        r["projections_graded"] = grade["status"] == "GRADED" and grade["forecast_records"] > 0 and grade["graded_records"] == grade["forecast_records"]
        r["projection_review_complete"] = grade["status"] in {"GRADED", "NO_FORECAST_ROWS"} and (grade["status"] == "NO_FORECAST_ROWS" or grade["forecast_records"] == grade["graded_records"])
    from tools import verify_durable_store as VDS
    gate = VDS.last_gate()
    r["durable_store_continuity"] = gate.get("continuity_gate", "FAIL")
    r["durable_store_detail"] = {k: v for k, v in gate.items() if k != "continuity_gate"}
    # Memory continuity alone does not certify projections or production readiness.
    r["projection_ready"] = False
    r["production_ready"] = False
    r["production_readiness_gate"] = {"status": "NOT_CERTIFIED",
        "reasons": ["projection acceptance, calibration, deployment, and holdout gates are separate"]}
    from postgame_review import learning_gates as LG
    gates = _learning_gates(gid, g, r["durable_store_continuity"])
    r["learning_gates"] = gates["gates"]
    r["open_learning_gates"] = gates["open_gates"]
    r["original_forecasts_settled"] = LG.forecasts_settled(gates)
    results_ok = all(r[k] for k in ("official_final_verified", "play_by_play_ingested", "projection_review_complete", "breakdown_written"))
    # Ingesting results is not grading forecasts: an empty review says nothing about the published pregame packet.
    stats_ok = results_ok and r["original_forecasts_settled"]
    r["outstanding_evidence_gaps"] = [k for k, v in r.items() if v is False]
    # learning_status depends on the memory write below, so the episode records the statistical status
    r["statistical_learning_status"] = "STATS_COMPLETE" if stats_ok else UNGRADED if results_ok else "PARTIAL"
    try:
        r["ghost6_memory"] = _persist_ghost6_experience(gid, g, r)
        r["ghost6_memory_persisted"] = True
        r["memory_readback_verified"] = True
    except Exception as exc:  # grading remains available; memory failure stays visible and retryable
        r["ghost6_memory"] = {"status": "PERSIST_FAILED", "error": f"{type(exc).__name__}: {exc}",
                              "activation_status": "none", "numerical_weight": 0}
        r["ghost6_memory_persisted"] = False
        r["memory_readback_verified"] = False
    r["learning_status"] = (
        "LEARNING_CYCLE_COMPLETE" if stats_ok and r["film_comprehension_verified"]
        and r["ghost6_memory_persisted"] and r["durable_store_continuity"] == "PASS" else
        "STATS_COMPLETE_MEMORY_PERSIST_FAILED_FILM_PENDING" if stats_ok and not r["ghost6_memory_persisted"] else
        "STATS_AND_FILM_COMPLETE_CONTINUITY_UNPROVEN" if stats_ok and r["film_comprehension_verified"] else
        "STATS_COMPLETE_FILM_VIA_EXTERNAL_ANALYST" if stats_ok and r["external_analyst_film_verified"] else
        "STATS_COMPLETE_FILM_PENDING" if stats_ok else
        UNGRADED if results_ok else "PARTIAL")
    r["outstanding_evidence_gaps"] = [k for k, v in r.items() if v is False]
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    (RECEIPTS / f"{gid}.json").write_text(json.dumps(r, indent=1) + "\n")
    return r


def _fail(g, name, tail):
    st = g["steps"][name]
    st["ok"] = False
    g["next_retry_at"] = iso(now() + backoff(st["attempts"]))
    g["last_error"] = f"{name}: {tail[-1] if tail else 'failed'}"
    if st["attempts"] >= MAX_ATTEMPTS:
        _transition(g, "DEAD_LETTER", g["last_error"])


def advance_week(season, week, gids, games, refreshed, runner=None):
    """Run each step once for all due games of one week (the steps are week-batched commands).
    A game moves on only when its own artifact exists; a failed step schedules that game's retry."""
    runner = runner or _run
    plan = [
        ("OFFICIAL_RESULTS_INGESTED", ["postgame_review.pbp_log", "refresh", "--season", str(season)]),
        ("PROJECTIONS_GRADED", ["postgame_review.game_review", "--no-refresh", "--week", str(week), "--games", *gids]),
        ("BREAKDOWN_WRITTEN", ["postgame_review.game_breakdown", "--week", str(week), "--games", *gids]),
        ("MEMORY_UPDATED", None),
    ]
    alive = [gid for gid in gids if games[gid]["state"] != "DEAD_LETTER"]
    for name, cmd in plan:
        need = [gid for gid in alive if not games[gid]["steps"].get(name, {}).get("ok")]
        if not need:
            continue
        if name == "OFFICIAL_RESULTS_INGESTED" and refreshed:
            ok, tail = True, ["pbp_log refresh ran earlier in this job"]
        elif name == "MEMORY_UPDATED":
            a = runner(["engines.defense_role_memory", "--as-of-week", str(week)])
            b = runner(["engines.usage_reliance", "--as-of-week", str(week)])
            ok, tail = a[0] and b[0], a[1] + b[1]
        else:
            ok, tail = runner(cmd)
        for gid in need:
            g = games[gid]
            st = g["steps"].setdefault(name, {"attempts": 0})
            st.update(attempts=st["attempts"] + 1, last_at=iso(now()), tail=tail)
            r = receipt(gid, g)
            have = {"OFFICIAL_RESULTS_INGESTED": r["play_by_play_ingested"], "PROJECTIONS_GRADED": r.get("projection_review_complete", r.get("projections_graded", False)),
                    "BREAKDOWN_WRITTEN": r["breakdown_written"], "MEMORY_UPDATED": r["defense_role_cards_updated"] and r["usage_reliance_updated"]}[name]
            if ok and have:
                st["ok"] = True
                _transition(g, name)
            else:
                _fail(g, name, tail if not ok else [f"{name} ran but the artifact for {gid} is missing"])
        alive = [gid for gid in alive if games[gid]["steps"].get(name, {}).get("ok")]
    gamebooks(season, week, [gid for gid in gids if games[gid]["state"] != "DEAD_LETTER"], games, runner)
    return alive


def gamebooks(season, week, gids, games, runner=None):
    """Official NFL game book (PDF) as its own sub-state: a late PDF never blocks the stats learning."""
    runner = runner or _run
    need = [gid for gid in gids if not (ROOT / "data/gamebooks" / str(season) / f"wk{week:02d}" / gid).exists()
            and games[gid].get("gamebook", {}).get("next_retry_at", "") <= iso(now())]
    if not need:
        for gid in gids:
            games[gid].setdefault("gamebook", {})["status"] = "INGESTED"
        return
    ok, tail = runner(["tools.pull_gamebooks", "--weeks", str(week), "--season", str(season)])
    for gid in need:
        gb = games[gid].setdefault("gamebook", {"attempts": 0})
        gb["attempts"] = gb.get("attempts", 0) + 1
        if (ROOT / "data/gamebooks" / str(season) / f"wk{week:02d}" / gid).exists():
            gb.update(status="INGESTED", at=iso(now()))
            gb.pop("next_retry_at", None)
        else:
            gb.update(status="PENDING_RETRY", tail=tail, next_retry_at=iso(now() + backoff(gb["attempts"])))


def film_step(gid, g, plays_loader=None):
    from engines import film_providers as FP
    from engines import film_intake as FI
    f = g.setdefault("film", {})
    _s0 = gid.split("_")[0]
    if FI.files_for(gid) and not f.get("complete"):
        # outside analyst's notes (e.g. ChatGPT watched the highlight): checked against the official log,
        # recorded as external evidence, never as Ghost6's own visual processing
        if plays_loader is None:
            from postgame_review.pbp_log import load_season
            plays_loader = lambda: load_season(int(_s0))  # noqa: E731
        allp = plays_loader()
        ext = FI.ingest(gid, allp[allp.game_id == gid])
        f["external"] = {"status": ext["status"], "checked_at": ext["checked_at"], "intake_hash": _intake_hash(gid),
                         "analysts": [n.get("analyst") for n in ext["notes"]],
                         "match_rate": max((n.get("match_rate") or 0 for n in ext["notes"]), default=None)}
    cfg = FP.configured()
    known = FP.discover_youtube({"game_id": gid, "away": gid.split("_")[2], "home": gid.split("_")[3], "week": int(gid.split("_")[1]), "kickoff": ""}, key="") \
        if not cfg["discovery"]["ready"] else {}
    if known.get("status") == "DISCOVERED":
        f.update(video=known["url"], video_source=known["provider"])
    if not cfg["gemini"]["ready"] and (not cfg["discovery"]["ready"] or known.get("status") == "DISCOVERED"):
        f.update(status="PENDING_NO_CREDENTIAL", missing=cfg["gemini"]["missing"] + ([] if known.get("status") == "DISCOVERED" else cfg["discovery"]["missing"]),
                 checked_at=iso(now()), next_retry_at=iso(now() + timedelta(hours=6)))
        return f
    _s, w, away, home = gid.split("_")
    if plays_loader is None:
        from postgame_review.pbp_log import load_season
        plays_loader = lambda: load_season(int(_s))  # noqa: E731
    plays = plays_loader()
    rec = FP.film_cycle({"game_id": gid, "away": away, "home": home, "week": int(w), "kickoff": g.get("kickoff") or f"{_s}-09-01T00:00:00Z"},
                        plays[plays.game_id == gid])
    f["attempts"] = f.get("attempts", 0) + 1
    f.update(status=rec["status"], complete=rec["film_complete"], checked_at=iso(now()),
             visual_input_processed=bool(rec.get("watch", {}).get("visual_input_processed")),
             video=rec.get("video", {}).get("url"))
    if not rec["film_complete"]:
        f["next_retry_at"] = iso(now() + backoff(f["attempts"]))
    return f


def one_model_step(gid, g, runner=None):
    """Grade the frozen one-model projection and store its lessons. Its failure is recorded and never blocks the receipt."""
    if not _exists(f"research/learning_state/brain/frozen/{gid}.json"):
        return
    # state is saved after this block, so the final time is passed on instead of read back
    ok, tail = (runner or _run)(["one_model.learn", gid, "--write", "--final-at", g.get("final_detected_at") or iso(now())])
    g["steps"]["ONE_MODEL_LEARNED"] = {"ok": ok, "last_at": iso(now()), "tail": tail}


def cmd_due(season, fetch=None, state=STATE):
    rows = schedule(season)
    week = current_week(rows)
    finals = espn_finals(season, week, fetch=fetch)
    doc = json.loads(Path(state).read_text()) if Path(state).exists() else {"games": {}}
    new = [gid for gid, f in finals.items() if f["completed"] and doc["games"].get(gid, {}).get("state", "GAME_SCHEDULED") in ("GAME_SCHEDULED", "GAME_IN_PROGRESS")]
    pending = due_games(doc) if doc.get("games") else []
    live = [gid for gid, f in finals.items() if f["status"] in ("STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_END_PERIOD") and _exists(f"research/learning_state/brain/frozen/{gid}.json")]
    return {"week": week, "newly_final": new, "retry_due": pending, "due": bool(new or pending), "live": live}


def cmd_run(season, fetch=None, refreshed=False, only=None, plays_loader=None, state=STATE, runner=None, backfill_from=None):
    rows = schedule(season)
    week = current_week(rows)
    try:
        finals = espn_finals(season, week, fetch=fetch)
        espn_ok = True
    except Exception as e:  # noqa: BLE001 - provider outage: recover from nflverse
        finals, espn_ok = {}, f"ESPN unavailable: {type(e).__name__}"
    me = owner()
    with locked_state(state) as doc:
        new = detect(doc, season, week, finals, [r for r in rows if int(r["week"]) >= (backfill_from or week - 1)])
        todo = [only] if only else due_games(doc)
        for gid in todo:
            g = _game(doc, gid)
            g["lease"] = {"owner": me, "expires": iso(now() + timedelta(minutes=LEASE_MINUTES))}
        doc["runs"] = (doc.get("runs", []) + [{"at": iso(now()), "owner": me, "week": week, "espn": espn_ok, "new_final": new, "todo": todo}])[-200:]
    done = {}
    with locked_state(state) as doc:
        games = doc["games"]
        mine = [gid for gid in todo if games[gid].get("lease", {}).get("owner") == me]
        for gid in mine:
            if games[gid]["state"] == "GAME_SCHEDULED" and only:
                _transition(games[gid], "GAME_FINAL_DETECTED", "manual replay of a final event")
                games[gid]["final_source"] = games[gid].get("final_source") or "replay"
        stats_todo = [gid for gid in mine if games[gid]["state"] not in (*STATS_DONE, "LEARNING_CYCLE_COMPLETE")]
        by_week = {}
        for gid in stats_todo:
            by_week.setdefault(int(gid.split("_")[1]), []).append(gid)
        ready = []
        for wk in sorted(by_week):
            ready += advance_week(season, wk, by_week[wk], games, refreshed or wk != min(by_week), runner)
            refreshed = True
        for gid in mine:
            g = games[gid]
            if gid in ready or g["state"] in STATS_DONE:
                film_step(gid, g, plays_loader)
                one_model_step(gid, g, runner)
                r = receipt(gid, g)
                g["steps"]["RECEIPT_WRITTEN"] = {"ok": True, "last_at": iso(now()), "learning_status": r["learning_status"]}
                _transition(g, r["learning_status"] if r["learning_status"] in ("LEARNING_CYCLE_COMPLETE", UNGRADED)
                            else "STATS_LEARNING_COMPLETE", r["learning_status"])
                if g["state"] != "DEAD_LETTER":
                    g.pop("next_retry_at", None)
                    # A prior failed attempt is no longer the current status once the
                    # statistical review has recovered and reached this terminal stage.
                    g.pop("last_error", None)
            g.pop("lease", None)
            done[gid] = {"state": g["state"], "film": g.get("film", {}).get("status")}
            if g["state"] == "DEAD_LETTER" and gid not in [d["game_id"] for d in doc["dead_letter"]]:
                doc["dead_letter"].append({"game_id": gid, "at": iso(now()), "error": g.get("last_error")})
    return {"week": week, "espn": espn_ok, "newly_final": new, "advanced": done}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["due", "run", "status", "replay"])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--game")
    ap.add_argument("--refreshed", action="store_true", help="pbp_log refresh already ran in this job")
    ap.add_argument("--backfill-from", type=int, help="also recover finals from this week on (default: last week and this week)")
    a = ap.parse_args(argv)
    if a.cmd == "due":
        try:
            r = cmd_due(a.season)
        except Exception as e:  # noqa: BLE001 - fail open: let the run step recover
            r = {"due": True, "error": type(e).__name__}
        print(json.dumps(r))
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
                fh.write(f"due={'true' if r['due'] else 'false'}\n")
                fh.write(f"live={'true' if r.get('live') else 'false'}\n")
        return 0
    if a.cmd == "status":
        doc = json.loads(STATE.read_text()) if STATE.exists() else {"games": {}}
        for gid, g in sorted(doc["games"].items()):
            print(f"{gid:22} {g['state']:26} film={g.get('film', {}).get('status')}")
        print(f"dead letter: {len(doc.get('dead_letter', []))}")
        return 0
    r = cmd_run(a.season, refreshed=a.refreshed, only=a.game if a.cmd == "replay" else None, backfill_from=a.backfill_from)
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
