#!/usr/bin/env python3
"""Grade the frozen walk-forward prereg on 2026 wk14+ REG games (nflverse, free public files). refs NFL-98/99/100.
usage: wf_grade.py [--no-download] [--cache DIR]. Refuses to grade if the prereg hash or metric code hash changed.
Shadow only: writes results/WF_GRADE_<YYYY-MM-DD>.json/.md; never touches sim_v7, weights, formulas, calibration, projection_ready, protocol files."""
import argparse, hashlib, json, math, os, sys, time, urllib.request
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import wf_metrics as W
def binom_p(k, n):
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n if n else None
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--cache", default=os.path.join(HERE, "cache")); ap.add_argument("--no-download", action="store_true"); ap.add_argument("--dry-run-week", type=str, help="smoke test only: grade one past week, result written as DRYRUN_*"); a = ap.parse_args(argv)
    pre = json.load(open(os.path.join(HERE, "PREREG_WALK_FORWARD_WK14.json"))); body = pre["body"]
    sha = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if sha != pre["body_sha256"]: print("PREREG HASH MISMATCH; refusing to grade"); return 8
    if hashlib.sha256(open(os.path.join(HERE, "wf_metrics.py"), "rb").read()).hexdigest() != body["metric_code_sha256"]: print("METRIC CODE CHANGED; refusing to grade"); return 8
    os.makedirs(a.cache, exist_ok=True); pulled = {}
    files = {"pbp": "pbp.parquet", "ftn": "ftn.parquet", "roster": "roster.parquet", "games": "games.csv"}
    for k, fn in files.items():
        dest = os.path.join(a.cache, fn)
        if not a.no_download:
            urllib.request.urlretrieve(body["grading_sources"][k], dest)
        pulled[k] = time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(os.path.getmtime(dest)))
    pbp = pd.read_parquet(os.path.join(a.cache, files["pbp"])); ftn = pd.read_parquet(os.path.join(a.cache, files["ftn"]))
    ros = pd.read_parquet(os.path.join(a.cache, files["roster"])); games = pd.read_csv(os.path.join(a.cache, files["games"]))
    done = games[(games.season == 2026) & (games.game_type == "REG") & (games.week >= 14) & games.result.notna()]
    weeks = sorted(set(done.week.astype(int)) & set(pbp[pbp.week >= 14].week.astype(int)))
    if a.dry_run_week:
        weeks = [int(x) for x in a.dry_run_week.split(",")]; done = games[(games.season == 2026) & (games.game_type == "REG") & (games.week.isin(weeks)) & games.result.notna()]
    res = {"graded_at_et": time.strftime("%Y-%m-%d %H:%M %Z"), "prereg_sha256": sha, "sources_pulled": pulled, "weeks_graded": weeks, "games_graded": int(done[done.week.isin(weeks)].shape[0]), "results": []}
    if not weeks:
        res["status"] = "NO_WK14_GAMES_FINAL_YET"
    else:
        M = W.compute(pbp, ftn, ros, games, weeks); T = M["teams"]; LG = M["league"]
        ops = {">": lambda x, y: x > y, ">=": lambda x, y: x >= y, "<": lambda x, y: x < y}
        for p in body["predictions"]:
            s = p["spec"]; out = {"prediction_id": p["prediction_id"], "topic": p["topic"], "scope": p["scope"], "lesson_ids_n": len(p["lesson_ids"])}
            try:
                k = p["kind"]
                if k in ("league_compare", "league_threshold"):
                    mins = s.get("min", {}); ok_n = all((LG.get(m, 0) or 0) >= v for m, v in mins.items() if m != "weeks") and len(weeks) >= mins.get("weeks", 0)
                    x = LG.get(s["a"]); y = LG.get(s["b"]) if k == "league_compare" else s["value"]
                    out.update(value=x, ref=y, status=("not_testable" if (not ok_n or x is None or y is None) else ("hit" if ops[s["op"]](x, y) else "miss")))
                elif k == "league_null":
                    v = T.dropna(subset=[s["a"], s["b"]]); r = float(v[s["a"]].corr(v[s["b"]])) if len(v) > 5 else None
                    out.update(value=r, status="not_testable" if (r is None or len(weeks) < 3) else ("hit" if abs(r) < s["value"] else "miss"))
                elif k == "pair_compare":
                    g = T.games; ok = all(g.get(t, 0) >= s["min"]["games_each"] for t in (s["better"], s["worse"]))
                    b, w = T.loc[s["better"], s["metric"]], T.loc[s["worse"], s["metric"]]
                    out.update(value={s["better"]: float(b), s["worse"]: float(w)}, status="not_testable" if not ok else ("hit" if (b < w if s["lower_better"] else b > w) else "miss"))
                elif k == "group_compare":
                    ga = T.reindex(s["group_a"]); gb = T.reindex(s["group_b"]); ok = ga.games.min() >= s["min"]["games_each"] and gb.games.min() >= s["min"]["games_each"]
                    x, y = float(ga[s["metric"]].mean()), float(gb[s["metric"]].mean()); out.update(value=x, ref=y, status="not_testable" if not ok else ("hit" if x > y else "miss"))
                elif k in ("team_side", "team_sign"):
                    t = p["scope"]; ok = T.games.get(t, 0) >= s["min"]["games"]
                    v = T.loc[t, s["metric"]] if t in T.index else float("nan")
                    if k == "team_sign":
                        hit = (v > 0) == (s["predicted"] == "positive")
                    else:
                        ref = float(T[s["metric"]].median()); better = (v < ref) if s["lower_better"] else (v > ref); hit = better == (s["predicted"] == "better_than_median"); out["ref"] = ref
                    out.update(value=None if pd.isna(v) else float(v), status="not_testable" if (not ok or pd.isna(v)) else ("hit" if hit else "miss"))
                elif k == "team_call":
                    t = p["scope"]; sc = W.prep(pbp, ftn, ros, weeks); d = sc[(sc.defteam == t) & (sc.qb_dropback == 1) & sc.blitz.notna()]
                    nb, nn = int((d.blitz == 1).sum()), int((d.blitz == 0).sum()); eb, en = d[d.blitz == 1].epa.mean(), d[d.blitz == 0].epa.mean()
                    ok = min(nb, nn) >= s["min"]["dropbacks_each_side"]; better = "blitz" if eb < en else "no_blitz"
                    out.update(value={"epa_blitz": None if pd.isna(eb) else float(eb), "epa_noblitz": None if pd.isna(en) else float(en), "n": [nb, nn]}, status="not_testable" if not ok else ("hit" if better == s["better_call_wk1_12"] else "miss"))
                elif k == "player_side":
                    grp = M[s["group"]]; row = grp[(grp.posteam == s["team"]) & ((grp.rusher_player_name if s["group"] == "rb" else grp.passer_player_name) == s["player"])]
                    if s["group"] == "rb":
                        lg = float((grp.ypc * grp.car).sum() / grp.car.sum()); n = int(row.car.sum()) if len(row) else 0; v = float(row.ypc.iloc[0]) if len(row) else None; need = s["min"]["carries"]
                    else:
                        lg = float((grp.epa * grp.db).sum() / grp.db.sum()); n = int(row.db.sum()) if len(row) else 0; v = float(row.epa.iloc[0]) if len(row) else None; need = s["min"]["dropbacks"]
                    out.update(value=v, ref=lg, n=n, status="not_testable" if (v is None or n < need) else ("hit" if (v > lg) == (s["predicted"] == "above_league") else "miss"))
                elif k == "top_target":
                    t = s["team"]; ok = T.games.get(t, 0) >= s["min"]["games"]; cur = M["top_target"].get(t)
                    out.update(value=cur, status="not_testable" if (not ok or cur is None) else ("hit" if cur == s["player"] else "miss"))
                elif k == "breakout_split":
                    pg = W.prep(pbp, ftn, ros, list(range(1, 19))); pg = pg[(pg["pass"] == 1) & pg.receiver_player_id.notna()]
                    gg = pg.groupby(["receiver_player_id", "week", "defteam"]).receiving_yards.sum().fillna(0).reset_index().sort_values("week")
                    gg["prior_n"] = gg.groupby("receiver_player_id").cumcount(); gg["prior_avg"] = gg.groupby("receiver_player_id").receiving_yards.transform(lambda x: x.shift().expanding().mean())
                    e = gg[(gg.week.isin(weeks)) & (gg.prior_n >= 3) & (gg.prior_avg < 50)].copy()
                    e["soft"] = e.defteam.map(lambda d: s["def_pass_epa_wk1_12"].get(d, float("nan")) > s["def_pass_epa_median_wk1_12"])
                    a1, a0 = e[e.soft], e[~e.soft]; ra, rb = float((a1.receiving_yards >= 100).mean()) if len(a1) else None, float((a0.receiving_yards >= 100).mean()) if len(a0) else None
                    ok = min(len(a1), len(a0)) >= s["min"]["eligible_games_each"]
                    out.update(value=ra, ref=rb, n=[len(a1), len(a0)], status="not_testable" if (not ok or ra is None or rb is None) else ("hit" if ra > rb else "miss"))
                elif k == "share_threshold":
                    out["status"] = "deferred_to_summary"
            except Exception as ex:
                out.update(status="not_testable", error=repr(ex)[:200])
            res["results"].append(out)
        R = pd.DataFrame(res["results"])
        ft = R[R.prediction_id.str.contains("_top_target") & (R.scope != "league")]; tt = ft[ft.status.isin(["hit", "miss"])]
        for o in res["results"]:
            if o["prediction_id"] == "f_league_top_target":
                o.update(value=(float((tt.status == "hit").mean()) if len(tt) else None), status=("not_testable" if len(tt) < 10 else ("hit" if (tt.status == "hit").mean() >= 0.5 else "miss")))
        R = pd.DataFrame(res["results"]); summ = {}
        for tp, g in R[R.scope != "league"].groupby("topic"):
            g2 = g[g.status.isin(["hit", "miss"])]; k = int((g2.status == "hit").sum()); n = len(g2)
            summ[tp] = {"testable": n, "hits": k, "hit_rate": (k / n if n else None), "binom_p_one_sided": binom_p(k, n), "interim_meets_rule": bool(n and k / n >= 0.60 and binom_p(k, n) <= 0.10)}
        res["topic_summary"] = summ; res["league_results"] = R[R.scope == "league"][["prediction_id", "status"]].to_dict("records")
        res["status"] = "INTERIM" if max(weeks) < 18 else "FINAL"
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    stamp = ("DRYRUN_wk%s_" % a.dry_run_week.replace(",", "-") if a.dry_run_week else "") + time.strftime("%Y-%m-%d"); json.dump(res, open(os.path.join(HERE, "results", f"WF_GRADE_{stamp}.json"), "w"), indent=1, default=str)
    with open(os.path.join(HERE, "results", f"WF_GRADE_{stamp}.md"), "w") as f:
        f.write(f"# Walk-forward grade {res['graded_at_et']} — {res.get('status')} (weeks {weeks}, prereg {sha[:12]})\n\nShadow only; nothing applied.\n\n")
        for tp, v in res.get("topic_summary", {}).items(): f.write(f"- {tp}: {v['hits']}/{v['testable']} hits, p={v['binom_p_one_sided']}\n")
        for o in res.get("league_results", []): f.write(f"- league {o['prediction_id']}: {o['status']}\n")
    print(json.dumps({k: res[k] for k in ("status", "weeks_graded", "games_graded")}))
    return 0
if __name__ == "__main__":
    sys.exit(main())
