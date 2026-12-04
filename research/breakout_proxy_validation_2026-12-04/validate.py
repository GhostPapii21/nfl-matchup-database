"""Paired, non-prospective SIM V7 MC receiving-tail research demonstration."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
import re
from unicodedata import normalize, combining

import numpy as np

from engines.sim_v7 import data as D, engine as E

QUOTE = Path("data/historical/odds_canonical/blitz_v2/canonical/CANONICAL_PREGAME_BLITZ.csv.gz")
BOOKS = Path("data/gamebooks/2026")
EVENTS = ("60+", "80+", "100+", "line+20", "line+30")
BINS = (0., .05, .10, .20, .30, .50, .70, 1.01)
ARMS = ("baseline", "native_neutral", "native_role_stress")
SCENARIOS = ("favorite_controls", "competitive", "underdog_chases")
POLICY = "historical WR1/TE1 sensitivity, not inferred defense/shell/bracket effect"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def js(p):
    return json.loads(p.read_bytes())


def csvrows(p):
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def parse_time(t):
    d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    if d.utcoffset() is None:
        raise ValueError("missing offset")
    return d


def gamebook(game_id):
    root = BOOKS / f"wk{game_id.split('_')[1]}" / game_id
    p = js(root / "provenance.json")
    if p["nflverse_game_id"] != game_id or not p["source_url"].startswith("https://static.www.nfl.com/"):
        raise ValueError("unexpected gamebook identity/domain")
    if digest((root / p["pdf_file"]).read_bytes()) != p["pdf_sha256"]:
        raise ValueError("gamebook PDF hash mismatch")
    m, = csvrows(root / "parsed/game_meta.csv")
    if m["nflverse_game_id"] != game_id or any(m[k] == "" for k in ("visitor_final", "home_final")):
        raise ValueError("unbound or non-final results")
    time, tz = m["start_time"].rsplit(" ", 1)
    offsets = {"EDT":-4,"EST":-5,"CDT":-5,"CST":-6,"MDT":-6,"MST":-7,"PDT":-7,"PST":-8,"BST":1,"GMT":0,"CEST":2,"CET":1}
    ko = datetime.strptime(m["date_iso"] + " " + time, "%Y-%m-%d %I:%M %p").replace(tzinfo=timezone(timedelta(hours=offsets[tz])))
    recp = root / "parsed/receiving.csv"
    played = defaultdict(set)
    for kind in ("lineups", "participation"):
        for r in csvrows(root / f"parsed/{kind}.csv"):
            if kind == "lineups" or r["list_name"] == "substitution":
                played[r["team_abbr"]].add(nm(r["player"]))
    yards = {}
    for r in csvrows(recp):
        if r["scope"] == "final" and r["is_total"].lower() == "false" and r["player"] and r["yds"]:
            k = (r["team_abbr"], nm(r["player"]))
            y = int(r["yds"])
            if k in yards:
                raise ValueError(f"duplicate receiving row: {k}")
            yards[k] = y
            played[k[0]].add(k[1])
    return m, ko, yards, played, {"pdf_sha256": p["pdf_sha256"], "receiving_csv_sha256": digest(recp.read_bytes()), "url": p["source_url"]}


def nm(s):
    return "".join(c for c in normalize("NFKD", s.lower()) if c.isalnum() and not combining(c))


def abbrev(s):
    parts = s.split()
    while len(parts) > 2 and nm(parts[-1]) in {"jr","sr","ii","iii","iv"}:
        parts.pop()
    return nm(parts[0][:1] + "".join(parts[1:])) if len(parts) >= 2 else ""


def quote_census():
    result = defaultdict(dict)
    rawdir = QUOTE.parents[1] / "raw_oddsapi"
    byprefix = defaultdict(list)
    for p in rawdir.glob("*.json"):
        byprefix[p.name.split("_")[0]].append(p)
    counts = Counter()
    cache = {}
    with gzip.open(QUOTE, "rt", newline="") as f:
        for r in csv.DictReader(f):
            gid = r["game_id"]
            if not re.fullmatch(r"2026_(07|08)_[A-Z]+_[A-Z]+",gid):
                continue
            if (r["book"],r["market"],r["period"],r["record_class"],r["observation_pregame_status"]) != (
                "draftkings","player_reception_yds","FULL_GAME","RAW_BOOK_QUOTE","PREGAME_SNAPSHOT"):
                continue
            counts["canonical_side_rows"] += 1
            h = r["raw_sha256"]
            if h not in cache:
                match = [p for p in byprefix[h[:16]] if digest(p.read_bytes()) == h]
                cache[h] = js(match[0]) if len(match) == 1 else None
            p = cache[h]
            if not p:
                counts["missing_verified_raw"] += 1
                continue
            try:
                d = p["data"]
                t, ko = parse_time(p["timestamp"]), parse_time(d["commence_time"])
                if d["id"] != r["event_id"] or t != parse_time(r["snapshot_ts_utc"]) or ko != parse_time(r["commence_time_utc"]):
                    continue
                if not timedelta(0) < ko-t <= timedelta(hours=6):
                    continue
                b, = [x for x in d["bookmakers"] if x["key"] == "draftkings"]
                m, = [x for x in b["markets"] if x["key"] == "player_reception_yds"]
                last = max(parse_time(b["last_update"]),parse_time(m["last_update"]))
                if last > t or t - last > timedelta(hours=6):
                    continue
                player = r["player"]
                line = float(r["line"])
                if not (line > 0 and line%1 == .5):
                    continue
                sides = {x["name"]: x["price"] for x in m["outcomes"] if x["description"] == player and x["point"] == line}
                raw_sides = [x for x in m["outcomes"] if x["description"] == player and x["point"] == line]
                if len(raw_sides) != 2 or set(sides) != {"Over","Under"} or sides.get(r["outcome"]) != float(r["price"]):
                    continue
                ident = (player, h, line)
                result[gid][ident] = {"line":line,"capture":t,"event_start":ko,"update":last,"raw_sha256":h,"book":"draftkings","home_name":d["home_team"],"away_name":d["away_team"],"event_id":d["id"]}
            except (ValueError, KeyError, TypeError):
                counts["refused_raw_rows"] += 1
    return result, counts


def pregame_players(game):
    ctx = {t: D.team_context(t, game["cutoff"]) for t in (game["home"],game["away"])}
    players = {}
    for t, c in ctx.items():
        for r in c.players.itertuples():
            if r.role == "SKILL" and r.pos in {"WR","TE","RB","FB"}:
                if r.gsis in players:
                    raise ValueError("same historical identity in both teams")
                players[r.gsis] = (t, r.name, r.pos)
    return ctx, players


def role_multipliers(game, ctx):
    # Fixed ex-ante 20% role stress; not derived from future game or defense.
    # Role assigned by prior 3 TEAM games' verified PBP receiver-target counts only.
    full = D.load_pbp()
    result = {}
    for t, c in ctx.items():
        p = full[(full.game_date < game["cutoff"]) & (full.posteam == t)
                 & full.game_id.isin(c.games.game_id.iloc[-3:]) & (full.pass_attempt == 1)
                 & (full.sack != 1) & (full.two_point_attempt != 1)]
        counts = p.receiver_player_id.value_counts().to_dict()
        picks = {}
        for pos in ("WR","TE"):
            ids = sorted([(counts.get(r.gsis, 0),r.gsis) for r in c.players.itertuples() if r.pos == pos],
                         key=lambda v: (-v[0], v[1]))
            if ids and ids[0][0] >= 5 and (len(ids) == 1 or ids[0][0] > ids[1][0]):
                picks[ids[0][1]] = .80
        result[t] = picks
    return result


def simulate(game, arm, n, ctx):
    scenario_collect = dict(methods=("mc",), scenarios=SCENARIOS, n=n, batch=max(2000,3*n), max_raw_mult=40,
                            log=lambda *_:None, save_target_budgets=True)
    if arm != "baseline":
        scenario_collect["research_target_budget"] = True
    g = dict(game)
    if arm == "native_role_stress":
        g["breakout_proxy_plans"] = {t:proxy_plan(t,game,picks) for t,picks in role_multipliers(g,ctx).items() if picks}
    out = E.run_cells(g, **scenario_collect)["results"]["mc"]
    cells = out["cells"]
    if len(cells) != 4 or any(v["execution_status"] != "OK" or v["trial_count"] != n for v in cells.values()):
        raise ValueError(f"non-passing native cells: {[(s,v['execution_status']) for s,v in cells.items()]}")
    weights = out["scenario_frequency"]
    if abs(sum(weights.values())-1.) > 1e-5:
        raise ValueError("scenario weights do not form exhaustive partition")
    budget_receipt = {}
    for sc, cell in cells.items():
        x = cell["X"]
        checks = {}
        for team in (game["home"], game["away"]):
            prefix = team + "|budget_"
            if arm != "baseline":
                total, target = (np.asarray(x[prefix+k]) for k in ("pass_attempts","receiver_target_budget"))
                other = np.asarray(x[prefix+"other_receiver_targets"])
                named = sum(np.asarray(x[f"{r.gsis}|tgt"]) for r in ctx[team].players.itertuples() if r.role!="QB")
                categories = [np.asarray(x[prefix+k]) for k in ("throwaways","spikes","batted_passes","other_non_targets")]
                if not np.array_equal(target,named+other) or not np.array_equal(total,target+sum(categories)) or np.any(x[prefix+"unclassified_attempts"]):
                    raise ValueError("native budget conservation")
                if any(np.any(z<0) or np.any(np.floor(z)!=z) for z in (target,total,other,named,*categories)):
                    raise ValueError("native budget is not nonnegative integer")
                checks[team] = {"n":len(total),"attempts":int(total.sum()),"designated":int(target.sum()),
                                "other":int(other.sum()), "non_targets":int(sum(categories).sum()),
                                "target_budget_sha256":digest(target.tobytes()),
                                "ledger_sha256":digest(np.stack((total,target,named,other,*categories)).tobytes())}
        budget_receipt[sc] = checks
    return cells, weights, budget_receipt


def proxy_plan(team, game, picks):
    return {"target_multipliers":picks,"available_at_utc":game["cutoff"]+"T00:00:00Z",
            "provenance":"reconstructed prior-team-game role inputs, fixed 20% synthetic stress, not a timestamped historical predictor"}


def probability(arm, pid, threshold):
    cells, w, _ = arm
    return float(sum(w[s]*np.mean(c["X"][f"{pid}|recyds"] >= threshold) for s,c in cells.items()) / sum(w.values()))


def grade(rows, boot=1000):
    games = sorted({r["game"] for r in rows})
    if not games:
        return {"games": 0, "observations": 0, "metrics":{}}
    rng = np.random.default_rng(812033)
    reps = rng.integers(0,len(games),size=(boot,len(games)))
    result = {}
    for event in EVENTS:
        data = [r for r in rows if r["event"] == event]
        if not data:
            result[event] = {"n":0}
            continue
        scores = {}
        for a in ARMS:
            y = np.array([x["hit"] for x in data])
            p = np.array([x[a] for x in data])
            bs = float(np.mean((p-y)**2))
            loss = (p-y)**2 - (np.array([x["baseline"] for x in data])-y)**2
            bins = []
            for lo,hi in zip(BINS,BINS[1:]):
                b = (p>=lo)&(p<hi)
                if b.any():
                    bins.append({"lo":lo,"hi":min(1.,hi),"n":int(b.sum()), "p_mean":float(p[b].mean()),"event_rate":float(y[b].mean())})
            by = np.array([(sum(loss[i] for i,r in enumerate(data) if r["game"]==g),
                            sum(r["game"]==g for r in data)) for g in games])
            numer, den = by[reps].sum(axis=1).T
            scores[a] = {"brier":bs,"delta_brier_vs_baseline":float(loss.mean()),"bootstrap_95_delta":np.quantile(numer[den>0]/den[den>0],[.025,.975]).tolist(),
                         "reliability":bins}
        result[event] = {"n":len(data),"games":len(set(x["game"] for x in data)), "hits":sum(x["hit"] for x in data), "arms":scores}
    return {"games":len(games),"observations":len(rows),"metrics":result}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--draws", type=int, default=1500)
    p.add_argument("--games", type=int, default=0)
    args = p.parse_args()
    code = {p: digest(Path(p).read_bytes()) for p in ("engines/sim_v7/engine.py","engines/sim_v7/data.py","engines/sim_v7/target_budget_model.py")}
    quotes, qc = quote_census()
    exclusions, rows, validated = Counter(), [], {}
    for gid in sorted(quotes)[:args.games or None]:
        try:
            meta, kickoff, stats, played, gb = gamebook(gid)
            _, _, away, home = gid.split("_")
            game = {"game_id":gid, "home": home, "away": away, "fav": home,"cutoff":meta["date_iso"]}
            official = {home:meta["home_abbr"], away:meta["visitor_abbr"]}
            final = D.actual_game(gid)
            if int(meta["home_final"]) != final["home_pts"] or int(meta["visitor_final"]) != final["away_pts"]:
                raise ValueError("official/PBP final score disagreement")
            # The favorite is orientation-only; all four disjoint cells are recombined.
            ctx, players = pregame_players(game)
            pruned = defaultdict(dict)
            for (name, raw, line), qr in quotes[gid].items():
                if nm(qr["home_name"]) != nm(meta["home_team"]) or nm(qr["away_name"]) != nm(meta["visitor_team"]):
                    exclusions["raw_event_team_mismatch"] += 1
                    continue
                if not qr["capture"] < min(kickoff,qr["event_start"]):
                    exclusions["post_actual_or_listed_start_capture"] += 1
                    continue
                pruned[nm(name)][(qr["capture"],line)] = qr
            player_pbp = D.actual_player_stats(gid)
            qualified = []
            for pid,(t,name,_) in players.items():
                evidence = pruned.get(nm(name),{})
                if not evidence:
                    exclusions["no_raw_pregame_same_game_DK_player_line"] += 1
                    continue
                latest = max(k[0] for k in evidence)
                vals = [v for (at,_),v in evidence.items() if at==latest]
                if len(vals) != 1:
                    exclusions["ambiguous_latest_line"] += 1
                    continue
                nmx = abbrev(name)
                if not nmx or sum(abbrev(p[1])==nmx for p in players.values() if p[0]==t)!=1:
                    exclusions["ambiguous_same_team_gamebook_identity"] += 1
                    continue
                if nmx not in played[official[t]]:
                    exclusions["gamebook_participation_or_identity_unverified"] += 1
                    continue
                official_yards = stats.get((official[t],nmx),0)
                pbp_yards = player_pbp.at[pid,"recyds"] if pid in player_pbp.index else 0
                if official_yards != pbp_yards:
                    exclusions["official_pbp_player_yards_disagree"] += 1
                    continue
                qualified.append((pid,official_yards,vals[0]))
            if not qualified:
                continue
            a = {arm:simulate(game,arm,args.draws,ctx) for arm in ARMS}
        except (ValueError,KeyError,TypeError,FileNotFoundError) as e:
            exclusions["game_refused_"+str(e)] += 1
            continue
        validated[gid] = gb | {"gamebook_reported_start":kickoff.isoformat(),"players":len(qualified),"native_receipts":{arm:info[2] for arm,info in a.items() if arm!="baseline"}}
        for pid,y,qr in qualified:
            for event,k in zip(EVENTS, (60,80,100,qr["line"]+20,qr["line"]+30)):
                row = {"game":gid,"player_id":pid,"event":event,"cut":k,"hit":int(y>=k),
                       **{arm:probability(v,pid,k) for arm,v in a.items()}}
                row["quote"] = {ky: (v.isoformat() if isinstance(v,datetime) else v) for ky,v in qr.items()}
                rows.append(row)
    graded = grade(rows)
    print(json.dumps({"status":"retrospective_temporal_proxy_test" if rows else "blocked_no_eligible_paired_games",
                     "projection_ready":False,"frozen_2026_week_13_to_16_used":False,
                     "engine_code_sha256":code,"model_source":D.provenance(),"quote_archive_sha256":digest(QUOTE.read_bytes()),"quote_census":qc,"game_evidence":validated,
                     "exclusions":exclusions,"draws_per_cell":args.draws,"policy":POLICY,"metrics":graded,"rows":rows},indent=2))


if __name__ == "__main__":
    main()
