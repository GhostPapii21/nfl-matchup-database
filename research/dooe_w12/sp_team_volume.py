"""Recover the frozen spatial (sp) Week 12 team volumes by re-executing engines.spatial.slate's game setup with the
frozen seed, verifying every player's matchup-mode unconditional mean reproduces the committed sp.json, then
storing the team draws (targetable passes N_pass, designed rushes N_rush, scrambles) the sp run used.

    PYTHONPATH=. python research/dooe_w12/sp_team_volume.py --out runs/dooe_w12/sp_team_volume.json
"""
import argparse, json, os, time
import numpy as np

from engines.spatial import data as SD
from engines.spatial.build import Context, VARIANTS, team_spec
from engines.spatial.census import census
from engines.spatial.fit import POS_GROUP
from engines.spatial.sim import simulate_game
from engines.spatial.slate import frozen_games, MODES

FROZEN = "/mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate"
LATE = "/mnt/project-files/slate-2026-11-29-late/sim_v7_slate"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ctx = Context("2026-11-29")
    pos = SD.positions()
    out = {}
    for gid, path in frozen_games(FROZEN, LATE).items():
        t0 = time.time()
        fz = json.load(open(path))
        g = fz["meta"]["game"]
        home, away = g["home"], g["away"]
        exclude = set(g.get("exclude", []))
        implied = g.get("implied", {})
        mu = float(implied.get(home, 0) - implied.get(away, 0)) if implied else 1.5
        specs = {}
        for tm, op in ((home, away), (away, home)):
            plist = fz["meta"]["players"][tm]
            base = {p["gsis"] for p in plist if p.get("role") == "SKILL"}
            qb = next((p["gsis"] for p in plist if p.get("role") == "QB"), None)
            c = census(tm, 2026, 12, "2026-11-29", base, exclude)
            rec = sorted(set(c.loc[c.reason.str.startswith("PROJECTED"), "player_id"]) | (base - exclude))
            rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
            specs[tm] = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V3_plus_def_completion"])
        res = {m: simulate_game(specs[home], specs[away], mu, ctx.vol.margin_sd, 100_000, 20261129, mode=m) for m in MODES}
        sp = json.load(open(f"runs/spatial_slate_2026-11-29/{gid}.sp.json"))
        ref = {(r["player_id"], r["market"]): r["distribution"]["mean"] for r in sp["records"]
               if r["mode"] == "matchup" and r["scenario"] == "unconditional"}
        worst = 0.0
        checked = 0
        tv = {}
        for tm in (home, away):
            o = res["matchup"][tm]
            for i, pid in enumerate(specs[tm].players[:-1]):
                for m, x in (("targets", o["targets"][:, i]), ("rec_yds", o["rec_yds"][:, i])):
                    if (pid, m) in ref:
                        worst = max(worst, abs(float(x.mean()) - ref[(pid, m)]))
                        checked += 1
            tv[tm] = {k: dict(mean=float(o[k].mean()), p10=float(np.quantile(o[k], .1)), p50=float(np.median(o[k])),
                              p90=float(np.quantile(o[k], .9))) for k in ("N_pass", "N_rush", "scr")}
        out[gid] = dict(reproduced=bool(worst < 1e-3 and checked > 0), checked=checked, max_abs_mean_diff=worst,
                        margin_mu_home=mu, teams=tv, seconds=round(time.time() - t0, 1))
        print(gid, out[gid]["reproduced"], checked, worst, out[gid]["seconds"], flush=True)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
