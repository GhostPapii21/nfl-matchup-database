"""Research-only RB market tracker. Stable identity joins; market never changes model output."""
import argparse
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

BOOKS = ("fanduel", "draftkings", "betmgm")
MARKETS = ("rushing_yards", "receiving_yards", "rush_rec_yards")

def utc(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("timezone required")
    return d.astimezone(timezone.utc)

def quotes_by_player(quotes, as_of, max_age_minutes=180):
    """Require ID/team/opponent, pregame timestamp and coherent paired quote."""
    cutoff = utc(as_of)
    groups = defaultdict(list)
    for q in quotes:
        try:
            t = utc(q["retrieved_utc"])
            if not 0 <= (cutoff-t).total_seconds() <= max_age_minutes*60:
                continue
            if q["book"] not in BOOKS or q["market"] not in MARKETS or q.get("is_in_play") is not False or q.get("status") != "open":
                continue
            if not all(q.get(k) for k in ("player_id","team","opponent","game_id","snapshot_id")):
                continue
            if utc(q["kickoff_utc"]) <= cutoff or not math.isfinite(float(q["line"])) or abs(float(q["american"])) < 100 or not math.isfinite(float(q["american"])):
                continue
            groups[(q["player_id"],q["team"],q["opponent"],q["game_id"],q["market"],q["book"])].append((t,q))
        except (KeyError,TypeError,ValueError,AttributeError):
            continue
    result = defaultdict(dict)
    for key, entries in groups.items():
        newest = max(t for t,q in entries)
        pairs = defaultdict(dict)
        bad = set()
        for t,q in entries:
            if t != newest:
                continue
            k = (q["snapshot_id"],float(q["line"]))
            side = q.get("side","").lower()
            price = float(q["american"])
            if side not in ("over","under") or (side in pairs[k] and pairs[k][side] != price):
                bad.add(k)
            pairs[k][side] = price
        candidates = [(k,v) for k,v in pairs.items() if k not in bad and set(v)=={"over","under"}]
        if len(candidates)!=1:
            continue
        (snapshot,line), prices = candidates[0]
        result[key[:5]][key[5]] = {"line":line,"over":prices["over"],"under":prices["under"],"retrieved_utc":newest.isoformat(),"snapshot_id":snapshot}
    return result

def build(snapshot, profiles, defense, quotes=(), as_of=None):
    by_id = {p["id"]:p for p in profiles}
    by_def = {d["team"]:d for d in defense["teams"]}
    live = quotes_by_player(quotes, as_of) if as_of else {}
    rows = []
    for m in snapshot["players"]:
        p = by_id.get(m["player_id"], {})
        d = by_def.get(m["opponent"], {})
        flags = []
        if m["team"] not in p.get("teams",[]):
            flags.append("PROFILE_TEAM_UNVERIFIED")
            p = {}
        games = [g for g in p.get("games",[]) if g["week"] < snapshot["week"] and g["team"]==m["team"]]
        recent = sorted(games,key=lambda g:g["week"])[-6:]
        if len(recent)<6:
            flags.append("INCOMPLETE_RECENT_HISTORY")
        if p.get("observed_games",0)!=m["games"]:
            flags.append("APPEARANCE_COUNT_RECONCILIATION")
        if m.get("last5_cross_season"):
            flags.append("CROSS_SEASON_SAMPLE")
        if m["market_status"]!="displayed":
            flags.append("SCREENSHOT_MARKET_LOCKED")
        gap = m["season_avg"]-m["line"]
        if abs(gap)>=15:
            flags.append("VERIFY_ROLE_INJURY_OR_MATCHUP_CHANGE")
        lanes = sorted(d.get("lanes",[]),key=lambda x: x["shrunk_ypc"] if x["shrunk_ypc"] is not None else -1,reverse=True)[:2]
        flags += ["PLAYER_LANES_UNVERIFIED","CONTACT_UNVERIFIED","GAME_SCRIPT_UNVERIFIED","ROLE_NEWS_UNVERIFIED","COMBINED_PROJECTION_UNAVAILABLE"]
        if not any(k[:3]==(m["player_id"],m["team"],m["opponent"]) for k in live):
            flags.append("NO_VERIFIED_LIVE_BOOK_QUOTES")
        book_markets = {market:{} for market in MARKETS}
        for key,b in live.items():
            if key[:3]==(m["player_id"],m["team"],m["opponent"]):
                market=key[4]
                if book_markets[market]:
                    raise ValueError("ambiguous game identity")
                book_markets[market]=b
        books = book_markets["rushing_yards"]
        rows.append({"player_id":m["player_id"],"player":m["player"],"team":m["team"],"opponent":m["opponent"],"season_avg":m["season_avg"],"screen_line":m["line"],"screen_status":m["market_status"],"screen_avg_gap":round(gap,1),"screen_last5_avg":round(mean(m["last5"]),1),"profile_recent6_avg":mean(g["yards"] for g in recent) if recent else None,"profile_recent6_n":len(recent),"profile_recent6_carries":mean(g["carries"] for g in recent) if recent else None,"profile_ypc":p.get("ypc"),"profile_receiving_yards_per_observed_game":p["receiving_yards"]/p["observed_games"] if p.get("observed_games") else None,"book_markets":book_markets,"book_median":median(b["line"] for b in books.values()) if books else None,"book_high":max(b["line"] for b in books.values()) if books else None,"avg_minus_book_high":round(m["season_avg"]-max(b["line"] for b in books.values()),1) if books else None,"defense_weak_lanes":lanes,"player_lane_share":None,"contact":None,"role_adjustment":None,"combined_yards_projection":None,"flags":flags})
    return {"schema":"rb_market_tracker/1","research_only":True,"projection_ready":False,"rows":rows}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--research-dir",type=Path,required=True)
    ap.add_argument("--snapshot",type=Path,required=True)
    ap.add_argument("--quotes",type=Path)
    ap.add_argument("--as-of")
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    if a.quotes and not a.as_of:
        ap.error("--quotes requires --as-of")
    read=lambda p:json.loads(p.read_text())
    board=build(read(a.snapshot),read(a.research_dir/"matchup_profiles.json"),read(a.research_dir/"defensive_lane_board.json"),read(a.quotes) if a.quotes else [],a.as_of)
    a.output.write_text(json.dumps(board,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
