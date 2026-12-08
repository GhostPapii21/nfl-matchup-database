"""Task 6 / QDRE-5: build the data bundle for the matchup field dashboard (HTML in engines/spatial/heatmap_template.html)
and static PNG/SVG exports.

Everything drawn comes from the profile tables, the case-study output and the Sharp 2026 coverage file. Zone cells are
MEASURED target locations (nflverse pass_location x air_yards); route shapes are SCHEMATIC glyphs whose width encodes
the measured share of TARGETED routes (NGS charting via nflverse, prior season), never tracking paths; defender
markers are INFERRED encounter probabilities (pass-defense credits x snap mix), never assignments.

    python -m engines.spatial.heatmap_page --profiles runs/ext/profiles_2026-12-03 \
        --case runs/ext/kc_la/case/2026_13_KC_LA.case_study.json --teams KC LA --out runs/ext/dashboard
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from .data import REPO
from .zones import ZONES

TEMPLATE = os.path.join(os.path.dirname(__file__), "heatmap_template.html")
QB_SPLITS = {"all": ["all"], "pressure_proxy": ["yes", "no"], "blitz": ["yes", "no"], "play_action": ["yes", "no"],
             "man_zone": ["man", "zone"], "shell": ["single_high", "split"]}
WINDOWS = ["L3", "L5", "L6", "L7", "L10", "season", "prior_season"]


def _r(x, d=3):
    try:
        return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), d)
    except (TypeError, ValueError):
        return None


def bundle(profiles: str, case: str, teams: list) -> dict:
    cs = json.load(open(case))
    qz = pd.read_csv(os.path.join(profiles, "qb_zone.csv.gz"))
    qr = pd.read_csv(os.path.join(profiles, "qb_response.csv"))
    qt = pd.read_csv(os.path.join(profiles, "qb_targets_by_receiver.csv.gz"))
    rr = pd.read_csv(os.path.join(profiles, "receiver_routes.csv.gz"))
    rp = pd.read_csv(os.path.join(profiles, "receiver_profile.csv"))
    rz = pd.read_csv(os.path.join(profiles, "receiver_zone.csv.gz"))
    dz = pd.read_csv(os.path.join(profiles, "def_zone.csv.gz"))
    dt = pd.read_csv(os.path.join(profiles, "def_tendency.csv"))
    sharp = pd.read_csv(os.path.join(REPO, "data/coverage/sharp_coverage_2026.csv"))
    qbs = {t: v["qb"] for t, v in cs["qdre_ledger"].items()}
    out = {"game": {k: cs[k] for k in ("game_id", "home", "away", "cutoff", "trials_per_method")}, "zones": list(ZONES),
           "qb": {}, "defense": {}, "players": [], "windows": WINDOWS,
           "sources": {"zones": "nflverse play-by-play pass_location x air_yards (measured target location)",
                       "routes": "nflverse pbp_participation `route` = TARGETED receiver's route (NGS charting), 2025 season",
                       "coverage_2025": "nflverse pbp_participation defense_man_zone_type / defense_coverage_type (2025)",
                       "coverage_2026": "Sharp Football Analysis public coverage table, " + str(sharp.source_updated.iloc[0]),
                       "blitz": "FTN charting via nflverse (n_blitzers)", "pressure": "proxy = sack or QB hit (pbp); measured NGS pressure only through 2025",
                       "encounters": "INFERRED: credited pass defender share x defender snap mix; verified assignments = 0"}}
    for tm in teams:
        qid_rows = qr[(qr.team_latest == tm)]
        name = qbs.get(tm)
        q = qid_rows[qid_rows.qb_name.str.contains(str(name).split(" ")[-1], na=False)] if name else qid_rows
        if q.empty:
            continue
        qid = q.sort_values("dropbacks", ascending=False).qb_id.iloc[0]
        Z = qz[(qz.qb_id == qid)]
        zz = {}
        for s, vals in QB_SPLITS.items():
            for v in vals:
                for w in WINDOWS:
                    x = Z[(Z.split == s) & (Z.split_value == v) & (Z.window == w)]
                    if x.empty:
                        continue
                    tot = x[x.zone_name == "ALL"].att.sum()
                    cells = {}
                    for r in x[x.zone_name != "ALL"].itertuples(index=False):
                        cells[r.zone_name] = {"att": int(r.att), "share": _r(r.att / tot if tot else 0), "cmp": _r(r.cmp_pct),
                                              "ypa": _r(r.ypa, 2), "epa": _r(r.epa_per_att), "expl": _r(r.expl_rate),
                                              "td": int(r.td), "int": int(getattr(r, "int"))}
                    zz[f"{s}|{v}|{w}"] = {"n": int(tot), "cells": cells}
        R = qr[qr.qb_id == qid].set_index("window")
        resp = {w: {k: _r(v) for k, v in R.loc[w].items() if isinstance(v, (int, float, np.floating, np.integer))}
                for w in R.index}
        T = qt[(qt.qb_id == qid)]
        recv = {}
        for (s, v, w), x in T.groupby(["split", "split_value", "window"]):
            x = x.sort_values("targets", ascending=False).head(8)
            recv[f"{s}|{v}|{w}"] = [{"name": a, "pos": b, "share": _r(c), "targets": int(d)}
                                    for a, b, c, d in zip(x.receiver_player_name, x.rec_pos, x.share, x.targets)]
        out["qb"][tm] = {"id": qid, "name": name, "zones": zz, "response": resp, "receivers": recv,
                         "ledger": cs["qdre_ledger"][tm], "dooe": (cs.get("dooe_team") or {}).get(tm)}
        # defense of this team
        D = dz[(dz.defteam == tm)]
        dd = {}
        for r in D.itertuples(index=False):
            key = f"{r.split}|{r.split_value}|{r.window}|{r.rec_pos}"
            dd.setdefault(key, {"n": 0, "cells": {}})
            if r.zone_name == "ALL":
                dd[key]["n"] = int(r.att)
                dd[key]["all"] = {"ypa": _r(r.ypa, 2), "adj": _r(r.adj_yds_per_tgt_shrunk, 2), "expl": _r(r.expl_rate)}
            else:
                dd[key]["cells"][r.zone_name] = {"att": int(r.att), "ypa": _r(r.ypa, 2), "cmp": _r(r.cmp_pct),
                                                 "adj": _r(r.adj_yds_per_tgt_shrunk, 2), "adj_epa": _r(r.adj_epa_per_tgt_shrunk),
                                                 "expl": _r(r.expl_rate), "td": int(r.td)}
        tend = {r["window"]: {k: _r(v) for k, v in r.items() if k not in ("defteam", "window") and isinstance(v, (int, float, np.floating, np.integer))}
                for r in dt[dt.defteam == tm].to_dict("records")}
        sh = sharp[sharp.team == tm].iloc[0].to_dict() if (sharp.team == tm).any() else {}
        out["defense"][tm] = {"zones": dd, "tendency": tend,
                              "sharp_2026": {k: sh.get(k) for k in ("man_pct", "zone_pct", "mofc_pct", "mofo_pct", "source_updated")}}
    for p in cs["players"]:
        pid = p["player_id"]
        routes = {}
        for w in ("prior_season", "L10", "season"):
            x = rr[(rr.rid == pid) & (rr.window == w)]
            if len(x):
                routes[w] = [{"route": a, "share": _r(b), "att": int(c), "ypa": _r(d, 2), "expl": _r(e)}
                             for a, b, c, d, e in zip(x.route_family, x.route_share_of_targets, x.att, x.ypa, x.expl_rate)]
        prof = rp[(rp.rid == pid)].set_index("window")
        pr = {w: {k: _r(v) for k, v in prof.loc[w].items() if isinstance(v, (int, float, np.floating, np.integer))} for w in prof.index}
        zs = {}
        for w in ("L6", "season", "prior_season"):
            x = rz[(rz.rid == pid) & (rz.window == w)]
            zs[w] = {a: _r(b) for a, b in zip(x.zone_name, x.zone_share)}
        mk = {}
        for m, v in p["markets"].items():
            mk[m] = {k: v[k] for k in v if k in ("sp", "sp_coverage_variant", "sim_v7_mc", "sim_v7_gr", "dooe")}
        out["players"].append({"id": pid, "name": p["player"], "team": p["team"], "pos": p["pos"], "routes": routes,
                               "profile": pr, "zone_share": zs, "proj_zone_mix": p["target_zone_mix"],
                               "encounters": p["encounters_inferred"], "markets": mk})
    return out


def static_png(b: dict, out: str):
    """Matplotlib PNG + SVG export: QB target share by zone vs opponent adjusted yards/target allowed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    teams = list(b["qb"].keys())
    fig, axes = plt.subplots(1, len(teams), figsize=(7 * len(teams), 9), facecolor="#0f2a1d")
    if len(teams) == 1:
        axes = [axes]
    depth_y = {"0": (-5, 0), "1": (0, 10), "2": (10, 20), "3": (20, 35)}
    side_x = {"L": (0, 17.77), "M": (17.77, 35.53), "R": (35.53, 53.3)}
    for ax, tm in zip(axes, teams):
        opp = [t for t in b["defense"] if t != tm][0]
        q = b["qb"][tm]["zones"].get("all|all|L10") or b["qb"][tm]["zones"].get("all|all|season")
        d = b["defense"][opp]["zones"].get("all|all|L6|ALL", {"cells": {}})
        ax.set_facecolor("#1d4a33")
        ax.set_xlim(-2, 55.3)
        ax.set_ylim(-8, 37)
        for y in range(-5, 36, 5):
            ax.axhline(y, color="#ffffff", alpha=.18 if y % 10 else .35, lw=1)
        ax.axhline(0, color="#f5d061", lw=2.5, ls="--")
        for z, c in q["cells"].items():
            if z == "UNK":
                continue
            s, dep = z[0], z[1]
            x0, x1 = side_x[s]
            y0, y1 = depth_y[dep]
            share = c["share"] or 0
            adj = (d["cells"].get(z) or {}).get("adj") or 0.0
            col = plt.cm.RdYlBu_r(0.5 + max(-0.5, min(0.5, adj / 3.0)))
            ax.add_patch(FancyBboxPatch((x0 + .6, y0 + .3), x1 - x0 - 1.2, y1 - y0 - .6, boxstyle="round,pad=0,rounding_size=1.2",
                                        fc=col, ec="#ffffff", lw=.6, alpha=.25 + .7 * min(1, share / 0.22)))
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 + .8, f"{share:.0%}", ha="center", va="center", color="white", fontsize=15, weight="bold")
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 - 1.6, f"{c['ypa']:.1f} y/a  |  def {adj:+.1f}", ha="center", va="center",
                    color="white", fontsize=8.5, alpha=.9)
        ax.set_title(f"{b['qb'][tm]['name']} target share by zone (last 10 games)\nvs {opp} adjusted yds/target allowed (last 6)",
                     color="white", fontsize=12)
        ax.set_yticks([-5, 0, 10, 20, 30])
        ax.set_yticklabels(["-5", "LOS", "10", "20", "30"], color="white")
        ax.set_xticks([8.9, 26.6, 44.4])
        ax.set_xticklabels(["Left", "Middle", "Right"], color="white")
        for sp_ in ax.spines.values():
            sp_.set_visible(False)
    fig.text(.5, .02, "Cell color: opponent yds/target allowed vs expectation (red = vulnerable, blue = resistant), opponent- and "
             "passer-adjusted, shrunk. Opacity/label: QB target share. Measured target locations (nflverse).",
             ha="center", color="#d8e6dc", fontsize=9)
    os.makedirs(out, exist_ok=True)
    fig.savefig(os.path.join(out, "qb_vs_defense_zones.png"), dpi=160, facecolor=fig.get_facecolor())
    fig.savefig(os.path.join(out, "qb_vs_defense_zones.svg"), facecolor=fig.get_facecolor())
    plt.close(fig)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--teams", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    b = bundle(a.profiles, a.case, a.teams)
    os.makedirs(a.out, exist_ok=True)
    js = json.dumps(b, separators=(",", ":"), default=str)
    open(os.path.join(a.out, "dashboard_data.json"), "w").write(js)
    html = open(TEMPLATE).read().replace("/*__DATA__*/null", js)
    open(os.path.join(a.out, "matchup_field.html"), "w").write(html)
    static_png(b, a.out)
    print("wrote", a.out, f"{len(js) / 1e3:.0f} KB data")


if __name__ == "__main__":
    main()
