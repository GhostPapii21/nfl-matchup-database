"""Honest held-out test of the rule-search approach: search tier x condition cells on ONE half only, freeze the winners,
then grade them on the other half. Both directions.

    python3 research/archetype_matchup_2026-12-05/honest_rules.py -> honest_rules.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze import DEV, HELD, boot, dec  # noqa: E402
from model import prep  # noqa: E402


def conditions(d, ref):
    q = lambda c, p: ref[c].quantile(p)
    return {
        "any": pd.Series(True, index=d.index),
        "line 10%+ under season avg": d.line <= 0.9 * d.ypg,
        "line 10%+ under season median": d.line <= 0.9 * d.med_g,
        "line above season avg": d.line > d.ypg,
        "lane soft (top third)": d.lane_z >= q("lane_z", 2 / 3),
        "lane tough (bottom third)": d.lane_z <= q("lane_z", 1 / 3),
        "def pass yds/g top fifth": d.d_pass_yds_pg >= q("d_pass_yds_pg", .8),
        "def pass yds/g bottom fifth": d.d_pass_yds_pg <= q("d_pass_yds_pg", .2),
        "def faces most pass att (top third)": d.d_pass_att_pg >= q("d_pass_att_pg", 2 / 3),
        "game total top third": d.total_line >= q("total_line", 2 / 3),
        "game total bottom third": d.total_line <= q("total_line", 1 / 3),
        "team underdog 3.5+": d.team_fav <= -3.5,
        "team favorite 3.5+": d.team_fav >= 3.5,
        "coverage fit bad (bottom third)": d.cov_fit <= q("cov_fit", 1 / 3),
        "coverage fit good (top third)": d.cov_fit >= q("cov_fit", 2 / 3),
        "1+ starting CB/S out": d.db_out >= 1,
        "1+ starting LB out": d.lb_out >= 1,
        "dome": d.dome == 1,
        "engine STEP UP": d.engine_action == "STEP_UP",
        "engine FADE": d.engine_action == "FADE",
    }


def search(tr, min_n=15, min_edge=0.08):
    found = []
    C = conditions(tr, tr)
    for arch in ["ALL", "ALPHA", "DEEP", "MID", "SHORT"]:
        am = pd.Series(True, index=tr.index) if arch == "ALL" else tr.archetype == arch
        for cname, cm in C.items():
            g = tr[am & cm.fillna(False)]
            if len(g) < min_n or (arch == "ALL" and cname == "any"):
                continue
            h = g.o.mean()
            if abs(h - 0.5) >= min_edge:
                found.append({"arch": arch, "cond": cname, "side": "over" if h > .5 else "under", "train_hit": round(h, 3), "train_n": len(g)})
    return sorted(found, key=lambda r: -abs(r["train_hit"] - .5))


def apply(te, ref, rules):
    C = conditions(te, ref)
    side = pd.Series("", index=te.index)
    for r in rules[::-1]:      # strongest rule written last wins
        am = pd.Series(True, index=te.index) if r["arch"] == "ALL" else te.archetype == r["arch"]
        side[am & C[r["cond"]].fillna(False)] = r["side"]
    return side


def grade(d, side):
    out = {}
    for s in ("over", "under"):
        g = d[side == s]
        if s == "under":
            g = g[g.under.notna()]
        if not len(g):
            out[s] = {"n": 0}
            continue
        w = (g.actual > g.line) if s == "over" else (g.actual < g.line)
        pr = np.where(w, dec(g[s]) - 1, -1.0)
        out[s] = {"n": int(len(g)), "hit": round(float(w.mean()), 3), "roi": round(float(pr.mean()), 3),
                  "roi_ci": boot(g.assign(_p=pr), lambda x: x._p.mean()) if len(g) >= 15 else None}
    return out


def main():
    y = prep()
    R = {}
    for name, tr_w, te_w in [("search wk8-10 -> grade wk11-12", DEV, HELD), ("search wk11-12 -> grade wk8-10", HELD, DEV)]:
        tr, te = y[y.week.isin(tr_w)], y[y.week.isin(te_w)]
        rules = search(tr)
        side = apply(te, tr, rules)
        R[name] = {"n_rules_found": len(rules), "rules": rules, "graded": grade(te, side)}
        # which of the found rules held up on their own
        per = []
        C = conditions(te, tr)
        for r in rules:
            am = pd.Series(True, index=te.index) if r["arch"] == "ALL" else te.archetype == r["arch"]
            g = te[am & C[r["cond"]].fillna(False)]
            per.append({**r, "test_n": int(len(g)), "test_hit": round(float(g.o.mean()), 3) if len(g) else None,
                        "held_same_direction": bool(len(g) and ((g.o.mean() > .5) == (r["side"] == "over")))})
        R[name]["per_rule"] = per
        same = sum(p["held_same_direction"] for p in per)
        print(f"\n== {name}: {len(rules)} rules found on the search half; {same} pointed the same way on the test half ==")
        print("graded on test half:", R[name]["graded"])
        for p in per[:25]:
            print(f"  {p['arch']:5s} {p['cond']:38s} {p['side']:5s} search {p['train_hit']:.0%} n{p['train_n']:3d} -> test {p['test_hit']} n{p['test_n']}")
    json.dump(R, open(HERE / "honest_rules.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
