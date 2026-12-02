"""Task 9: Carolina at Tampa Bay (MNF 2026-11-30) known-outcome diagnostic. Nothing here is tuned to this game: every
model is the one fitted chronologically before 2026-11-30 and run with the dev-chosen settings.

Ladder (all spatial rungs share the same uniforms, so differences are model, not Monte Carlo noise):
  1 original      sim_v7 mc and gr (fresh 100k run, cutoff 2026-11-30) + the frozen pregame engine feed
  2 spatial       sp neutral mode (QB zones + allocation, no defense)
  3 + route       sp opp_only... no: routes have no 2026 charting, so no route-conditioned model exists to run;
                  the rung is reported as the targeted-route DIAGNOSTIC only (2025 route profile vs TB's 2025
                  coverage), and the projection equals rung 2/4
  4 + defense     sp matchup mode (defensive direction tilt + defensive completion/yards effects)
  5 full          sp matchup + coverage tilt (V5) + QDRE dropback ledger
  (+ encounter)   inferred encounters are reported, never used to move a projection (not validated)

    python research/sim_v7_ext_2026-12-02/car_tb_replay.py --sim-dir runs/ext/car_tb/sim_v7 --out research/sim_v7_ext_2026-12-02/car_tb
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from engines.spatial import data as D  # noqa: E402
from engines.spatial.build import Context, team_spec, VARIANTS  # noqa: E402
from engines.spatial.census import census  # noqa: E402
from engines.spatial.charting import ledger  # noqa: E402
from engines.spatial.fit import POS_GROUP  # noqa: E402
from engines.spatial.sim import simulate_game  # noqa: E402
from engines.spatial.slate import player_markets  # noqa: E402
from engines.spatial.zones import ZONES  # noqa: E402

GID, CUTOFF = "2026_12_CAR_TB", "2026-11-30"
FOCUS = ["Jalen Coker", "Tetairoa McMillan", "Emeka Egbuka", "Chuba Hubbard", "Bucky Irving"]
FEED = "/mnt/project-files/car-tb-mnf-2026-11-30/grade-and-ceiling-v2/2026_12_CAR_TB.json"


def rank(x, y):
    x = np.asarray(x, float)
    return {"p_ge_actual": float((x >= y).mean()), "pit": float((x < y).mean() + 0.5 * (x == y).mean()),
            "p50": float(np.median(x)), "p90": float(np.quantile(x, .9)), "mean": float(x.mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=100_000)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fz = json.load(open(os.path.join(a.sim_dir, f"{GID}.sim_v7.json")))
    meta = fz["meta"]
    g = meta["game"]
    home, away = g["home"], g["away"]
    exclude = set(g.get("exclude", []))
    implied = g.get("implied", {})
    mu = float(implied.get(home, 0) - implied.get(away, 0)) if implied else 1.5
    ctx = Context(CUTOFF)
    names, pos = D.player_names(), D.positions()
    specs = {"base": {}, "cov": {}}
    for tm, op in ((home, away), (away, home)):
        plist = meta["players"][tm]
        base = {p["gsis"] for p in plist if p.get("role") == "SKILL"}
        qb = next((p["gsis"] for p in plist if p.get("role") == "QB"), None)
        c = census(tm, 2026, 12, CUTOFF, base, exclude)
        rec = sorted(set(c.loc[c.reason.str.startswith("PROJECTED"), "player_id"]) | (base - exclude))
        rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
        specs["base"][tm] = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V3_plus_def_completion"])
        specs["cov"][tm] = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V5_coverage_tilt"])
    seed = 20261130
    runs = {m: simulate_game(specs["base"][home], specs["base"][away], mu, ctx.vol.margin_sd, a.n, seed, mode=m)
            for m in ("neutral", "opp_only", "matchup")}
    runs["full"] = simulate_game(specs["cov"][home], specs["cov"][away], mu, ctx.vol.margin_sd, a.n, seed, mode="matchup")
    # actuals (read only here, after every model has run)
    L = ledger()
    G = L[(L.game_id == GID)]
    T = G[G.outcome == "target"]
    act_rec = T.groupby("receiver_player_name").rec_yds.sum()
    p = D.pbp()
    R = p[(p.game_id == GID) & (p.rush_attempt == 1)].groupby("rusher_player_name").rushing_yards.sum()
    sv = {}
    for r in fz.get("unconditional_records", []):
        if r.get("player_id") and r.get("method") in ("mc", "gr") and r["market"] in ("rec_yds", "rush_yds"):
            d = r["distribution"]
            sv[(r["player_id"], r["market"], r["method"])] = d
    feed = json.load(open(FEED)) if os.path.exists(FEED) else {"players": []}
    fp = {x["player"]: x for x in feed["players"]}
    out = []
    for tm in (home, away):
        sp = specs["base"][tm]
        for i, pid in enumerate(sp.players[:-1]):
            nm = names.get(pid, pid)
            full = D.player_names().get(pid, nm)
            disp = next((f for f in FOCUS if f.split()[-1] in str(full) and str(full)[0] == f[0]), None)
            if not disp:
                continue
            short = f"{disp.split()[0][0]}.{disp.split()[-1]}"
            j = sp.rushers.index(pid) if pid in sp.rushers else None
            row = {"player": disp, "team": tm, "pos": sp.pos[i]}
            for market, act in (("rec_yds", float(act_rec.get(short, 0.0))), ("rush_yds", float(R.get(short, 0.0)))):
                if market == "rush_yds" and j is None:
                    continue
                row[market] = {"actual": act}
                for rung, key in (("2_spatial_neutral", "neutral"), ("2b_spatial_opp_direction_only", "opp_only"),
                                  ("4_spatial_matchup", "matchup"), ("5_full_cov_tilt", "full")):
                    x = player_markets(runs[key][tm], i, j)[market]
                    row[market][rung] = rank(x, act)
                    thr = 90 if market == "rec_yds" else 100
                    row[market][rung][f"p_ge_{thr}"] = float((np.asarray(x) >= thr).mean())
                for mth in ("mc", "gr"):
                    d = sv.get((pid, market, mth))
                    if d:
                        row[market][f"1_sim_v7_{mth}"] = {"p50": d.get("median"), "p90": d.get("p90"), "mean": d.get("mean")}
                fe = (fp.get(disp) or {}).get("markets", {}).get(market, {})
                row[market]["frozen_pregame_feed"] = {k: {"median": v.get("median"), "p90": v.get("p90")}
                                                     for k, v in fe.items() if isinstance(v, dict) and "median" in v}
            out.append(row)
    # diagnostics that never touch a projection
    H = L[L.game_date < CUTOFF]
    diag = {}
    for nm in FOCUS[:3]:
        short = f"{nm.split()[0][0]}.{nm.split()[-1]}"
        t_act = T[T.receiver_player_name == short]
        hist = H[(H.outcome == "target") & (H.receiver_player_name == short)]
        h26 = hist[hist.season == 2026]
        diag[nm] = {
            "actual_targets_by_zone": t_act.zone_name.value_counts().to_dict(),
            "actual_explosive_receptions": int(t_act.explosive.sum()),
            "actual_air_yards": t_act.air_yards.tolist(), "actual_yac": t_act.yac.fillna(0).tolist(),
            "pregame_2026_target_zone_share": (h26.zone_name.value_counts(normalize=True).round(3).to_dict()),
            "pregame_2026_targets": int(len(h26)),
            "pregame_2026_explosive_rate_per_target": float(h26.explosive.mean()) if len(h26) else None,
            "pregame_2025_targeted_routes": hist[hist.season == 2025].route_family.value_counts(normalize=True).round(3).to_dict(),
        }
    # TB pass defense pregame (last 6 games before the cutoff), opponent-adjusted by zone, WR targets
    prof = None
    try:
        from engines.spatial.profiles import defense_tables
        DZ, DT = defense_tables(CUTOFF, 2026)
        x = DZ[(DZ.defteam == "TB") & (DZ.window == "L6") & (DZ.split == "all") & (DZ.rec_pos == "WR")]
        prof = {r.zone_name: {"att": int(r.att), "ypa": round(r.ypa, 2), "adj_yds_per_tgt": round(r.adj_yds_per_tgt_shrunk, 2),
                              "expl_rate": round(r.expl_rate, 3)} for r in x.itertuples()}
        diag["TB_def_vs_WR_L6"] = prof
        diag["TB_tendency_L6"] = DT[(DT.defteam == "TB") & (DT.window == "L6")].iloc[0].dropna().to_dict()
    except Exception as e:
        diag["TB_def_error"] = str(e)
    res = {"game_id": GID, "cutoff": CUTOFF, "trials": a.n, "seed": seed, "ladder": out, "diagnostics": diag,
           "not_tuned_to_this_game": True,
           "route_rung": "no 2026 route charting exists, so a route-conditioned projection cannot be run; diagnostic only",
           "encounter_rung": "inferred encounters are not validated and are not allowed to move projections"}
    json.dump(res, open(os.path.join(a.out, "car_tb_replay.json"), "w"), indent=1, default=str)
    for r in out:
        for m in ("rec_yds", "rush_yds"):
            if m in r:
                z = r[m]
                print(r["player"], m, "actual", z["actual"], {k: (round(v.get("p50", 0) or 0, 1), round(v.get("p_ge_actual", -1), 3))
                                                              for k, v in z.items() if isinstance(v, dict) and "p50" in v})


if __name__ == "__main__":
    main()
