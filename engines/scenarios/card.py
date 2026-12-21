"""Scenario card for one game from kept DOOE slate trials (engines.dooe.slate --keep DIR).

    python -m engines.scenarios.card --trials /tmp/dooe_trials/2026_16_X_Y.V4_full.npz --game 2026_16_X_Y \
        --as-of 2026-12-27T16:30:00Z --out runs/scenario_cards

What it writes (JSON + Markdown):
  * environment weights (script x scoring, half-time flip), raw and tilted to the timestamped sharp line quoted
    before --as-of (if one exists; otherwise the card says "no timestamped line" and stays untilted)
  * per player: mean, median, p10/p25/p75/p90, sd, P(> line) if --lines given, conditional P by script,
    sensitivity span and the narrow-assumption flag
  * the conservation audit of these trials
  * module status from engines.scenarios.status (research_only unless validated)
Every number is computed from the same trials, so a team's environment and its players' lines stay joint.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import conservation as C
from . import scenarios as S
from .market import line_as_of
from .status import module_status


def from_slate_npz(path: str, game_id: str) -> tuple[dict, dict]:
    """Map engines.dooe.slate keep-file keys ('{team}|{stat}') to the trial-store convention."""
    raw = dict(np.load(path, allow_pickle=False))
    parts = game_id.split("_")
    away, home = parts[2], parts[3]
    z, meta = {"dooe_half_margin_home": raw["half_margin_home"]}, {"players": {}, "rushers": {}}
    for side, tm in (("h", home), ("a", away)):
        for k, v in raw.items():
            if k.startswith(f"{tm}|") and k.split("|")[1] not in ("players", "rushers"):
                z[f"dooe_{side}_{k.split('|')[1]}"] = v
        meta["players"][side] = [str(x) for x in raw[f"{tm}|players"]]
        meta["rushers"][side] = [str(x) for x in raw[f"{tm}|rushers"]]
    meta.update(home=home, away=away, game_id=game_id)
    return z, meta


def _dist(x, w=None):
    q = [S.wquantile(x, p, w) for p in (0.1, 0.25, 0.5, 0.75, 0.9)]
    return dict(mean=round(float(np.average(x, weights=w)), 2), p10=round(q[0], 1), p25=round(q[1], 1),
                median=round(q[2], 1), p75=round(q[3], 1), p90=round(q[4], 1), sd=round(float(x.std()), 2))


def build(z: dict, meta: dict, as_of: str | None, lines: dict | None = None, names: dict | None = None) -> dict:
    mh = z["dooe_h_points"] - z["dooe_a_points"]
    tot = z["dooe_h_points"] + z["dooe_a_points"]
    card = dict(game_id=meta["game_id"], home=meta["home"], away=meta["away"], trials=int(len(mh)),
                status=module_status(), environments_raw=S.game_environments(z))
    w = None
    ml = line_as_of(meta["game_id"], as_of) if as_of else None
    if ml:
        w, info = S.market_tilt(mh, tot, ml["home_margin"], ml["total"])
        card["market_line"] = ml
        card["tilt"] = info
        if info.get("ok"):
            card["environments_tilted"] = S.game_environments(z, w=w)
        else:
            w = None
    else:
        card["market_line"] = "no timestamped line before as_of; environments are the engine's own"
    card["conservation"] = C.failures(C.audit_dooe(z)) or "all checks pass"
    players = []
    for side in ("h", "a"):
        env = S.team_script(S.script_class(mh), side)
        team = meta["home"] if side == "h" else meta["away"]
        for stat, idkey, col in (("rec_yds", "players", "p_rec_yds"), ("targets", "players", "p_targets"),
                                 ("rush_yds", "rushers", "p_rush_yds"), ("carries", "rushers", "p_carries")):
            for i, pid in enumerate(meta[idkey][side][:-1]):
                x = z[f"dooe_{side}_{col}"][:, i].astype(float)
                if x.mean() < (1.0 if stat in ("targets", "carries") else 8.0):
                    continue
                line = (lines or {}).get((pid, stat))
                thr = line if line is not None else round(float(S.wquantile(x, 0.5, w)), 1)
                sens = S.sensitivity(x, thr, env, 5, w=w, names=[n.replace("home", "team").replace("away", "opp")
                                                                for n in S.SCRIPTS])
                players.append(dict(team=team, player_id=pid, player=(names or {}).get(pid, pid), stat=stat,
                                    distribution=_dist(x, w), threshold=thr,
                                    threshold_kind="book line" if line is not None else "sim median",
                                    p_over=round(sens["p"], 3), sensitivity_span=round(sens["span"], 3),
                                    narrow_assumption=sens["narrow"], narrow_env=sens["narrow_env"],
                                    by_script={k: (round(v["p_event"], 3) if v["p_event"] is not None else None)
                                               for k, v in sens["by_env"].items()}))
    card["players"] = sorted(players, key=lambda r: -r["sensitivity_span"])
    return card


def to_markdown(c: dict) -> str:
    L = [f"# Scenario card {c['away']} @ {c['home']} ({c['trials']} trials)", "",
         f"Status: {c['status']['scenario_layer']['status']}. {c['status']['scenario_layer']['why']}", ""]
    env = c.get("environments_tilted") or c["environments_raw"]
    L += ["| script (home view) | weight |", "|---|---:|"] + [f"| {k} | {v:.0%} |" for k, v in env["script"].items()]
    L += ["", "| scoring | weight |", "|---|---:|"] + [f"| {k} | {v:.0%} |" for k, v in env["scoring"].items()]
    if "half_flip" in env:
        L += ["", f"Half-time leader loses: {env['half_flip']:.0%}"]
    ml = c["market_line"]
    L += ["", f"Market anchor: {ml if isinstance(ml, str) else ml['book'] + ' ' + ml['spread_snapshot_utc']}", "",
          "| player | stat | median | p10-p90 | P(> thr) | thr | span | narrow |", "|---|---|---:|---|---:|---:|---:|---|"]
    for r in c["players"][:40]:
        d = r["distribution"]
        L.append(f"| {r['player']} ({r['team']}) | {r['stat']} | {d['median']} | {d['p10']}-{d['p90']} | "
                 f"{r['p_over']:.0%} | {r['threshold']} ({r['threshold_kind']}) | {r['sensitivity_span']:.2f} | "
                 f"{', '.join(r['narrow_env']) if r['narrow_assumption'] else ''} |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", required=True)
    ap.add_argument("--game", required=True)
    ap.add_argument("--as-of", required=True, help="forecast time; only lines quoted before it are used")
    ap.add_argument("--lines", help="optional CSV player_id,stat,line")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    z, meta = from_slate_npz(a.trials, a.game)
    lines = None
    if a.lines:
        df = pd.read_csv(a.lines)
        lines = {(r.player_id, r.stat): float(r.line) for r in df.itertuples()}
    try:
        from engines.dooe.slate import player_names
        names = player_names()
    except Exception:  # noqa: BLE001
        names = None
    c = build(z, meta, a.as_of, lines, names)
    os.makedirs(a.out, exist_ok=True)
    json.dump(c, open(os.path.join(a.out, f"{a.game}.scenarios.json"), "w"), indent=1, default=float)
    open(os.path.join(a.out, f"{a.game}.scenarios.md"), "w").write(to_markdown(c))
    print(os.path.join(a.out, f"{a.game}.scenarios.md"))


if __name__ == "__main__":
    main()
