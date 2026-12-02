"""Equation V: evidence-conditioned workload scenarios for players returning from an absence.

Two separate questions, never merged:
  availability   P(active and plays >= 1 offensive snap | pregame evidence)           (logistic, L2 = lam_a)
  workload       usage ratio vs the player's pre-absence baseline, given he plays, for
                 snaps, carries share, targets share, 3rd/4th-down touch share, goal-line carry share
                 mean = ridge on the same evidence (lam_w); spread = joint residual vectors from training events
                 (one training event's residuals across all five metrics are drawn together, so correlation is kept)
Evidence (all known before kickoff): final practice status (FP/LP/DNP/none), report status (Questionable/Doubtful/
none), games missed (1, 2-3, 4+), reserve stint during the absence, position (RB/WR/TE).

Scenarios reported per player: inactive, limited (<50% of baseline snaps), partial (50-85%), full (>=85%), each with
mean multipliers for every usage type. Production today (sim_v7 `returning`) assumes availability 1 and ratio 1.

    python -m engines.workload.returning validate --out research/workload_v/validate.json
    python -m engines.workload.returning scenarios --season 2026 --week 13 --out research/workload_v/wk13_scenarios.json
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from . import data as WD

METRICS = WD.METRICS
FEATS = {"practice": ["LP", "DNP", "none", "unknown"], "report": ["Questionable", "Doubtful"],
         "k_bin": ["2-3", "4+"], "res_stint": [True], "pos": ["WR", "TE"]}
RATIO_CAP = 3.0
BASE_MIN = 0.02
DEV = {2025}
EXPLORATORY = "2026 wk4-12 (reused block: exploratory only)"
INDEPENDENT = {2024}
GRID = [0.3, 1.0, 3.0, 10.0, 30.0]


def X(E: pd.DataFrame) -> np.ndarray:
    cols = [np.ones(len(E))]
    for f, levels in FEATS.items():
        for lv in levels:
            cols.append((E[f].values == lv).astype(float))
    return np.column_stack(cols)


def fit_avail(Xa, y, lam):
    def nll(b):
        z = Xa @ b
        return np.sum(np.logaddexp(0, z) - y * z) + 0.5 * lam * np.sum(b[1:] ** 2)

    def grad(b):
        g = Xa.T @ (expit(Xa @ b) - y)
        g[1:] += lam * b[1:]
        return g
    return minimize(nll, np.zeros(Xa.shape[1]), jac=grad, method="L-BFGS-B").x


def ratios(E: pd.DataFrame) -> np.ndarray:
    R = np.full((len(E), len(METRICS)), np.nan)
    for j, m in enumerate(METRICS):
        b, a = E[f"base_{m}"].values, E[f"act_{m}"].values
        ok = b >= BASE_MIN
        R[ok, j] = np.clip(a[ok] / b[ok], 0, RATIO_CAP)
    return R


def fit_work(Xw, R, lam):
    """Ridge per metric on rows where the metric is defined; returns coefficient matrix and the residual matrix."""
    B = np.zeros((Xw.shape[1], R.shape[1]))
    res = np.full_like(R, np.nan)
    pen = lam * np.eye(Xw.shape[1])
    pen[0, 0] = 0
    for j in range(R.shape[1]):
        ok = ~np.isnan(R[:, j])
        if ok.sum() < 5:
            B[0, j] = 1.0
            continue
        A = Xw[ok]
        B[:, j] = np.linalg.solve(A.T @ A + pen, A.T @ R[ok, j])
        res[ok, j] = R[ok, j] - A @ B[:, j]
    return B, res


class Model:
    def __init__(self, train: pd.DataFrame, lam_a=3.0, lam_w=3.0):
        self.ba = fit_avail(X(train), train.played.values.astype(float), lam_a)
        P = train[train.played]
        self.Bw, res = fit_work(X(P), ratios(P), lam_w)
        res = res[~np.all(np.isnan(res), 1)]
        self.res = np.where(np.isnan(res), 0.0, res)
        self.n_train = len(train)

    def p_active(self, E):
        return expit(X(E) @ self.ba)

    def ratio_draws(self, E, n=400, seed=0):
        rng = np.random.default_rng(seed)
        mu = X(E) @ self.Bw                                   # events x metrics
        idx = rng.integers(0, len(self.res), (len(E), n))
        return np.clip(mu[:, None, :] + self.res[idx], 0, RATIO_CAP)   # events x n x metrics


class Unconditional(Model):
    """Baseline B1: no evidence. Training availability rate and the training ratio pool."""
    def __init__(self, train: pd.DataFrame):
        self.pa = float(train.played.mean())
        R = ratios(train[train.played])
        self.mu = np.nanmean(R, 0)
        self.res = np.where(np.isnan(R), 0.0, R - self.mu)
        self.n_train = len(train)

    def p_active(self, E):
        return np.full(len(E), self.pa)

    def ratio_draws(self, E, n=400, seed=0):
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(self.res), (len(E), n))
        return np.clip(self.mu[None, None, :] + self.res[idx], 0, RATIO_CAP)


def crps_samples(x, y):
    x = np.sort(x)
    n = len(x)
    return float(np.abs(x - y).mean() - ((2 * np.arange(1, n + 1) - n - 1) @ x) / (n * n))


def score_block(E_all: pd.DataFrame, block: pd.Series, lam_a, lam_w, n=400, post_inactives=False):
    """Walk-forward by week: each test week uses only events from earlier dates. Returns one row per event x model."""
    out = []
    test = E_all[block]
    for (season, week), T in test.groupby(["season", "week"]):
        cutoff = T.game_date.min()
        train = E_all[E_all.game_date < cutoff]
        if len(train) < 60:
            continue
        models = {"V": Model(train, lam_a, lam_w), "B1_uncond": Unconditional(train)}
        Tm = T[T.played] if post_inactives else T
        if Tm.empty:
            continue
        for name, M in models.items():
            pa = np.ones(len(Tm)) if post_inactives else M.p_active(Tm)
            dr = M.ratio_draws(Tm, n, seed=int(season * 100 + week))
            out += _score_rows(Tm, name, pa, dr, n)
        out += _score_rows(Tm, "B0_production", np.ones(len(Tm)), np.ones((len(Tm), n, len(METRICS))), n)
    return pd.DataFrame(out)


def _score_rows(T, name, pa, dr, n):
    rows = []
    rng = np.random.default_rng(1)
    for i, e in enumerate(T.itertuples(index=False)):
        act = rng.random(n) < pa[i]
        r = {"model": name, "game_id": e.game_id, "season": e.season, "week": e.week, "gsis_id": e.gsis_id,
             "played": float(e.played), "p_active": float(pa[i]),
             "brier_active": float((pa[i] - e.played) ** 2),
             "ll_active": float(-np.log(np.clip(pa[i] if e.played else 1 - pa[i], 1e-6, 1)))}
        p_full = float(np.mean(act & (dr[i, :, 0] >= 0.85)))
        full = float(e.played and getattr(e, "base_snap_sh") > 0 and getattr(e, "act_snap_sh") / getattr(e, "base_snap_sh") >= 0.85)
        r["p_full"], r["full"], r["brier_full"] = p_full, full, (p_full - full) ** 2
        for j, m in enumerate(METRICS):
            b = getattr(e, f"base_{m}")
            y = getattr(e, f"act_{m}")
            if not (b >= BASE_MIN) or pd.isna(y):
                r[f"crps_{m}"] = np.nan
                continue
            draws = np.where(act, np.clip(b * dr[i, :, j], 0, 1), 0.0)
            r[f"crps_{m}"] = crps_samples(draws, float(y))
        rows.append(r)
    return rows


def paired(S: pd.DataFrame, a: str, b: str, col: str, B=2000, seed=7):
    """Mean of (loss_b - loss_a) per event, cluster bootstrap by game; positive = model a better."""
    x = S[S.model == a].set_index(["game_id", "gsis_id"])[col]
    y = S[S.model == b].set_index(["game_id", "gsis_id"])[col]
    d = (y - x).dropna()
    if d.empty:
        return None
    g = d.groupby(level=0).agg(["sum", "size"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (B, len(g)))
    s, c = g["sum"].values[idx].sum(1), g["size"].values[idx].sum(1)
    bs = s / c
    return {"mean": float(d.mean()), "lo90": float(np.quantile(bs, .05)), "hi90": float(np.quantile(bs, .95)),
            "events": int(len(d)), "games": int(len(g))}


COLS = ["brier_active", "ll_active", "brier_full"] + [f"crps_{m}" for m in METRICS]


def summarize(S):
    out = {"events": int(S[S.model == "V"].shape[0]),
           "mean": S.groupby("model")[COLS].mean().round(5).to_dict("index")}
    for b in ("B0_production", "B1_uncond"):
        out[f"V_vs_{b}"] = {c: paired(S, "V", b, c) for c in COLS}
    # reliability of P(active) and P(full) in 5 bins
    V = S[S.model == "V"]
    for col, y in (("p_active", "played"), ("p_full", "full")):
        bins = pd.cut(V[col], [0, .2, .4, .6, .8, 1.0001], include_lowest=True)
        out[f"reliability_{col}"] = V.groupby(bins, observed=True).agg(pred=(col, "mean"), obs=(y, "mean"),
                                                                        n=(y, "size")).round(3).reset_index(
            drop=True).to_dict("records")
    return out


def validate(out):
    E = WD.events()
    res = {"n_events": E.groupby("season").size().to_dict()}
    dev = E.season.isin(DEV) & (E.week >= 2)
    grid = {}
    for la in GRID:
        for lw in GRID:
            S = score_block(E, dev, la, lw)
            V = S[S.model == "V"]
            grid[f"{la}_{lw}"] = {"ll_active": float(V.ll_active.mean()),
                                  "crps_sum": float(V[[f"crps_{m}" for m in METRICS]].mean().sum())}
    la = min(GRID, key=lambda a: np.mean([grid[f"{a}_{w}"]["ll_active"] for w in GRID]))
    lw = min(GRID, key=lambda w: grid[f"{la}_{w}"]["crps_sum"])
    res["dev_grid"] = grid
    res["chosen"] = {"lam_a": la, "lam_w": lw, "chosen_on": "2025 events only"}
    blocks = {"dev_2025": dev,
              "exploratory_2026_wk4_12": (E.season == 2026) & E.week.between(4, 12),
              "independent_2024": E.season.isin(INDEPENDENT) & (E.week >= 4)}
    for name, blk in blocks.items():
        res[name] = {"pregame": summarize(score_block(E, blk, la, lw)),
                     "post_inactives": summarize(score_block(E, blk, la, lw, post_inactives=True))}
    json.dump(res, open(out, "w"), indent=1, default=str)
    return res


def _scen(M, E1, season, week):
    pa = float(M.p_active(E1)[0])
    dr = M.ratio_draws(E1, 4000, seed=season * 100 + week)[0]
    snap = dr[:, 0]
    sc = {"inactive": {"p": round(1 - pa, 3)}}
    for k, msk in {"limited": snap < 0.5, "partial": (snap >= 0.5) & (snap < 0.85), "full": snap >= 0.85}.items():
        sc[k] = {"p": round(pa * float(msk.mean()), 3),
                 **({f"mult_{m}": round(float(dr[msk, j].mean()), 3) for j, m in enumerate(METRICS)} if msk.any() else {})}
    return {"p_active": round(pa, 3), "expected_mult_if_active": {m: round(float(dr[:, j].mean()), 3)
                                                                  for j, m in enumerate(METRICS)}, "scenarios": sc}


def scenarios(season, week, out, lam_a=None, lam_w=None, chosen=None):
    """Scenario table for this week's returning players (events whose outcome is not yet known)."""
    if chosen:
        c = json.load(open(chosen))["chosen"]
        lam_a, lam_w = c["lam_a"], c["lam_w"]
    E = WD.events_pending(season, week)
    H = WD.events()
    M = Model(H, lam_a, lam_w)
    rows = []
    for e in E.itertuples(index=False):
        base = {"player": e.full_name, "gsis_id": e.gsis_id, "team": e.team, "pos": e.pos,
                "evidence": {"practice": e.practice, "report": e.report, "games_missed": int(e.k_missed),
                             "reserve_stint": bool(e.res_stint), "latest_roster_status": e.latest_roster_status,
                             "injury_report_published": bool(e.report_published)},
                "baseline": {m: (None if pd.isna(getattr(e, f"base_{m}")) else round(float(getattr(e, f"base_{m}")), 3))
                             for m in METRICS}}
        if e.report_published:
            base["if_report"] = {"as_published": _scen(M, pd.DataFrame([e._asdict()]), season, week)}
        else:
            alt = {}
            for prac, rep in (("FP", "none"), ("LP", "Questionable"), ("DNP", "Questionable")):
                d = e._asdict()
                d.update(practice=prac, report=rep)
                alt[f"{prac}/{rep}"] = _scen(M, pd.DataFrame([d]), season, week)
            base["if_report"] = alt
        rows.append(base)
    res = {"season": season, "week": week, "lam_a": lam_a, "lam_w": lam_w, "train_events": M.n_train,
           "players": rows, "note": "research only; production sim_v7 assumes p_active=1 and ratio=1 for returning players"}
    json.dump(res, open(out, "w"), indent=1)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    v = sp.add_parser("validate")
    v.add_argument("--out", required=True)
    s = sp.add_parser("scenarios")
    s.add_argument("--season", type=int, required=True)
    s.add_argument("--week", type=int, required=True)
    s.add_argument("--chosen", required=True, help="validate.json holding the dev-chosen lambdas")
    s.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "validate":
        r = validate(a.out)
        print(json.dumps({k: r[k] for k in ("n_events", "chosen")}, indent=1))
        for b in ("dev_2025", "exploratory_2026_wk4_12", "independent_2024"):
            print(b, json.dumps(r[b]["pregame"]["mean"], indent=0)[:900])
    else:
        r = scenarios(a.season, a.week, a.out, chosen=a.chosen)
        print(json.dumps(r, indent=1)[:3000])


if __name__ == "__main__":
    main()
