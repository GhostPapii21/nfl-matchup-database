"""Equation W: ordinary / explosive receiving-yardage mixture vs the spatial engine's whole-play resampling.

Holding each player-game's actual catches and their target zones fixed (so only the per-catch yardage law is
tested, never volume), yards per catch are drawn from:

  A   (existing sp PlayPools)  with weight n/(n+25) one of the player's own completed plays in that depth band,
      else a completed play from the position x zone pool. Explosives enter only through those real plays.
  W   pi = P(catch >= 20 | zone, player) = expit(a_zone + b . f_player)   then
      yards ~ explosive pool (pos x zone, >= 20)  with prob pi,  ordinary pool (pos x zone, < 20) otherwise.
      f_player (as of the cutoff, shrunk to the position mean with k pseudo-catches/targets):
        W1  historical explosive rate per catch
        W2  W1 + aDOT + deep-target share (air >= 20)
        W3  W2 + archetype (position group x YAC-over-expected tercile)
      W never uses the player's own pool, so the explosive information is not counted twice.

Scores per player-game (catches >= 1): CRPS of receiving yards, Brier and log loss of 60+ / 90+ yards, P(>=20 catch)
Brier per catch, and upper-tail reliability. Walk-forward by week; history = 730 days before the week (as sp).
Blocks: dev 2025 wk4-18 (choose the variant), exploratory 2026 wk4-12 (reused), independent 2024 wk6-18 (untouched).

    python -m engines.tails.w_receiving --out research/tails_wx/w_receiving.json
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from engines.spatial import data as SD
from engines.spatial.fit import POS_GROUP
from engines.spatial.zones import NZ, UNK

K = 40.0
M_OWN = 25.0
N_DRAW = 2000
THR = (60, 90)
EPS = 1e-6
BLOCKS = {"dev_2025": (2025, range(4, 19)), "exploratory_2026_wk4_12": (2026, range(4, 13)),
          "independent_2024": (2024, range(6, 19))}
VARIANTS = ("A_sp_pools", "W1", "W2", "W3")


def _shrunk(num, den, prior, k):
    return (num + k * prior) / (den + k)


def player_feats(H: pd.DataFrame, pos: dict) -> pd.DataFrame:
    c = H[H.cmp == 1]
    g = H.groupby("receiver_player_id")
    f = pd.DataFrame({"tg": g.size(), "adot_sum": g.air.sum(min_count=1), "deep": g.air.apply(lambda a: (a >= 20).sum())})
    gc = c.groupby("receiver_player_id")
    f["catches"] = gc.size()
    f["expl"] = gc.yds.apply(lambda y: (y >= 20).sum())
    f["yacoe_sum"] = gc.apply(lambda d: (d.yac - d.xyac_mean_yardage).sum(min_count=1))
    f = f.fillna(0.0)
    f["pg"] = f.index.map(lambda p: POS_GROUP.get(pos.get(p, "WR"), "WR"))
    out = []
    for pg, d in f.groupby("pg"):
        pr_e = d.expl.sum() / max(d.catches.sum(), 1)
        pr_a = d.adot_sum.sum() / max(d.tg.sum(), 1)
        pr_d = d.deep.sum() / max(d.tg.sum(), 1)
        pr_y = d.yacoe_sum.sum() / max(d.catches.sum(), 1)
        o = pd.DataFrame(index=d.index)
        o["pg"] = pg
        o["expl_rate"] = _shrunk(d.expl, d.catches, pr_e, K)
        o["adot"] = _shrunk(d.adot_sum, d.tg, pr_a, K)
        o["deep_sh"] = _shrunk(d.deep, d.tg, pr_d, K)
        o["yacoe"] = _shrunk(d.yacoe_sum, d.catches, pr_y, K)
        out.append(o)
    F = pd.concat(out)
    F["yac_t"] = F.groupby("pg").yacoe.transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False)).astype(int)
    return F


def design(z, F_rows, var):
    cols = [np.eye(NZ + 1)[z]]
    if var in ("W1", "W2", "W3"):
        cols.append(np.log(np.clip(F_rows.expl_rate.values, 1e-3, 1))[:, None])
    if var in ("W2", "W3"):
        cols += [F_rows.adot.values[:, None] / 10.0, F_rows.deep_sh.values[:, None] * 5.0]
    if var == "W3":
        for pg in ("TE", "RB"):
            cols.append((F_rows.pg.values == pg).astype(float)[:, None])
        for t in (0, 2):
            cols.append((F_rows.yac_t.values == t).astype(float)[:, None])
    return np.hstack(cols)


def fit_logit(Xm, y, lam=1.0):
    def f(b):
        zz = Xm @ b
        return np.sum(np.logaddexp(0, zz) - y * zz) + 0.5 * lam * np.sum(b ** 2)

    def g(b):
        return Xm.T @ (expit(Xm @ b) - y) + lam * b
    return minimize(f, np.zeros(Xm.shape[1]), jac=g, method="L-BFGS-B").x


class Pools:
    def __init__(self, C: pd.DataFrame):
        self.zone = {}
        for (pg, z), d in C.groupby(["pg", "zone"]):
            self.zone[(pg, z)] = d.yds.values
        self.allp = {pg: d.yds.values for pg, d in C.groupby("pg")}
        band = np.where(C.zone.values == UNK, 4, C.zone.values // 3)
        self.own = {k: d.yds.values for k, d in C.assign(band=band).groupby(["receiver_player_id", "band"])}

    def zp(self, pg, z):
        p = self.zone.get((pg, z))
        return p if p is not None and len(p) >= 5 else self.allp.get(pg, self.allp["WR"])


def week_rows(T: pd.DataFrame, season: int, week: int, pos: dict, rng):
    W = T[(T.season == season) & (T.week == week)]
    if W.empty:
        return []
    cutoff = W.game_date.min()
    lo = (pd.Timestamp(cutoff) - pd.Timedelta(days=730)).strftime("%Y-%m-%d")
    H = T[(T.game_date < cutoff) & (T.game_date >= lo)]
    C = H[H.cmp == 1].assign(pg=lambda d: d.receiver_player_id.map(pos).map(POS_GROUP).fillna("WR"))
    pools = Pools(C)
    F = player_feats(H, pos)
    Fd = F.reindex(C.receiver_player_id)
    for col, v in F.groupby("pg")[["expl_rate", "adot", "deep_sh", "yacoe"]].mean().iterrows():
        pass
    # missing players (none in history) get their position-group means
    def feats_for(ids, pgs):
        X = F.reindex(ids)
        means = F.groupby("pg")[["expl_rate", "adot", "deep_sh"]].mean()
        for c in ("expl_rate", "adot", "deep_sh"):
            X[c] = X[c].fillna(pd.Series(pgs, index=X.index).map(means[c]))
        X["pg"] = pgs
        X["yac_t"] = X.yac_t.fillna(1).astype(int)
        return X
    Xc = feats_for(C.receiver_player_id.values, C.pg.values)
    coef = {v: fit_logit(design(C.zone.values.astype(int), Xc, v), (C.yds.values >= 20).astype(float))
            for v in ("W1", "W2", "W3")}
    Wc = W[W.cmp == 1].assign(pg=lambda d: d.receiver_player_id.map(pos).map(POS_GROUP).fillna("WR"))
    Xw = feats_for(Wc.receiver_player_id.values, Wc.pg.values)
    pis = {v: expit(design(Wc.zone.values.astype(int), Xw, v) @ coef[v]) for v in coef}
    Wc = Wc.assign(**{f"pi_{v}": pis[v] for v in pis})
    rows = []
    for (gid, pid), d in Wc.groupby(["game_id", "receiver_player_id"]):
        y = float(d.yds.sum())
        pg = d.pg.iloc[0]
        draws = {v: np.zeros(N_DRAW) for v in VARIANTS}
        pexp = {v: [] for v in VARIANTS}
        for r in d.itertuples(index=False):
            z = int(r.zone)
            pool = pools.zp(pg, z)
            b = 4 if z == UNK else z // 3
            own = pools.own.get((pid, b))
            w = 0.0 if own is None else len(own) / (len(own) + M_OWN)
            use_own = rng.random(N_DRAW) < w
            a = rng.choice(pool, N_DRAW)
            if own is not None:
                a = np.where(use_own, rng.choice(own, N_DRAW), a)
            draws["A_sp_pools"] += a
            pexp["A_sp_pools"].append(w * (np.mean(own >= 20) if own is not None else 0) + (1 - w) * np.mean(pool >= 20))
            ex, od = pool[pool >= 20], pool[pool < 20]
            for v in ("W1", "W2", "W3"):
                pi = float(getattr(r, f"pi_{v}"))
                if len(ex) == 0 or len(od) == 0:
                    draws[v] += rng.choice(pool, N_DRAW)
                    pexp[v].append(float(np.mean(pool >= 20)))
                    continue
                isx = rng.random(N_DRAW) < pi
                draws[v] += np.where(isx, rng.choice(ex, N_DRAW), rng.choice(od, N_DRAW))
                pexp[v].append(pi)
        yc = (d.yds.values >= 20).astype(float)
        for v in VARIANTS:
            x = draws[v]
            row = {"season": season, "week": week, "game_id": gid, "player_id": pid, "variant": v, "y": y,
                   "catches": len(d), "crps": _crps(x, y),
                   "brier_catch20": float(np.mean((np.array(pexp[v]) - yc) ** 2))}
            for t in THR:
                p = float(np.mean(x >= t))
                o = float(y >= t)
                row[f"p{t}"], row[f"o{t}"] = p, o
                row[f"brier{t}"] = (p - o) ** 2
                row[f"ll{t}"] = -np.log(np.clip(p if o else 1 - p, EPS, 1))
            rows.append(row)
    return rows


def _crps(x, y):
    x = np.sort(x)
    n = len(x)
    return float(np.abs(x - y).mean() - ((2 * np.arange(1, n + 1) - n - 1) @ x) / (n * n))


def paired(S, a, b, col, B=2000, seed=7):
    x = S[S.variant == a].set_index(["game_id", "player_id"])[col]
    y = S[S.variant == b].set_index(["game_id", "player_id"])[col]
    d = (y - x).dropna()
    g = d.groupby(level=0).agg(["sum", "size"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (B, len(g)))
    bs = g["sum"].values[idx].sum(1) / g["size"].values[idx].sum(1)
    return {"mean": float(d.mean()), "lo90": float(np.quantile(bs, .05)), "hi90": float(np.quantile(bs, .95)),
            "n": int(len(d)), "games": int(len(g))}


COLS = ["crps", "brier_catch20", "brier60", "ll60", "brier90", "ll90"]


def summarize(S):
    out = {"player_games": int((S.variant == "A_sp_pools").sum()),
           "mean": S.groupby("variant")[COLS].mean().round(5).to_dict("index"),
           "vs_A": {v: {c: paired(S, v, "A_sp_pools", c) for c in COLS} for v in VARIANTS[1:]}}
    for v in VARIANTS:
        X = S[S.variant == v]
        bins = pd.cut(X.p90, [0, .05, .1, .2, .3, 1.0001], include_lowest=True)
        out.setdefault("reliability_p90", {})[v] = X.groupby(bins, observed=True).agg(
            pred=("p90", "mean"), obs=("o90", "mean"), n=("o90", "size")).round(3).reset_index(drop=True).to_dict("records")
    return out


def run(blocks, out):
    T = SD.targets()
    pos = SD.positions()
    rng = np.random.default_rng(20261202)
    res = {}
    for name, (season, weeks) in blocks.items():
        rows = []
        for w in weeks:
            rows += week_rows(T, season, w, pos, rng)
        S = pd.DataFrame(rows)
        res[name] = summarize(S)
        S.to_parquet(out.replace(".json", f".{name}.parquet"), index=False)
        print(name, json.dumps(res[name]["mean"]), flush=True)
    json.dump(res, open(out, "w"), indent=1)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--blocks", nargs="*", default=list(BLOCKS))
    a = ap.parse_args(argv)
    run({k: BLOCKS[k] for k in a.blocks}, a.out)


if __name__ == "__main__":
    main()
