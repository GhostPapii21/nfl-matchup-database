"""One-shot missing feed and calibration readiness inventory, derived from actual game outputs.

Never guesses provider entitlement, recent availability or model calibration.
Both MISSING and HISTORICAL_ONLY are visible. JSON is an execution audit,
not an automated retrieval or an instruction to bypass proprietary feeds.
"""
from __future__ import annotations
import argparse
import json
from collections import defaultdict
from pathlib import Path


def summarize(directory: Path, expected_games: list[str], weather_audit: dict | None = None):
    checks=defaultdict(lambda:{"available":[],"missing":[]})
    sources=defaultdict(lambda:{"available":[],"missing":[],"historical":[]})
    cutoffs=[]
    game_results=[]
    calibration={}
    missing_games=[]
    for game in expected_games:
        path=directory/(game+".sim_v7.json")
        if not path.is_file():
            missing_games.append(game)
            continue
        doc=json.loads(path.read_text())
        meta=doc.get("meta") or {}
        trigger=meta.get("orchestrator_trigger") or {}
        advanced=meta.get("advanced_scouting") or {}
        for team, item in (trigger.get("teams") or {}).items():
            label=game+":"+team
            for k, v in (item.get("checks") or {}).items():
                group=checks[k]["available" if v.get("status")=="AVAILABLE" else "missing"]
                group.append(label)
        for team, item in advanced.items():
            label=game+":"+team
            for src, raw in (
                ("pff_qb", (item.get("qb") or {}).get("pff") or {}),
                ("pff_offensive_line", item.get("pass_protection") or {}),
                ("sharp_2026", item.get("sharp_public_2026_offense") or {}),
                ("ngs_qb", (item.get("qb") or {}).get("ngs") or {}),
                ("personnel", item.get("personnel") or {}),
            ):
                status=raw.get("status") or "MISSING"
                bucket="available" if status in ("MEASURED_LICENSED_EXPORT","MEASURED_PUBLIC_2026") else (
                    "historical" if status in ("MEASURED_HISTORICAL","HISTORICAL_ONLY",
                                                "MEASURED_CURRENT_2026_WITH_2025_DEFENSE_RESPONSE")
                    else "missing")
                sources[src][bucket].append({"game_team":label,"status":status,
                                             "latest_week":raw.get("latest_week"),
                                             "source":raw.get("source")})
            for rid, p in (item.get("receivers") or {}).items():
                ngs=p.get("ngs") or {}
                pff=p.get("pff") or {}
                if ngs.get("status")=="MEASURED_HISTORICAL":
                    sources["ngs_receivers"]["historical"].append({
                        "game_team":label,"player_id":rid,
                        "latest_week":ngs.get("latest_week")})
                elif ngs.get("status")!="MEASURED_PUBLIC_2026":
                    sources["ngs_receivers"]["missing"].append({"game_team":label,"player_id":rid})
                if pff.get("status")!="MEASURED_LICENSED_EXPORT":
                    sources["pff_routes"]["missing"].append({
                        "game_team":label,"player_id":rid,"status":pff.get("status")})
        gate=meta.get("probability_calibration_gate") or {}
        calibration[game]={"eligible":gate.get("eligible",False),
                           "artifact_engine":gate.get("artifact_engine"),
                           "reasons":gate.get("reasons",["MISSING_CALIBRATION_GATE"])}
        cutoffs.append((game, (meta.get("game") or {}).get("cutoff")))
        game_results.append({"game_id":game,
                             "research_execution_status":meta.get("status"),
                             "calibrated":gate.get("eligible") is True})
    wx=weather_audit or {}
    return {
        "schema":"sim-v73-calibration-feeds-inventory/1",
        "expected_games":len(expected_games),
        "captured_games":len(game_results),
        "missing_games":missing_games,
        "calibration":calibration,
        "source_cutoffs":dict(cutoffs),
        "checks":{k:{"available":len(v["available"]),"missing":len(v["missing"]),
                     "missing_game_teams":v["missing"]} for k,v in sorted(checks.items())},
        "providers":{k:{"available":len(v["available"]),"missing":len(v["missing"]),
                        "historical":len(v["historical"]),
                        "missing_examples":v["missing"][:8],
                        "historical_examples":v["historical"][:6]}
                     for k,v in sorted(sources.items())},
        "weather_refresh":{"refreshed":wx.get("refreshed"),
                           "missing":[{"game_id":x.get("game_id"),"status":x.get("status"),
                                       "reason":x.get("reason")} for x in wx.get("games",[])
                                      if x.get("status")!="REFRESHED"]},
        "probability_ready":bool(game_results) and not missing_games and
            all(calibration[g]["eligible"] for g in calibration),
        "note":"Research-only execution is not proof of calibration; absence of detailed play-level or licensed sources is not a zero observation.",
    }


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--dir",type=Path,required=True)
    ap.add_argument("--games",nargs="+",required=True)
    ap.add_argument("--weather-audit",type=Path)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args(argv)
    weather=json.loads(args.weather_audit.read_text()) if args.weather_audit and args.weather_audit.is_file() else None
    result=summarize(args.dir,args.games,weather)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"captured_games":result["captured_games"],
                      "expected_games":result["expected_games"],
                      "probability_ready":result["probability_ready"],
                      "missing_checks":{k:v["missing"] for k,v in result["checks"].items() if v["missing"]},
                      "output":str(args.out)}))
    return 0 if result["captured_games"]==result["expected_games"] else 1


if __name__=="__main__":
    raise SystemExit(main())
