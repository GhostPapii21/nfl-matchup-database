"""Every-game execution contract for the complete NFL research orchestra.

A module that was never called is NOT equivalent to one whose source was
actually checked and unavailable. Execution receipts distinguish omitted
modules, attempted but missing evidence, and measured data. One game requires
all modules to have generated provenance; being complete does not certify
betting probabilities, live odds, or proprietary source entitlement.
"""
from __future__ import annotations

import json
from pathlib import Path

MODULES=(
    "game_config_and_starters", "simulation_three_methods",
    "defensive_opportunity", "weather_context", "matchup_intelligence",
    "advanced_qb_line_personnel", "ngs_receivers_routes",
    "qb_contact_target_response", "ftn_blitz_read_checkdowns",
    "market_book_comparison", "historical_market_priors",
    "probability_calibration_gate", "team_execution_checks",
)
VALID=("EXECUTED", "EXECUTED_WITH_SOURCE_GAPS", "BLOCKED_MISSING_SOURCE")

def evaluate(doc:dict, report:Path|None=None, price:Path|None=None) -> dict:
    meta=doc.get("meta") or {}
    game=meta.get("game") or {}
    gid=game.get("game_id")
    teams={game.get("home"),game.get("away")}
    statuses={}
    failures=[]
    def add(key,present,source_status="EXECUTED",note=""):
        if not present:
            statuses[key]={"status":"NOT_EXECUTED_OR_MISSING","note":note}
            failures.append(key)
        else:
            statuses[key]={"status":source_status,"note":note}

    starters=game.get("starter_qbs") or {}
    add("game_config_and_starters",
        bool(gid) and set(starters)==teams and len(teams)==2,
        note="Named starting QB for each offense; no silent backup replacement")
    records=doc.get("records") or []
    residual=doc.get("residual_records") or []
    cells={(x.get("method"),x.get("scenario")) for x in records+residual if x.get("market")=="total_points"
           and x.get("execution_status")=="OK"}
    expected={(m,s) for m in ("mc","bias","gr")
              for s in ("favorite_controls","competitive","underdog_chases","residual")}
    add("simulation_three_methods",expected.issubset(cells),
        note="3 methods x 4 scenarios; trial counts separately checked by slate verifier")

    defense=meta.get("defensive_integration") or {}
    add("defensive_opportunity",set(defense)==teams and
        all((defense[t] or {}).get("opportunity") for t in teams))

    matchup=meta.get("matchup_intelligence") or {}
    weather=(matchup.get("weather") or {})
    add("weather_context",bool(weather.get("status")),
        "EXECUTED" if weather.get("status")=="MEASURED_FORECAST" else "EXECUTED_WITH_SOURCE_GAPS",
        "Source may be stale; no implied simulation weather adjustment")

    add("matchup_intelligence",
        matchup.get("schema")=="sim-v72-matchup-intelligence/1"
        and set((matchup.get("sides") or {}))==teams,
        note="Secondary, coverage, run/pass allowances, red zone, quarter and QB hypotheses")

    advanced=meta.get("advanced_scouting") or {}
    add("advanced_qb_line_personnel",
        set(advanced)==teams and all("pass_protection" in advanced[t] and
                                     "personnel" in advanced[t] and
                                     "qb" in advanced[t] for t in teams),
        note="Source may be unlicensed, missing, or stale; must preserve source status")

    ngs=meta.get("ngs_route_matchups") or {}
    ngs_ok=(ngs.get("schema")=="sim-v73-ngs-route-defender-audit/1"
            and ngs.get("game_id")==gid and set((ngs.get("teams") or {}))==teams
            and all("receivers" in ngs["teams"][t] and
                    "route_to_defender_matching_status" in ngs["teams"][t] for t in teams))
    add("ngs_receivers_routes",ngs_ok,
        "EXECUTED_WITH_SOURCE_GAPS" if ngs.get("measured_receiver_defender_assignments_available") is not True
        else "EXECUTED",
        "Public NGS aDOT/separation not play-level route or CB matchups")

    contact=meta.get("qb_disruption_targets") or {}
    add("qb_contact_target_response",
        contact.get("schema")=="sim-v73-qb-contact-target-diagnostics/1"
        and contact.get("game_id")==gid
        and set((contact.get("quarterbacks") or {}))==teams,
        "EXECUTED_WITH_SOURCE_GAPS",
        "qb_hit is a measured hit indicator, not all pressures")

    ftn=meta.get("ftn_blitz_target_profiles") or {}
    checked=(ftn.get("schema")=="sim-v73-ftn-blitz-checkdown-profile/1"
             and ftn.get("game_id")==gid and isinstance(ftn.get("source_receipts"),list)
             and set((ftn.get("qbs") or {}))==teams
             and ftn.get("status") not in (None,"UNAVAILABLE"))
    if checked and ftn.get("play_level_blitz"):
        # All executed FTN samples require exact game/play joins, valid blitzer
        # counts, and a stated cutoff. Do not accept missing-play success.
        checked=all(
            item.get("ftn_play_join_missing")==0 and
            item.get("invalid_blitzer_count")==0 and
            item.get("season_week_exclusive") is not None
            for q in ftn["qbs"].values() for item in q.get("by_season",[]))
        checked=checked and all(q.get("status") in ("MEASURED","NO_MATCHED_OR_INCOMPLETE_CHARTING")
                                for q in ftn["qbs"].values())
    add("ftn_blitz_read_checkdowns",checked,
        "EXECUTED" if ftn.get("status")=="MEASURED_FTN_PRE_GAME_BLITZ_CHECKDOWNS"
        else "BLOCKED_MISSING_SOURCE",
        "Blitz and CHK are charted; pressure and zone/man-by-play absent")

    books=meta.get("sportsbook_price_comparison") or {}
    add("market_book_comparison",
        books.get("schema")=="sim-v73-price-aware-research/1"
        and isinstance(books.get("quotes"),list) and
        price is not None and price.is_file(),
        "EXECUTED_WITH_SOURCE_GAPS" if books.get("actionable_bets")!=0 or
        any(q.get("decision_status")!="NO_ACTION_UNCALIBRATED" for q in books.get("quotes",[]))
        else "EXECUTED",
        "Quoting engine executed; freshness and authenticated odds are separate checks")

    hist=meta.get("historical_market_trends") or {}
    recent=meta.get("historical_market_trends_recent3") or {}
    add("historical_market_priors",
        hist.get("completed_regular_games",0)>0 and recent.get("completed_regular_games",0)>0
        and hist.get("forecast_season")==recent.get("forecast_season"),
        note="Prior seasons only, historic rates NOT directly applied as unvalidated odds adjustment")

    cal=meta.get("probability_calibration_gate") or {}
    add("probability_calibration_gate",
        isinstance(cal.get("eligible"),bool) and isinstance(cal.get("reasons"),list),
        "EXECUTED_WITH_SOURCE_GAPS" if not cal.get("eligible") else "EXECUTED",
        "Uncalibrated remains research only; no certification by execution alone")

    trig=meta.get("orchestrator_trigger") or {}
    add("team_execution_checks",
        trig.get("schema")=="sim-v73-game-trigger-checklist/1"
        and set((trig.get("teams") or {}))==teams
        and all(isinstance(trig["teams"][t].get("checks"),dict)
                and len(trig["teams"][t]["checks"])>=20 for t in teams),
        note="Every source present or explicitly listed as unavailable")

    add("readable_narrative_report",
        report is not None and report.is_file() and
        report.stat().st_size>=300 and
        all(s in report.read_text() for s in (
            "Next Gen Stats receiver routes",
            "QB disruption response",
            "FTN-charted checkdowns")),
        note="Must include routes, QB contact, actual blitz/checkdown breakdown")

    bad=[key for key,x in statuses.items() if x["status"]=="NOT_EXECUTED_OR_MISSING"]
    return {"schema":"sim-v73-orchestra-execution/1","game_id":gid,
            "expected_modules":len(statuses),"executed_modules":len(statuses)-len(bad),
            "not_executed":bad,
            "all_modules_triggered":not bad,
            "full_data_available":not bad and all(
                v["status"]=="EXECUTED" for v in statuses.values()),
            "projection_ready":False,
            "module_receipts":statuses}

def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--file",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    doc=json.loads(a.file.read_text())
    result=evaluate(doc,a.file.with_name(a.file.name.replace(".sim_v7.json",".matchup.md")),
                    a.file.with_name(a.file.name.replace(".sim_v7.json",".fanduel_draftkings_prices.json")))
    if a.out.exists():raise FileExistsError("do not overwrite past execution evidence")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in (
        "game_id","all_modules_triggered","executed_modules","expected_modules","not_executed")}))
    return 0 if result["all_modules_triggered"] else 3
if __name__=="__main__":raise SystemExit(main())
