"""Current-engine historical replay preflight, leakage/audit gates (no fake passes).

Only source files verified on disk count. Historical model predictions may be
replayed with date-only game cutoffs. For a *betting probability certificate*,
game-level snapshot provenance and actual pregame bookmaker line times must be
verified; a final historical game outcome cannot serve as a pregame feature.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, date, timezone, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ENGINE_PATH=ROOT/"engines/sim_v7/engine.py"
MANIFEST=ROOT/"engines/spatial/DATA_MANIFEST.json"
GRADE_INDEX=ROOT/"grading/FINAL_GAME_GRADE_INVENTORY_20261130.json"
SOURCES={
 "pbp_2024":"data/historical/nflverse/play_by_play_2024.parquet",
 "pbp_2025":"fixtures/week8/phase_walk/src/pbp25.parquet",
 "pbp_2026_frozen":"data/historical/nflverse/pbp_2026_w1_11_pulled_20261124T1717ET.parquet",
 "pbp_2026_updated":"data/historical/nflverse/pbp_2026_w1_12_pulled_20261130T0230Z.parquet",
 "players":"fixtures/players.parquet",
 "snaps_2024":"data/historical/nflverse/snap_counts_2024.parquet",
 "snaps_2025":"data/historical/nflverse/snaps_2025.parquet",
 "snaps_2026":"data/historical/nflverse/snaps_2026_w1_12_pulled_20261130T0230Z.parquet",
 "ftn_2025":"data/historical/nflverse/charting/ftn_charting_2025.parquet",
 "ftn_2026":"data/historical/nflverse/charting/ftn_charting_2026.parquet",
 "ngs_receiving":"data/historical/nflverse/charting/ngs_receiving.parquet",
 "roster_weekly_2026":"data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261130T0230Z.parquet",
}
def digest(path:Path)->str:
    sha=hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda:fh.read(1024*1024),b""):
            sha.update(block)
    return sha.hexdigest()

def extract_engine_version():
    import ast
    tree=ast.parse(ENGINE_PATH.read_text())
    for v in tree.body:
        if isinstance(v,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="ENGINE_VERSION" for t in v.targets):
            return ast.literal_eval(v.value)
    raise RuntimeError("Current engine version not available")

def run_source_audit():
    manifest={str(x["file"]):x for x in json.loads(MANIFEST.read_text())}
    result={}
    for label,rel in SOURCES.items():
        path=ROOT/rel
        if not path.is_file():
            result[label]={"path":rel,"status":"MISSING","manifest_hash_verified":False}
            continue
        entry=manifest.get(rel)
        actual=digest(path)
        expected=entry.get("sha256") if entry else None
        result[label]={"path":rel,"size_bytes":path.stat().st_size,"sha256":actual,
                       "manifest_sha256":expected,"manifest_hash_verified":bool(expected and actual==expected),
                       "status":"HASH_VERIFIED" if expected and actual==expected else
                               "HASH_MISMATCH" if expected else "PRESENT_NOT_MANIFESTED"}
    return result

def game_id_season(game_id):
    match=re.match(r"^(20\d{2})_(\d{1,2})_[A-Za-z]{2,4}_[A-Za-z]{2,4}$",game_id)
    return int(match.group(1)) if match else None

def historical_board_audit(game_id):
    path=ROOT/"dashboard"/"data"/f"{game_id}.json"
    if not path.is_file():
        return {"game_id":game_id,"board_status":"MISSING","pregame_snapshot_certified":False}
    doc=json.loads(path.read_text())
    game=doc.get("game") or {}
    game_day=game.get("date")
    if not game_day:
        return {"game_id":game_id,"board_status":"NO_GAME_DATE","pregame_snapshot_certified":False}
    try: date.fromisoformat(game_day)
    except (ValueError,TypeError):
        return {"game_id":game_id,"board_status":"INVALID_GAME_DATE","pregame_snapshot_certified":False}
    # Both fields must be before game day (conservatively excludes same-day
    # prekickoff records when no provable local kickoff timestamp exists).
    candidate_stamps={
        "board_generated_utc":doc.get("generated_utc"),
        "board_built_utc":doc.get("board_built_utc"),
        "book_retrieved_utc":(doc.get("books") or {}).get("retrieved_utc")
    }
    parsed={}
    for key,val in candidate_stamps.items():
        if not val:parsed[key]=None;continue
        try:parsed[key]=datetime.fromisoformat(str(val).replace("Z","+00:00")).date().isoformat()
        except ValueError:parsed[key]="INVALID"
    predated=bool(parsed.get("board_generated_utc") and parsed["board_generated_utc"]<game_day and
        parsed.get("board_built_utc") and parsed["board_built_utc"]<game_day)
    book_ok=bool(parsed.get("book_retrieved_utc") and parsed["book_retrieved_utc"]<game_day)
    # Even a correctly timestamped book retrieval may not prove each quote's
    # originating timestamp. Therefore cert remains false without signatures.
    return {"game_id":game_id,"season":game_id_season(game_id),"game_date":game_day,
        "board_status":"PREDATES_GAME_DATE" if predated else "UNVERIFIED_OR_POSTGAME_BOARD",
        "observed_dates":parsed,"snapshot_predates_game_date":predated,
        "book_capture_predates_game_date":book_ok,
        "book_quote_individual_last_update_certified":False,
        "pregame_snapshot_certified":False,
        "board_sha256":digest(path),
        "postgame_result_field_present":"result" in doc}

def audit():
    sources=run_source_audit()
    grade=json.loads(GRADE_INDEX.read_text())
    games=sorted({z["game_id"] for z in grade["fully_archived"]+grade["summary_only"]})
    boards=[historical_board_audit(x) for x in games]
    years={}
    for yr in (2024,2025,2026):
        selected=[q for q in boards if q.get("season")==yr]
        pbp=sources["pbp_2026_updated" if yr==2026 else "pbp_"+str(yr)]
        years[str(yr)]={
            "grading_inventory_games":len(selected),
            "historical_pbp_status":pbp["status"],
            "model_replay_inputs_possible":pbp["status"] in ("HASH_VERIFIED","PRESENT_NOT_MANIFESTED"),
            "committed_pregame_boards_dated_before_game":sum(q.get("snapshot_predates_game_date") is True for q in selected),
            "independently_verified_book_quote_snapshots":0}
    missing=[k for k,v in sources.items() if v["status"] in ("MISSING","HASH_MISMATCH")]
    replay_input_ready=all(sources[k]["status"] in ("HASH_VERIFIED","PRESENT_NOT_MANIFESTED")
        for k in ("pbp_2024","pbp_2025","pbp_2026_updated","players"))
    # No claims of 100% pregame replay without exact historical boards.
    return {"schema":"historical_v733_replay_preflight/1",
        "audited_at_utc":datetime.now(timezone.utc).isoformat(),
        "current_engine":extract_engine_version(),
        "seasons":[2024,2025,2026],"sources":sources,
        "grades_in_inventory":len(games),"complete_grades":len(grade["fully_archived"]),
        "summary_only":len(grade["summary_only"]),"years":years,
        "board_audits":boards,"missing_or_hash_mismatch_sources":missing,
        "basic_pbp_player_replay_inputs_ready":replay_input_ready,
        "certification_status":"NOT_CERTIFIED_UNTIL_CHRONOLOGICAL_HOLDOUT",
        "rules":{"only_history_before_game":True,"game_cutoff_exclusive":True,
                 "no_postgame_board_features":True,"never_infer_archived_book_update_from_retrieval":True,
                 "untouched_final_holdout_required":True,"market_by_market_validation":True},
        "notes":["Past games may be replayed using today's engine so long as as-of data is truly pregame.",
                 "Game results and future opponent personnel must never enter features.",
                 "Potential player markets can be backtested with final stat labels; betting ROI needs historical real quotes.",
                 "A completed simulation cannot substitute for current-version probability calibration."]}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path)
    a=p.parse_args(argv)
    x=audit()
    if a.out:
        a.out.parent.mkdir(parents=True,exist_ok=True)
        a.out.write_text(json.dumps(x,indent=2)+"\n")
    print("HISTORICAL_REPLAY_PREFLIGHT="+json.dumps(x,separators=(",",":")))
    print("HISTORICAL_REPLAY_GATE="+json.dumps({k:x[k] for k in
        ("current_engine","grades_in_inventory","basic_pbp_player_replay_inputs_ready",
         "missing_or_hash_mismatch_sources","certification_status")}))
    return 0
if __name__=="__main__":raise SystemExit(main())
