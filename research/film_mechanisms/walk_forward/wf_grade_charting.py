#!/usr/bin/env python3
"""Grade the frozen CHARTING addendum prereg (PREREG_ADDENDUM_CHARTING_WK14.json) on 2026 wk14+ REG games. refs NFL-98. Shadow only.
usage: wf_grade_charting.py [--no-download] [--dry-run-week 13]. Refuses if the addendum hash or charting_metrics.py hash changed.
Uses the same free nflverse files as wf_grade.py (cache/). Writes results/WF_GRADE_CHARTING_<date>.json/.md."""
import argparse, hashlib, json, math, os, sys, time, urllib.request
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import charting_metrics as M
SRC = {"pbp": ("pbp.parquet", "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_2026.parquet"),
       "ftn": ("ftn.parquet", "https://github.com/nflverse/nflverse-data/releases/download/ftn_charting/ftn_charting_2026.parquet")}
def binom_p(k, n): return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n if n else None
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-download", action="store_true"); ap.add_argument("--dry-run-week"); a = ap.parse_args()
    pre = json.load(open(os.path.join(HERE, "PREREG_ADDENDUM_CHARTING_WK14.json"))); body = pre["body"]
    sha = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if sha != pre["body_sha256"]: print("ADDENDUM HASH MISMATCH; refusing"); return 8
    if hashlib.sha256(open(os.path.join(HERE, "charting_metrics.py"), "rb").read()).hexdigest() != body["metric_code_sha256"]: print("METRIC CODE CHANGED; refusing"); return 8
    cache = os.path.join(HERE, "cache"); os.makedirs(cache, exist_ok=True); pulled = {}
    for k, (fn, url) in SRC.items():
        dest = os.path.join(cache, fn)
        if not a.no_download: urllib.request.urlretrieve(url, dest)
        pulled[k] = time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(os.path.getmtime(dest)))
    pbp = pd.read_parquet(os.path.join(cache, "pbp.parquet")); ftn = pd.read_parquet(os.path.join(cache, "ftn.parquet"))
    weeks = [int(x) for x in a.dry_run_week.split(",")] if a.dry_run_week else sorted(int(w) for w in pbp[(pbp.week >= 14) & (pbp.season_type == "REG")].week.unique())
    P = M.prep(pbp[(pbp.week.isin(weeks)) & (pbp.season_type == "REG")], ftn)
    res = []; byt = {}
    for pr in body["predictions"]:
        s = pr["spec"]; r = M.team_metric(P, s["team"], s["metric"])
        if r["n_a"] < s["min_each_bucket"] or r["n_b"] < s["min_each_bucket"]: v = "not_yet_testable"
        else: v = "hit" if ((r["diff"] > 0) == (s["op"] == ">")) else "miss"
        res.append({"lesson_id": pr["lesson_id"], "verdict": v, "observed": r})
        t = byt.setdefault(pr["topic"], [0, 0])
        if v != "not_yet_testable": t[1] += 1; t[0] += v == "hit"
    tag = "DRYRUN_" if a.dry_run_week else ""
    out = {"graded_at_et": time.strftime("%Y-%m-%d %H:%M %Z"), "addendum_sha256": sha, "weeks": weeks, "sources_pulled": pulled, "results": res,
           "by_topic": {k: {"hits": h, "n": n, "p": binom_p(h, n)} for k, (h, n) in byt.items()}, "note": "shadow only; passing makes a lesson eligible for Rico's review, nothing auto-applies"}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True); d = time.strftime("%Y-%m-%d")
    json.dump(out, open(os.path.join(HERE, "results", f"WF_GRADE_CHARTING_{tag}{d}.json"), "w"), indent=1)
    md = [f"# Charting addendum grade {out['graded_at_et']} (weeks {weeks}, addendum {sha[:12]})", "", "Shadow only; nothing applied.", ""]
    md += [f"- {k}: {v['hits']}/{v['n']} hits, p={v['p']}" for k, v in out["by_topic"].items()]
    open(os.path.join(HERE, "results", f"WF_GRADE_CHARTING_{tag}{d}.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md)); return 0
if __name__ == "__main__": sys.exit(main())
