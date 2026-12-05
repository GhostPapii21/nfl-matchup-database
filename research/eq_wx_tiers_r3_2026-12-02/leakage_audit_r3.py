"""Round-3 future-data corruption audit (PREREGISTRATION_R3.md).

For each cutoff (season, week), every play in that week and later (same season and all later seasons) is corrupted:
yards, air yards, completions, receiver/rusher ids shuffled, scores randomised. Tiers, tier features, the W/X week states
and one full team-game simulation per kind must come out bit-identical.

  PYTHONPATH=. python3 research/eq_wx_tiers_r3_2026-12-02/leakage_audit_r3.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_r3 as R  # noqa: E402
from engines.equations import common as CM, eq_w as W  # noqa: E402

CUTOFFS = [(2024, 11), (2024, 15), (2025, 12), (2025, 17)]


def corrupt(pbp, season, week, seed=99):
    rng = np.random.default_rng(seed)
    d = pbp.copy()
    fut = ((d.season == season) & (d.week >= week)) | (d.season > season)
    n = int(fut.sum())
    d.loc[fut, "yards_gained"] = rng.integers(-10, 90, n)
    d.loc[fut, "air_yards"] = rng.integers(-5, 50, n)
    d.loc[fut, "complete_pass"] = rng.integers(0, 2, n)
    d.loc[fut, "score_differential"] = rng.integers(-35, 35, n)
    for c in ("receiver_player_id", "rusher_player_id"):
        v = np.asarray(d.loc[fut, c].values, dtype=object).copy()
        rng.shuffle(v)
        d.loc[fut, c] = v
    return d, n


def snapshot(season, week):
    R._G.clear()
    st = R.states(season, week)
    ts = st["ts"]
    T = ts.T.sort_index()
    feats = T[["g", "t", "c", "e", "tt", "tc", "tshare", "cshare", "pexp_global", "adot", "wtier", "rtier", "team"]]
    ww, xs = st["ww"], st["xs"]
    extra = {"team_t": ww.base.team_t, "opp_rel": ww.opp_rel, "share_x": xs.base.share, "a_team": xs.a, "pexp_tier": ts.pexp_tier,
             "tier_pexp": ts.tier_pexp, "lg_pexp": ts.lg_pexp}
    return feats, extra, st


def sim_probe(block, season, week, cfg):
    bt = R.bt_frame(block)
    st = R.states(season, week)
    g = bt[bt.week == week][["game_id", "team"]].drop_duplicates().iloc[0]
    opp, spread, total = R.game_env(g.game_id, g.team)
    cw = R.candidates(bt, g.game_id, g.team, "rec")
    cx = R.candidates(bt, g.game_id, g.team, "rush")
    o, _ = R.sim_w_team(123, 500, st, cw, g.team, opp, total, spread, R.wparams(cfg, "TH"))
    ox = R.sim_x_team(123, 500, st, cx, g.team, spread, total, R.xparams(cfg, "TH"))
    return np.concatenate([o[p]["yds"] for p in cw] + [ox[p]["yds"] for p in cx])


def main():
    cfg = json.load(open(R.FIT_FILE))
    clean = CM.load_pbp().copy()
    out = []
    for season, week in CUTOFFS:
        block = {2024: "indep", 2025: "fit"}[season]
        CM._C["pbp"] = clean
        f0, e0, _ = snapshot(season, week)
        y0 = sim_probe(block, season, week, cfg)
        bad, n = corrupt(clean, season, week)
        CM._C["pbp"] = bad
        f1, e1, _ = snapshot(season, week)
        y1 = sim_probe(block, season, week, cfg)
        same_feats = f0.equals(f1)
        same_extra = all(json.dumps(e0[k], sort_keys=True, default=float) == json.dumps(e1[k], sort_keys=True, default=float) for k in e0)
        out.append({"season": season, "week": week, "plays_corrupted": n, "tier_features_identical": bool(same_feats),
                    "week_state_identical": bool(same_extra), "simulation_identical": bool(np.array_equal(y0, y1)),
                    "n_players_tiered": int(len(f0)), "tier_counts_W": f0.wtier.value_counts().to_dict(),
                    "tier_counts_RB": f0[f0.rtier != "U"].rtier.value_counts().to_dict()})
        print(out[-1], flush=True)
        # sanity: corrupting the PAST must change things (the audit can detect leakage at all)
        if season == 2025 and week == 12:
            past, _ = corrupt(clean, season, 4)
            CM._C["pbp"] = past
            f2, _, _ = snapshot(season, week)
            out.append({"control": "corrupt weeks >= 4 (past of the wk12 cutoff)", "tier_features_changed": bool(not f0.equals(f2))})
            print(out[-1], flush=True)
    CM._C["pbp"] = clean
    ok = all(r.get("tier_features_identical", True) and r.get("week_state_identical", True) and r.get("simulation_identical", True) for r in out)
    ok = ok and all(r.get("tier_features_changed", True) for r in out)
    json.dump({"pass": bool(ok), "checks": out}, open(os.path.join(HERE, "leakage_audit_r3.json"), "w"), indent=1, default=str)
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
