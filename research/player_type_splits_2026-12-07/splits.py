"""Do player-type, QB, defense and offense-structure splits improve the sweet-spot board's rung reads? Held-out test.

python research/player_type_splits_2026-12-07/splits.py --out /tmp/bt/out [--packets A_props_graded.csv]

Board today (sweetspot/confidence.py): logit P(actual > line + k) = a_k + b_k*logit(FD no-vig p_over) + d_k*log(line)
[+ 0.468 * engine gap]. Every player with the same line and price gets the same read, whatever his role or matchup.

Test: per market and rung, add one family of split features on top of the board (the board's own logit is a fixed
offset, so a family can only help if it carries information the line does not), fit on earlier seasons, score on a
season the fit never saw:
  fold A: fit 2024 -> score 2025      fold B: fit 2024-25 -> score 2026 (wk1-13)
Families: player type, QB, defense, defense man/zone (fold A only), offense structure, matchup interactions
(player type x defense / QB), and all together. Scores: log loss and Brier vs the board (negative = better), 95% CI from
resampling whole games, and the calibration of the board inside each player type (does it over- or under-rate a role
the same way every season?). Then the slips: tiered 3-leg slips built with and without the winning splits.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

KS = {"player_receiving_yards": [-15, -10, 0, 10, 15], "player_rushing_yards": [-15, -10, 0, 10, 15],
      "player_receptions": [-2, -1, 0, 1, 2]}
SHORT = {"player_receiving_yards": "rec_yds", "player_rushing_yards": "rush_yds", "player_receptions": "receptions"}
MIN_T = {"player_receiving_yards": 9.5, "player_rushing_yards": 9.5, "player_receptions": 1.5}
ROLES = ["WR_ALPHA", "WR_DEEP", "WR_SHORT", "WR_MID", "TE1", "TE2", "RB_LEAD", "RB_COMMITTEE", "RB_BACKUP", "QB"]
LAM = 10.0  # ridge penalty on standardized split coefficients (fixed in advance, not tuned on the test seasons)


def families(fold):
    fam = {
        "player type": ["r_" + r for r in ROLES] + ["rb_pass", "cv", "catch_rate", "drop_rate"],
        "QB": ["qb_epa", "qb_sack", "qb_catchable", "qb_change"],
        "defense": ["d_epa_pass", "d_expl_pass", "d_sack", "d_epa_rush", "d_expl_rush", "d_rec_idx", "d_rush_idx"],
        "offense structure": ["o_pass_rate", "o_plays", "implied_tt"],
        "matchup interactions": ["x_deep_explpass", "x_alpha_epapass", "x_short_epapass", "x_te_epapass", "x_rblead_eparush",
                                 "x_rbpass_epapass", "x_wr_qbepa", "x_deep_qbcatch"],
    }
    if fold == "A":
        fam["defense man/zone"] = ["d_man", "x_short_man", "x_deep_man"]
    fam["all"] = sorted({c for v in fam.values() for c in v})
    return fam


def add_cols(R):
    R = R.copy()
    for r in ROLES:
        R["r_" + r] = (R.role == r).astype(float)
    R["qb_change"] = R.qb_change.fillna(0).astype(float)
    R["d_rec_idx"] = R.d_rec_idx.clip(0.3, 2.5)
    R["d_rush_idx"] = R.d_rush_idx.clip(0.3, 2.5)
    R["cv"] = R.cv.clip(0, 2.5)
    wr = R.role.str.startswith("WR")
    R["x_deep_explpass"] = R.r_WR_DEEP * R.d_expl_pass
    R["x_alpha_epapass"] = R.r_WR_ALPHA * R.d_epa_pass
    R["x_short_epapass"] = R.r_WR_SHORT * R.d_epa_pass
    R["x_te_epapass"] = (R.r_TE1 + R.r_TE2) * R.d_epa_pass
    R["x_rblead_eparush"] = R.r_RB_LEAD * R.d_epa_rush
    R["x_rbpass_epapass"] = R.rb_pass * R.d_epa_pass
    R["x_wr_qbepa"] = wr * R.qb_epa
    R["x_deep_qbcatch"] = R.r_WR_DEEP * R.qb_catchable
    R["x_short_man"] = R.r_WR_SHORT * R.d_man
    R["x_deep_man"] = R.r_WR_DEEP * R.d_man
    return R


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_offset(X, y, off, lam=LAM):
    """Logistic regression with a fixed offset and ridge on the coefficients (intercept unpenalized)."""
    n, k = X.shape

    def f(w):
        z = off + w[0] + X @ w[1:]
        ll = np.sum(np.logaddexp(0, z) - y * z)
        g0 = 1 / (1 + np.exp(-z)) - y
        grad = np.concatenate([[g0.sum()], X.T @ g0 + lam * w[1:]])
        return ll + 0.5 * lam * np.sum(w[1:] ** 2), grad
    return minimize(f, np.zeros(k + 1), jac=True, method="L-BFGS-B").x


def fit_base(g, k, mk):
    """The board's own model refit on the training seasons only (a + d*log line [+ b*logit p for receptions])."""
    y = (g.actual > g.line + k).astype(float).values
    cols = [np.log(np.maximum(g.line.values, .5))]
    if mk == "player_receptions":
        cols.insert(0, logit(np.clip(g.p_over.values, .02, .98)))
    X = np.column_stack(cols)
    w = fit_offset((X - X.mean(0)) / X.std(0), y, np.zeros(len(y)), lam=1e-6)
    return {"w": w, "mu": X.mean(0), "sd": X.std(0)}


def base_z(m, g, mk):
    cols = [np.log(np.maximum(g.line.values, .5))]
    if mk == "player_receptions":
        cols.insert(0, logit(np.clip(g.p_over.values, .02, .98)))
    X = (np.column_stack(cols) - m["mu"]) / m["sd"]
    return m["w"][0] + X @ m["w"][1:]


def long_rows(R, mk, k):
    g = R[(R.market == mk) & (R.line + k >= MIN_T[mk])].dropna(subset=["actual", "line"]).copy()
    g["k"] = k
    g["y"] = (g.actual > g.line + k).astype(float)
    return g


def run_fold(R, fold, train_seasons, test_season):
    fam = families(fold)
    tr_all = R[R.season.isin(train_seasons)]
    te_all = R[R.season == test_season]
    preds = []
    for mk, ks in KS.items():
        for k in ks:
            tr, te = long_rows(tr_all, mk, k), long_rows(te_all, mk, k)
            bm = fit_base(tr, k, mk)
            z_tr, z_te = base_z(bm, tr, mk), base_z(bm, te, mk)
            out = te[["game_id", "season", "week", "player", "pid", "market", "line", "actual", "role", "k", "y", "p_over"]].copy()
            out["p_board"] = 1 / (1 + np.exp(-z_te))
            for name, cols in fam.items():
                Xtr = tr[cols].astype(float)
                med = Xtr.median()
                Xtr = Xtr.fillna(med)
                mu, sd = Xtr.mean(), Xtr.std().replace(0, 1).fillna(1)
                w = fit_offset(((Xtr - mu) / sd).values, tr.y.values, z_tr)
                Xte = ((te[cols].astype(float).fillna(med) - mu) / sd).fillna(0).values
                out["p_" + name] = 1 / (1 + np.exp(-(z_te + w[0] + Xte @ w[1:])))
            preds.append(out)
    P = pd.concat(preds, ignore_index=True)
    P["fold"] = fold
    return P, list(fam)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def score(P, fams, rng, n_boot=500):
    rows = []
    games = P.game_id.unique()
    gi = {g: i for i, g in enumerate(games)}
    P = P.assign(gidx=P.game_id.map(gi))
    for (fold, mk), g in list(P.groupby(["fold", "market"])) + [((f, "ALL"), d) for f, d in P.groupby("fold")]:
        base_ll = ll(g.p_board.values, g.y.values)
        base_br = (g.p_board.values - g.y.values) ** 2
        gidx = g.gidx.values
        ug = np.unique(gidx)
        for name in fams:
            d_ll = ll(g["p_" + name].values, g.y.values) - base_ll
            d_br = (g["p_" + name].values - g.y.values) ** 2 - base_br
            # per-game sums for a cluster bootstrap
            s_ll = pd.Series(d_ll).groupby(gidx).sum().reindex(ug).values
            s_n = pd.Series(np.ones(len(d_ll))).groupby(gidx).sum().reindex(ug).values
            bs = []
            for _ in range(n_boot):
                ix = rng.integers(len(ug), size=len(ug))
                bs.append(s_ll[ix].sum() / s_n[ix].sum())
            lo, hi = np.percentile(bs, [2.5, 97.5])
            rows.append({"fold": fold, "market": mk, "family": name, "n": len(g), "board_logloss": base_ll.mean(),
                         "d_logloss": d_ll.mean(), "ci_lo": lo, "ci_hi": hi, "d_brier": d_br.mean(),
                         "verdict": "HELPS" if hi < 0 else ("HURTS" if lo > 0 else "no clear effect")})
    return pd.DataFrame(rows)


def role_calibration(P):
    """Board said vs actually hit, per player type and rung type, per held-out season."""
    P = P.copy()
    P["rung_type"] = np.where(P.k < 0, "step-down", np.where(P.k > 0, "step-up", "main line"))
    t = P.groupby(["season", "market", "role", "rung_type"]).agg(n=("y", "size"), said=("p_board", "mean"), hit=("y", "mean")).reset_index()
    t["gap"] = t.hit - t.said
    t["se"] = np.sqrt(t.said * (1 - t.said) / t.n)
    return t


def slips(P, col, floor, rng, n_legs=3, n_slips=4000):
    """Tiered rule from sweetspot.board.pick_legs: per player-market, the OVER rung closest to the line with read >= floor."""
    o = P[P[col] >= floor].sort_values("k", ascending=False).groupby(["game_id", "pid", "market"]).head(1)
    hits, said, depth = [], [], []
    weeks = [w for _, w in o.groupby(["season", "week"]) if w.game_id.nunique() >= n_legs]
    for _ in range(n_slips):
        w = weeks[rng.integers(len(weeks))]
        gs = rng.choice(w.game_id.unique(), n_legs, replace=False)
        sl = pd.concat([w[w.game_id == g].iloc[[rng.integers((w.game_id == g).sum())]] for g in gs])
        hits.append(bool(sl.y.all()))
        said.append(float(np.prod(sl[col])))
        depth.append(float(sl.k.where(sl.market != "player_receptions", sl.k * 10).mean()))
    return {"legs": len(o), "leg_hit": float(o.y.mean()), "leg_said": float(o[col].mean()), "slip_hit": float(np.mean(hits)),
            "slip_said": float(np.mean(said)), "avg_rung_yds": float(np.mean(depth))}


def flat_threshold(R):
    """Rico's example: everyone at 50+ receiving yards. Hit rate of 50+ by the player's FanDuel line."""
    g = R[(R.market == "player_receiving_yards")].dropna(subset=["actual"]).copy()
    g["hit50"] = (g.actual >= 50).astype(int)
    g["line_bucket"] = pd.cut(g.line, [0, 20.5, 30.5, 40.5, 50.5, 60.5, 70.5, 200], labels=["<=20.5", "21-30.5", "31-40.5", "41-50.5",
                                                                                       "51-60.5", "61-70.5", "71+"])
    t1 = g.groupby("line_bucket", observed=True).agg(n=("hit50", "size"), hit50=("hit50", "mean")).reset_index()
    t2 = g[g.role.isin(ROLES)].groupby(["line_bucket", "role"], observed=True).agg(n=("hit50", "size"), hit50=("hit50", "mean")).reset_index()
    t2 = t2[t2.n >= 40]
    ex = g[g.player.isin(["Amon-Ra St. Brown", "Savion Williams", "Tre Tucker"]) & (g.season == 2026)]
    ex = ex.groupby("player").agg(games=("hit50", "size"), avg_line=("line", "mean"), hit50=("hit50", "mean"),
                                  hit_line_minus15=("actual", lambda s: np.nan)).reset_index()
    for i, r in ex.iterrows():
        d = g[(g.player == r.player) & (g.season == 2026)]
        ex.loc[i, "hit_line_minus15"] = float((d.actual > d.line - 15).mean())
    return t1, t2, ex


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/out")
    ap.add_argument("--save", default=str(Path(__file__).parent / "out"))
    a = ap.parse_args()
    save = Path(a.save)
    save.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    R = add_cols(pd.read_parquet(f"{a.out}/rows_splits.parquet"))
    PA, famA = run_fold(R, "A", [2024], 2025)
    PB, famB = run_fold(R, "B", [2024, 2025], 2026)
    S = pd.concat([score(PA, famA, rng), score(PB, famB, rng)])
    S.to_csv(save / "split_scores.csv", index=False)
    pd.set_option("display.width", 250)
    print("=== held-out log loss vs the board (negative = split helps); 95% CI by resampling games ===")
    print(S.round(4).to_string(index=False))
    C = role_calibration(pd.concat([PA, PB]))
    C.to_csv(save / "role_calibration.csv", index=False)
    print("\n=== board said vs hit, by player type (held-out seasons) ===")
    piv = C[C.n >= 40].pivot_table(index=["market", "role", "rung_type"], columns="season", values=["n", "said", "hit", "gap"])
    print(piv.round(3).to_string())
    # slips on the 2026 held-out season (fold B): board vs every family
    res = {}
    for floor in (0.60, 0.70, 0.80):
        for name in ["board"] + famB:
            col = "p_board" if name == "board" else "p_" + name
            r = slips(PB, col, floor, np.random.default_rng(11))
            res[f"{floor:.2f} | {name}"] = r
    SL = pd.DataFrame(res).T
    SL.to_csv(save / "slips_2026.csv")
    print("\n=== 2026 held-out tiered 3-leg slips (one leg per game) ===")
    print(SL.round(3).to_string())
    t1, t2, ex = flat_threshold(R)
    print("\n=== flat 50+ receiving yards: hit rate by FanDuel line (2024-26) ===")
    print(t1.round(3).to_string(index=False))
    print(t2.pivot_table(index="line_bucket", columns="role", values="hit50", observed=True).round(2).to_string())
    print(ex.round(3).to_string(index=False))
    t1.to_csv(save / "flat50_by_line.csv", index=False)
    t2.to_csv(save / "flat50_by_line_role.csv", index=False)
    ex.to_csv(save / "flat50_examples.csv", index=False)
    pd.concat([PA, PB]).to_parquet(f"{a.out}/split_preds.parquet")


if __name__ == "__main__":
    main()
