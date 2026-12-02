"""Summarise sim_v7 (mc/gr), spatial (sp) and DOOE outputs for KC@LA by personnel scenario into one CSV + markdown.

  python3 research/thursday_kc_la_2026-12-03/summarize_scenarios.py <run_root> <out_dir>
run_root/<scenario>/{sim_v7,sp,dooe}/2026_13_KC_LA.*.json (any engine dir may be missing).
Bias is a recalibration of mc and is not reported as an independent method.
"""
from __future__ import annotations

import glob
import json
import os
import sys

import pandas as pd

GID = "2026_13_KC_LA"
MARKETS = ("targets", "receptions", "rec_yds", "rush_att", "rush_yds", "rush_rec_yds", "pass_yds", "pass_cmp", "pass_att",
           "rec_td", "rush_td", "pass_td", "anytime_td", "qb_scrambles", "qb_designed_runs", "scrambles", "designed_runs")
QS = ("p5", "p10", "p25", "median", "p75", "p90", "p95")


def _q(d):
    alias = {"p05": "p5", "p50": "median"}
    d = {alias.get(k, k): v for k, v in d.items()}
    return {k: d.get(k) for k in QS} | {"mean": d.get("mean")}


def sim_rows(path, scen):
    doc = json.load(open(path))
    names = {p["gsis"]: (p["name"], t, p["pos"]) for t, pl in doc["meta"]["players"].items() for p in pl}
    out = []
    for r in doc["unconditional_records"]:
        if r.get("method") not in ("mc", "gr") or not r.get("player_id") or r.get("market") not in MARKETS or not r.get("distribution"):
            continue
        nm, team, pos = names.get(r["player_id"], (r["player_id"], None, None))
        lp = r.get("line_probabilities") or []
        row = dict(scenario=scen, engine="sim_v7_" + r["method"], player_id=r["player_id"], player=nm, team=team, pos=pos,
                   market=r["market"], **_q(r["distribution"]), trials=r.get("trial_count"))
        if lp:
            x = lp[0]
            row.update(book_line=x.get("line"), p_over=x.get("p_over"), p_under=x.get("p_under"), p_push=x.get("p_push"), book=x.get("book"))
        out.append(row)
    return out, doc["meta"]


def sp_rows(path, scen):
    doc = json.load(open(path))
    out = []
    recs = doc.get("records") or doc.get("players") or []
    for r in recs:
        d = r.get("distribution") or r.get("q") or {}
        if not d or r.get("market") not in MARKETS:
            continue
        out.append(dict(scenario=scen, engine="spatial_sp", player_id=r.get("player_id"), player=r.get("player"), team=r.get("team"),
                        pos=r.get("pos"), market=r.get("market"), **_q(d), trials=r.get("trial_count") or doc.get("meta", {}).get("n")))
    return out


def dooe_rows(path, scen):
    doc = json.load(open(path))
    out = []
    for r in doc.get("records") or doc.get("players") or []:
        d = r.get("distribution") or r.get("q") or {}
        if not d or r.get("market") not in MARKETS:
            continue
        if r.get("variant") not in (None, "V3_dynamic"):
            continue
        out.append(dict(scenario=scen, engine="dooe", player_id=r.get("player_id"), player=r.get("player"), team=r.get("team"),
                        pos=r.get("pos"), market=r.get("market"), **_q(d), trials=r.get("trial_count") or doc.get("meta", {}).get("n")))
    return out


def main(root, out):
    rows, metas = [], {}
    for sd in sorted(glob.glob(os.path.join(root, "*"))):
        scen = os.path.basename(sd)
        p = os.path.join(sd, "sim_v7", f"{GID}.sim_v7.json")
        if os.path.exists(p):
            r, m = sim_rows(p, scen)
            rows += r
            metas[scen] = {"personnel_scenario": m["game"].get("personnel_scenario"), "exclude": m["game"].get("exclude"),
                           "returning": m["game"].get("returning"), "workload": m["game"].get("workload"), "cutoff": m["game"].get("cutoff")}
        p = os.path.join(sd, "sp", f"{GID}.sp.json")
        if os.path.exists(p):
            rows += sp_rows(p, scen)
        p = os.path.join(sd, "dooe", f"{GID}.dooe.json")
        if os.path.exists(p):
            rows += dooe_rows(p, scen)
    df = pd.DataFrame(rows)
    os.makedirs(out, exist_ok=True)
    df.to_csv(os.path.join(out, "kc_la_all_players_by_scenario.csv"), index=False)
    json.dump(metas, open(os.path.join(out, "scenario_meta.json"), "w"), indent=1)
    return df


if __name__ == "__main__":
    d = main(sys.argv[1], sys.argv[2])
    print(d.groupby(["scenario", "engine"]).size())
