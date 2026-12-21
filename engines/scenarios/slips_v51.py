"""Does V5.1 make better slip legs than the current read? Same FanDuel alt-over ladders and slip rules as
research/parlay_reads_2026-12-05 (2026 wk8-12, 9,082 rungs), graded on what happened.

Reads (each fitted on wk8-9 and scored on wk10-12, then the reverse, so every graded probability is out of sample):
  R0 current   logit P = a + b*logit(FanDuel break-even) + c*gap, gap from the mc+spatial blend median (as live)
  R1 V5.1      same form, gap from the V5.1 scenario-weighted DOOE median
  R2 both      both gaps
  R3 V5.1 prob a + b*logit(be) + c*logit(V5.1 P(clears rung))
Slips: the parlay_reads strategies (6 disjoint slips per week, one leg per player and per game), built from each
read in turn; payout = product of FanDuel leg prices.

    python -m engines.scenarios.slips_v51 --trials runs/scenarios_wf --out research/ghost6_v51/slips_v51.json
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import scenarios as S
from .market import line_as_of, quotes

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LEGS = os.path.join(REPO, "research", "parlay_reads_2026-12-05", "legs.csv")


def dec(a):
    return 1 + (a / 100 if a > 0 else 100 / -a)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def v51_rungs(legs: pd.DataFrame, trials: str, lead_min=90) -> pd.DataFrame:
    out = []
    for gid, g in legs.groupby("game_id"):
        f = os.path.join(trials, f"{gid}.json")
        if not os.path.exists(f):
            continue
        meta = json.load(open(f))
        z = np.load(f.replace(".json", ".npz"))
        mh = z["dooe_h_points"] - z["dooe_a_points"]
        tot = z["dooe_h_points"] + z["dooe_a_points"]
        w = None
        ko = quotes().loc[quotes().game_id == gid, "ko"]
        if len(ko):
            ml = line_as_of(gid, ko.iloc[0] - pd.Timedelta(minutes=lead_min))
            if ml:
                ww, info = S.market_tilt(mh, tot, ml["home_margin"], ml["total"])
                w = ww if info.get("ok") else None
        for (pid, mk), x in g.groupby(["player_id", "mk"]):
            arr = None
            for side in ("h", "a"):
                ids = meta["players" if mk == "rec_yds" else "rushers"][side][:-1]
                if pid in ids:
                    col = "p_rec_yds" if mk == "rec_yds" else "p_rush_yds"
                    arr = z[f"dooe_{side}_{col}"][:, ids.index(pid)].astype(float)
            if arr is None:
                continue
            ww = np.ones(len(arr)) / len(arr) if w is None else w
            med = float(S.wquantile(arr, 0.5, ww))
            for idx, r in x.iterrows():
                out.append(dict(idx=idx, p_v51=float(ww[arr > r.rung].sum()), med_v51=med, tilted=w is not None))
    return pd.DataFrame(out).set_index("idx")


def fit_lr(X, y, l2=0.1, it=50):
    X = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ b))
        g = X.T @ (y - p) - l2 * np.r_[0, b[1:]]
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.diag(np.r_[0, np.ones(len(b) - 1)])
        b = b + np.linalg.solve(H, g)
    return b


def pred_lr(b, X):
    return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), X]) @ b)))


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def build(cands, k, K, score):
    cands = cands.sort_values(score, ascending=False)
    used, slips = set(), []
    while len(slips) < K:
        cur, games = [], set()
        for c in cands.itertuples():
            if c.player_id in used or c.game_id in games:
                continue
            cur.append(c)
            games.add(c.game_id)
            used.add(c.player_id)
            if len(cur) == k:
                break
        if len(cur) < k:
            break
        slips.append(cur)
    return slips


def tag(g):
    return np.where(g >= 0.15, "STEP_UP", np.where(g <= -0.15, "FADE", "AGREE"))


def run(trials, B=2000):
    D = pd.read_csv(LEGS)
    V = v51_rungs(D, trials)
    D = D.join(V, how="inner")
    D["lb"] = logit(D.be)
    D["g0"] = ((D.med - D.main_line) / np.maximum(D.main_line, 10)).clip(-1, 1)
    D["g1"] = ((D.med_v51 - D.main_line) / np.maximum(D.main_line, 10)).clip(-1, 1)
    D["lp1"] = logit(D.p_v51)
    D["half"] = np.where(D.week <= 9, "a", "b")
    reads = {"R0_current": ["lb", "g0"], "R1_v51_gap": ["lb", "g1"], "R2_both": ["lb", "g0", "g1"],
             "R3_v51_prob": ["lb", "lp1"]}
    for r, f in reads.items():
        D[r] = np.nan
        for tr, te in (("a", "b"), ("b", "a")):
            b = fit_lr(D.loc[D.half == tr, f].values, D.loc[D.half == tr, "win"].values.astype(float))
            D.loc[D.half == te, r] = pred_lr(b, D.loc[D.half == te, f].values)
    y = D.win.values.astype(float)
    res = {"rungs": int(len(D)), "games": int(D.game_id.nunique()), "weeks": sorted(map(int, D.week.unique())),
           "tilted_share": round(float(D.tilted.mean()), 3), "log_loss": {"fanduel_break_even": round(float(ll(D.be, y).mean()), 5)}}
    rng = np.random.default_rng(3)
    for r in reads:
        res["log_loss"][r] = round(float(ll(D[r], y).mean()), 5)
    games = D.game_id.values
    ug = np.unique(games)
    for r in ("R1_v51_gap", "R2_both", "R3_v51_prob"):
        d = pd.Series(ll(D[r], y) - ll(D.R0_current, y)).groupby(games).sum()
        n = D.groupby("game_id").size().reindex(d.index)
        bs = [d.values[i].sum() / n.values[i].sum() for i in (rng.integers(0, len(d), len(d)) for _ in range(B))]
        res["log_loss"][f"{r}_minus_R0"] = dict(diff=round(float(d.sum() / n.sum()), 5),
                                               ci90=[round(float(q), 5) for q in np.quantile(bs, [.05, .95])])
    # leg calibration of the V5.1 read
    res["calibration_R3"] = [dict(bucket=str(b), n=int(len(x)), pred=round(float(x.R3_v51_prob.mean()), 3),
                                  hit=round(float(x.win.mean()), 3))
                             for b, x in D.groupby(pd.cut(D.R3_v51_prob, np.linspace(0, 1, 11)), observed=True)]
    # slips
    strat = {"anchor_3leg (read>=.75)": (lambda d, r: d[d[r] >= .75], 3),
             "anchor_3leg_step_up (read>=.75, STEP_UP)": (lambda d, r: d[(d[r] >= .75) & (d.tag == "STEP_UP")], 3),
             "read_2leg (read>=.50)": (lambda d, r: d[d[r] >= .5], 2),
             "read_3leg (read>=.50)": (lambda d, r: d[d[r] >= .5], 3)}
    S_ = {}
    for r in reads:
        gcol = "g1" if r in ("R1_v51_gap", "R3_v51_prob") else "g0"
        X = D.assign(tag=tag(D[gcol]), ev=D[r] * D.price.map(dec))
        for name, (flt, k) in strat.items():
            rows = []
            for w, d in X.groupby("week"):
                for legs in build(flt(d, r), k, 6, "ev"):
                    hit = all(c.win for c in legs)
                    pay = float(np.prod([dec(c.price) for c in legs]))
                    rows.append(dict(week=int(w), hit=int(hit), pred=float(np.prod([getattr(c, r) for c in legs])),
                                     payout=pay, profit=pay - 1 if hit else -1.0, legs_hit=sum(c.win for c in legs), k=k))
            x = pd.DataFrame(rows)
            if x.empty:
                continue
            S_.setdefault(name, {})[r] = dict(slips=int(len(x)), hits=int(x.hit.sum()), hit_rate=round(float(x.hit.mean()), 3),
                                              predicted=round(float(x.pred.mean()), 3),
                                              leg_hit_rate=round(float(x.legs_hit.sum() / x.k.sum()), 3),
                                              avg_payout=round(float(x.payout.mean()), 2), roi=round(float(x.profit.mean()), 3))
    res["slips"] = S_
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(a.trials)
    json.dump(r, open(a.out, "w"), indent=1)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
