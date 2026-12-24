"""One command for a full game breakdown: both permanent boards, recall, projections, simulations and evidence.

    python -m tools.ghost6_game_bundle --game-id 2026_16_HOU_PHI --stage pregame --full-intelligence --validate   # full breakdown
    python -m tools.ghost6_game_bundle build --date 2026-12-27 --sims skip                      # a whole slate
    python -m tools.ghost6_game_bundle build --game-id 2026_15_NE_KC --stage postgame
    python -m tools.ghost6_game_bundle latest --game-id 2026_16_HOU_PHI                         # newest manifest here
    python -m tools.ghost6_game_bundle fetch --game-id 2026_16_HOU_PHI                          # from the durable branch
    python -m tools.ghost6_game_bundle verify --game-id 2026_16_HOU_PHI                         # hashes + re-render
    python -m tools.ghost6_game_bundle coverage --season 2026 --week 16 --write

A run is written once to game_artifacts/<season>/week_<NN>/<game>/runs/<run_id>/ and never changed. The manifest lists
the thirteen parts of a full breakdown; a part that is missing or unreviewed says so and blocks certification. Nothing
is filled in to pass a gate. Simulations run here are research output even when the dual-board evidence gate is closed:
they are labelled that way and cannot certify the game. projection_ready is always false.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from tools import ghost6_dashboards as G

ROOT = Path(__file__).resolve().parents[1]
STORE = "game_artifacts"
SCHEMA = "ghost6-game-bundle/1"
GAME = re.compile(r"^(\d{4})_(\d{2})_([A-Z]{2,3})_([A-Z]{2,3})$")
RUN = re.compile(r"^\d{8}T\d{6}Z-(pregame|postgame)-[0-9a-f]{8}$")
N_REQUIRED = 100_000
SCENARIOS = ("favorite_controls", "competitive", "underdog_chases")
BRANCH = "data/learning-state"
COMPONENTS = ("historical_lesson_recall", "team_matchup_injuries_coaching", "tactical_intelligence_v5",
              "rushing_intelligence_v4", "weather", "situational_football", "opportunity_intelligence",
              "breakout_intelligence", "player_projections", "red_zone_touchdowns", "three_simulation_methods",
              "market_comparison", "postgame_learning")
STATUSES = ("COMPLETE", "PARTIAL", "BLOCKED", "PENDING", "NOT_REQUESTED", "NOT_APPLICABLE")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def utc(value):
    t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timestamp needs a time zone")
    return t.astimezone(timezone.utc)


def now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def parse_game(game_id):
    m = GAME.match(game_id or "")
    if not m:
        raise ValueError("game id must look like 2026_16_HOU_PHI")
    return int(m[1]), int(m[2]), m[3], m[4]


def game_dir(game_id, root=ROOT):
    season, week, *_ = parse_game(game_id)
    return Path(root) / STORE / str(season) / f"week_{week:02d}" / game_id


def runs(game_id, root=ROOT):
    d = game_dir(game_id, root) / "runs"
    return sorted((p for p in d.glob("*") if RUN.match(p.name) and (p / "manifest.json").is_file()), key=lambda p: p.name) if d.is_dir() else []


def commit():
    if os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GITHUB_SHA"):
        return os.environ.get("RENDER_GIT_COMMIT") or os.environ["GITHUB_SHA"]
    p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return p.stdout.strip() or None


def part(status, *, evidence=None, missing=(), note=None):
    assert status in STATUSES
    if status in ("PARTIAL", "BLOCKED") and not missing:
        raise ValueError("an incomplete component must name what is missing")
    return {"status": status, "evidence": evidence, "missing": list(missing), **({"note": note} if note else {})}


# --- inputs -----------------------------------------------------------------------------------------------------

def roster_snapshot(board, root=ROOT):
    """The archived roster whose bytes are the ones this board was built from."""
    want = ((board.get("sources") or {}).get("rosters") or {}).get("sha256")
    for side in sorted((Path(root) / "data/historical/nflverse").glob("roster_weekly_*.provenance.json")):
        try:
            doc = json.loads(side.read_text())
        except ValueError:
            continue
        p = Path(root) / str(doc.get("file"))
        if want and doc.get("sha256") == want and p.is_file() and sha(p.read_bytes()) == want:
            return p.relative_to(root).as_posix()
    return None


def qb_scenario(game_id, board, forecast_at, cutoff, out, root=ROOT):
    """Bind reviewed, dated QB evidence to this forecast. Timestamps on the evidence itself are never changed."""
    src = Path(root) / "pregame/qb_evidence" / f"{game_id}.json"
    if not src.is_file():
        return None
    doc = json.loads(src.read_text())
    if doc.get("schema") != "ghost6-qb-evidence/1" or doc.get("game_id") != game_id:
        raise ValueError("QB evidence file is for another game or schema")
    r = board["sources"]["rosters"]
    path = Path(out) / "qb_scenario.json"
    path.write_text(json.dumps({"schema": "simv7-qb-scenario-run/1", "scenario_id": f"{game_id}_reviewed_evidence",
        "game_id": game_id, "as_of": forecast_at, "source_cutoff": cutoff,
        "roster_snapshot": {k: r.get(k) for k in ("url", "sha256", "retrieved_utc")},
        **{k: doc[k] for k in ("team_qbs", "team_evidence", "injury_uncertainty", "notes") if k in doc}}, indent=1))
    return path


def original_board(game_id, root=ROOT):
    """The board as it stood in the last commit proven to be public before kickoff (postgame stage)."""
    from postgame_review.original_forecasts import load_inventory
    inv = load_inventory(parse_game(game_id)[0])
    rows = ((inv or {}).get("games") or {}).get(game_id, {}).get("originals", [])
    for row in rows:
        if row["class"] != "ORIGINAL_PACKET" or not row.get("published_before_kickoff"):
            continue
        p = subprocess.run(["git", "show", f"{row['commit']}:dashboard/data/{game_id}.json"], cwd=root, capture_output=True)
        if p.returncode == 0:
            return p.stdout, row
    return None, None


# --- simulations ------------------------------------------------------------------------------------------------

def _tail(p):
    """The line that says why: an explicit failure if there is one, else the last line."""
    lines = (p.stdout + "\n" + p.stderr).strip().splitlines()
    why = [x for x in lines if "FAILED" in x or "Error" in x or "BLOCKED by" in x]
    return (why or lines or [f"exit {p.returncode}"])[-1][:300]


def simulate(game_id, board, forecast_at, n, out, root=ROOT, timeout=1200, chain=None):
    """mc and gr (sim_v7) and sp (spatial). `bias` is mc recalibrated, so it is stored but never counted."""
    out = Path(out)
    result = {"trials_required": N_REQUIRED, "trials_requested": n, "independent_methods": {}, "derived_methods": {},
              "classification": "RESEARCH_ONLY_UNCERTIFIED", "failures": []}
    et = utc(forecast_at).astimezone(ZoneInfo("America/New_York")).date().isoformat()
    snap = roster_snapshot(board, root)
    if not snap:
        result["failures"].append("no archived roster matches the board's roster hash")
        return result
    from engines.input_manifest import InputManifestError
    from tools.build_input_manifest import write_game
    try:
        manifest = write_game(game_id, forecast_at, out, cutoff=et, roster_snapshot=snap, repo=root)
    except InputManifestError as exc:
        result["failures"].append(f"inputs refused: {exc}")
        return result
    inputs = json.loads(manifest.read_text())["inputs"]
    result["play_by_play_input"] = {"path": inputs["pbp_2026"]["path"], "through_week": inputs["pbp_2026"]["latest_week"]}
    result["stale_inputs"] = sorted(k for k, v in inputs.items() if v.get("freshness") == "STALE")
    qb = qb_scenario(game_id, board, forecast_at, et, out, root)
    cmd = [sys.executable, "-m", "engines.sim_v7.cli", "run", "--game", game_id, "--n", str(n), "--cutoff", et,
           "--as-of", forecast_at, "--input-manifest", str(manifest), "--roster-snapshot", snap, "--out", str(out)]
    cmd += ["--intelligence-run", str(chain)] if chain else []
    try:
        p = subprocess.run(cmd + (["--qb-scenario-file", str(qb)] if qb else []), cwd=root, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        result["failures"].append(f"sim_v7: no result within {timeout} s")
        return result
    frozen = out / f"{game_id}.sim_v7.json"
    if p.returncode or not frozen.is_file():
        result["failures"].append("sim_v7: " + _tail(p))
        return result
    doc = json.loads(frozen.read_text())
    cells = {(r["method"], r["scenario"]): r["trial_count"] for r in doc["records"]
             if r.get("execution_status") == "OK" and r.get("trial_count")}
    refused = {(r["method"], r["scenario"]): r["execution_status"] for r in doc["records"] if r.get("execution_status") not in (None, "OK")}
    for m in ("mc", "gr", "bias"):
        row = {"engine": "engines.sim_v7", "accepted_trials_by_scenario": {s: cells.get((m, s), 0) for s in SCENARIOS}}
        row["met_trials"] = all(v >= N_REQUIRED for v in row["accepted_trials_by_scenario"].values())
        row["engine_status"] = {x: refused[(m, x)] for x in SCENARIOS if (m, x) in refused and not cells.get((m, x))}
        if m == "bias":
            row["note"] = "monotone recalibration of the mc draws; not an independent method"
        result["derived_methods" if m == "bias" else "independent_methods"][m] = row
    result["lessons_applied"] = {t: d.get("applied", []) + d.get("memory_applied", []) for t, d in (doc["meta"].get("lesson_draw") or {}).items() if isinstance(d, dict)}
    try:
        p = subprocess.run([sys.executable, "-m", "engines.spatial.slate", "--frozen", str(out), "--cutoff", et, "--n", str(n),
                            "--out", str(out), "--games", game_id, "--forecast-at", forecast_at], cwd=root, capture_output=True, text=True, timeout=timeout)
        sp = out / f"{game_id}.sp_receipt.json"
        if p.returncode or not sp.is_file():
            result["failures"].append("spatial: " + _tail(p))
        else:
            rec = json.loads(sp.read_text())
            conserved = all(v is True for t in rec["invariants"].values() for k, v in t.items() if isinstance(v, bool))
            freq = {team: t["script_frequency"] for team, t in rec["invariants"].items()}
            result["independent_methods"]["sp"] = {"engine": "engines.spatial", "trials": rec["trials"],
                "met_trials": rec["trials"] >= N_REQUIRED and conserved, "invariants_hold": conserved, "script_frequency": freq,
                "note": "one unconditional 100,000-game run split into three scripts by simulated margin; the margin is drawn around the market spread"}
    except subprocess.TimeoutExpired:
        result["failures"].append(f"spatial: no result within {timeout} s")
    return result


def projections(game_id, out):
    """Median and 10th to 90th percentile by player, market and method."""
    rows = {}

    def add(r, method, dist):
        if r.get("player_id"):
            k = (r["player_id"], r["market"])
            row = rows.setdefault(k, {"player_id": r["player_id"], "player": r.get("player_name"), "team": r.get("team"),
                                      "position": r.get("position"), "market": r["market"], "methods": {}})
            row["methods"][method] = {"p10": dist.get("p10"), "median": dist.get("median", dist.get("p50")), "p90": dist.get("p90"), "mean": dist.get("mean")}
    p = Path(out) / f"{game_id}.sim_v7.json"
    if p.is_file():
        for r in json.loads(p.read_text()).get("unconditional_records", []):
            if r.get("execution_status") == "OK":
                add(r, r["method"], r["distribution"])
    p = Path(out) / f"{game_id}.sp.json"
    if p.is_file():
        for r in json.loads(p.read_text())["records"]:
            if r["mode"] == "matchup" and r["scenario"] == "unconditional":
                add(r, "sp", r["distribution"])
    return sorted(rows.values(), key=lambda r: (r["team"] or "", r["player"] or "", r["market"]))


# --- status of the thirteen parts -------------------------------------------------------------------------------

def _issues(receipt, *words):
    return [i for i in receipt["issues"] if any(w in i for w in words)]


def visually_approved(root=ROOT):
    """The owner's recorded approval counts only for the exact renderer they looked at."""
    a = json.loads((Path(root) / "dashboards/registry.json").read_text())["certification"].get("owner_visual_approval") or {}
    return a.get("renderer_sha256") == sha((Path(root) / "tools/ghost6_dual_board_render.py").read_bytes())


def assess(game_id, stage, board, receipt, sims, market, gates, root=ROOT):
    sides, wx = board.get("sides") or {}, board.get("weather") or {}
    packet = f"pregame/packets/{game_id}/packet.json"
    source = packet if (Path(root) / packet).is_file() else None
    review = [*([] if visually_approved(root) else ["owner visual approval"]), *_issues(receipt, "SPATIAL")]
    c = {}
    c["historical_lesson_recall"] = (part("COMPLETE", evidence="learning_recall/recall.json") if receipt.get("recall_verified")
                                     else part("BLOCKED", missing=_issues(receipt, "RECALL") or ["recall receipt"]))
    gaps = _issues(receipt, "active_roster", "quarterback_decision", "UNRESOLVED_QB")
    c["team_matchup_injuries_coaching"] = part("PARTIAL" if gaps else "COMPLETE", evidence=source, missing=gaps) if sides else part("BLOCKED", missing=["game board"])
    for key, name, words in (("tactical_intelligence_v5", "tactical_v5", ("zones", "opportunity")), ("rushing_intelligence_v4", "rushing_v4", ("rushing_lanes", "opportunity"))):
        if not receipt.get("renderer_ready"):
            c[key] = part("BLOCKED", missing=receipt["issues"] or ["renderer"])
        else:
            c[key] = part("PARTIAL", evidence=f"{name}/{name}.html", missing=_issues(receipt, *words) + review, note="rendered and interactive; evidence or approval incomplete")
    c["weather"] = part("COMPLETE", evidence="evidence/board.json.gz#weather") if wx.get("status") in ("OK", "INDOOR") else part("BLOCKED", missing=[f"weather status {wx.get('status')}"])
    ledger = {p.get("phase"): p.get("status") for p in board.get("phase_ledger") or []}
    partial = [f"packet phase {k}: {v}" for k, v in ledger.items() if v != "AUTO"]
    c["situational_football"] = part("PARTIAL", evidence="evidence/board.json.gz#phase_ledger", missing=partial) if partial else part("COMPLETE" if ledger else "BLOCKED", evidence="evidence/board.json.gz#phase_ledger", missing=[] if ledger else ["phase ledger"])
    opp = all((s.get("opportunity") or {}).get("team_pass_attempts") is not None for s in sides.values()) and bool(sides)
    c["opportunity_intelligence"] = part("PARTIAL" if opp else "BLOCKED", evidence="evidence/board.json.gz#sides/*/opportunity" if opp else None,
                                         missing=_issues(receipt, "conditioned_opportunity") or ["reviewed script-conditioned opportunity"])
    watch = any((s.get("watch") or {}).get("receivers") for s in sides.values())
    c["breakout_intelligence"] = part("PARTIAL" if watch else "BLOCKED", evidence="evidence/board.json.gz#sides/*/watch" if watch else None, missing=["validated breakout probabilities"])
    ok = [m for m, r in (sims or {}).get("independent_methods", {}).items() if r["met_trials"]]
    fail = (sims or {}).get("failures", [])
    c["player_projections"] = part("PARTIAL", evidence="projections/players.json", missing=["probability calibration for this engine version"]) if ok else part("BLOCKED", missing=fail or ["simulations not run"])
    c["red_zone_touchdowns"] = part("PARTIAL", evidence="projections/players.json", missing=["touchdown probability calibration"]) if ok else part("BLOCKED", missing=fail or ["simulations not run"])
    if stage == "postgame":
        gap = ["three independent 100,000-trial forecasts published before kickoff"]   # a run made now is not a forecast
        c["player_projections"] = part("PARTIAL", evidence="evidence/original_forecast.json", missing=["simulation projections published before kickoff"], note="original packet projections are graded in evidence/")
        c["red_zone_touchdowns"], c["three_simulation_methods"] = part("BLOCKED", missing=gap), part("BLOCKED", missing=gap)
    elif sims is None:
        c["three_simulation_methods"] = part("BLOCKED", missing=["simulations not run (--sims skip)"])
    elif len(ok) == 3:
        c["three_simulation_methods"] = part("COMPLETE", evidence="simulations/summary.json", note="mc, gr and sp each reached 100,000; outputs are uncalibrated")
    else:
        c["three_simulation_methods"] = part("PARTIAL" if ok else "BLOCKED", evidence="simulations/summary.json", missing=fail or [f"100,000 trials for {m}" + "".join(f" ({x}: {why})" for x, why in (sims["independent_methods"].get(m, {}).get("engine_status") or {}).items())
                                                                          for m in ("mc", "gr", "sp") if m not in ok])
    books = (board.get("books") or {}).get("status")
    c["market_comparison"] = part("NOT_REQUESTED") if not market else part("COMPLETE", evidence="evidence/board.json.gz#books") if str(books).startswith("OK") else part("BLOCKED", missing=[f"book prices status {books}"])
    if stage == "pregame":
        c["postgame_learning"] = part("PENDING", note="game not played at this cutoff")
    else:
        open_ = [f"{k}: {v['status']}" for k, v in (gates or {}).items() if v["status"] not in ("COMPLETE", "NOT_APPLICABLE")]
        c["postgame_learning"] = part("PARTIAL", evidence="evidence/learning_gates.json", missing=open_) if open_ else part("COMPLETE" if gates else "BLOCKED", evidence="evidence/learning_gates.json", missing=[] if gates else ["learning gates"])
    assert tuple(c) == COMPONENTS
    return c


# --- build ------------------------------------------------------------------------------------------------------

def _gz(path, raw):
    path.write_bytes(gzip.compress(raw, mtime=0))


def place_boards(game_id, board_path, scratch, run, forecast, root=ROOT):
    """Render both canonical boards and put them, the recall and the frozen board into the run folder."""
    from tools.dual_board_gate import prepare
    raw = Path(board_path).read_bytes()
    receipt = prepare({"game_id": game_id, "path": str(board_path), "board": json.loads(raw)}, scratch, as_of=forecast, repo=str(root))
    receipt = {k: v for k, v in receipt.items() if k != "artifact_dir"}
    flat, run = Path(scratch) / game_id, Path(run)
    for d in ("tactical_v5", "rushing_v4", "projections", "simulations", "evidence", "learning_recall"):
        (run / d).mkdir(parents=True, exist_ok=True)
    _gz(run / "evidence/board.json.gz", raw)
    (run / "evidence/dual_board_receipt.json").write_text(json.dumps(receipt, indent=1) + "\n")
    for name, dest in (("payload.json", "matchup_data.json"), ("tactical_v5.html", "tactical_v5/tactical_v5.html"),
                       ("rushing_v4.html", "rushing_v4/rushing_v4.html"), ("recall.json", "learning_recall/recall.json")):
        if (flat / name).is_file():
            shutil.copy(flat / name, run / dest)
    return receipt


def intelligence(cmd, run, root=ROOT, timeout=900, **flags):
    """One part of the mandatory chain, in its own process. A refusal or crash stops the build; nothing is skipped."""
    argv = [sys.executable, "-m", "engines.intelligence.pipeline", cmd, "--run", str(run), "--root", str(root)]
    for k, v in flags.items():
        argv += [f"--{k.replace('_', '-')}", str(v)] if v is not None else []
    p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise ValueError("FULL_INTELLIGENCE_BLOCKED: " + _tail(p))


def build(game_id, stage="pregame", *, n=N_REQUIRED, sims="run", market=False, as_of=None, root=ROOT, store_root=None,
          board_raw=None, simulator=simulate, full=False, owner_tickets=None):
    """Write one immutable run and return (directory, manifest). `full` runs the mandatory intelligence chain in order."""
    root = Path(root)
    season, week, away, home = parse_game(game_id)
    store_root = Path(store_root or root)
    created, original = now(), None
    if stage == "postgame" and board_raw is None:
        board_raw, original = original_board(game_id, root)
        if board_raw is None:
            raise ValueError("NO_ORIGINAL_PREGAME_BOARD: no board proven public before kickoff; a later one is not substituted")
        as_of = as_of or original["committed_at"]
    if board_raw is None:
        board_raw = (root / "dashboard/data" / f"{game_id}.json").read_bytes()
    board = json.loads(board_raw)
    if stage == "postgame":
        sims = "skip"          # a simulation run after the game is not a forecast
    forecast = utc(as_of).isoformat() if as_of else created.isoformat()
    work = Path(tempfile.mkdtemp(prefix="ghost6-bundle-"))
    try:
        src = work / "src"
        src.mkdir()
        (src / f"{game_id}.json").write_bytes(board_raw)
        # Simulations first: they need most of a 2 GB machine, and the board code below loads the learning ledger.
        result, sd, run = None, work / "sims", work / "run"
        if full:                                   # boards, fourteen stages and the analyst forecast come before any simulation
            if stage != "pregame":
                raise ValueError("full intelligence is a pregame run; grade it with engines.intelligence.learn")
            chain_id = f"{created:%Y%m%dT%H%M%SZ}-{sha(board_raw + forecast.encode())[:12]}"
            intelligence("before", run, root, game_id=game_id, run_id=chain_id, cutoff=forecast, board=src / f"{game_id}.json", boards_dir=work / "boards", owner_tickets=owner_tickets)
            from engines.intelligence import pipeline
            pipeline.require_ready_for_simulation(run, game_id, forecast)
        if sims == "run":
            sd.mkdir()
            result = simulator(game_id, board, forecast, n, sd, root, **({"chain": run} if full else {}))
        receipt = json.loads((run / "evidence/dual_board_receipt.json").read_text()) if full else place_boards(game_id, src / f"{game_id}.json", work / "boards", run, forecast, root)
        if result:
            result["dual_board_evidence_gate_open"] = bool(receipt.get("simulation_ready"))
            (run / "simulations/summary.json").write_text(json.dumps(result, indent=1) + "\n")
            for f in sorted(sd.glob(f"{game_id}.*.json")) + sorted(sd.glob("qb_scenario.json")):
                if f.name.endswith(("sim_v7.json", "sim_v7.residual.json", "sp.json", "sp_receipt.json", "qb_scenario.json")):
                    _gz(run / "simulations" / (f.name + ".gz"), f.read_bytes())
            rows = projections(game_id, sd)
            if rows:
                (run / "projections/players.json").write_text(json.dumps({"game_id": game_id, "classification": "RESEARCH_ONLY_UNCALIBRATED", "projection_ready": False, "rows": rows}, separators=(",", ":")) + "\n")
        if stage == "pregame":     # recalled is not applied: say which lessons reach a number, and why the rest do not
            from postgame_review.lesson_application import trace
            from ghost6.schedule import catalog
            game, ledger = catalog().get(game_id), root / "research/learning_memory/ledger.json"
            if game and game.kickoff_utc and ledger.is_file() and created < utc(game.kickoff_utc):
                try:
                    applied = trace(game_id, forecast, game.kickoff_utc, ledger) | {"ledger_sha256": sha(ledger.read_bytes())}
                except (KeyError, ValueError) as exc:
                    applied = {"game_id": game_id, "status": "FAILED", "reason": f"{type(exc).__name__}: {exc}"}
                (run / "learning_recall/lesson_application.json").write_text(json.dumps(applied, indent=1) + "\n")
        if full:                                   # reconciliation, certification, pricing, exposure, eligibility, slip step
            sd.mkdir(exist_ok=True)
            if result:
                (sd / "result.json").write_text(json.dumps(result))
            intelligence("after", run, root, sims=sd)
        gates = None
        if stage == "postgame":
            from postgame_review import learning_gates as L
            gates = L.backlog(season)["games"].get(game_id, {}).get("gates")
            (run / "evidence/learning_gates.json").write_text(json.dumps(gates, indent=1) + "\n")
            (run / "evidence/original_forecast.json").write_text(json.dumps(original, indent=1) + "\n")
            for f in sorted((root / "grading/results").glob(f"{game_id}.*")):
                shutil.copy(f, run / "evidence" / f.name)
        parts = assess(game_id, stage, board, receipt, result, market, gates, root)
        blockers = [f"{k}: {v['status']} ({'; '.join(v['missing'][:3])})" for k, v in parts.items()
                    if v["status"] in ("PARTIAL", "BLOCKED") or (v["status"] == "PENDING" and stage == "postgame")]
        for d in [d for d in run.iterdir() if d.is_dir() and not any(d.iterdir())]:
            d.rmdir()
        chain = pipeline.summary(run) if full else None
        if full:
            blockers += [f"mandatory intelligence {k}: {'; '.join(v[:2])}" for k, v in chain["blocked_by"].items()]
        files = {p.relative_to(run).as_posix(): {"sha256": sha(p.read_bytes()), "bytes": p.stat().st_size} for p in sorted(run.rglob("*")) if p.is_file()}
        key = sha(json.dumps(files, sort_keys=True).encode())[:8]
        run_id = f"{created:%Y%m%dT%H%M%SZ}-{stage}-{key}"
        manifest = {"schema": SCHEMA, "run_id": run_id, "game_id": game_id, "season": season, "week": week, "away": away, "home": home,
                    "stage": stage, "created_at": created.isoformat(), "evidence_cutoff": forecast, "tested_commit": commit(),
                    "board_data_class": "ORIGINAL_PREGAME_BOARD_RENDERED_LATER" if original else "PREGAME_BOARD",
                    "matchup_data": {"file": "matchup_data.json" if "matchup_data.json" in files else None, "sha256": files.get("matchup_data.json", {}).get("sha256"), "source_board_sha256": sha(board_raw), "board_built_utc": board.get("board_built_utc")},
                    "dashboards": {"registry": G.REGISTRY, "GHOST6_TACTICAL_V5": "tactical_v5/tactical_v5.html" if "tactical_v5/tactical_v5.html" in files else None,
                                   "GHOST6_RUSHING_V4": "rushing_v4/rushing_v4.html" if "rushing_v4/rushing_v4.html" in files else None,
                                   "source_sha256": G.source_version(root), "specifications": [b["specification"] for b in G.load(root)["boards"]],
                                   "visual_certification": G.load(root)["certification"]["visual"]},
                    "components": parts, "breakdown_complete": not blockers, "blockers": blockers,
                    "production_certified": False, "projection_ready": False,
                    "intelligence": chain or {"status": "NOT_RUN", "protected_certification": "BLOCKED", "why": "built without --full-intelligence"}, "files": files,
                    "retrieve": f"python -m tools.ghost6_game_bundle fetch --game-id {game_id}", "guide": "docs/ghost6/05_dashboards/RETRIEVAL_GUIDE.md"}
        (run / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
        dest = game_dir(game_id, store_root) / "runs" / run_id
        if dest.exists():
            raise ValueError("IMMUTABLE_RUN_EXISTS: " + run_id)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(run, dest)
        return dest, manifest
    finally:
        shutil.rmtree(work, ignore_errors=True)


def verify(run, root=ROOT):
    """Problems with a stored run: changed, missing or added files, and boards that no longer match their data."""
    run, bad = Path(run), []
    m = json.loads((run / "manifest.json").read_text())
    here = {p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file()} - {"manifest.json"}
    if "stages_recorded" in (m.get("intelligence") or {}):
        from engines.intelligence.pipeline import audit
        bad += audit(run)
    bad += ["missing: " + f for f in sorted(set(m["files"]) - here)] + ["not in manifest: " + f for f in sorted(here - set(m["files"]))]
    bad += ["changed: " + f for f in sorted(here & set(m["files"])) if sha((run / f).read_bytes()) != m["files"][f]["sha256"]]
    if m["run_id"] != run.name or m["game_id"] != run.parent.parent.name:
        bad.append("identity does not match its folder")
    if not bad and m["dashboards"]["GHOST6_TACTICAL_V5"]:
        payload, kinds = json.loads((run / "matchup_data.json").read_text()), {b["id"]: b["renderer_kind"] for b in G.load(root)["boards"]}
        if m["dashboards"]["source_sha256"] == G.source_version(root):
            from tools.ghost6_dual_board_render import render
            bad += [f"{b} does not re-render from its stored data" for b, k in kinds.items() if render(payload, k).encode() != (run / m["dashboards"][b]).read_bytes()]
        else:
            print(f"NOTE: board source has changed since this run; re-render needs commit {m['tested_commit']}")
    return bad


# --- retrieval --------------------------------------------------------------------------------------------------

def fetch(game_id, root=ROOT, remote="origin", branch=BRANCH):
    """Copy this game's runs from the durable branch. Existing runs are compared, never replaced."""
    rel = game_dir(game_id, root).relative_to(root).as_posix()
    git = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True)
    if git("fetch", "-q", "--depth=1", remote, f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}").returncode:
        raise ValueError(f"cannot read {branch}")
    names = git("ls-tree", "-r", "--name-only", f"{remote}/{branch}", "--", rel).stdout.decode().split()
    for name in names:
        raw, p = git("show", f"{remote}/{branch}:{name}").stdout, Path(root) / name
        if p.exists() and p.read_bytes() != raw:
            raise ValueError("IMMUTABLE_RUN_DIFFERS: " + name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
    return len(names)


def next_slate(date, days, root=ROOT, at=None):
    """First date from `date` on, at most `days` later, that has a board for a game not yet kicked off."""
    from datetime import date as D, timedelta
    from ghost6.schedule import catalog
    at, first = at or now(), D.fromisoformat(date)
    found = []
    for gid, g in catalog().items():
        if g.kickoff_utc and utc(g.kickoff_utc) > at and (Path(root) / "dashboard/data" / f"{gid}.json").is_file():
            day = utc(g.kickoff_utc).astimezone(ZoneInfo("America/New_York")).date()
            if first <= day <= first + timedelta(days=days):
                found.append(day)
    return min(found).isoformat() if found else ""


def coverage(season, week, root=ROOT):
    from ghost6.schedule import season_games
    rows = []
    for g in sorted((g for g in season_games(season) if g.week == week), key=lambda g: (g.kickoff_utc or "", g.game_id)):
        have = runs(g.game_id, root)
        m = json.loads((have[-1] / "manifest.json").read_text()) if have else None
        c = (m or {}).get("components", {})
        rows.append({"game_id": g.game_id, "kickoff_utc": g.kickoff_utc, "run_id": m and m["run_id"],
                     "tactical_board": c.get("tactical_intelligence_v5", {}).get("status", "NOT_BUILT"), "rushing_board": c.get("rushing_intelligence_v4", {}).get("status", "NOT_BUILT"),
                     "boards_rendered": bool(m and m["dashboards"]["GHOST6_TACTICAL_V5"] and m["dashboards"]["GHOST6_RUSHING_V4"]),
                     "learning_recall": c.get("historical_lesson_recall", {}).get("status", "NOT_BUILT"), "simulations": c.get("three_simulation_methods", {}).get("status", "NOT_BUILT"),
                     "missing": sorted({x for v in c.values() for x in v["missing"]}), "breakdown_complete": bool(m and m["breakdown_complete"]), "production_certified": False})
    return {"schema": "ghost6-week-coverage/1", "season": season, "week": week, "generated_at": now().isoformat(), "games": rows,
            "totals": {"games": len(rows), "boards_rendered": sum(r["boards_rendered"] for r in rows), "three_methods_complete": sum(r["simulations"] == "COMPLETE" for r in rows),
                       "breakdowns_complete": sum(r["breakdown_complete"] for r in rows), "production_certified": 0},
            "note": "A rendered board is not validated intelligence. missing lists what each game still needs."}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0].startswith("--") and argv[0] not in ("--help",):
        argv.insert(0, "build")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["build", "latest", "fetch", "verify", "coverage", "next-slate"])
    ap.add_argument("--game-id", action="append", default=[])
    ap.add_argument("--date", help="every board with this game date")
    ap.add_argument("--stage", choices=["pregame", "postgame"], default="pregame")
    ap.add_argument("--validate", action="store_true", help="re-check the stored run; exit 4 unless the breakdown is complete")
    ap.add_argument("--sims", choices=["run", "skip"], default="run")
    ap.add_argument("--market", action="store_true", help="include the sportsbook comparison")
    ap.add_argument("--full-intelligence", action="store_true", help="run every mandatory stage in order, then projections, simulations and slip decisions")
    ap.add_argument("--owner-tickets", help='your tickets, for the exposure check: {"tickets": {"name": ["pick id", ...]}}')
    ap.add_argument("--n", type=int, default=N_REQUIRED)
    ap.add_argument("--as-of")
    ap.add_argument("--days", type=int, default=0)
    ap.add_argument("--season", type=int)
    ap.add_argument("--week", type=int)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "coverage":
        if not (a.season and a.week):
            ap.error("coverage needs --season and --week")
        doc = coverage(a.season, a.week)
        if a.write:
            p = ROOT / STORE / str(a.season) / f"week_{a.week:02d}" / "coverage.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(doc, indent=1) + "\n")
        print(json.dumps(doc["totals"]))
        return 0
    if a.cmd == "next-slate":
        print(next_slate(a.date, a.days))
        return 0
    ids = list(a.game_id)
    if a.date:
        from tools.sunday_full_breakdown import find_slate
        ids += [g["game_id"] for g in find_slate(a.date)]
    if not ids:
        print("NO_GAMES: nothing to do")
        return 3
    ids = list(dict.fromkeys(ids))
    if a.cmd == "build" and len(ids) > 1:      # one process per game, so memory is returned between games
        flags = ["--stage", a.stage, "--sims", a.sims, "--n", str(a.n), *(["--validate"] if a.validate else []),
                 *(["--market"] if a.market else []), *(["--full-intelligence"] if a.full_intelligence else []), *(["--as-of", a.as_of] if a.as_of else [])]
        codes = [subprocess.run([sys.executable, "-m", "tools.ghost6_game_bundle", "build", "--game-id", g, *flags], cwd=ROOT).returncode for g in ids]
        return 1 if any(c not in (0, 4) for c in codes) else max(codes)
    failed = incomplete = 0
    for gid in ids:
        try:
            parse_game(gid)
            if a.cmd == "build":
                run, m = build(gid, a.stage, n=a.n, sims=a.sims, market=a.market or a.full_intelligence, as_of=a.as_of, full=a.full_intelligence, owner_tickets=a.owner_tickets)
                bad = verify(run) if a.validate else []
                incomplete += not m["breakdown_complete"]
                print(f"GAME_BUNDLE {gid} run={m['run_id']} complete={m['breakdown_complete']} boards={bool(m['dashboards']['GHOST6_TACTICAL_V5'])} "
                      f"sims={m['components']['three_simulation_methods']['status']} path={run.relative_to(ROOT)}")
                if a.full_intelligence:
                    i = m["intelligence"]
                    print(f"INTELLIGENCE {gid} stages={i['stages_recorded']}/{i['stages_required']} certification={i['protected_certification']} forecasts={i.get('certification_counts')} picks={i.get('pick_status_counts')} slip={i.get('slip_result')}")
                for b in m["blockers"]:
                    print("  " + b[:260])
            elif a.cmd == "fetch":
                n = fetch(gid)
                print(f"FETCHED {gid} files={n}")
                bad = [x for r in runs(gid) for x in verify(r)] if n else ["no run on the durable branch"]
            else:
                have = runs(gid)
                if not have:
                    bad = ["no stored run; try fetch or build"]
                elif a.cmd == "latest":
                    print((have[-1] / "manifest.json").relative_to(ROOT))
                    bad = []
                else:
                    bad = [f"{r.name}: {x}" for r in have for x in verify(r)]
                    print(f"VERIFIED {gid} runs={len(have)} problems={len(bad)}")
        except (OSError, ValueError, KeyError) as exc:
            bad = [f"{type(exc).__name__}: {exc}"]
        for b in bad:
            print(f"  FAILED {gid}: {b}")
        failed += bool(bad)
    if failed:
        return 1
    return 4 if a.cmd == "build" and a.validate and incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
