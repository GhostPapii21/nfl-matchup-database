"""Immutable one-day noon ET sportsbook freeze with user-approved 6h age cap.

Quote validity means timestamped source, known bookmaker, time before freeze
and no more than six hours old. It does NOT establish an authorized API,
market availability for betting, a true opening line, or CLV.
"""
from __future__ import annotations
import argparse,hashlib,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from engines.sim_v7.market_clv_archive import board_quotes
from engines.sim_v7.market_clv import _dt

ALLOWED=("fanduel","draftkings","betmgm","bet365","pinnacle","circasports")
NOON_ET=datetime(2026,11,29,12,0,tzinfo=ZoneInfo("America/New_York"))
NOON_UTC=NOON_ET.astimezone(timezone.utc)
MAX_AGE=timedelta(hours=6)
def sha(b):return hashlib.sha256(b).hexdigest()

def evaluate(board_files,now=None,slate="2026-11-29",expected_games=None):
    # Explicit expected game count avoids silently accepting a partial slate.
    if expected_games is None:
        expected_games = 10 if slate=="2026-11-29" else None
    if expected_games is None or expected_games < 1:
        raise ValueError("REFUSED_EXPECTED_GAMES_REQUIRED")
    noon_utc = NOON_UTC if slate=="2026-11-29" else datetime.fromisoformat(slate+"T12:00:00").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
    now=now or datetime.now(timezone.utc)
    # Protect an actual noon lock from being forged at 10AM, or re-labeled later.
    if now<noon_utc:raise ValueError("REFUSED_NOT_YET_NOON")
    if now>noon_utc+timedelta(minutes=45):
        raise ValueError("REFUSED_OUTSIDE_NOON_CAPTURE_WINDOW")
    out={"schema":("nfl-noon-2026-11-29-bookmark-lock/1" if slate=="2026-11-29" else "nfl-noon-bookmark-lock/2"),"slate":slate,"expected_games":expected_games,
         "locked_at_utc":now.isoformat(),
         "requested_target_time_utc":noon_utc.isoformat(),
         "max_age_hours":6,
         "user_defined_quote_age_policy":"up_to_six_hours_at_lock",
         "official_provider_auth_verified":False,
         "closing_line_verified":False,
         "probability_calibrated":False,
         "games":[]}
    seen=set()
    for path in sorted(board_files):
        raw=Path(path).read_bytes()
        board=json.loads(raw)
        game=board.get("game") or {}
        if game.get("date")!=slate:continue
        gid=game["game_id"]
        if gid in seen:raise ValueError("duplicate game id")
        seen.add(gid)
        valid=[];rejected=[]
        for q in board_quotes(board):
            observed=_dt(q.get("captured_utc"))
            updated=_dt(q.get("book_last_update_utc"))
            # Bookmaker last-update time is the freshness clock, not the
            # board file's potentially newer collection timestamp.
            verified=(q.get("book") in ALLOWED and observed is not None
                      and updated is not None and updated<=observed
                      and updated<=now and now-updated<=MAX_AGE
                      and observed<=now)
            item=dict(q,source_age_hours=round((now-updated).total_seconds()/3600,3)
                      if updated else None)
            if verified:valid.append(item)
            else:rejected.append(item)
        out["games"].append({"game_id":gid,"board_sha256":sha(raw),
                             "captured_quote_count":len(valid),
                             "rejected_quote_count":len(rejected),
                             "eligible_quotes":valid,
                             "market_validity":"ACCEPTED_TIMESTAMPED_QUOTES_ONLY" if valid else "NO_VERIFIED_FRESH_QUOTES",
                             "rejected_source_count":len(rejected)})
    out["games_present"]=len(out["games"])
    out["games_with_eligible_quotes"]=sum(bool(g["eligible_quotes"]) for g in out["games"])
    out["eligible_quote_rows"]=sum(g["captured_quote_count"] for g in out["games"])
    out["status"]="COMPLETE_TIMESTAMPED_LOCK" if out["games_present"]==expected_games and out["games_with_eligible_quotes"]==expected_games else "INCOMPLETE_FRESHNESS_OR_GAME_COVERAGE"
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--boards",type=Path,default=Path("dashboard/data"))
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--slate",default="2026-11-29")
    ap.add_argument("--expected-games",type=int)
    ap.add_argument("--force-test-now",type=str,help="Test only. Never use for production lock")
    a=ap.parse_args()
    now=_dt(a.force_test_now) if a.force_test_now else datetime.now(timezone.utc)
    r=evaluate(a.boards.glob("2026_*.json"),now,slate=a.slate,expected_games=a.expected_games)
    if a.out.exists():raise FileExistsError("noon lock already exists")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(r,indent=2,sort_keys=True)+"\n").encode()
    a.out.write_bytes(raw)
    print(json.dumps({"status":r["status"],"games":r["games_present"],
                      "fresh_games":r["games_with_eligible_quotes"],
                      "rows":r["eligible_quote_rows"],
                      "sha256":sha(raw)}))
    return 0 if r["status"]=="COMPLETE_TIMESTAMPED_LOCK" else 2
if __name__=="__main__":raise SystemExit(main())
