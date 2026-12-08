"""Optional durable append-only storage of timestamped book snapshots.

The runner supplies MARKET_HISTORY_DATABASE_URL via service environment.
Never hardcode DSNs. No connection means NOT_CONFIGURED (not success).
Raw event+market+book+side+timestamp+line+price are hashed for idempotence.
"""
from __future__ import annotations
import argparse,hashlib,json,os
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path

DDL="""
CREATE TABLE IF NOT EXISTS market_quote_history (
 quote_fingerprint_sha256 text PRIMARY KEY,
 sport text NOT NULL,
 game_id text NOT NULL,
 bookmaker text NOT NULL,
 market text NOT NULL,
 side text NOT NULL,
 line numeric NULL,
 american_price numeric NOT NULL,
 source_observed_utc timestamptz NOT NULL,
 source_book_update_utc timestamptz NULL,
 kickoff_utc timestamptz NULL,
 source_board_sha256 text NOT NULL,
 quote_json jsonb NOT NULL,
 stored_utc timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS market_quote_history_game_lookup
 ON market_quote_history(sport,game_id,market,bookmaker,side,source_observed_utc);
"""

def rows_from_capture(doc,sport="NFL"):
    if doc.get("schema")!="sim-v73-book-snapshot/1":
        raise ValueError("unrecognized snapshot evidence schema")
    rows=[]
    for game in doc.get("sources") or []:
        if game.get("status")!="PREGAME_VERIFIED":
            continue
        gid=game.get("game_id")
        for q in game.get("quotes") or []:
            if q.get("game_id")!=gid:raise ValueError("cross-game quote")
            captured=q.get("captured_utc")
            if not gid or not captured or not game.get("source_board_sha256"):
                raise ValueError("quote provenance incomplete")
            key={"sport":sport,"game_id":gid,"bookmaker":q.get("book"),
                 "market":q.get("market"),"side":q.get("side"),
                 "line":q.get("line"),"price_american":q.get("price_american"),
                 "captured_utc":captured,"board_sha256":game["source_board_sha256"]}
            if any(key.get(k) is None for k in ("bookmaker","market","side","price_american")):
                raise ValueError("quote identity incomplete")
            fingerprint=hashlib.sha256(json.dumps(key,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            rows.append({"fingerprint":fingerprint,"sport":sport,"game_id":gid,
                         "book":q["book"],"market":q["market"],"side":q["side"],
                         "line":q.get("line"),"price":q["price_american"],
                         "captured":captured,"last_update":q.get("book_last_update_utc"),
                         "kickoff":game.get("kickoff_utc"),
                         "board_hash":game["source_board_sha256"],"json":json.dumps(q,sort_keys=True)})
    return rows

def persist(input_path:Path,dsn:str|None=None,sport="NFL"):
    doc=json.loads(input_path.read_text())
    rows=rows_from_capture(doc,sport)
    if not dsn:
        return {"status":"NOT_CONFIGURED","rows":len(rows),
                "durable":False,"table":"market_quote_history",
                "note":"Set MARKET_HISTORY_DATABASE_URL in Render cron environment to enable idempotent writes."}
    try:
        import psycopg
    except ImportError:
        return {"status":"MISSING_POSTGRES_DRIVER","rows":len(rows),
                "durable":False,"required":"psycopg[binary]"}
    inserted=0
    # Uses the database's own transaction; rollback on any failure.
    with psycopg.connect(dsn,connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute(DDL)
            for r in rows:
                cur.execute(
                    """INSERT INTO market_quote_history
                    (quote_fingerprint_sha256,sport,game_id,bookmaker,market,side,
                     line,american_price,source_observed_utc,source_book_update_utc,
                     kickoff_utc,source_board_sha256,quote_json)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
                    ON CONFLICT (quote_fingerprint_sha256) DO NOTHING""",
                    (r["fingerprint"],r["sport"],r["game_id"],r["book"],
                     r["market"],r["side"],r["line"],r["price"],r["captured"],
                     r["last_update"],r["kickoff"],r["board_hash"],r["json"]))
                inserted+=cur.rowcount
        conn.commit()
    return {"status":"PERSISTED","rows":len(rows),"new_rows":inserted,
            "durable":True,"table":"market_quote_history"}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--sport",default="NFL")
    args=ap.parse_args()
    try:r=persist(args.input,os.environ.get("MARKET_HISTORY_DATABASE_URL"),args.sport)
    except Exception as e:
        r={"status":"PERSIST_FAILED","durable":False,
           "error_type":type(e).__name__,
           "note":"No DSN or secret printed. Review database connectivity and schema permissions."}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps(r))
    if r["status"] in ("PERSIST_FAILED","MISSING_POSTGRES_DRIVER"):
        return 2
    return 0
if __name__=="__main__":raise SystemExit(main())
