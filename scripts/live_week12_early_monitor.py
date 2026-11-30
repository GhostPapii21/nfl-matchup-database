"""Week 12 live PBP + pregame/market evidence + post-final research grading for early and late games.
Run every five minutes on 2026-11-29 using Render cron; does not require GitHub Actions.
Output is a per-run JSON stdout receipt plus local files. Persist files externally for archival.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.live_pbp import SB, SUM, get, plays_of, box_players, _nm, num, FIX
from tools.capture_market_books import capture_board
from tools.live_directional_audit import inspect as inspect_directional, EVENTS as DIRECTIONAL_EVENTS

ROOT = Path(__file__).resolve().parents[1]
DATE = "20261129"
GAMES = ("NO_CIN","NYG_IND","NYJ_MIA","ATL_MIN","TEN_JAX","BAL_HOU","NE_LAC","SEA_SF","WAS_ARI")
MARKETS = {"rec_yds":"yards_mean","receptions":"receptions_mean","targets":"targets_mean",
           "rush_yds":"yards_mean","carries":"carries_mean"}
UTC = timezone.utc

def pred_players(board):
    ret={}
    for side in board["sides"].values():
        team=side["offense"]
        for p in (side.get("opportunity") or {}).get("receivers") or []:
            if p.get("yards_mean") is not None:
                key=(team,_nm(p["player"]))
                ret.setdefault(key,{"team":team,"player":p["player"]})
                ret[key].update(rec_yds=p.get("yards_mean"),receptions=p.get("receptions_mean"),
                                targets=p.get("targets_mean"),pre_game=True)
        for p in (side.get("opportunity") or {}).get("rushers") or []:
            if p.get("yards_mean") is not None:
                key=(team,_nm(p["player"]))
                ret.setdefault(key,{"team":team,"player":p["player"]})
                ret[key].update(rush_yds=p.get("yards_mean"),carries=p.get("carries_mean"),pre_game=True)
    return ret

def snapshot(board_path):
    board=json.loads(board_path.read_text())
    pre=capture_board(board_path)
    return board,{"game_id":board["game"]["game_id"],"board_sha256":hashlib.sha256(board_path.read_bytes()).hexdigest(),
       "quote_status":pre["status"],"quote_count":pre["quote_count"],"captured_utc":pre["capture_observed_utc"],
       "kickoff_utc":pre["kickoff_utc"],"closing_price_locked":False,"opening_price_locked":False,
       "source":"dashboard pregame board, observation timestamp independent of audit time"}

def norm_person(name):
    import re, unicodedata
    ascii_name=unicodedata.normalize("NFKD",str(name or ""))
    ascii_name="".join(ch for ch in ascii_name if not unicodedata.combining(ch))
    return re.sub(r"(jr|sr|ii|iii|iv)$","",_nm(ascii_name))

def grade(board,box,state):
    preds=pred_players(board)
    known={(_nm(k[0]),norm_person(k[1])):v for k,v in box.items()}
    grade_rows=[];missed=[];unverified_missing_boxscore=[]
    for (team,nm),p in preds.items():
        matched=(_nm(team),norm_person(p["player"]))
        if matched not in known:
            unverified_missing_boxscore.append({"team":team,"player":p["player"],
                "reason":"NOT_IN_BOXSCORE_ACTIVE_STATUS_UNVERIFIED",
                "warning":"Do not score absent player as verified zero; may be inactive/traded/no stat"})
            continue
        x=known[matched]
        vals={"rec_yds":num(x.get("rec_yds")),"receptions":num(x.get("receptions")),
              "targets":num(x.get("targets")),"rush_yds":num(x.get("rush_yds")),
              "carries":num(x.get("carries"))}
        for market in ("targets","receptions","rec_yds","carries","rush_yds"):
            projected=p.get(market)
            if projected is None:continue
            actual=vals[market];err=actual-float(projected)
            grade_rows.append({"team":team,"player":p["player"],"market":market,
                               "projected":round(float(projected),2),"actual":actual,
                               "error":round(err,2),"absolute_error":round(abs(err),2),
                               "status":"FINAL" if state=="post" else "IN_PROGRESS_NOT_GRADED",
                               "warning":"Pregame board projection, not updated injury-override research replay"})
    starters={norm_person(n) for n in (board.get("game",{}).get("listed_qbs") or {}).values()}
    projected_names={(t,norm_person(p["player"])) for (t,_),p in preds.items()}
    for (team,name),v in box.items():
        if (team,norm_person(name)) in projected_names or norm_person(name) in starters: continue
        if any(num(v.get(k))>0 for k in ("receptions","rush_yds","rec_yds","targets")):
            missed.append({"team":team,"player":name,"receptions":num(v.get("receptions")),
                           "targets":num(v.get("targets")),"rec_yds":num(v.get("rec_yds")),
                           "rush_yds":num(v.get("rush_yds")),"reason":"Produced without baseline individual projection"})
    final=state=="post"
    out={"status":"FINAL_GRADED" if final else "LIVE_NOT_GRADED",
         "baseline":"pregame dashboard opportunity projections (not injury-adjusted V7.3 replay)",
         "model_projections_validated":False,"grade_rows":grade_rows,
         "missed_players":missed,"unverified_missing_boxscore_players":unverified_missing_boxscore,
         "final":final,"roster_gate":"INCOMPLETE_NO_OFFICIAL_ACTIVE_SNAP_CERTIFICATION",
         "missing_player_policy":"EXCLUDED_FROM_MAE_NOT_ASSUMED_ZERO"}
    if final:
        out["mae_by_market"]={k:round(sum(r["absolute_error"] for r in grade_rows if r["market"]==k)/
                                      max(1,sum(r["market"]==k for r in grade_rows)),2)
                               for k in ("receptions","rec_yds","rush_yds","targets","carries")}
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--date",default=DATE)
    ap.add_argument("--out",type=Path,default=ROOT/"research/live_2026_w12")
    ap.add_argument("--force",action="store_true")
    ap.add_argument("--emit-full-plays",action="store_true",
                    help="Emit full snapshot in stdout for Render log-only archival")
    a=ap.parse_args()
    now=datetime.now(UTC)
    if (now.astimezone(ZoneInfo("America/New_York")).strftime("%Y%m%d")!=a.date and not a.force):
        print(json.dumps({"status":"NOT_DUE","utc":now.isoformat()}));return 0
    from datetime import datetime as _dt
    try: slate_iso=_dt.strptime(a.date, "%Y%m%d").strftime("%Y-%m-%d")
    except ValueError:
        ap.error("--date must be YYYYMMDD")
    games=[]
    for board_path in sorted((ROOT/"dashboard/data").glob("2026_*.json")):
        try:
            board=json.loads(board_path.read_text())
            if board["game"]["date"] == slate_iso:
                games.append((board["game"]["game_id"], board["game"]["away"]+"_"+board["game"]["home"],board_path))
        except (OSError,KeyError,ValueError):
            continue
    if not games:
        print(json.dumps({"status":"REFUSED_NO_BOARDS","slate":slate_iso}));return 3
    try:events=get(SB.format(d=a.date)).get("events") or []
    except Exception as e:
        print(json.dumps({"status":"FETCH_FAILED","type":type(e).__name__}));return 2
    by={}
    for e in events:
        co=e["competitions"][0]
        teams={c["homeAway"]:FIX.get(c["team"]["abbreviation"],c["team"]["abbreviation"]) for c in co["competitors"]}
        gid=f"{teams['away']}_{teams['home']}"
        by[gid]=e
    receipt={"schema":"week12-live-pbp-grade/1","audit_utc":now.isoformat(),
             "games_expected":len(games),"slate_date":slate_iso,"source_branch":"ops/dooe-trigger-integration-20261130","games":[],"pregame_pricing_certified_close":False,
             "persistent_file_archive":"LOCAL_ONLY_REQUIRES_EXTERNAL_PERSISTENCE"}
    a.out.mkdir(parents=True,exist_ok=True)
    for full_id,gid,boardfile in games:
        e=by.get(gid)
        if not e or not boardfile.is_file():
            receipt["games"].append({"game":gid,"status":"MISSING_GAME_OR_BOARD"});continue
        board,pre=snapshot(boardfile)
        co=e["competitions"][0];state=co["status"]["type"]["state"]
        event_id=e["id"]
        row={"game":gid,"event_id":event_id,"state":state,"pregame":pre}
        if state=="pre":
            row.update(status="NOT_STARTED");receipt["games"].append(row);continue
        try:
            summary=get(SUM.format(e=event_id))
            plays=plays_of(summary);box=box_players(summary)
            scores={c["homeAway"]:c.get("score") for c in co["competitors"]}
            g=grade(board,box,state)
            dest=a.out/full_id;dest.mkdir(exist_ok=True)
            (dest/"plays.jsonl").write_text("".join(json.dumps(p,ensure_ascii=True)+"\n" for p in plays))
            (dest/"box.json").write_text(json.dumps({f"{t}|{n}":v for (t,n),v in box.items()},indent=2)+"\n")
            (dest/"vs_pregame.json").write_text(json.dumps(g,indent=2)+"\n")
            (dest/"event.json").write_text(json.dumps({"game":gid,"state":state,"scores":scores,
               "plays":len(plays),"last_play":plays[-1] if plays else None,"timestamp":now.isoformat()},indent=2)+"\n")
            if gid in DIRECTIONAL_EVENTS:
                directional=inspect_directional(summary,gid)
                (dest/"directional_defense.json").write_text(json.dumps(directional,indent=2)+"\n")
                row["directional_status"]=directional["confidence"]
                row["directional_plays"]=directional["plays"]
            if state=="post":
                (dest/"postgame_grade.json").write_text(json.dumps(g,indent=2)+"\n")
            row.update(status=g["status"],score=scores,plays=len(plays),last_sequence=plays[-1]["seq"] if plays else None,
                       missed_players=g["missed_players"][:12],
                       grade_count=len(g["grade_rows"]) if state=="post" else 0,
                       mae_by_market=g.get("mae_by_market"),
                       playbyplay_source="ESPN summary drives, current and previous")
            if a.emit_full_plays:
                # One JSONL event per play avoids max-log-line truncation and keeps
                # stable play IDs for deduplicating repeated five-minute polls.
                for play in plays:
                    print(json.dumps({"event":"NFL_PBP","game":gid,"event_id":event_id,
                                      "captured_utc":now.isoformat(),"play":play},
                                     separators=(",",":"),ensure_ascii=True),flush=True)
        except Exception as ex:
            row.update(status="GAME_CAPTURE_FAILED",error_type=type(ex).__name__)
        receipt["games"].append(row)
    receipt["games_captured"]=sum(x["status"] in ("FINAL_GRADED","LIVE_NOT_GRADED") for x in receipt["games"])
    receipt["final_graded"]=sum(x["status"]=="FINAL_GRADED" for x in receipt["games"])
    (a.out/"_monitor_receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,separators=(",",":"),ensure_ascii=True))
    return 0 if all(g["status"] in ("FINAL_GRADED","LIVE_NOT_GRADED","NOT_STARTED") for g in receipt["games"]) else 3
if __name__=="__main__":sys.exit(main())
