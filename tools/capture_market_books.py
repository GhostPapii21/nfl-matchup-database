"""Capture time-stamped NFL research board quotes for downstream CLV evaluation.

This writes an auditable *source snapshot*, not a closing line. The Render
cron worker must persist this externally for next-year automated CLV.
Never recast source label 'open' or 'consensus' as a real bookmaker quote.
"""
from __future__ import annotations
import argparse,hashlib,json
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from engines.sim_v7.market_clv_archive import board_quotes
from engines.sim_v7.market_clv import _dt

def _sha(raw):return hashlib.sha256(raw).hexdigest()

def capture_board(path:Path,at:datetime|None=None):
 raw=path.read_bytes()
 board=json.loads(raw)
 retrieved=(board.get("books") or {}).get("retrieved_utc")
 kickoff=(board.get("weather") or {}).get("kickoff_utc")
 if not kickoff:
    g=board.get("game") or {}
    if g.get("date") and g.get("kickoff_et"):
        try:
            local=datetime.fromisoformat(g["date"]+"T"+g["kickoff_et"]).replace(tzinfo=ZoneInfo("America/New_York"))
            kickoff=local.astimezone(timezone.utc).isoformat()
        except (TypeError,ValueError):
            kickoff=None
 ts=_dt(retrieved);kick=_dt(kickoff)
 at=at or datetime.now(timezone.utc)
 q=board_quotes(board)
 status=("PREGAME_VERIFIED" if ts and kick and ts<kick and ts<=at
         else "REFUSED_MISSING_OR_POST_KICKOFF_TIME")
 if not q:status="MISSING_CAPTURED_BOOK_MARKETS"
 return {"game_id":(board.get("game") or {}).get("game_id"),
         "source_board_sha256":_sha(raw),
         "source_board":str(path),"capture_observed_utc":retrieved,
         "audit_created_utc":at.isoformat(),
         "kickoff_utc":kickoff,"status":status,
         "quote_count":len(q) if status=="PREGAME_VERIFIED" else 0,
         "quotes":q if status=="PREGAME_VERIFIED" else [],
         "opening_quote_verified":False,
         "closing_quote_verified":False,
         "provenance_note":"Board values are an observed snapshot, not certified open or close; use later same-book capture within 30 min kickoff."}

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--slate",required=True)
 ap.add_argument("--out",type=Path,required=True)
 ap.add_argument("--boards",type=Path,default=Path("dashboard/data"))
 a=ap.parse_args()
 rows=[]
 for p in sorted(a.boards.glob("2026_*.json")):
    try:
      b=json.loads(p.read_text())
      if (b.get("game") or {}).get("date")==a.slate:
        rows.append(capture_board(p))
    except (ValueError,OSError):
      continue
 out={"schema":"sim-v73-book-snapshot/1","slate":a.slate,
      "sources":rows,"games":len(rows),
      "pregame_games":sum(r["status"]=="PREGAME_VERIFIED" for r in rows),
      "durable_storage":"NOT_VERIFIED_LOCAL_WORKER_FILE",
      "can_certify_open_or_close":False}
 a.out.parent.mkdir(parents=True,exist_ok=True)
 a.out.write_text(json.dumps(out,indent=2)+"\n")
 print(json.dumps({k:v for k,v in out.items() if k!="sources"}))
 # Any nonempty, date-filtered slate is valid; completeness belongs to the
    # external official slate comparison, not an assumed Sunday game count.
    return 0 if len(rows)>0 else 2

if __name__=="__main__":
 raise SystemExit(main())
