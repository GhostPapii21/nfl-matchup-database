"""Fail-closed V7.2 Sunday receipt audit. Never promotes projection_ready."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

METHODS = ("mc", "bias", "gr")
SCRIPTS = ("favorite_controls", "competitive", "underdog_chases")
RESIDUAL = "residual"
from engines.sim_v7.engine import ENGINE_VERSION as ENGINE


def _cells(records, scripts, required):
    rows = [r for r in records if r.get("market") == "total_points"]
    by_key = {(r.get("method"), r.get("scenario")): r for r in rows}
    expected = {(m, s) for m in METHODS for s in scripts}
    errors = []
    if len(rows) != len(expected) or set(by_key) != expected:
        errors.append(f"missing/duplicate cells: expected {sorted(expected)}, got {sorted(by_key)}")
    for key in expected:
        row = by_key.get(key, {})
        if row.get("trial_count") != required or row.get("execution_status") != "OK":
            errors.append(f"{key} rejected: trials={row.get('trial_count')} status={row.get('execution_status')}")
    return errors


def verify_one(path: Path, n: int) -> dict:
    record = {"game_id": path.name.split(".")[0], "file": str(path), "passed": False, "errors": []}
    if not path.is_file():
        record["errors"].append("simulation artifact missing")
        return record
    raw = path.read_bytes()
    doc = json.loads(raw)
    meta = doc.get("meta") or {}
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    record["engine"] = meta.get("engine")
    record["source_cutoff"] = (doc.get("records") or [{}])[0].get("source_cutoff")
    if meta.get("engine") != ENGINE:
        record["errors"].append("wrong engine")
    if meta.get("status") != "RESEARCH_ONLY_NOT_PROJECTION_READY":
        record["errors"].append("missing research-only lock")
    records = doc.get("records") or []
    residual = doc.get("residual_records") or []
    record["errors"] += _cells(records, SCRIPTS, n)
    record["errors"] += _cells(residual, (RESIDUAL,), n)
    if any(r.get("execution_status") != "OK" for r in records + residual):
        record["errors"].append("non-OK market record")
    if any(r.get("source_cutoff") != record["source_cutoff"] for r in records + residual):
        record["errors"].append("source-cutoff mismatch")
    by_team = meta.get("defensive_integration") or {}
    record["opportunity"] = {}
    for team, row in by_team.items():
        op = (row or {}).get("opportunity") or {}
        record["opportunity"][team] = op
        if op.get("status") != "EXPERIMENTAL_UNVALIDATED_OPPORTUNITY":
            record["errors"].append(f"{team} opportunity missing/uncertified")
    if len(record["opportunity"]) != 2:
        record["errors"].append("missing two-team opportunity evidence")
    if any(r.get("calibration_status", "").startswith("CALIBRATED_HOLDOUT_VALIDATED")
           for r in records + residual):
        record["errors"].append("inherited stale calibration label")
    # Every accepted slate game must include its weather/coverage/player matchup report.
    matchup = meta.get("matchup_intelligence") or {}
    record["matchup_gate"] = matchup.get("gate", "MISSING")
    record["matchup_weather"] = (matchup.get("weather") or {}).get("status", "MISSING")
    record["matchup_gaps"] = {
        team: side.get("gaps", []) for team, side in (matchup.get("sides") or {}).items()
    }
    if matchup.get("schema") != "sim-v72-matchup-intelligence/1":
        record["errors"].append("missing matchup intelligence schema")
    if len(matchup.get("sides") or {}) != 2:
        record["errors"].append("matchup evidence missing one or both teams")
    for team, side in (matchup.get("sides") or {}).items():
        for key in ("coverage", "defensive_secondary", "pass_zones", "rushing_lanes",
                    "position_allowances", "quarterback", "passing_outlook",
                    "player_edge_hypotheses"):
            if key not in side:
                record["errors"].append(f"{team} matchup field missing: {key}")
    narrative = path.with_name(path.name.replace(".sim_v7.json", ".matchup.md"))
    record["matchup_report_file"] = str(narrative)
    if not narrative.is_file() or narrative.stat().st_size < 300:
        record["errors"].append("missing readable matchup report")
    # Missing current source data stays visible in matchup_gaps; never claim freshness.
    trigger=meta.get("orchestrator_trigger") or {}
    record["orchestrator_status"]=trigger.get("status","MISSING")
    if trigger.get("schema")!="sim-v73-game-trigger-checklist/1":
        record["errors"].append("missing one-shot orchestrator receipt")
    if len(trigger.get("teams") or {})!=2:
        record["errors"].append("missing both teams in game trigger")
    for team, trace in (trigger.get("teams") or {}).items():
        if (trace.get("last_five") or {}).get("team_games")!=5:
            record["errors"].append(f"{team}: missing five team-game opportunity samples")
        if "recent_five_target_share" not in (trace.get("checks") or {}):
            record["errors"].append(f"{team}: missing recent-five target share gate")
        # Missing personnel packages remain explicit, not defaulted to zero.
        pkg=(trace.get("checks") or {}).get("offense_personnel_packages") or {}
        if pkg.get("status") not in ("AVAILABLE","MISSING"):
            record["errors"].append(f"{team}: personnel evidence not classified")
    if any(not row.get("recent_five") for team in (matchup.get("sides") or {}).values()
           for row in team.get("player_edge_hypotheses",[])[:3]):
        record["errors"].append("missing recent five opportunity tracing in player edges")
    # Advanced sources must be captured for each offense without forging
    # PFF metrics or converting prior-season personnel into current season.
    advanced=meta.get("advanced_scouting") or {}
    record["advanced_source_status"]={}
    if len(advanced)!=2:
        record["errors"].append("missing two-team advanced scouting evidence")
    for team,sc in advanced.items():
        qb=(sc.get("qb") or {}).get("ngs") or {}
        personnel=sc.get("personnel") or {}
        line=sc.get("pass_protection") or {}
        record["advanced_source_status"][team]={
            "ngs_qb":qb.get("status"),"ngs_latest_week":qb.get("latest_week"),
            "personnel":personnel.get("status"),
            "pff_pass_blocking":line.get("status"),
            "receivers":len(sc.get("receivers") or {})}
        if qb.get("status") not in ("MEASURED_HISTORICAL","MISSING"):
            record["errors"].append(f"{team}: unclassified NGS QB metrics")
        if qb.get("status")=="MEASURED_HISTORICAL" and qb.get("latest_week",99)>11:
            record["errors"].append(f"{team}: NGS includes forbidden future week")
        if personnel.get("current_season_verified") is True:
            if (personnel.get("current_2026_source") !=
                "data/coverage/sharp_public_team_scouting_2026.json"
                or not personnel.get("current_2026_offense")):
                record["errors"].append(f"{team}: current personnel lacks 2026 Sharp provenance")
        elif personnel.get("status") not in ("HISTORICAL_ONLY","PARTIAL","MISSING"):
            record["errors"].append(f"{team}: unclassified prior personnel evidence")
        if line.get("status") not in ("MISSING_LICENSED_EXPORT",
                                      "MEASURED_LICENSED_EXPORT","MISSING_PLAYER_TEAM",
                                      "REJECTED_PROVENANCE","REJECTED_SCHEMA"):
            record["errors"].append(f"{team}: offensive-line source unclassified")
    if advanced and any("advanced_sources" not in side for side in
                        (matchup.get("sides") or {}).values()):
        record["errors"].append("advanced scouting missing from readable matchup source")
    calibration=meta.get("probability_calibration_gate") or {}
    record["probability_calibration"]={
        "eligible":calibration.get("eligible",False),
        "reasons":calibration.get("reasons",["MISSING_CALIBRATION_GATE"]),
        "artifact_engine":calibration.get("artifact_engine"),
        "bias_reweighting_mode":meta.get("bias_reweighting_mode"),
    }
    if calibration.get("eligible") is not False and meta.get("status")=="RESEARCH_ONLY_NOT_PROJECTION_READY":
        record["errors"].append("research output contains unexpected calibration promotion")
    if not calibration:
        record["errors"].append("missing calibration eligibility gate")
    for row in records+residual:
        if str(row.get("calibration_status","")).startswith("CALIBRATED_HOLDOUT_VALIDATED"):
            record["errors"].append("unearned calibrated probability label")
            break
    # A missing calibration map is an analytical gap, not proof the
    # research simulator failed to execute. Keep projection_ready=false.
    # Exact-book, exact-line odds comparison exists for each game, but
    # uncalibrated model output cannot claim a deployable EV edge.
    prices=meta.get("sportsbook_price_comparison") or {}
    separate=path.with_name(path.name.replace(".sim_v7.json",".fanduel_draftkings_prices.json"))
    record["book_pricing"]={
        "exists":separate.is_file(),
        "quotes":len(prices.get("quotes") or []),
        "model_calibrated":prices.get("calibrated"),
        "decision_counts":{},
    }
    if prices.get("schema")!="sim-v73-price-aware-research/1":
        record["errors"].append("missing FanDuel/DraftKings pricing engine")
    if not separate.is_file():
        record["errors"].append("missing separate FD/DK price receipt")
    for q in prices.get("quotes") or []:
        status=q.get("decision_status")
        cnt=record["book_pricing"]["decision_counts"]
        cnt[status]=cnt.get(status,0)+1
        if q.get("actionable_edge") is True:
            record["errors"].append("unvalidated actionable betting edge surfaced")
            break
        if q.get("book") not in ("fanduel","draftkings"):
            record["errors"].append("unrecognized price source")
            break
    if prices.get("actionable_bets")!=0:
        record["errors"].append("unvalidated betting recommendations detected")
    # A simulation that follows a backup's last-three starts instead of the
    # named game-day starter is NOT an accepted matchup projection.
    expected_qbs=(meta.get("game") or {}).get("starter_qbs") or {}
    game_teams={(meta.get("game") or {}).get("home"),(meta.get("game") or {}).get("away")}
    if set(expected_qbs)!=game_teams:
        record["errors"].append("incomplete named starter QB lock for both teams")
    for team,wanted in expected_qbs.items():
        team_players=(meta.get("players") or {}).get(team) or []
        starters=[p for p in team_players if p.get("role")=="QB"]
        if len(starters)!=1 or starters[0].get("name","").casefold()!=str(wanted).casefold():
            record["errors"].append(f"{team}: starting QB mismatch; wanted {wanted}")
            continue
        gsis=starters[0]["gsis"]
        gr_qb=next((r for r in (doc.get("unconditional_records") or [])
                    if r.get("method")=="gr" and r.get("market")=="pass_att"
                    and r.get("player_id")==gsis),None)
        if gr_qb is None or (gr_qb.get("distribution") or {}).get("mean",0)<5:
            record["errors"].append(f"{team}: GR starting QB replay near-zero passing attempts")
    # Independent orchestra acceptance enforces that every new analytics
    # module actually executed, not merely that the simulator wrote cells.
    try:
        from tools.verify_game_orchestra import evaluate as verify_orchestra
    except ModuleNotFoundError:
        # Support both python -m tools.verify_v72_slate and the legacy
        # python tools/verify_v72_slate.py script entrypoint.
        from verify_game_orchestra import evaluate as verify_orchestra
    orchestration=verify_orchestra(doc,narrative,separate)
    record["orchestra"]={
        "all_modules_triggered":orchestration["all_modules_triggered"],
        "executed_modules":orchestration["executed_modules"],
        "expected_modules":orchestration["expected_modules"],
        "missing_modules":orchestration["not_executed"],
        "module_receipts":orchestration["module_receipts"],
    }
    if not orchestration["all_modules_triggered"]:
        record["errors"].append(
            "orchestra modules omitted: "+", ".join(orchestration["not_executed"]))
    record["passed"] = not record["errors"]
    return record


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--n", type=int, default=100000)
    ap.add_argument("--summary", type=Path, required=True)
    a = ap.parse_args(argv)
    rows = [verify_one(a.dir / f"{gid}.sim_v7.json", a.n) for gid in a.games]
    body = {"schema": "sim-v72-slate-verification/1", "engine": ENGINE,
            "expected_games": len(a.games), "verified_games": sum(x["passed"] for x in rows),
            "trials_per_method_script": a.n, "projection_ready": False,
            "all_ok": all(x["passed"] for x in rows), "games": rows}
    a.summary.parent.mkdir(parents=True, exist_ok=True)
    a.summary.write_text(json.dumps(body, indent=2) + "\n")
    print(json.dumps({"all_ok": body["all_ok"], "verified": body["verified_games"],
                      "expected": body["expected_games"], "summary": str(a.summary),
                      "game_errors": {x.get("game_id",str(i)): x["errors"] for i,x in enumerate(rows) if x.get("errors")}}))
    return 0 if body["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
