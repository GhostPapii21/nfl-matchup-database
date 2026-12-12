"""Safely attempt fresh FanDuel/DraftKings sportsbook quotes for Sunday boards.

Uses the existing public direct scraper (pregame.sportsbooks); access
refusals and timeouts are reported, never bypassed. Only a fresh
same-line paired quote from the existing direct_books validator is copied
to the game board. Original board quotes survive as stale research data,
not current prices. Never rewrites dates to make prices appear fresh.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# When invoked as python tools/refresh_fanduel_draftkings.py, sys.path[0]
# is tools/, not the repository root. Support both script and module entrypoints.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pregame import direct_books as DB

BOOKS=("fanduel","draftkings","betmgm","pinnacle")


def _dt(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z","+00:00")).astimezone(timezone.utc)
    except (TypeError,ValueError,AttributeError):return None


def update_board(board_path: Path, *, now=None, fetch_audit=None) -> dict:
    now=now or datetime.now(timezone.utc)
    board=json.loads(board_path.read_text())
    game=board.get("game") or {}
    gid=game.get("game_id")
    if not gid:return {"game_id":None,"status":"REJECTED_NO_GAME_ID"}
    home,away=game.get("home"),game.get("away")
    if not home or not away:return {"game_id":gid,"status":"REJECTED_TEAMS"}
    kickoff=_dt((board.get("weather") or {}).get("kickoff_utc"))
    if kickoff is None or now>=kickoff:
        return {"game_id":gid,"status":"REFUSED_MISSING_OR_PAST_KICKOFF","updated":0}
    source=DB.books_block(gid,home,away,BOOKS)
    if not source:return {"game_id":gid,"status":"NO_DIRECT_PAIRS","updated":0}
    block=board.setdefault("books",{})
    existing=block.setdefault("markets",{})
    updated=[]
    failures={}
    for market_key,market in source["markets"].items():
        for book in BOOKS:
            quote=(market.get("books") or {}).get(book)
            if not quote:continue
            t=_dt(quote.get("last_update"))
            if t is None or t>now or t>=kickoff or now-t>timedelta(hours=6):
                failures[f"{market_key}:{book}"]="STALE_OR_INVALID_TIMESTAMP"
                continue
            if not quote.get("prices") or (quote.get("line") is None and market_key!="moneyline"):
                failures[f"{market_key}:{book}"]="MISSING_LINE_OR_PRICES"
                continue
            previous=(existing.get(market_key) or {}).get("books",{}).get(book) or {}
            pt=_dt(previous.get("last_update"))
            if pt is not None and t<pt:
                failures[f"{market_key}:{book}"]="OLDER_THAN_EXISTING"
                continue
            dest=existing.setdefault(market_key,{"sides":market.get("sides"),"books":{}})
            dest.setdefault("books",{})[book]=quote
            updated.append({"market":market_key,"book":book,
                            "line":quote["line"],"timestamp":quote["last_update"],
                            "source":quote.get("source")})
    if updated:
        book_times={}
        for mk in existing.values():
            for name in BOOKS:
                q=(mk.get("books") or {}).get(name) or {}
                stamp=_dt(q.get("last_update"))
                if stamp and (name not in book_times or stamp>book_times[name]):
                    book_times[name]=stamp
        block.setdefault("book_retrieved_utc",{}).update(
            {name:stamp.isoformat() for name,stamp in book_times.items()})
        # Never overwrite block.retrieved_utc with a new fresh time when
        # other sportsbook feeds used for an overall gate are old.
        block["fd_dk_refresh"]={"captured_at_utc":now.isoformat(),
                                "updated_quotes":len(updated),
                                "required_books":list(BOOKS),
                                "status":"PARTIAL_OR_COMPLETE"}
        board_path.write_text(json.dumps(board,indent=2)+"\n")
    return {"game_id":gid,"status":"UPDATED" if updated else "NO_NEW_VALID_PAIRS",
            "updated":len(updated),"updated_quotes":updated,
            "reject_counts":len(failures),
            "rejected_examples":dict(list(failures.items())[:12]),
            "direct_fetch_status":(fetch_audit or {}).get("status")}


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--slate",required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--fetch",action="store_true")
    ap.add_argument("--fetch-timeout",type=int,default=210)
    args=ap.parse_args(argv)
    root=Path(__file__).resolve().parents[1]
    log={"status":"NOT_REQUESTED"}
    if args.fetch:
        cmd=[sys.executable,"-m","pregame.sportsbooks"]
        try:
            completed=subprocess.run(cmd,cwd=root,timeout=args.fetch_timeout,
                                     capture_output=True,text=True,check=False)
            log={"status":"EXIT_"+str(completed.returncode),
                 "stdout":completed.stdout[-3000:],
                 "stderr":completed.stderr[-1500:]}
        except subprocess.TimeoutExpired:
            log={"status":"TIMEOUT","timeout_seconds":args.fetch_timeout}
        except OSError as e:
            log={"status":"FETCH_FAILED","reason":type(e).__name__}
    rows=[]
    for p in sorted((root/"dashboard"/"data").glob("2026_*.json")):
        try:date=json.loads(p.read_text()).get("game",{}).get("date")
        except (OSError,ValueError):continue
        if date==args.slate:
            rows.append(update_board(p,fetch_audit=log))
    doc={"schema":"sim-v73-fanduel-draftkings-refresh/1",
         "slate":args.slate,"fetch":log,"games":rows,
         "games_updated":sum(r.get("updated",0)>0 for r in rows),
         "quotes_updated":sum(r.get("updated",0) for r in rows),
         "projection_ready":False}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(doc,indent=2)+"\n")
    print(json.dumps({"games":len(rows),"games_updated":doc["games_updated"],
                      "quotes_updated":doc["quotes_updated"],
                      "fetch_status":log["status"],"audit":str(args.out)}))
    return 0 if rows else 3


if __name__=="__main__":
    raise SystemExit(main())
