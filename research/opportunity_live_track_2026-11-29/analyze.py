import json, math, statistics as st, collections
G = json.load(open("graded.json"))
R = {}
def brier(ps, ys): return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ps)
def buckets(ps, ys, edges=(0, .1, .2, .3, .4, .5, .6, 1.01)):
    out = []
    for lo, hi in zip(edges, edges[1:]):
        idx = [i for i, p in enumerate(ps) if lo <= p < hi]
        if idx: out.append({"bucket": f"{int(lo*100)}-{min(int(hi*100),100)}%", "n": len(idx), "predicted": round(st.mean(ps[i] for i in idx), 3), "hit": round(st.mean(ys[i] for i in idx), 3)})
    return out
# A. usage-model simulation (Opportunity tab), weeks 10-12
for stat in ("rec", "rush"):
    rs = [g for g in G if g["stat"] == stat and g["p"]]
    for t in ("70", "80", "90", "100"):
        ps = [g["p"].get(t) for g in rs]; ys = [int(g["actual"] >= int(t)) for g in rs]
        keep = [i for i, p in enumerate(ps) if p is not None]
        ps = [ps[i] for i in keep]; ys = [ys[i] for i in keep]
        base = st.mean(ys)
        R[f"sim_{stat}_{t}"] = {"n": len(ps), "predicted_avg": round(st.mean(ps), 3), "hit_rate": round(base, 3), "brier": round(brier(ps, ys), 4),
                               "brier_flat": round(brier([base]*len(ys), ys), 4), "calibration": buckets(ps, ys)}
    # median bias
    d = [g["actual"] - g["proj_median"] for g in rs if g["proj_median"] is not None]
    dm = [g["actual"] - g["proj_mean"] for g in rs if g["proj_mean"] is not None]
    R[f"sim_{stat}_median_bias"] = {"n": len(d), "actual_minus_median_mean": round(st.mean(d), 1), "actual_minus_median_median": round(st.median(d), 1),
                                   "actual_minus_mean_mean": round(st.mean(dm), 1)}
    # by projection tier (top guys)
    top = [g for g in rs if (g["proj_median"] or 0) >= 55]
    if top: R[f"sim_{stat}_top_median_bias"] = {"n": len(top), "actual_minus_median_mean": round(st.mean(g["actual"] - g["proj_median"] for g in top), 1),
                                                "actual_minus_mean_mean": round(st.mean(g["actual"] - g["proj_mean"] for g in top), 1)}
    # vs book main line
    wl = [g for g in rs if g.get("main_line") and g["proj_median"] is not None]
    if wl:
        R[f"vs_book_{stat}"] = {"n": len(wl), "model_median_minus_line": round(st.mean(g["proj_median"] - g["main_line"] for g in wl), 1),
            "actual_minus_line_mean": round(st.mean(g["actual"] - g["main_line"] for g in wl), 1),
            "actual_minus_line_median": round(st.median(g["actual"] - g["main_line"] for g in wl), 1),
            "over_hit": round(st.mean(int(g["actual"] > g["main_line"]) for g in wl), 3),
            "mae_model_median": round(st.mean(abs(g["actual"] - g["proj_median"]) for g in wl), 1),
            "mae_book_line": round(st.mean(abs(g["actual"] - g["main_line"]) for g in wl), 1),
            "mae_avg_of_both": round(st.mean(abs(g["actual"] - (g["proj_median"] + g["main_line"]) / 2) for g in wl), 1),
            "when_model_below_line_by_10plus": None}
        lo = [g for g in wl if g["proj_median"] <= g["main_line"] - 10]
        hi = [g for g in wl if g["proj_median"] >= g["main_line"] + 10]
        R[f"vs_book_{stat}"]["when_model_below_line_by_10plus"] = {"n": len(lo), "under_hit": round(st.mean(int(g["actual"] < g["main_line"]) for g in lo), 3) if lo else None}
        R[f"vs_book_{stat}"]["when_model_above_line_by_10plus"] = {"n": len(hi), "over_hit": round(st.mean(int(g["actual"] > g["main_line"]) for g in hi), 3) if hi else None}
# B. 80-yard watch model (weeks 11-12) and stars
for stat in ("rec", "rush"):
    rs = [g for g in G if g["stat"] == stat and g["w_p80"] is not None]
    for t, k in (("80", "w_p80"), ("100", "w_p100")):
        ps = [g[k] for g in rs]; ys = [int(g["actual"] >= int(t)) for g in rs]
        if ps: R[f"watch_{stat}_{t}"] = {"n": len(ps), "predicted_avg": round(st.mean(ps), 3), "hit_rate": round(st.mean(ys), 3), "brier": round(brier(ps, ys), 4), "calibration": buckets(ps, ys)}
stars = collections.defaultdict(list)
for g in G:
    if g.get("stars"): stars[g["stars"]].append(g)
R["stars"] = {s: {"n": len(v), "pred80": round(st.mean((x["blend80"] or x["w_p80"]) for x in v), 3), "hit80": round(st.mean(int(x["actual"] >= 80) for x in v), 3),
                  "hit100": round(st.mean(int(x["actual"] >= 100) for x in v), 3),
                  "players": sorted([(x["player"], x["game_id"][5:], x["actual"]) for x in v], key=lambda z: -z[2])} for s, v in sorted(stars.items())}
unstar80 = [g for g in G if g["w_p80"] is not None and not g.get("stars") and g["actual"] >= 80]
R["missed_80_games_not_starred"] = sorted([(g["player"], g["game_id"][5:], g["actual"], g["w_p80"], g["p"].get("80")) for g in unstar80], key=lambda z: -z[2])
# C. against FanDuel's alt price at 79.5 / 99.5
for rung, key in (("80", "fd79"), ("100", "fd99"), ("70", "fd69"), ("90", "fd89")):
    for stat in ("rec", "rush"):
        rs = [g for g in G if g["stat"] == stat and g.get(key) and g["p"].get(rung) is not None]
        if len(rs) < 5: continue
        ys = [int(g["actual"] >= int(rung)) for g in rs]
        bk = [g[key] for g in rs]; sim = [g["p"][rung] for g in rs]
        lg = lambda p: math.log(min(max(p, 1e-4), 1-1e-4) / (1 - min(max(p, 1e-4), 1-1e-4)))
        blend = [1/(1+math.exp(-(0.5*lg(a)+0.5*lg(b)))) for a, b in zip(sim, bk)]
        e = {"n": len(rs), "book_break_even_avg": round(st.mean(bk), 3), "hit_rate": round(st.mean(ys), 3), "sim_avg": round(st.mean(sim), 3),
             "brier_book": round(brier(bk, ys), 4), "brier_sim": round(brier(sim, ys), 4), "brier_blend": round(brier(blend, ys), 4)}
        if rung in ("80", "100"):
            wr = [g for g in rs if g["w_p80"] is not None]
            if wr:
                wk = "w_p80" if rung == "80" else "w_p100"
                e["watch_n"] = len(wr); e["brier_watch"] = round(brier([g[wk] for g in wr], [int(g["actual"] >= int(rung)) for g in wr]), 4)
                e["brier_book_same_rows"] = round(brier([g[key] for g in wr], [int(g["actual"] >= int(rung)) for g in wr]), 4)
        # flat-bet result where sim beats book break-even by 5+ points
        pick = [g for g, s, b in zip(rs, sim, bk) if s - b >= 0.05]
        if pick:
            pnl = [(1 / g[key] - 1) if g["actual"] >= int(rung) else -1 for g in pick]
            e["sim_edge5_bets"] = {"n": len(pick), "hit": round(st.mean(int(g["actual"] >= int(rung)) for g in pick), 3), "roi": round(st.mean(pnl), 3)}
        pickb = [g for g, s, b in zip(rs, blend, bk) if s - b >= 0.03]
        if pickb:
            pnl = [(1 / g[key] - 1) if g["actual"] >= int(rung) else -1 for g in pickb]
            e["blend_edge3_bets"] = {"n": len(pickb), "hit": round(st.mean(int(g["actual"] >= int(rung)) for g in pickb), 3), "roi": round(st.mean(pnl), 3)}
        R[f"fd_{stat}_{rung}"] = e
# D. focus players
F = ["Ja'Marr Chase", "Tee Higgins", "Jaxon Smith-Njigba", "Chris Olave"]
R["focus_history"] = [{k: g[k] for k in ("player", "game_id", "proj_median", "main_line", "actual", "w_p80", "stars")} | {"p80_sim": g["p"].get("80"), "p100_sim": g["p"].get("100")} for g in G if g["player"] in F]
json.dump(R, open("backtest_results.json", "w"), indent=1)
for k, v in R.items():
    if k in ("stars", "missed_80_games_not_starred", "focus_history"): print(k, json.dumps(v)[:1500]); continue
    print(k, {a: b for a, b in v.items() if a != "calibration"})
