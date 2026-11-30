"""Chronological fitting of Equation A (direction), E (phi) and B (defensive tilt).

Train = 2025 regular season QB-games (each predicted only from games strictly before it), test = 2026 weeks
1-11 (Week 12 Sunday games are excluded from parameter selection: they are development case studies).

    python -m engines.spatial.calibrate --out engines/spatial/params_spatial.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import time

import numpy as np
import pandas as pd

from . import data as D
from .fit import (DirParams, DefParams, QBGames, qb_direction, league_prior, multinomial_logloss, dm_loglik,
                  fit_phi, defense_profiles, tilt)
from .zones import NZ

W12_SUNDAY = "2026-11-29"


def eval_rows(qg: QBGames, min_n=10):
    q = qg.qb.merge(qg.primary[["game_id", "posteam", "passer_player_id"]], on=["game_id", "posteam", "passer_player_id"])
    q = q[q[list(range(NZ))].sum(axis=1) >= min_n]
    return q


_LEAGUE = {}


def predict_all(qg, rows, p: DirParams, T):
    preds = []
    leagues = _LEAGUE
    for r in rows.itertuples(index=False):
        d = r.game_date
        if d not in leagues:
            leagues[d] = league_prior(T[T.game_date < d], d)
        P, n = qb_direction(qg, r.passer_player_id, r.posteam, r.season, d, leagues[d], p)
        preds.append(P)
    return np.vstack(preds)


def logloss(rows, P):
    C = rows[list(range(NZ))].values.astype(float)
    return float(-(C * np.log(np.clip(P, 1e-12, 1))).sum() / C.sum())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="engines/spatial/params_spatial.json")
    ap.add_argument("--role", default="engines/spatial/role_fit.json")
    a = ap.parse_args(argv)
    t0 = time.time()
    T = D.targets()
    qg = QBGames(T)
    rows = eval_rows(qg)
    rows = rows[rows.game_date < W12_SUNDAY]
    tr = rows[(rows.season == 2025)]
    te = rows[(rows.season == 2026)]
    out = {"train_qb_games": int(len(tr)), "test_qb_games": int(len(te)),
           "train_targets": int(tr[list(range(NZ))].values.sum()), "test_targets": int(te[list(range(NZ))].values.sum())}
    # reference models
    refs = {}
    refs["league_only"] = DirParams(kappa=1e9, prior="league")
    refs["raw_qb_no_shrink"] = DirParams(lam=0.0, kappa=0.5, prior="league", rho_team=1, sigma_season=1)
    refs["proposed_eq_A_lambda0.1_kappa20_league"] = DirParams(lam=0.1, kappa=20, prior="league", rho_team=1, sigma_season=1)
    grid = dict(lam=[0.0, 0.02, 0.05, 0.1], kappa=[40, 100, 200, 400, 800, 1600], prior=["league", "team"],
                rho_team=[1.0, 0.5], sigma_season=[1.0, 0.5, 0.25], team_kappa=[60.0])
    res = []
    for vals in itertools.product(*grid.values()):
        p = DirParams(**dict(zip(grid.keys(), vals)))
        if p.prior == "league" and p.team_kappa != 60.0:
            continue
        res.append((logloss(tr, predict_all(qg, tr, p, T)), p))
    res.sort(key=lambda x: x[0])
    best = res[0][1]
    out["grid_size"] = len(res)
    out["best_dir_params"] = best.__dict__
    out["train_logloss_best"] = res[0][0]
    Pte = predict_all(qg, te, best, T)
    out["test_logloss"] = {"fitted_best": logloss(te, Pte)}
    for k, p in refs.items():
        out["test_logloss"][k] = logloss(te, predict_all(qg, te, p, T))
    # top 5 on train for transparency
    out["train_top5"] = [{"ll": r[0], **r[1].__dict__} for r in res[:5]]
    # ---- Equation E: phi (league and per-QB), fitted on train predictions
    Ptr = predict_all(qg, tr, best, T)
    C_tr = tr[list(range(NZ))].values.astype(float)
    league_phi = fit_phi(list(zip(C_tr, Ptr)))
    C_te = te[list(range(NZ))].values.astype(float)
    ll_mult = sum(dm_loglik(c, P, 1e7) for c, P in zip(C_te, Pte))
    ll_dm = sum(dm_loglik(c, P, league_phi) for c, P in zip(C_te, Pte))
    per_qb = {}
    for qb, idx in tr.groupby("passer_player_id").indices.items():
        per_qb[qb] = fit_phi([(C_tr[i], Ptr[i]) for i in idx], league_logphi=np.log(league_phi), tau=0.75)
    ll_dmq = sum(dm_loglik(c, P, per_qb.get(q, league_phi)) for c, P, q in zip(C_te, Pte, te.passer_player_id))
    out["phi"] = {"league": league_phi, "per_qb_n": len(per_qb),
                  "per_qb_quantiles": np.quantile(list(per_qb.values()), [.1, .5, .9]).tolist(),
                  "test_loglik_multinomial_no_overdispersion": float(ll_mult),
                  "test_loglik_dm_league_phi": float(ll_dm), "test_loglik_dm_per_qb_phi": float(ll_dmq)}
    # ---- Equation B: defensive target tilt. pre = all QB-games with pregame P (as-of each game).
    allrows = qg.qb[qg.qb.game_date < W12_SUNDAY]
    Pall = predict_all(qg, allrows, best, T)
    Call = allrows[list(range(NZ))].values.astype(float)
    pre = pd.DataFrame({"defteam": allrows.defteam.values, "game_date": allrows.game_date.values,
                        "obs": list(Call), "exp": list(Call.sum(1)[:, None] * Pall)})
    pos = {tuple(k): i for i, k in enumerate(allrows[["game_id", "posteam", "passer_player_id"]].values.tolist())}

    def ll_def(rows_eval, dp: DefParams):
        tot, n = 0.0, 0.0
        cache = {}
        for r in rows_eval.itertuples(index=False):
            i = pos[(r.game_id, r.posteam, r.passer_player_id)]
            d = r.game_date
            if d not in cache:
                cache[d] = defense_profiles(pre, d, dp)
            X = cache[d].get(r.defteam)
            P = Pall[i] if X is None else tilt(Pall[i], X, dp.beta)
            l, c = multinomial_logloss(Call[i], P)
            tot += l
            n += c
        return tot / n

    dres = []
    for lamd, m, beta in itertools.product([400, 800, 1600], [20, 40, 80, 160], [0.0, 0.3, 0.5, 0.7, 0.9, 1.2]):
        dp = DefParams(lam_days=lamd, m=m, beta=beta)
        dres.append((ll_def(tr, dp), dp))
    dres.sort(key=lambda x: x[0])
    bd = dres[0][1]
    out["best_def_params"] = bd.__dict__
    out["def_train_logloss"] = {"best": dres[0][0], "beta0": ll_def(tr, DefParams(beta=0.0))}
    out["def_test_logloss"] = {"best": ll_def(te, bd), "beta0": ll_def(te, DefParams(beta=0.0)),
                               "proposed_beta1_raw": ll_def(te, DefParams(lam_days=bd.lam_days, m=bd.m, beta=1.0))}
    # paired game-level bootstrap of the test improvement (best vs league-only, and defense tilt vs none)
    rng = np.random.default_rng(7)
    def per_game(rows_eval, P):
        C = rows_eval[list(range(NZ))].values.astype(float)
        return -(C * np.log(np.clip(P, 1e-12, 1))).sum(1), C.sum(1)
    lb, nb = per_game(te, Pte)
    ll0, _ = per_game(te, predict_all(qg, te, refs["league_only"], T))
    diffs = []
    for _ in range(2000):
        ix = rng.integers(0, len(lb), len(lb))
        diffs.append((ll0[ix].sum() - lb[ix].sum()) / nb[ix].sum())
    out["test_gain_vs_league_nats_per_target_ci90"] = np.quantile(diffs, [.05, .5, .95]).tolist()
    # paired bootstrap of the defensive-tilt gain on test
    def per_game_def(rows_eval, dp):
        ls, ns = [], []
        cache = {}
        for r in rows_eval.itertuples(index=False):
            i = pos[(r.game_id, r.posteam, r.passer_player_id)]
            if r.game_date not in cache:
                cache[r.game_date] = defense_profiles(pre, r.game_date, dp)
            X = cache[r.game_date].get(r.defteam)
            P = Pall[i] if X is None else tilt(Pall[i], X, dp.beta)
            l, c = multinomial_logloss(Call[i], P)
            ls.append(l); ns.append(c)
        return np.array(ls), np.array(ns)
    l1, n1 = per_game_def(te, bd)
    l0, _ = per_game_def(te, DefParams(beta=0.0))
    bs = []
    for _ in range(2000):
        ix = rng.integers(0, len(l1), len(l1))
        bs.append((l0[ix].sum() - l1[ix].sum()) / n1[ix].sum())
    out["def_test_gain_nats_per_target_ci90"] = np.quantile(bs, [.05, .5, .95]).tolist()
    out["completion"] = completion_check()
    try:
        out["role_a"] = json.load(open(a.role))["role_a"]
    except Exception:
        out["role_a"] = None
    out["runtime_seconds"] = round(time.time() - t0, 1)
    out["provenance"] = D.provenance()
    json.dump(out, open(a.out, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in out.items() if k not in ("provenance", "train_top5")}, indent=1, default=float))




def completion_check(split="2026-09-01", end=W12_SUNDAY):
    """Equation D out-of-sample check: fit before `split`, score 2026 targets before Week 12 Sunday.
    Also estimates the shared QB-game latent sd out of sample (in-sample random effects absorb it)."""
    T = D.targets()
    from .fit import CompletionModel
    m = CompletionModel().fit(T, split)
    te = T[(T.game_date >= split) & (T.game_date < end)]
    z = te.zone.values
    def probs(use_def=True, use_qb=True, use_rec=True):
        out = np.empty(len(te))
        for j, (q, r, d, zz) in enumerate(zip(te.passer_player_id, te.receiver_player_id, te.defteam, z)):
            band = 4 if zz == 12 else zz // 3
            eta = m.a[zz] + (m.u.get(q, 0) if use_qb else 0) + (m.v.get(r, 0) if use_rec else 0) + (m.d.get(f"{d}:{band}", 0) if use_def else 0)
            out[j] = 1 / (1 + np.exp(-eta))
        return out
    y = te.cmp.values
    res = {}
    for name, kw in {"zone_only": dict(use_def=False, use_qb=False, use_rec=False),
                     "zone_qb": dict(use_def=False, use_rec=False),
                     "zone_qb_rec": dict(use_def=False),
                     "zone_qb_rec_def": {}}.items():
        p = probs(**kw)
        res[name] = {"brier": float(np.mean((y - p) ** 2)),
                     "logloss": float(-np.mean(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)))}
        if name == "zone_qb_rec_def":
            g = pd.DataFrame({"g": te.game_id.values + te.passer_player_id.values, "y": y, "p": p, "v": p * (1 - p)})
            g = g.groupby("g").agg(n=("y", "size"), y=("y", "sum"), p=("p", "sum"), v=("v", "sum"))
            g = g[g.n >= 10]
            ex = ((g.y - g.p) ** 2 - g.v).sum() / (g.v ** 2).sum()
            res["oos_dispersion_ratio"] = float(((g.y - g.p) ** 2).sum() / g.v.sum())
            res["sigma_game_oos"] = float(np.sqrt(max(ex, 0.0)))
    # FTN two-stage decomposition diagnostic (2026): P(cmp) = P(catchable) * P(cmp | catchable)
    tf = D.targets(with_ftn=True)
    tf = tf[(tf.season == 2026) & (tf.game_date < end)]
    c = tf.is_catchable_ball.astype("float")
    res["ftn_two_stage_2026"] = {
        "targets_with_ftn": int(c.notna().sum()), "p_catchable": float(c.mean()),
        "p_cmp_given_catchable": float(tf.loc[c == 1, "cmp"].mean()),
        "p_cmp_given_uncatchable": float(tf.loc[c == 0, "cmp"].mean()),
        "drop_rate_on_catchable": float(tf.loc[c == 1, "is_drop"].astype(float).mean()),
        "contested_rate": float(tf.is_contested_ball.astype(float).mean()),
        "cmp_given_contested": float(tf.loc[tf.is_contested_ball == True, "cmp"].mean()),
        "n_test": int(len(te))}
    return res


if __name__ == "__main__":
    main()
