"""Normalize preserved NFL snapshot prices into strict CLV event series.

One archive is one particular sportsbook at one recorded pull time. Prefer
provider last_update as provenance metadata; do NOT relabel stale bookmaker
updates as actual closing time or treat a board's 'open' pseudo-book as an
independent opening capture.
"""
from __future__ import annotations
import argparse,collections,json
from pathlib import Path
from .market_clv import evaluate,_dt

def packet_quotes(packet:dict,kickoff_utc:str,game_id:str):
    meta=packet.get("meta") or {}
    captured=meta.get("pulled_utc")
    if not _dt(captured) or not _dt(kickoff_utc) or not _dt(captured)<_dt(kickoff_utc):
        return []
    result=[]
    for row in packet.get("rows") or []:
        book=row.get("book");market={"h2h":"moneyline","spreads":"spread","totals":"total"}.get(row.get("market"))
        if not book or not market or row.get("reference_only"):
            continue
        price_a,price_b=row.get("price_a"),row.get("price_b")
        if price_a is None or price_b is None:
            continue
        for side,price,handicap in ((row.get("side_a"),price_a,row.get("line")),
                                   (row.get("side_b"),price_b,
                                    -float(row["line"]) if market=="spread" and row.get("line") is not None
                                    else row.get("line"))):
            if not side:continue
            result.append({
              "game_id":game_id,"book":book,"market":market,"side":str(side),
              "price_american":price,"line":handicap,
              "captured_utc":captured,"book_last_update_utc":row.get("book_last_update"),
              "source":"archived team_prices_from_packet.json",
              "provider_status":meta.get("status")})
    return result

def board_quotes(board:dict):
    g=board.get("game") or {}
    bookroot=board.get("books") or {}
    captured=bookroot.get("retrieved_utc")
    if not captured:return []
    out=[]
    for market,section in (bookroot.get("markets") or {}).items():
        name={"moneyline":"moneyline","spread":"spread","total":"total"}.get(market)
        if not name:continue
        for book,details in (section.get("books") or {}).items():
            if book in ("consensus","open") or not details.get("prices"):continue
            point=details.get("line")
            # Board spread line belongs to first listed side, not necessarily home.
            first=(section.get("sides") or [None])[0]
            for side,price in details["prices"].items():
                if price is None:continue
                line=(float(point) if str(side)==str(first) else -float(point)) if name=="spread" and point is not None else point
                out.append({"game_id":g.get("game_id"),"book":book,"market":name,"side":side,
                            "price_american":price,"line":line,
                            "captured_utc":captured,
                            "book_last_update_utc":details.get("last_update"),
                            "source":"dashboard pregame/direct_lines",
                            "provider_status":bookroot.get("status")})
    return out

def audit_snapshots(repo_root:Path):
    from pathlib import Path
    root=Path(repo_root)
    groups=collections.defaultdict(list)
    for lockfile in sorted((root/"snapshots").glob("*/*/LOCK.json")):
        lock=json.loads(lockfile.read_text())
        gid=lock["game_id"]
        pricefile=lockfile.parent/"inputs"/"team_prices_from_packet.json"
        if pricefile.is_file():
            packet=json.loads(pricefile.read_text())
            groups[gid].extend(packet_quotes(packet,lock["kickoff_utc"],gid))
    results=[]
    for game,raw in sorted(groups.items()):
        # Duplicate source snapshots must not count as independent observations.
        uniq={}
        for row in raw:
            key=(row["book"],row["market"],row["side"],row["captured_utc"],
                 row["price_american"],row["line"])
            uniq[key]=row
        data=list(uniq.values())
        locks=list((root/"snapshots"/game).glob("*/LOCK.json"))
        kickoff=json.loads(locks[0].read_text())["kickoff_utc"]
        combos=sorted({(r["book"],r["market"],r["side"]) for r in data})
        for book,market,side in combos:
            x=evaluate(data,kickoff,book,market,side)
            results.append({"game_id":game,"book":book,"market":market,"side":side,
                            "status":x["status"],"open_available":x.get("open_available",False),
                            "close_available":x.get("close_available",False),
                            "clv_points":x.get("clv_points"),
                            "moneyline_clv_ev":x.get("moneyline_clv_ev"),
                            "beats_close":x.get("beats_close"),
                            "entry_at":(x.get("entry") or {}).get("captured_utc"),
                            "close_at":(x.get("close") or {}).get("captured_utc")})
    counter=collections.Counter(x["status"] for x in results)
    valid=[x for x in results if x["beats_close"] is not None]
    return {"schema":"historical-snapshot-clv-coverage/1",
            "games_in_archived_packets":len(groups),"evaluated_book_market_side_series":len(results),
            "status_counts":dict(counter),"certified_close_series":len(valid),
            "clv_positive_count":sum(x["beats_close"] is True for x in valid),
            "hit_rate_against_close":round(sum(x["beats_close"] is True for x in valid)/len(valid),5) if valid else None,
            "missing_true_close_is_not_a_loss":True,
            "provider_observation_time_not_necessarily_book_last_update":True,
            "research_only":True,"series":results}

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[2])
 ap.add_argument("--out",type=Path,required=True)
 a=ap.parse_args(); d=audit_snapshots(a.repo);a.out.parent.mkdir(parents=True,exist_ok=True)
 a.out.write_text(json.dumps(d,indent=2)+"\n")
 print(json.dumps({k:v for k,v in d.items() if k!="series"}))
if __name__=="__main__":main()
