"""Receiver intelligence board for SF@LAC from the scenario runs (research only).

    python research/receiver_seesaw_2026-12-15/summarize_scenarios.py runs/sf_lac_seesaw_20261215 research/receiver_seesaw_2026-12-15/out/scenarios
    python research/receiver_seesaw_2026-12-15/board.py research/receiver_seesaw_2026-12-15/out/scenarios

Numbers are simulation means (sim_v7 mc, sim_v7 gr, spatial sp, DOOE; bias is a recalibration of mc and is not a
method). Qualitative columns come from out/*.json and are labelled with their validation status.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PLAYERS = ["Mike Evans", "Deebo Samuel Sr.", "Keenan Allen", "George Kittle", "Christian McCaffrey", "Jordan Watkins"]
ENGINES = ["sim_v7_mc", "sim_v7_gr", "spatial_sp", "dooe"]

QUAL = {  # from out/defense_profiles.json (LAC before wk15), out/sf_receiver_profiles_wk15.json, injury reports 12-14
    "Mike Evans": ("No measured alignment. Throw-depth proxy: LAC deep 15.4 YPT season but 8.7 last 5 (tightened)",
                   "None shown: 2023-25 fit vs LAC +0.03 yds/tgt; LAC light blitz (23%)",
                   "High: Achilles tendinitis since wk5, est. DNP Mon 12/14, 4-day turnaround",
                   "Read-based: 53/63 first-read targets; vertical (aDOT 13.8), 42% of yds from longest catch"),
    "Deebo Samuel Sr.": ("No measured alignment. Screens vs LAC 5.9 YPT vs 5.5 league (neutral)",
                         "None shown: fit vs LAC 0.00 yds/tgt",
                         "Medium-high: shoulder (wk12), est. limited Mon, 45% snaps wk14",
                         "Designed/play-called: 18/43 designed targets + 1-5 designed runs; YAC 9.1/rec; 49% of yds from longest"),
    "Keenan Allen": ("No measured alignment. LAC intermediate 12.3 YPT last 5 vs ~10.2 league",
                     "Fit vs LAC +0.15 yds/tgt (2023-25, small)",
                     "Low (rest days only)",
                     "Vacated-target absorber: 7 tgts in both games with Evans or Samuel out, 3-4 when both played"),
    "George Kittle": ("LAC vs TE 9.4 YPT season, 10.0 last 5 (league 7.1); short TEs +7.6 yds over own avg vs LAC (n=14)",
                      "Fit vs LAC +0.02 yds/tgt",
                      "Low",
                      "Read-based: Purdy's top first-read target (51); 30% of focus targets; 50% of yds from longest"),
    "Christian McCaffrey": ("LAC strong vs RB receiving (4.4 YPT vs 5.8); backfield receivers -9.7 vs own avg (n=12)",
                            "n/a",
                            "Low (rest days only)",
                            "Checkdown/designed: 20 CHK + 12 DES of 70 targets"),
    "Jordan Watkins": ("-", "-", "Low", "Fringe WR; gains most in S7"),
}


def main(scen_dir: str, out_md: str | None = None):
    d = pd.read_csv(Path(scen_dir) / "all_players_by_scenario.csv")
    d = d[(d.team == "SF") & d.market.isin(["targets", "receptions", "rec_yds"]) & d.engine.isin(ENGINES)]
    team = d[d.market == "targets"].groupby(["scenario", "engine"])["mean"].sum()
    lines = ["# SF receiver board vs LAC (research only, projection_ready=false)", "",
             "Means over 100k trials per method. Primary = sim_v7 mc; [low-high] = range across the four independent methods "
             "(sim_v7 mc, sim_v7 gr, spatial, DOOE). Target share = mc targets / mc team targets. No scenario is weighted.", ""]
    for scen in sorted(d.scenario.unique()):
        s = d[d.scenario == scen]
        lines += [f"## {scen}", "", f"Team targets (mc / gr / sp / dooe): " + " / ".join(
            f"{team.get((scen, e), float('nan')):.1f}" for e in ENGINES), "",
            "| Player | Expected targets | Target share | Receptions | Receiving yards | Alignment advantage | Coverage advantage | Injury risk | Primary production mechanism |",
            "|---|---|---|---|---|---|---|---|---|"]
        for p in PLAYERS:
            x = s[s.player == p]
            if x.empty:
                lines.append(f"| {p} | inactive | - | - | - | - | - | - | - |")
                continue

            def cell(mk, fmt="{:.1f}"):
                y = x[x.market == mk].set_index("engine")["mean"]
                if "sim_v7_mc" not in y:
                    return "-"
                return f"{fmt.format(y['sim_v7_mc'])} [{fmt.format(y.min())}-{fmt.format(y.max())}]"
            tm = x[(x.market == "targets") & (x.engine == "sim_v7_mc")]["mean"]
            share = f"{tm.iloc[0] / team.get((scen, 'sim_v7_mc')):.1%}" if len(tm) else "-"
            q = QUAL.get(p, ("-",) * 4)
            lines.append(f"| {p} | {cell('targets')} | {share} | {cell('receptions')} | {cell('rec_yds')} | {q[0]} | {q[1]} | {q[2]} | {q[3]} |")
        lines.append("")
    text = "\n".join(lines)
    if out_md:
        Path(out_md).write_text(text)
    return text, team


if __name__ == "__main__":
    t, team = main(sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else str(Path(sys.argv[1]) / "board.md")))
    print(team.unstack().round(1))
