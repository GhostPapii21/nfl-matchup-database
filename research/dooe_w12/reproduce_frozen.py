"""Recover the EXACT team opportunity distributions behind the frozen Week 12 sim_v7 runs.

The frozen JSONs only store player summaries. This re-executes engine.run_cells with the frozen game config
(meta.game: cutoff, exclusions, implied points, defensive profiles), the frozen seed and engine 3.0 behaviour
(RUSH_FILL_RESERVE=False), then checks every frozen mc/gr cell summary is reproduced before trusting the team
totals (dropbacks, targets, scrambles, designed rushes) the engine drew internally.

    PYTHONPATH=. python research/dooe_w12/reproduce_frozen.py --out runs/dooe_w12/frozen_team_volume.json
"""
import argparse, json, os, time
import numpy as np

from engines.sim_v7 import engine as E
from engines.spatial.slate import frozen_games

FROZEN = "/mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate"
LATE = "/mnt/project-files/slate-2026-11-29-late/sim_v7_slate"
MK = {"att": "pass_att", "tgt": "targets", "car": "rush_att", "recyds": "rec_yds", "rushyds": "rush_yds"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--games", nargs="*")
    ap.add_argument("--n", type=int, default=100_000)
    a = ap.parse_args()
    E.RUSH_FILL_RESERVE = False   # frozen runs were engine sim_v7.3.0 (before the carry fix)
    res = {}
    for gid, path in frozen_games(FROZEN, LATE).items():
        if a.games and gid not in a.games:
            continue
        fz = json.load(open(path))
        g = fz["meta"]["game"]
        seed0 = 20261129
        t0 = time.time()
        R = E.run_cells(g, methods=("mc", "gr"), n=a.n, seed=seed0, include_residual=True, log=lambda *x: None)
        frozen = {(r["method"], r["scenario"], r.get("player_id"), r["market"]): r["distribution"]
                  for r in fz["records"] + fz.get("residual_records", [])}
        checked = mism = 0
        worst = 0.0
        for method in ("mc", "gr"):
            seed_ok = R["results"][method]["seed"] == next(r["seed"] for r in fz["records"] if r["method"] == method)
            for s, cell in R["results"][method]["cells"].items():
                X = cell["X"]
                for k, v in X.items():
                    gs, st = k.split("|")
                    if st not in MK:
                        continue
                    f = frozen.get((method, s, gs, MK[st]))
                    if f is None:
                        continue
                    checked += 1
                    d = abs(float(np.mean(v)) - f["mean"])
                    worst = max(worst, d)
                    if d > 5e-3 * max(1.0, abs(f["mean"])):
                        mism += 1
        out = {"seconds": round(time.time() - t0, 1), "cells_checked": checked, "mean_mismatches": mism,
               "max_abs_mean_diff": worst, "reproduced": mism == 0 and checked > 0, "seed_matches": bool(seed_ok),
               "scenario_frequency": {m: R["results"][m]["scenario_frequency"] for m in ("mc", "gr")}, "teams": {}}
        for t in (g["home"], g["away"]):
            tm = {}
            for method in ("mc", "gr"):
                cells = R["results"][method]["cells"]
                fr = R["results"][method]["scenario_frequency"]
                qb = R["ctxs"][t].players.gsis.iloc[0]
                d = {}
                keys = (["team_dropbacks", "team_targets", "team_scrambles", "team_designed", "team_skill_designed"]
                        if method == "mc" else [])
                series = {k: [(cells[s]["X"][f"{t}|{k}"], fr[s]) for s in cells] for k in keys}
                series["qb_att"] = [(cells[s]["X"][f"{qb}|att"], fr[s]) for s in cells]
                series["qb_car"] = [(cells[s]["X"][f"{qb}|car"], fr[s]) for s in cells]
                ids = [p for p in R["ctxs"][t].players.gsis if p != qb]
                series["modeled_skill_car"] = [(sum(cells[s]["X"].get(f"{p}|car", 0) for p in ids), fr[s]) for s in cells]
                series["modeled_tgt"] = [(sum(cells[s]["X"].get(f"{p}|tgt", 0) for p in ids), fr[s]) for s in cells]
                for k, parts in series.items():
                    mu = sum(np.mean(x) * w for x, w in parts) / sum(w for _, w in parts)
                    med = float(np.median(np.concatenate([x for x, _ in parts])))
                    q = [float(np.quantile(np.concatenate([x for x, _ in parts]), p)) for p in (.1, .5, .9)]
                    d[k] = {"mean_mixture": float(mu), "pooled_p10_p50_p90": q, "pooled_median": med}
                tm[method] = d
            out["teams"][t] = tm
        res[gid] = out
        print(gid, out["reproduced"], checked, mism, round(worst, 4), out["seconds"], "s", flush=True)
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
