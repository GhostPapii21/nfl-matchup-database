"""Aggregate Week 14 native grades (grading/results) and the supplement. Research only, not validated."""
import collections, glob, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
v = lambda x: x.get("value") if isinstance(x, dict) else x
rows = []
for f in sorted(glob.glob(str(ROOT / "grading/results/2026_14_*.jsonl"))):
    if not f.endswith(".research.jsonl"):
        rows += [json.loads(l) for l in open(f)]
research = []
for f in sorted(glob.glob(str(ROOT / "grading/results/2026_14_*.research.jsonl"))):
    research += [json.loads(l) for l in open(f)]
sup = json.loads((ROOT / "research/week14_p2_native_grading/supplement.json").read_text())
num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
out = {"research_only": True, "validated": False, "not_betting_advice": True, "projection_ready": False}
fp = [r for r in rows if r["kind"] == "flagged_prop"]
c = collections.defaultdict(collections.Counter)
for r in fp:
    c[r["market_type"]][str(v(r["result"]))] += 1
out["flagged_props_rows_by_market"] = {k: dict(x) for k, x in c.items()}
uniq = {}
for r in fp:
    if str(v(r["result"])) in ("win", "loss"):
        uniq.setdefault((r["game_id"], r["player"], r["market_type"]), r)
u = collections.defaultdict(collections.Counter)
for r in uniq.values():
    u[r["market_type"]][v(r["result"])] += 1
out["flagged_props_unique_player_market_first_book"] = {k: dict(x) for k, x in u.items()}
pp = collections.defaultdict(list)
for r in rows:
    if r["kind"] in ("player_projection", "team_projection") and num(v(r["actual"])) and num(v(r["projection"])):
        pp[(r["kind"], r["market_type"])].append(v(r["actual"]) - v(r["projection"]))
out["projection_error"] = {f"{k}|{m}": {"n": len(e), "mae": round(sum(map(abs, e)) / len(e), 2), "bias_actual_minus_proj": round(sum(e) / len(e), 2),
                                        "share_actual_above_proj": round(sum(x > 0 for x in e) / len(e), 3)} for (k, m), e in sorted(pp.items())}
tm = collections.defaultdict(collections.Counter)
for r in rows:
    if r["kind"] == "team_market":
        tm[r["market_type"]][str(v(r["result"]))] += 1
out["team_markets"] = {k: dict(x) for k, x in tm.items()}
counts = collections.Counter((r["kind"], r["market_type"]) for r in rows)
known = collections.Counter((r["kind"], r["market_type"]) for r in rows if v(r["actual"]) not in (None, "unknown"))
out["forecast_rows"] = {f"{k}|{m}": {"rows": n, "actual_known": known[(k, m)]} for (k, m), n in sorted(counts.items())}
out["research_snapshot_rows"] = {"rows": len(research), "games": sorted({r["game_id"] for r in research})}
se = collections.defaultdict(list)
for r in research:
    if num(v(r.get("actual"))) and num(v(r.get("projection"))):
        se[r.get("quantity")].append(v(r["actual"]) - v(r["projection"]))
out["locked_snapshot_sim_team_error"] = {k: {"n": len(e), "mae": round(sum(map(abs, e)) / len(e), 2)} for k, e in se.items()}
sc = collections.defaultdict(list); hl = []; bw = []
for r in sup["game_script"]:
    if r["metric"] == "halftime_leader": hl.append(r["hit"])
    elif r["metric"] == "home_win_prob": bw.append(r["brier"])
    else: sc[r["metric"]].append(r["actual"] - r["forecast"])
out["game_script"] = {"halftime_leader_hits": f"{sum(hl)}/{len(hl)}", "home_win_brier_mean": round(sum(bw) / len(bw), 4), "home_win_n": len(bw),
                      **{m: {"n": len(e), "mae": round(sum(map(abs, e)) / len(e), 2)} for m, e in sc.items()}}
cd = [r["error"] for r in sup["combined_derived"]]
out["combined_rush_rec_derived"] = {"n": len(cd), "mae": round(sum(map(abs, cd)) / len(cd), 2) if cd else None}
sp = collections.defaultdict(list)
for r in sup["min_ne_sim_player_box"]:
    if r["actual"] is not None: sp[r["metric"]].append(r)
out["min_ne_sim_player_box"] = {m: {"n": len(x), "mae": round(sum(abs(r["error"]) for r in x) / len(x), 2),
                                    "in_p10_p90": f"{sum(r['in_p10_p90'] for r in x)}/{len(x)}"} for m, x in sp.items()}
mk = sup["min_ne_sim_vs_market"]
out["min_ne_sim_vs_market"] = {"n": len(mk), "brier_model": round(sum(r["brier_model"] for r in mk) / len(mk), 4) if mk else None,
                               "brier_book_novig": round(sum(r["brier_book"] for r in mk) / len(mk), 4) if mk else None}
out["breakout_candidates"] = sup["breakout_candidates"]
out["games"] = [{k: g[k] for k in ("game_id", "kickoff_utc", "packet_commit", "packet_generated_utc", "push_utc", "generated_before_kickoff",
                                   "pushed_before_kickoff", "execution_class", "final")} for g in sup["games"]]
(ROOT / "research/week14_p2_native_grading/summary.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
print(json.dumps(out, indent=1)[:9000])
