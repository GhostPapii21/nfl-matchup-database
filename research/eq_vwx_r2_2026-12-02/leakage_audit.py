"""Leakage audit for the 2024 block: perturb every 2024 play at week >= target week and require identical
point-in-time states (round-1 and round-2 W/X inputs). Also checks the sim_v7 walk-forward cutoffs vs kickoff.

  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/leakage_audit.py
"""
from __future__ import annotations

import hashlib
import json
import os
import pickle
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from engines.equations import common as CM, eq_w as W, eq_x as X, eq_w2 as W2, eq_x2 as X2  # noqa: E402

FIT = json.load(open(os.path.join(HERE, "fit_r2.json"))) if os.path.exists(os.path.join(HERE, "fit_r2.json")) else None
SLOPES = {"form": "tau2", "b0": -0.25, "b1": -0.12, "b2": 0.72, "b3": -0.17}   # any fixed slopes work for the identity test


def h(obj) -> str:
    def norm(o):
        if isinstance(o, dict):
            return sorted(((str(k), norm(v)) for k, v in o.items()))
        if isinstance(o, pd.DataFrame):
            return o.sort_index().round(12).to_csv()
        if isinstance(o, pd.Series):
            return o.sort_index().round(12).to_csv()
        if isinstance(o, np.ndarray):
            return np.sort(np.round(o.astype(float), 12)).tobytes()
        if isinstance(o, float):
            return round(o, 12)
        return o
    return hashlib.sha256(pickle.dumps(norm(obj))).hexdigest()[:16]


def states(pbp, wk):
    tg = W.targets_frame(pbp)
    w = W.WeekState(tg, 2024, wk)
    w2 = W2.WeekStateW2(tg, 2024, wk)
    x2 = X2.WeekState2(pbp, 2024, wk, SLOPES)
    x = x2.base
    return {
        "W.rate_team": h(w.team_t), "W.def_allow_pos(round1)": h(w.def_allow), "W.target_share": h(w.share),
        "W.player_table(cr,expl,deep,aDOT,ord)": h(w.P[["n", "cr", "expl", "deep", "adot", "ordm"]]),
        "W.league_per_catch_pools": h({p: v for p, v in w.pool.items()}), "W.league_rates(cr,expl,deep,aDOT)": h(w.lg),
        "W.own_catches": h({k: v for k, v in w.own.items()}),
        "W2.opp_rel": h(w2.opp_rel), "W2.def_share(share-based def_allow_pos)": h(w2.def_share),
        "W2.cv_pos/adot_pos/cr_pos": h([w2.cv_pos, w2.adot_pos, w2.cr_pos]),
        "X.run_model(round1)": h(x.run), "X.team_plays": h(x.plays), "X.league_carry_pool": h(x.pool),
        "X.ypc_shrunk": h(x.ypc), "X.carry_share": h(x.share),
        "X2.team_intercepts": h(x2.a), "X2.explosive_rate_p_exp": h(x2.pexp), "X2.lg_p_exp": h(x2.lg_pexp),
        "X2.short/explosive_pools": h([x2.short_pool, x2.expl_pool]), "X2.roles": h(x2.role),
    }


def perturb(pbp, wk):
    p = pbp.copy()
    m = ((p.season == 2024) & (p.week >= wk)).values
    rng = np.random.default_rng(wk)
    p.loc[m, "yards_gained"] = p.loc[m, "yards_gained"].fillna(0) + 37
    p.loc[m, "air_yards"] = p.loc[m, "air_yards"].fillna(0) + 11
    p.loc[m, "complete_pass"] = 1 - p.loc[m, "complete_pass"].fillna(0)
    p.loc[m, "score_differential"] = -p.loc[m, "score_differential"].fillna(0) + 3
    for c in ("receiver_player_id", "rusher_player_id"):
        v = p.loc[m, c].to_numpy(dtype=object).copy()
        rng.shuffle(v)
        p.loc[m, c] = v
    sw = m & ((p.rush_attempt == 1) | (p.pass_attempt == 1)).values & p.posteam.notna().values
    ra = p.loc[sw, "rush_attempt"].values.copy()
    p.loc[sw, "rush_attempt"] = p.loc[sw, "pass_attempt"].values
    p.loc[sw, "pass_attempt"] = ra
    return p, int(m.sum())


def main():
    pbp = CM.load_pbp()
    res = {"what": "2024 wk10-18: states built from the real play-by-play vs from a copy where every 2024 play at week >= the target week "
                   "is corrupted (yards +37, air yards +11, completions flipped, run/pass flipped, score diff flipped, receivers/rushers shuffled). "
                   "Identical hashes = the state reads nothing from the target week or later.", "weeks": {}}
    ok_all = True
    for wk in range(10, 19):
        a = states(pbp, wk)
        p2, n = perturb(pbp, wk)
        b = states(p2, wk)
        diff = [k for k in a if a[k] != b[k]]
        # sanity: the perturbation does change a state that is allowed to see the target week (week + 1 cutoff)
        ctl = None
        if wk < 18:
            c1, c2 = states(pbp, wk + 1), states(p2, wk + 1)
            ctl = sum(c1[k] != c2[k] for k in c1)
        res["weeks"][wk] = {"plays_corrupted": n, "n_state_items": len(a), "items_changed": diff,
                            "control_items_changed_at_week+1_cutoff": ctl}
        ok_all &= not diff
        print(wk, n, diff, ctl, flush=True)
    res["all_identical"] = bool(ok_all)
    # sim_v7 walk-forward cutoffs vs first kickoff of each 2024 week
    g = CM.load_games()
    g = g[(g.season == 2024) & (g.game_type == "REG")]
    log = open(os.path.join(CM.REPO, "research/eq_vwx_2026-12-02/inputs/bt24.log")).read()
    cut = {int(w): d for w, d in re.findall(r"2024 wk(\d+): cutoff (\d{4}-\d{2}-\d{2})", log)}
    res["simv7_cutoffs"] = {w: {"cutoff": cut.get(w), "first_gameday": str(g[g.week == w].gameday.min()),
                                "cutoff_le_first_gameday": cut.get(w) is not None and cut[w] <= str(g[g.week == w].gameday.min())} for w in range(10, 19)}
    json.dump(res, open(os.path.join(HERE, "leakage_audit.json"), "w"), indent=1)
    print(json.dumps(res["simv7_cutoffs"], indent=0), res["all_identical"])


if __name__ == "__main__":
    main()
