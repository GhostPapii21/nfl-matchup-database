"""Self-contained HTML heatmaps from a spatial slate run (no plotting dependency; values come only from the run).

    python -m engines.spatial.report --sp runs/spatial_slate_2026-11-29 --out runs/spatial_slate_2026-11-29/heatmaps.html

Six views per team: defensive target allowance (opponent-adjusted log ratio), QB directional tendency,
player target exposure by zone, combined neutral -> matchup zone targets, ceiling impact (CRN-paired dP90 with
opportunity vs completion split), opportunity vs conversion (expected targets vs yards per target).
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os

GRID = [["L3", "M3", "R3"], ["L2", "M2", "R2"], ["L1", "M1", "R1"], ["L0", "M0", "R0"]]
DEPTH = ["20+", "10-19", "0-9", "behind LOS"]


def _color(v, lo, hi, diverging=False):
    if diverging:
        m = max(abs(lo), abs(hi), 1e-9)
        t = max(-1, min(1, v / m))
        return f"rgba(200,60,50,{t:.2f})" if t > 0 else f"rgba(40,110,200,{-t:.2f})"
    t = 0 if hi <= lo else (v - lo) / (hi - lo)
    return f"rgba(40,130,90,{0.08 + 0.85 * t:.2f})"


def grid(title, vals: dict, fmt="{:.1%}", diverging=False, note=""):
    xs = [vals.get(z, 0.0) for row in GRID for z in row]
    lo, hi = min(xs), max(xs)
    cells = []
    for d, row in zip(DEPTH, GRID):
        tds = "".join(f'<td style="background:{_color(vals.get(z, 0), lo, hi, diverging)}">{z}<br><b>{fmt.format(vals.get(z, 0))}</b></td>' for z in row)
        cells.append(f"<tr><th>{d}</th>{tds}</tr>")
    unk = f'<div class="unk">UNK: {fmt.format(vals.get("UNK", 0))}</div>' if "UNK" in vals else ""
    return (f'<div class="g"><h4>{html.escape(title)}</h4><table><tr><th></th><th>Left</th><th>Middle</th><th>Right</th></tr>'
            f'{"".join(cells)}</table>{unk}<p class="n">{html.escape(note)}</p></div>')


def _pct(x):
    return "" if x is None else f"{x:.0%}"


def team_section(tm, h, impact):
    z = h["zones"]
    P0 = dict(zip(z, h["P_neutral"]))
    P1 = dict(zip(z, h["P_matchup"]))
    X = dict(zip(z, h["defense_log_ratio"]))
    out = [f"<h3>{html.escape(tm)} offense (QB {html.escape(str(h.get('qb_name')))})</h3><div class='row'>"]
    out.append(grid("1. Opponent defense: targets allowed vs expected (log ratio)", X, "{:+.2f}", True,
                    "Opponent-adjusted for each opposing QB's own tendency; red = more targets than expected. Opportunity only."))
    out.append(grid("2. QB directional tendency (shrunk, neutral)", P0, note="Eq A: Dirichlet posterior, kappa=400 toward league."))
    out.append(grid("4. Matchup-adjusted minus neutral", {k: P1[k] - P0[k] for k in z}, "{:+.2%}", True,
                    "Eq B tilt with fitted beta=0.7 (test gain not significant)."))
    out.append("</div><div class='row'>")
    pz = h["player_zone_targets"]
    top = sorted(pz, key=lambda p: -sum(pz[p]["matchup"]))[:4]
    for p in top:
        out.append(grid(f"3. {p}: expected targets by zone", dict(zip(z, pz[p]["matchup"])), "{:.2f}",
                        note=f"total {sum(pz[p]['matchup']):.1f}"))
    out.append("</div>")
    rows = [r for r in impact if r["team"] == tm and r["targets_matchup"] >= 1.5]
    rows.sort(key=lambda r: -r["rec_yds_p90_matchup"])
    tr = "".join(
        f"<tr><td>{html.escape(r['player'])}</td><td>{r['position']}</td><td>{r['targets_matchup']:.1f}</td>"
        f"<td>{r['rec_yds_p50_neutral']:.0f} / {r['rec_yds_p50_matchup']:.0f}</td><td>{r['rec_yds_p90_neutral']:.0f} / {r['rec_yds_p90_matchup']:.0f}</td>"
        f"<td>{r['d_p90']:+.0f}</td><td>{r['d_mean_opportunity']:+.1f}</td><td>{r['d_mean_completion_efficiency']:+.1f}</td>"
        f"<td>{'' if r['book_rec_yds_line'] is None else r['book_rec_yds_line']}</td>"
        f"<td>{_pct(r['p_over_line_matchup'])}</td>"
        f"<td>{(r['rec_yds_p50_matchup'] / max(r['targets_matchup'], .1)):.1f}</td></tr>" for r in rows)
    out.append("<h4>5-6. Ceiling impact and opportunity vs conversion (receiving yards, 100k CRN-paired trials)</h4>"
               "<table class='t'><tr><th>Player</th><th>Pos</th><th>E[targets]</th><th>P50 neutral / matchup</th>"
               "<th>P90 neutral / matchup</th><th>dP90</th><th>d mean: opportunity</th><th>d mean: completion</th>"
               f"<th>Book line</th><th>P(over)</th><th>P50 yds per target</th></tr>{tr}</table>")
    return "".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sp", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    parts = []
    for f in sorted(glob.glob(os.path.join(a.sp, "*.sp_heatmap.json"))):
        gid = os.path.basename(f).split(".")[0]
        h = json.load(open(f))
        imp = json.load(open(f.replace(".sp_heatmap.json", ".sp_impact.json")))
        parts.append(f"<section><h2>{gid}</h2>" + "".join(team_section(tm, h[tm], imp) for tm in h) + "</section>")
    css = ("body{font-family:system-ui,sans-serif;margin:16px;background:#fff;color:#111}.row{display:flex;flex-wrap:wrap;gap:14px}"
           ".g{min-width:220px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 6px;font-size:12px;text-align:center}"
           ".t td{text-align:right}.n,.unk{font-size:11px;color:#555;max-width:260px}")
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>Spatial matchup heatmaps</title><style>{css}</style></head><body>"
           "<h1>Spatial matchup heatmaps (research only, projection_ready=false)</h1>"
           "<p>Zones are TARGET locations (nflverse pass_location x air_yards), not alignment or route path.</p>"
           + "".join(parts) + "</body></html>")
    open(a.out, "w").write(doc)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
