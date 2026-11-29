"""Today's opportunity board: usage model (Opportunity tab), 80-yard watch, sim_v7 (PR #168, 9:40 AM refresh), book lines."""
import json, math, re, statistics as st, glob, csv, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]; SIM = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/nonexistent")
DATE = sys.argv[3] if len(sys.argv) > 3 else "2026-11-29"
def norm(n): return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", (n or "").lower()))
QS = [("p5", .05), ("p10", .10), ("p15", .15), ("p20", .20), ("p25", .25), ("median", .5), ("p75", .75), ("p90", .9), ("p95", .95)]
def p_at_least(dist, x):
    pts = [(dist[k], q) for k, q in QS if dist.get(k) is not None]
    if not pts or dist.get("sd", 0) == 0: return None
    if x <= pts[0][0]: return round(1 - pts[0][1] * max(x, 0) / max(pts[0][0], 1e-9), 3)
    for (v0, q0), (v1, q1) in zip(pts, pts[1:]):
        if v0 <= x <= v1:
            q = q0 + (q1 - q0) * ((x - v0) / (v1 - v0) if v1 > v0 else 0)
            return round(1 - q, 3)
    v90, v95 = dist["p90"], dist["p95"]; scale = max((v95 - v90) / math.log(2), 1e-6)
    return round(0.05 * math.exp(-(x - v95) / scale), 3)
def sim_v7(gid):
    f = SIM / f"{gid}.sim_v7.json"
    if not f.exists(): return {}
    d = json.load(open(f)); out = {}
    for r in d["unconditional_records"]:
        if r["market"] not in ("rec_yds", "rush_yds") or not r.get("player_id"): continue
        out.setdefault((r["player_id"], r["market"]), []).append(r)
    res = {}
    for k, rs in out.items():
        dists = [r["distribution"] for r in rs if (r["distribution"] or {}).get("sd", 0) > 0]
        if not dists: continue
        lp = {}
        for r in rs:
            for l in r.get("line_probabilities") or []: lp.setdefault(l["line"], []).append(l["p_over"])
        res[k] = {"median": round(st.mean(x["median"] for x in dists), 1), "mean": round(st.mean(x["mean"] for x in dists), 1),
                  **{f"p{t}": round(st.mean(p_at_least(x, t) for x in dists), 3) for t in (70, 80, 90, 100)},
                  "p_over_lines": {ln: round(st.mean(v), 3) for ln, v in lp.items()}}
    return res
players, bets = [], []
for f in sorted(glob.glob(str(REPO / "dashboard/data/*.json"))):
    d = json.load(open(f)); g = d.get("game") or {}
    if g.get("date") != DATE: continue
    sv = sim_v7(g["game_id"])
    for sk, s in d["sides"].items():
        opp = s.get("opportunity") or {}; w = s.get("watch") or {}
        wm = {"rec": {e["player_id"]: e for e in w.get("receivers") or []}, "rush": {e["player_id"]: e for e in w.get("rushers") or []}}
        roles = {r.get("player_id"): r for r in (s.get("roles") or {}).get("receivers", []) + (s.get("roles") or {}).get("rushers", [])}
        rroles = {r.get("player_id"): r for r in (s.get("roles") or {}).get("rushers", [])}
        inj = {norm(x["player"]): x.get("game_status") for x in s.get("offense_injuries") or []}
        for kind, stat in (("receivers", "rec"), ("rushers", "rush")):
            for r in opp.get(kind) or []:
                if r.get("status"): continue
                pid = r.get("player_id"); e = wm[stat].get(pid) or {}
                role = (rroles if stat == "rush" else roles).get(pid) or {}
                log = role.get("log") or []
                yk = "yards"
                season = st.mean(x.get(yk, 0) for x in log) if log else None
                last3 = st.mean(x.get(yk, 0) for x in log[-3:]) if log else None
                mk = "receiving_yards" if stat == "rec" else "rushing_yards"
                bl = (r.get("book_lines") or {}).get(mk) or {}
                v7 = sv.get((pid, "rec_yds" if stat == "rec" else "rush_yds"), {})
                line = bl.get("median")
                v7_over = None
                if line is not None and v7.get("p_over_lines"):
                    near = min(v7["p_over_lines"], key=lambda L: abs(L - line)); v7_over = v7["p_over_lines"][near] if abs(near - line) <= 1.5 else None
                dr = (s.get("defense_rank") or {}).get({"WR": "wr_rec_yards_pg", "TE": "te_rec_yards_pg", "RB": "rb_rec_yards_pg" if stat == "rec" else "rb_rush_yards_pg"}.get(r.get("pos"), "")) or {}
                players.append({"game": g["game_id"][8:], "kickoff_et": g["kickoff_et"], "team": s["offense"], "opp": s["defense"], "player": r["player"], "pos": r.get("pos"),
                    "stat": "receiving" if stat == "rec" else "rushing", "injury": inj.get(norm(r["player"])),
                    "share": (r.get("inputs") or {}).get("target_share_used" if stat == "rec" else "carry_share_used"),
                    "volume": r.get("targets_mean") if stat == "rec" else r.get("carries_mean"),
                    "season_ypg": round(season, 1) if season is not None else None, "last3_ypg": round(last3, 1) if last3 is not None else None,
                    "def_rank_vs_pos": dr.get("rank"), "def_allows_pos_pg": (r.get("inputs") or {}).get("def_allows_position_yards_pg"),
                    "usage_median": r.get("yards_median"), "usage_mean": r.get("yards_mean"),
                    **{f"usage_p{t}": (r.get("yards") or {}).get(str(t)) for t in (70, 80, 90, 100)},
                    "watch_p80": e.get("p80"), "watch_p100": e.get("p100"), "stars": e.get("stars"),
                    "fd80_american": (e.get("book80") or {}).get("american"), "fd80_break_even": (e.get("book80") or {}).get("break_even"), "blend80": (e.get("book80") or {}).get("blend"),
                    "v7_median": v7.get("median"), **{f"v7_p{t}": v7.get(f"p{t}") for t in (70, 80, 90, 100)},
                    "book_line": line, "books": bl.get("books"), "v7_p_over_line": v7_over,
                    "usage_minus_line": round(r["yards_median"] - line, 1) if line is not None and r.get("yards_median") is not None else None,
                    "v7_minus_line": round(v7["median"] - line, 1) if line is not None and v7.get("median") is not None else None,
                    "why": (e.get("why") or [])[:5]})
        for b in (s.get("best_bets") or {}).get("picks") or []:
            bb = b["best"]
            bets.append({"game": g["game_id"][8:], "player": b["player"], "pos": b.get("pos"), "market": b["market"], "side": bb["side"], "line": bb["line"], "book": bb["book"],
                         "american": bb["american"], "p_model": bb["p_model"], "p_market": bb["p_market"], "p_bet": bb["p_bet"], "edge": bb["edge"], "ev": bb["ev_per_dollar"],
                         "pulled_utc": bb.get("retrieved_utc"), "flags": b.get("flags")})
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
json.dump({"built_from": "dashboard/data boards in this checkout + sim_v7 outputs in " + str(SIM),
           "players": players, "beat_the_line": sorted(bets, key=lambda x: -x["ev"])}, open(out / f"board_{DATE}.json", "w"), indent=1)
keys = [k for k in players[0] if k not in ("books", "why")]
with open(out / f"board_{DATE}.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=keys + ["why"]); w.writeheader()
    for p in sorted(players, key=lambda p: -(p["usage_p80"] or 0)): w.writerow({**{k: p[k] for k in keys}, "why": "; ".join(p["why"])})
print(len(players), "players", len(bets), "bets")
for nm in ("Ja'Marr Chase", "Tee Higgins", "Jaxon Smith-Njigba", "Chris Olave"):
    for p in players:
        if p["player"] == nm: print(json.dumps({k: v for k, v in p.items() if k not in ("books",)}))
