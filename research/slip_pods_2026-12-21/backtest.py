"""Pod slips (2+2+2, 2+2+1) vs the current generator, 2026 wk8-12 FanDuel alt ladders, matched slip price.

Legs: research/parlay_reads_2026-12-05/legs.csv (56 games, 9,082 alt-over rungs with results).
Read per rung: logit P = a + b*logit(break-even) + c*gap, CROSS-FIT (fit on wk8-9, score wk10-12 and the reverse),
so no leg is scored by a model that saw it. Leg rules for both structures are the generator's own (no FADE overs,
no NO_READ, read >= 0.55, price >= -700, one leg per player per slip).
Shared realizations: DOOE V4_full walk-forward trials (build_trials.py), each game simulated once.

Units:
  current  = rico_slips.generate.best_block, 3 legs per game, two games stacked -> 6-leg slip (the generator's
             SGP+ stack with --legs 3).
  pods_222 = rico_slips.pods.best_pod, 2 legs per game, three games -> 6 legs.
  pods_221 = two 2-leg pods + one single leg from a third game -> 5 legs.
Every structure is priced to the same slip target (product of FanDuel leg prices). Slip results are averaged over
every disjoint combination of games within a week; CIs are game-cluster bootstraps.

    PYTHONPATH=. python research/slip_pods_2026-12-21/backtest.py
"""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from rico_slips.common import action, dec, to_american
from rico_slips.generate import best_block
from rico_slips import pods as PD

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGS = ROOT / "research/parlay_reads_2026-12-05/legs.csv"
TRIALS = ROOT / "runs/slip_pods_trials"
MIN_P = 0.55
TARGETS = (600, 1000, 2000)


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_logit(X, y, iters=50):
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        q = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (q * (1 - q))[:, None]) + 1e-6 * np.eye(len(w))
        w += np.linalg.solve(H, X.T @ (y - q))
    return w


def legs_with_reads() -> pd.DataFrame:
    d = pd.read_csv(LEGS)
    d = d[d.price.notna() & d.win.notna()].copy()
    d["gap"] = ((d.med - d.main_line) / np.maximum(d.main_line, 10)).clip(-1, 1)
    d["lbe"] = logit(d.be.values)
    d["half"] = np.where(d.week <= 9, "A", "B")
    d["p"] = np.nan
    fits = {}
    for h in ("A", "B"):
        tr = d[(d.half != h) & d.gap.notna()]
        w = fit_logit(tr[["lbe", "gap"]].values, tr.win.values.astype(float))
        fits[h] = [round(float(x), 3) for x in w]
        te = d.half == h
        g = d.loc[te, "gap"].fillna(0).values
        d.loc[te, "p"] = 1 / (1 + np.exp(-(w[0] + w[1] * d.loc[te, "lbe"].values + w[2] * g)))
    d["action"] = [action(None if g != g else g) for g in d.gap]
    d = d.rename(columns={"game_id": "game", "mk": "stat", "price": "american"})
    d["key"] = d.player_id
    d["label"] = (d.rung + 0.5).astype(int).astype(str) + "+"
    d.attrs["fits"] = fits
    return d


def unit_result(legs: pd.DataFrame | None, trials: dict) -> dict | None:
    if legs is None or len(legs) == 0:
        return None
    ps, pi, ok = PD.joint_p(trials, legs)
    return dict(hit=int(legs.win.astype(int).all()), p=ps, p_indep=pi, price_dec=float(legs.american.map(dec).prod()),
                n=len(legs), in_sims=ok, players=list(legs.player))


def build_units(d: pd.DataFrame, target: int) -> pd.DataFrame:
    rows = []
    t_dec = dec(target)
    for g, c in d.groupby("game"):
        f = TRIALS / f"{g}.npz"
        if not f.exists():
            continue
        tr = PD.load_trials(f)
        c = c.reset_index(drop=True)
        blk_t = to_american(math.sqrt(t_dec))          # two 3-leg blocks
        cur = best_block(c, 3, blk_t, MIN_P, set())
        u = unit_result(cur if len(cur) == 3 else None, tr)
        if u:
            rows.append(dict(game=g, week=int(c.week.iloc[0]), kind="current3", **u))
        for kind, size, tgt in (("pod2_222", 2, t_dec ** (2 / 6)), ("pod2_221", 2, t_dec ** (2 / 5)),
                                ("pod1_221", 1, t_dec ** (1 / 5))):
            for shared in (True, False):
                b = PD.best_pod(c, tr, size, tgt, MIN_P, use_shared=shared)
                u = unit_result(b["legs"] if b else None, tr)
                if u:
                    rows.append(dict(game=g, week=int(c.week.iloc[0]), kind=kind + ("" if shared else "_indepsel"), **u))
    return pd.DataFrame(rows)


def _combos(games: list, spec: list[str]):
    """Disjoint game tuples for a spec: homogeneous -> combinations; 2+2+1 -> pod-game pairs x a third single game."""
    k = len(spec)
    if len(set(spec)) == 1:
        yield from itertools.combinations(range(len(games)), k)
        return
    for pair in itertools.combinations(range(len(games)), k - 1):
        for x in range(len(games)):
            if x not in pair:
                yield pair + (x,)


def slip_stats(units: pd.DataFrame, spec: list[str], rng=None) -> dict:
    """Average over every disjoint game combination within a week. spec = unit kinds, one per game."""
    hits, ps, pis, rets, prices = [], [], [], [], []
    for w, uw in units.groupby("week"):
        by = {k: uw[uw.kind == k].set_index("game") for k in set(spec)}
        games = sorted(set.intersection(*[set(by[k].index) for k in set(spec)]))
        if rng is not None and games:
            games = list(rng.choice(games, size=len(games), replace=True))
        for combo in _combos(games, spec):
            gs = [games[i] for i in combo]
            if len(set(gs)) < len(gs):
                continue  # a bootstrap duplicate can't sit twice on one slip
            rr = [by[k].loc[g] for k, g in zip(spec, gs)]
            h = int(all(r.hit for r in rr))
            pdec = float(np.prod([r.price_dec for r in rr]))
            hits.append(h); ps.append(np.prod([r.p for r in rr])); pis.append(np.prod([r.p_indep for r in rr]))
            rets.append(h * pdec - 1); prices.append(pdec)
    if not hits:
        return dict(n=0)
    return dict(n=len(hits), hit=float(np.mean(hits)), pred_shared=float(np.mean(ps)), pred_indep=float(np.mean(pis)),
                ret=float(np.mean(rets)), price=to_american(float(np.median(prices))))


def boot(units, spec, B=400, seed=3):
    rng = np.random.default_rng(seed)
    hs, rs = [], []
    for _ in range(B):
        s = slip_stats(units, spec, rng)
        if s["n"]:
            hs.append(s["hit"]); rs.append(s["ret"])
    q = lambda x: [round(float(np.quantile(x, 0.05)), 4), round(float(np.quantile(x, 0.95)), 4)]
    return dict(hit_ci90=q(hs), ret_ci90=q(rs))


def pair_calibration(d: pd.DataFrame) -> dict:
    """Every eligible same-game pair (different players): log loss / Brier of the joint hit, shared vs independent."""
    ys, ps, pis, gm = [], [], [], []
    for g, c in d.groupby("game"):
        f = TRIALS / f"{g}.npz"
        if not f.exists():
            continue
        tr = PD.load_trials(f)
        e = PD.eligible(c, MIN_P).reset_index(drop=True)
        m, found = PD.hit_matrix(tr, e)
        if m is None:
            continue
        pl, p, win = e.player.values, e.p.values, e.win.values.astype(int)
        for i, j in itertools.combinations(range(len(e)), 2):
            if pl[i] == pl[j] or not (found[i] and found[j]):
                continue
            ys.append(win[i] & win[j]); ps.append(float((m[:, i] & m[:, j]).mean())); pis.append(p[i] * p[j]); gm.append(g)
    y, ps, pis = np.array(ys), np.clip(np.array(ps), 1e-4, 1 - 1e-4), np.clip(np.array(pis), 1e-4, 1 - 1e-4)
    ll = lambda q: float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))
    br = lambda q: float(np.mean((q - y) ** 2))
    # game-cluster bootstrap of the log-loss difference
    gm = np.array(gm)
    ug = np.unique(gm)
    idx = {g: np.where(gm == g)[0] for g in ug}
    rng = np.random.default_rng(5)
    diffs = []
    for _ in range(500):
        s = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        yy, a, b = y[s], ps[s], pis[s]
        diffs.append(float(-np.mean(yy * np.log(a) + (1 - yy) * np.log(1 - a)) + np.mean(yy * np.log(b) + (1 - yy) * np.log(1 - b))))
    return dict(pairs=int(len(y)), games=int(len(ug)), actual_joint_rate=float(y.mean()), mean_shared=float(ps.mean()),
                mean_indep=float(pis.mean()), logloss_shared=ll(ps), logloss_indep=ll(pis), brier_shared=br(ps),
                brier_indep=br(pis), logloss_diff_shared_minus_indep_ci90=[round(float(np.quantile(diffs, 0.05)), 5),
                                                                          round(float(np.quantile(diffs, 0.95)), 5)])


def main():
    d = legs_with_reads()
    res = dict(read_fits_crossfit=d.attrs["fits"], legs=int(len(d)), games_with_trials=len(list(TRIALS.glob("*.npz"))),
               pair_calibration=pair_calibration(d), targets={})
    allu = []
    for t in TARGETS:
        u = build_units(d, t)
        u["target"] = t
        allu.append(u)
        r = {}
        for name, spec in (("current_3+3", ["current3", "current3"]),
                           ("pods_222", ["pod2_222"] * 3),
                           ("pods_222_indep_selection", ["pod2_222_indepsel"] * 3),
                           ("pods_221", ["pod2_221", "pod2_221", "pod1_221"])):
            s = slip_stats(u, spec)
            if s["n"]:
                s.update(boot(u, spec))
            r[name] = s
        r["units"] = {k: dict(n=int(len(g)), hit=round(float(g.hit.mean()), 4), pred_shared=round(float(g.p.mean()), 4),
                              pred_indep=round(float(g.p_indep.mean()), 4), in_sims=round(float(g.in_sims.mean()), 3))
                      for k, g in u.groupby("kind")}
        res["targets"][str(t)] = r
        print(t, json.dumps(r, indent=1), flush=True)
    pd.concat(allu).drop(columns=["players"]).to_csv(HERE / "units.csv", index=False)
    (HERE / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["pair_calibration"], indent=1))


if __name__ == "__main__":
    main()
