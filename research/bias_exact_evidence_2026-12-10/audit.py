"""Read-only census: current joint SIM V7 Bias inputs are not calibration evidence."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
AUDITED_REF = "64a80bbd67b4b5220ab1629f01bfec4844c1a38c"
BASE = Path("data/historical/odds_canonical/blitz_v2")
CANONICAL = BASE / "canonical/CANONICAL_PREGAME_BLITZ.csv.gz"
PROPS = {"player_pass_yds":"pass_yds", "player_pass_attempts":"pass_att",
         "player_pass_completions":"pass_cmp", "player_pass_tds":"pass_td",
         "player_receptions":"receptions", "player_reception_yds":"rec_yds",
         "player_rush_attempts":"rush_att", "player_rush_yds":"rush_yds",
         "player_rush_reception_yds":"rush_rec_yds", "player_anytime_td":"anytime_td"}
MARKETS = PROPS | {"h2h":"moneyline", "spreads":"spread", "totals":"total_points",
                   "team_totals":"team_points"}
BOOKS = {"draftkings", "fanduel", "betmgm", "pinnacle"}
TZ = {"EDT":-4, "EST":-5, "CDT":-5, "CST":-6, "MDT":-6, "MST":-7,
      "PDT":-7, "PST":-8, "BST":1, "GMT":0, "CEST":2, "CET":1}
FOLDS = {"train": (2025, 5, 18), "validation": (2026, 3, 7), "test": (2026, 8, 11)}
REFS = [Path("runs/sim_v73_price_calibration_20261128/FINAL_ACCEPTANCE.json"),
        Path("runs/calibration/2026_16_games_earliest_lock_retrospective.json"),
        Path("runs/prospective/2026_12_NO_CIN/SOURCE_AND_CALIBRATION_GAPS.json")]
GHOST = Path("data/historical/odds_canonical/ghost6_inventory/canonical/CANONICAL_PREGAME_GHOST6.csv.gz")
Q = Path("research/method_archive/walkforward/simv7_mc_gr_q101.parquet")
def digest(p):
    return sha256(p.read_bytes()).hexdigest()
def js(p):
    return json.loads(p.read_bytes())
def ts(s):
    x = datetime.fromisoformat(s.replace("Z","+00:00"))
    if x.utcoffset() is None: raise ValueError("non-aware clock")
    return x
def fold(game):
    if not re.fullmatch(r"20\d{2}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}",game):
        return None
    y,w=map(int,game.split("_")[:2])
    return next((k for k,(year,lo,hi) in FOLDS.items() if y==year and lo<=w<=hi),None)
def name(x):
    return "".join(c.lower() for c in x if c.isalnum())
def first(p):
    with p.open(newline="") as h:
        return next(csv.DictReader(h))
def book_start(root, game):
    p=root/f"data/gamebooks/2026/wk{game[5:7]}/{game}"
    provenance=js(p/"provenance.json")
    if provenance["nflverse_game_id"] != game or not re.fullmatch(r"[a-f0-9]{64}",provenance["pdf_sha256"]): raise ValueError("book identity")
    m=first(p/"parsed/game_meta.csv")
    if m["nflverse_game_id"]!=game or m["home_final"]=="" or m["visitor_final"]=="": raise ValueError("gamebook non-final or mismatched")
    h,z=m["start_time"].rsplit(" ",1)
    t=datetime.strptime(m["date_iso"]+" "+h,"%Y-%m-%d %I:%M %p").replace(tzinfo=timezone(timedelta(hours=TZ[z])))
    return (t,name(m["home_team"]),name(m["visitor_team"]),provenance["pdf_sha256"])
def point(raw):
    if raw in ("",None): return None
    v=float(raw)
    if not math.isfinite(v): raise ValueError("nonfinite line")
    return v
def check(row, raw, official):
    d=raw["data"]
    capture,scheduled=ts(raw["timestamp"]),ts(d["commence_time"])
    k,home,away,_=official
    if (d["id"],capture,scheduled)!=(row["event_id"],ts(row["snapshot_ts_utc"]),ts(row["commence_time_utc"])):
        raise ValueError("event_or_clock_mismatch")
    if (name(d["home_team"]),name(d["away_team"]))!=(home,away): raise ValueError("teams_mismatch")
    if not capture<min(k,scheduled) or not timedelta(0)<scheduled-capture<=timedelta(hours=6):
        raise ValueError("capture_not_in_pregame_window")
    book,=[b for b in d["bookmakers"] if b["key"]==row["book"]]
    market,=[m for m in book["markets"] if m["key"]==row["market"]]
    for panel in (book,market):
        if not timedelta(0)<=capture-ts(panel["last_update"])<=timedelta(hours=6):
            raise ValueError("source_clock_stale_or_future")
    subject=row["player"]
    ln=point(row["line"])
    wanted=row["outcome"]
    def o(o): return (o["name"],point(o.get("point")),o.get("description","") or "")
    os=market["outcomes"]
    choice,=[x for x in os if o(x)==(wanted,ln,subject)]
    if float(choice["price"]) != float(row["price"]): raise ValueError("price_mismatch")
    if row["market"] in ("h2h","spreads"):
        opp_name=d["away_team"] if wanted==d["home_team"] else d["home_team"]
        if name(wanted) not in {home,away}: raise ValueError("team_outcome_mismatch")
        other_point=-ln if row["market"]=="spreads" and ln is not None else None
        other,=[x for x in os if o(x)==(opp_name,other_point,subject)]
        market_line=abs(ln) if ln is not None else None
    else:
        if wanted not in ("Over","Under"): raise ValueError("not_two_sided_over_under")
        opposite="Under" if wanted=="Over" else "Over"
        other,=[x for x in os if o(x)==(opposite,ln,subject)]
        market_line=ln
    if any(abs(float(x["price"]))<100 for x in (choice,other)):
        raise ValueError("non_american_price")
    return (row["game_id"],row["book"],MARKETS[row["market"]],subject,market_line,capture.isoformat())
def price_inventory(root):
    data=defaultdict(set); raw_files=defaultdict(list); cache={}; books={}; failures=Counter(); seen_rows=Counter(); sources=set()
    for p in (root/BASE/"raw_oddsapi").glob("*.json"): raw_files[p.name.split("_")[0]].append(p)
    if not raw_files: raise ValueError("raw odds archive not present")
    with gzip.open(root/CANONICAL,"rt",newline="") as file:
        for row in csv.DictReader(file):
            game=row["game_id"]; phase=fold(game)
            if not phase or row["book"] not in BOOKS or row["market"] not in MARKETS: continue
            if (row["record_class"],row["observation_pregame_status"],row["period"])!=("RAW_BOOK_QUOTE","PREGAME_SNAPSHOT","FULL_GAME"): continue
            seen_rows[phase]+=1
            key=row["raw_sha256"]
            if key not in cache:
                p=[p for p in raw_files[key[:16]] if digest(p)==key]
                cache[key]=js(p[0]) if len(p)==1 else None
            if not cache[key]: failures[(phase,"no_hash_bound_raw_payload")]+=1; continue
            if game not in books:
                try: books[game]=book_start(root,game)
                except (ValueError, OSError, KeyError, StopIteration):
                    books[game]=None
            if books[game] is None: failures[(phase,"no_independent_gamebook_start")]+=1; continue
            try:
                paired=check(row,cache[key],books[game])
            except (ValueError,KeyError,TypeError) as e:
                failures[phase,str(e)]+=1
                continue
            data[phase].add(paired)
            sources.add((key,game,books[game][3]))
    return data, seen_rows, failures, sorted(sources)
def alternate_inventory(root):
    # Discovery only: these archives do not independently certify any joined rows.
    with gzip.open(root/GHOST,"rt",newline="") as file:
        years=Counter(row["season"] for row in csv.DictReader(file))
    year25=Counter()
    files=0
    raw_hashes=[]
    for p in sorted((root/BASE/"raw_oddsapi").glob("*.json")):
        doc=js(p)
        d=doc.get("data") if isinstance(doc,dict) else None
        if not isinstance(d,dict) or not str(d.get("commence_time","")).startswith("2025"):
            continue
        files+=1
        raw_hashes.append(digest(p))
        for book in d.get("bookmakers",[]):
            if book.get("key") in BOOKS:
                year25.update(book["key"]+":"+m["key"] for m in book.get("markets",[]))
    return {"ghost6_canonical_rows_by_season":dict(years),
            "ghost6_overlaps_primary_archive_and_not_added":True,
            "blitz_2025_raw_event_payloads":files,
            "blitz_2025_book_market_occurrences_not_admitted":dict(year25),
            "blitz_2025_raw_payload_sha256":raw_hashes,
            "note":"Raw alternates are leads only: no authoritative start/settlement + stable subject + exact-current joint forecasts joined; no 2025 pass_yds anchors observed."}
def oid(root,p):
    return subprocess.check_output(["git","-C",str(root),"rev-parse",p],text=True).strip()
def build(root):
    import pandas as pd
    from engines.sim_v7.calibration_gate import calibration_eligibility
    qman=js(root/Q.parent/"manifest.json")
    if digest(root/Q)!=qman["file_sha256"]: raise ValueError("q101 hash mismatch")
    engine_path=Path("engines/sim_v7/engine.py")
    engine=re.search(r'^ENGINE_VERSION = "([^"]+)"',(root/engine_path).read_text(),re.M)[1]
    legacy_path=Path("engines/sim_v7/calibration_v7.json")
    old=js(root/legacy_path)
    gate=calibration_eligibility(old,engine,kickoff_utc="2026-12-11T01:15:00Z")
    q=pd.read_parquet(root/Q,columns=["game_id","market","method"])
    q=q[q["method"].eq("mc")]
    old_rows=defaultdict(Counter); old_games=defaultdict(set)
    for row in q.itertuples():
        p=fold(row.game_id)
        if p:
            old_rows[p][row.market]+=1
            old_games[p,row.market].add(row.game_id)
    prices,raws,failures,bindings=price_inventory(root)
    reports=[]
    refs=subprocess.check_output(["git","-C",str(root),"ls-tree","-r","--name-only",AUDITED_REF],text=True).splitlines()
    sim_paths=[Path(x) for x in refs if x.endswith(".sim_v7.json")]
    if not sim_paths or not all((root/p).is_file() for p in sim_paths):
        raise ValueError("checkout all tracked .sim_v7.json receipts before audit")
    matches=[]
    for p in sim_paths:
        d=js(root/p)
        g=p.name.split(".")[0]
        v=d.get("meta",{}).get("engine")
        report=dict(path=str(p),sha256=digest(root/p),engine=v,game_id=g,fold=fold(g),
                    conditional_summary=len(d.get("records",[])),
                    unconditional_summary=len(d.get("unconditional_records",[])),
                    full_joint_trial_rows=False)
        reports.append(report)
        if report["fold"] and report["engine"]==engine: matches.append(report)
    if matches:
        # New evidence must be examined and explicitly admitted; fail rather
        # than issuing a categorically zero availability report on a new tree.
        raise ValueError("same-engine in-fold reports now exist; inspect joint draw, code, freeze and quote bindings")
    for phase in FOLDS:
        by_market=defaultdict(list)
        for row in prices[phase]:
            by_market[row[2]].append(row)
        def market(m):
            rr=by_market[m]
            unique={(g,book,subject,line) for g,book,_,subject,line,_ in rr}
            games={g for g,*_ in unique}
            overlap=games&old_games[phase,m]
            return dict(raw_two_sided_line_observations=len(rr),distinct_game_book_subject_lines=len(unique),
                        games=len(games),by_book=dict(sorted(Counter(x[1] for x in unique).items())),
                        legacy_q101_rows=old_rows[phase][m],legacy_q101_games=len(old_games[phase,m]),
                        price_legacy_game_market_overlap=len(overlap),
                        exact_current_paired_rows=0)
        reports.append(dict(fold=phase,windows=FOLDS[phase],canonical_price_side_rows=raws[phase],
                  quote_rejections={why:n for (p,why),n in sorted(failures.items()) if p==phase},
                  by_market={m:market(m) for m in sorted(set(by_market)|set(old_rows[phase]))}))
    return dict(schema="sim-v7-exact-bias-evidence-census/1",status="BLOCKED_INSUFFICIENT_MATCHED_EVIDENCE",
                source_tree=oid(root,AUDITED_REF),current_engine=engine,projection_ready=False,
                weights_changed=False,can_promote=False,fit_executed=False,
                frozen_2026_weeks_13_to_16_in_folds=False,
                evidence_files={str(p):digest(root/p) for p in (CANONICAL,GHOST,Q,Q.parent/"manifest.json",engine_path,
                    legacy_path,Path("engines/sim_v7/calibration_gate.py"),Path("engines/sim_v7/calibration.py"),*REFS)},
                alternate_price_sources=alternate_inventory(root),
                audited_quote_raw_gamebook_bindings=bindings,archived_reports=reports[:-len(FOLDS)],folds=reports[-len(FOLDS):],
                shipped_calibration_runtime_gate=gate,
                possession_snapshot_npz_count=sum(x.startswith("snapshots/") and x.endswith("/sim_arrays.npz") for x in refs),
                note="Quote/game association is inventory only; never claims GSIS or exact-line forecast/settlement alignment. Quotes counted against official book start from tracked parsed gamebook metadata; inventory does not download/recheck PDF bytes. Frozen weeks excluded; same-version retrospective summaries after holdout cannot enter it. This tool does not fit, alter calibration, or create a promotion artifact.")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=ROOT)
    a=parser.parse_args()
    print(json.dumps(build(a.root),indent=2,sort_keys=True))
if __name__=="__main__":
    main()
