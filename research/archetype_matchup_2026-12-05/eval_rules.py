"""Grade the matchup calls (rules.py) on 2026 wk8-12 FanDuel receiving-yards main lines and alt-over rungs.

    python3 research/archetype_matchup_2026-12-05/eval_rules.py   -> rules_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze import boot, dec, DEV, HELD  # noqa: E402
from rules import matchup_call  # noqa: E402


def calls(df):
    out = df.apply(lambda r: matchup_call(r.archetype, r.line if "line" in r else r.main_line, r.ypg, r.d_pass_yds_pg, r.lane_z, r.get('cov_fit', float('nan'))), axis=1)
    df["call"] = [c[0] for c in out]
    df["rule"] = [c[1] for c in out]
    return df


def main():
    m = pd.read_csv(HERE / "main_rows.csv")
    y = m[(m.market == "receiving_yards") & m.archetype.isin(["ALPHA", "DEEP", "MID", "SHORT"])].copy()
    y = calls(y)
    y["eg"] = (y.engine_med - y.line) / y.line.clip(lower=10)
    y["engine_action"] = np.where(y.eg >= .15, "STEP_UP", np.where(y.eg <= -.15, "FADE", np.where(y.eg.notna(), "AGREE", "NO_ENGINE")))
    R = {"main": {}, "rungs": {}, "engine_x_call": {}}
    print("== Main line, by rule: over hit (dev / held) | over ROI [90% CI] | under hit, ROI (two-sided wk10-12 only) ==")
    for rule, g in y.groupby("rule"):
        ow = (g.actual > g.line)
        op = np.where(ow, dec(g.over) - 1, -1.0)
        u = g[g.under.notna()]
        uw = u.actual < u.line
        up = np.where(uw, dec(u.under) - 1, -1.0)
        rec = {"n": int(len(g)), "over_hit": round(float(ow.mean()), 3),
               "over_hit_dev": round(float(ow[g.week.isin(DEV)].mean()), 3), "over_hit_held": round(float(ow[g.week.isin(HELD)].mean()), 3),
               "n_dev": int(g.week.isin(DEV).sum()), "n_held": int(g.week.isin(HELD).sum()),
               "over_roi": round(float(op.mean()), 3), "over_roi_ci": boot(g.assign(_p=op), lambda x: x._p.mean()),
               "under_n": int(len(u)), "under_hit": round(float(uw.mean()), 3) if len(u) else None,
               "under_roi": round(float(up.mean()), 3) if len(u) else None,
               "under_roi_ci": boot(u.assign(_p=up), lambda x: x._p.mean()) if len(u) >= 15 else None}
        R["main"][rule] = rec
        print(f"{rule:20s} n={rec['n']:3d} over {rec['over_hit']:.0%} ({rec['over_hit_dev']:.0%} n{rec['n_dev']} / {rec['over_hit_held']:.0%} n{rec['n_held']}) "
              f"ROI {rec['over_roi']:+.0%} {rec['over_roi_ci']} | under n{rec['under_n']} {rec['under_hit']} ROI {rec['under_roi']} {rec['under_roi_ci']}")
    print("\n== Engine action (PR 209) x matchup call: over hit at main ==")
    t = y.groupby(["engine_action", "call"]).apply(lambda g: f"{(g.actual > g.line).mean():.0%} n{len(g)}", include_groups=False).unstack()
    print(t.fillna("-"))
    R["engine_x_call"] = t.fillna("-").to_dict()

    r = pd.read_csv(HERE / "rung_rows.csv")
    r = r[r.archetype.isin(["ALPHA", "DEEP", "MID", "SHORT"])].copy()
    r = calls(r)
    r["off"] = r.rung - r.main_line
    r["band"] = pd.cut(r.off, [-1e9, -15, -5, 5, 15, 1e9], labels=["line-20", "line-10", "main", "line+10", "line+20"])
    print("\n== Alt-over rungs by matchup call: hit vs FanDuel break-even, ROI ==")
    for (call, band), g in r.groupby(["call", "band"], observed=True):
        prof = np.where(g.win == 1, dec(g.price) - 1, -1.0)
        R["rungs"][f"{call}|{band}"] = {"n": int(len(g)), "players": int(g.groupby(["game_id", "player_id"]).ngroups),
                                       "hit": round(float(g.win.mean()), 3), "priced": round(float(g.be.mean()), 3),
                                       "roi": round(float(prof.mean()), 3), "roi_ci": boot(g.assign(_p=prof), lambda x: x._p.mean(), 1000)}
        x = R["rungs"][f"{call}|{band}"]
        print(f"{call:11s} {band:8s} n={x['n']:4d} ({x['players']} player-games) hit {x['hit']:.0%} vs {x['priced']:.0%} ROI {x['roi']:+.0%} {x['roi_ci']}")
    json.dump(R, open(HERE / "rules_results.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
