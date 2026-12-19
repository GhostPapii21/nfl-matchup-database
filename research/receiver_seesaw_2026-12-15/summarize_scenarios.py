"""Summarise sim_v7 (mc/gr), spatial (sp) and DOOE outputs for one game by personnel scenario into one CSV + markdown.

  python3 research/receiver_seesaw_2026-12-15/summarize_scenarios.py <run_root> <out_dir>
run_root/<scenario>/{sim_v7,sp,dooe}/2026_13_KC_LA.*.json (any engine dir may be missing).
Bias is a recalibration of mc and is not reported as an independent method.
"""
from __future__ import annotations

import glob
import json
import os
import sys

import pandas as pd

GID = os.environ.get("GID", "2026_15_SF_LAC")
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
        if lp:   # pinnacle when quoted (sharpest), else the first book; every book's line is in the JSON
            x = next((y for y in lp if y.get("book") == "pinnacle"), lp[0])
            row.update(book_line=x.get("line"), p_over=x.get("p_over"), p_under=x.get("p_under"), p_push=x.get("p_push"), book=x.get("book"))
        out.append(row)
    return out, doc["meta"]


def sp_rows(path, scen):
    """spatial matchup mode (the mode the ceiling rule uses), unconditional over game scripts."""
    doc = json.load(open(path))
    out = []
    recs = doc.get("records") or doc.get("players") or []
    for r in recs:
        d = r.get("distribution") or r.get("q") or {}
        if not d or r.get("market") not in MARKETS or r.get("scenario", "unconditional") != "unconditional" or r.get("mode") != "matchup":
            continue
        out.append(dict(scenario=scen, engine="spatial_sp", player_id=r.get("player_id"), player=r.get("player_name"), team=r.get("team"),
                        pos=r.get("position"), market=r.get("market"), **_q(d), trials=r.get("trial_count") or doc.get("meta", {}).get("n")))
    return out


def dooe_rows(path, scen):
    """DOOE V3_dynamic (its primary variant), unconditional over game scripts."""
    doc = json.load(open(path))
    out = []
    for r in doc.get("records") or doc.get("players") or []:
        d = r.get("distribution") or r.get("q") or {}
        if not d or r.get("market") not in MARKETS:
            continue
        if r.get("method") != "V3_dynamic" or r.get("scenario", "unconditional") != "unconditional":
            continue
        out.append(dict(scenario=scen, engine="dooe", player_id=r.get("player_id"), player=r.get("player_name"), team=r.get("team"),
                        pos=r.get("position"), market=r.get("market"), **_q(d), trials=r.get("trial_count") or doc.get("meta", {}).get("n")))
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
    df.to_csv(os.path.join(out, "all_players_by_scenario.csv"), index=False)
    json.dump(metas, open(os.path.join(out, "scenario_meta.json"), "w"), indent=1)
    write_md(df, os.path.join(out, "scenarios.md"))
    return df


def write_md(df, path):
    """One table per market with a book line: every scenario side by side, all four engines' medians, sim_v7 exact-line P(over)."""
    lines = [f"# {GID} by personnel scenario (research only, not weighted, projection_ready=false)", "",
             "Medians per engine; P(over) is sim_v7's exact count over 100k trials at the book line (pinnacle when quoted). "
             "spatial = matchup mode, DOOE = V3_dynamic, both unconditional over game script. Bias is an mc recalibration, not shown as a method.", ""]
    mc = df[(df.engine == "sim_v7_mc") & df.book_line.notna()]
    piv = {}
    for e in ("sim_v7_mc", "sim_v7_gr", "spatial_sp", "dooe"):
        piv[e] = df[df.engine == e].set_index(["scenario", "player_id", "market"])["median"]
    for mk in ("rec_yds", "rush_yds", "receptions", "rush_att", "pass_yds", "rush_rec_yds"):
        m = mc[mc.market == mk]
        if m.empty:
            continue
        lines += [f"## {mk}", "", "| scenario | player | line | mc med | gr med | sp med | dooe med | P(over) mc | P(over) gr |", "|---|---|---|---|---|---|---|---|---|"]
        gr = df[(df.engine == "sim_v7_gr")].set_index(["scenario", "player_id", "market"])["p_over"]
        for r in m.sort_values(["player", "scenario"]).itertuples():
            k = (r.scenario, r.player_id, mk)
            g = lambda e: piv[e].get(k) if k in piv[e].index else None
            fm = lambda v: "" if v is None or v != v else f"{v:.1f}"
            fp = lambda v: "" if v is None or v != v else f"{v:.3f}"
            lines.append(f"| {r.scenario} | {r.player} | {r.book_line} | {fm(r.median)} | {fm(g('sim_v7_gr'))} | {fm(g('spatial_sp'))} | "
                         f"{fm(g('dooe'))} | {fp(r.p_over)} | {fp(gr.get(k) if k in gr.index else None)} |")
        lines.append("")
    open(path, "w").write("\n".join(lines))


if __name__ == "__main__":
    d = main(sys.argv[1], sys.argv[2])
    print(d.groupby(["scenario", "engine"]).size())
