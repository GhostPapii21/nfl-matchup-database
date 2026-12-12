"""Does our disagreement with FanDuel's ladder carry information?

python research/rung_disagreement_2026-12-07/analyze.py --rd /tmp/bt/rd

For every FanDuel over rung: FanDuel implied = 1/decimal price (what you pay, vig included). Our chance = engine blend
(sim_v7 mc + spatial). gap = ours - FanDuel. Buckets were fixed before looking at results. Confidence ranges resample
whole games (the 10+ rungs of one player's ladder move together, so they are not independent bets).

Two versions of "ours":
  raw        the engine numbers as they are (they run ~7-9 pts below the price on average)
  recal      engine re-calibrated on EARLIER weeks only (wk10-12 uses wk8-9, wk13 uses wk8-12), so a constant engine
             bias does not masquerade as disagreement. wk8-9 has no earlier weeks and is left out of recal.
Information test: logistic  win ~ a + b*logit(FD implied) + c*(logit(ours) - logit(FD implied)).
  c = 0  -> our disagreement carries nothing beyond the price; c > 0 -> it carries information.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(__file__))
from common import cluster_boot, dec, expit, ll, logit, wilson  # noqa: E402

GAP_BINS = [-1, -0.20, -0.10, -0.05, 0.05, 0.10, 0.20, 1]
GAP_LAB = ["we lower 20+", "we lower 10-20", "we lower 5-10", "within 5", "we higher 5-10", "we higher 10-20",
           "we higher 20+"]
OFF_BINS = [-999, -17.5, -12.5, -7.5, -2.5, 2.5, 7.5, 12.5, 17.5, 27.5, 999]
OFF_LAB = ["line-20 or lower", "line-15", "line-10", "line-5", "main", "line+5", "line+10", "line+15", "line+20/25",
           "line+30 or higher"]


def summarize(g, boot=True):
    n = len(g)
    k = int(g.win.sum())
    lo, hi = wilson(k, n)
    out = {"rungs": n, "games": g.game_id.nunique(), "player_markets": g.groupby(["game_id", "nkey", "market"]).ngroups,
           "fd_implied": g.be.mean(), "ours": g.p_use.mean(), "hit": g.win.mean(), "hit_lo_naive": lo,
           "hit_hi_naive": hi, "hit_minus_implied": g.win.mean() - g.be.mean(), "roi": g.profit.mean()}
    if boot and n >= 20:
        out["hmi_lo"], out["hmi_hi"] = cluster_boot(g, lambda d: d.win.mean() - d.be.mean(), n=400)
        out["roi_lo"], out["roi_hi"] = cluster_boot(g, lambda d: d.profit.mean(), n=400)
    return out


def info_test(d, col):
    X = np.column_stack([logit(d.be), logit(d[col]) - logit(d.be)])
    m = LogisticRegression(C=1e6).fit(X, d.win)
    c = float(m.coef_[0][1])

    def fc(s):
        Xs = np.column_stack([logit(s.be), logit(s[col]) - logit(s.be)])
        try:
            return float(LogisticRegression(C=1e6).fit(Xs, s.win).coef_[0][1])
        except ValueError:
            return np.nan
    lo, hi = cluster_boot(d, fc, n=300)
    return {"c": c, "c_lo": lo, "c_hi": hi, "b": float(m.coef_[0][0]), "a": float(m.intercept_[0]), "n": len(d),
            "games": d.game_id.nunique()}


def recalibrate(R):
    R = R.copy()
    R["p_recal"] = np.nan
    for test, train in (("wk10-12", ["wk8-9"]), ("wk13 (forward)", ["wk8-9", "wk10-12"])):
        tr = R[R.period.isin(train)]
        for mk in ("rec_yds", "rush_yds"):
            t = tr[tr.market == mk]
            m = LogisticRegression(C=1e6).fit(np.column_stack([logit(t.p_model), np.log1p(t.rung.clip(0))]), t.win)
            idx = (R.period == test) & (R.market == mk)
            X = np.column_stack([logit(R.loc[idx, "p_model"]), np.log1p(R.loc[idx, "rung"].clip(0))])
            R.loc[idx, "p_recal"] = m.predict_proba(X)[:, 1]
    return R


def table(R, by, use):
    rows = []
    D = R.assign(p_use=R[use], gbin=pd.cut(R[use] - R.be, GAP_BINS, labels=GAP_LAB))
    for keys, g in D.groupby(by, observed=True):
        keys = keys if isinstance(keys, tuple) else (keys,)
        rows.append({**dict(zip(by, keys)), **summarize(g)})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", default="/tmp/bt/rd")
    a = ap.parse_args()
    R = pd.read_csv(f"{a.rd}/rungs.csv")
    R = R.dropna(subset=["p_model", "be", "win"])
    R["profit"] = np.where(R.win == 1, dec(R.price) - 1, -1.0)
    R["offbin"] = pd.cut(R.off, OFF_BINS, labels=OFF_LAB)
    R = recalibrate(R)
    res = {}

    # 1. buckets, raw engine, every period and all
    t_raw = pd.concat([table(R, ["gbin"], "p_model").assign(period="all wk8-13"),
                       table(R, ["period", "gbin"], "p_model")])
    t_raw.to_csv(f"{a.rd}/gap_buckets_raw.csv", index=False)
    Rc = R.dropna(subset=["p_recal"])
    t_cal = pd.concat([table(Rc, ["gbin"], "p_recal").assign(period="wk10-13 (recal, out of sample)"),
                       table(Rc, ["period", "gbin"], "p_recal")])
    t_cal.to_csv(f"{a.rd}/gap_buckets_recal.csv", index=False)

    # 2. by market x direction, by rung x direction (recal)
    Rc = Rc.assign(direction=np.where(Rc.p_recal - Rc.be >= 0.05, "we higher 5+",
                                      np.where(Rc.p_recal - Rc.be <= -0.05, "we lower 5+", "within 5")))
    table(Rc, ["market", "direction"], "p_recal").to_csv(f"{a.rd}/market_direction.csv", index=False)
    table(Rc, ["market", "offbin", "direction"], "p_recal").to_csv(f"{a.rd}/rung_direction.csv", index=False)

    # 3. information test per period and engine
    info = {}
    for per, d in [("all wk8-13", R)] + list(R.groupby("period")):
        for col in ("p_model", "p_mc", "p_sp"):
            dd = d.dropna(subset=[col])
            info[f"{per} | {col}"] = info_test(dd, col)
    for per, d in [("wk10-13 recal", Rc)] + list(Rc.groupby("period")):
        info[f"{per} | p_recal"] = info_test(d, "p_recal")
    res["information_test"] = info

    # 4. forward log loss wk13: price only vs price+engine (fit wk8-12) vs engine recal alone
    tr, te = R[R.week <= 12], R[R.week == 13]
    m0 = LogisticRegression(C=1e6).fit(logit(tr.be).reshape(-1, 1), tr.win)
    X = lambda d: np.column_stack([logit(d.be), logit(d.p_model) - logit(d.be)])  # noqa: E731
    m1 = LogisticRegression(C=1e6).fit(X(tr), tr.win)
    res["wk13_forward_log_loss"] = {
        "n": len(te), "games": int(te.game_id.nunique()),
        "fd_price_as_is": ll(te.be, te.win),
        "fd_price_vig_removed (fit wk8-12)": ll(m0.predict_proba(logit(te.be).reshape(-1, 1))[:, 1], te.win),
        "fd_price + engine (fit wk8-12)": ll(m1.predict_proba(X(te))[:, 1], te.win),
        "engine recal alone": ll(te.p_recal, te.win), "engine raw": ll(te.p_model, te.win),
        "blend_fit": {"a": float(m1.intercept_[0]), "b": float(m1.coef_[0][0]), "c": float(m1.coef_[0][1])}}

    # 5. per player-market (one row per player per game; then players across games)
    pm = Rc.groupby(["period", "game_id", "player", "market"]).agg(
        rungs=("win", "size"), gap=("p_recal", lambda s: np.nan), ours=("p_recal", "mean"), fd=("be", "mean"),
        hit=("win", "mean"), actual=("actual", "first"), main_line=("main_line", "first"), med=("med", "first")).reset_index()
    pm["gap"] = pm.ours - pm.fd
    pm["hit_minus_fd"] = pm.hit - pm.fd
    pm.to_csv(f"{a.rd}/player_games.csv", index=False)
    pl = pm.groupby(["player", "market"]).agg(games=("game_id", "size"), avg_gap=("gap", "mean"),
                                             hit_minus_fd=("hit_minus_fd", "mean")).reset_index()
    pl.to_csv(f"{a.rd}/players.csv", index=False)
    # does a player-level disagreement line up with the player-level outcome?
    res["player_game_corr"] = {"n_player_games": len(pm),
                               "corr_gap_vs_hit_minus_fd": float(np.corrcoef(pm.gap, pm.hit_minus_fd)[0, 1]),
                               "corr_median_gap_vs_actual_minus_line": float(np.corrcoef(
                                   (pm.med - pm.main_line) / np.maximum(pm.main_line, 10),
                                   (pm.actual - pm.main_line) / np.maximum(pm.main_line, 10))[0, 1])}

    # 6. wk13 two-sided main lines incl receptions: side we favour vs its no-vig price
    M = pd.read_csv(f"{a.rd}/main_w13.csv")
    M = M[M.push == 0]
    M["gap"] = M.p_model_over - M.p_fair_over
    M["side"] = np.where(M.gap > 0, "over", "under")
    M["side_win"] = np.where(M.side == "over", M.over_win, 1 - M.over_win)
    M["side_fair"] = np.where(M.side == "over", M.p_fair_over, 1 - M.p_fair_over)
    M["side_price"] = np.where(M.side == "over", M.over, M.under)
    M["profit"] = np.where(M.side_win == 1, dec(M.side_price) - 1, -1.0)
    M["size"] = pd.cut(M.gap.abs(), [0, 0.05, 0.10, 0.20, 1], labels=["0-5", "5-10", "10-20", "20+"], include_lowest=True)
    mrows = []
    for keys, g in M.groupby(["market", "size"], observed=True):
        lo, hi = wilson(int(g.side_win.sum()), len(g))
        mrows.append({"market": keys[0], "gap_pts": keys[1], "n": len(g), "games": g.game_id.nunique(),
                      "fair": g.side_fair.mean(), "hit": g.side_win.mean(), "lo": lo, "hi": hi, "roi": g.profit.mean(),
                      "over_share": (g.side == "over").mean()})
    for keys, g in M.groupby(["size"], observed=True):
        lo, hi = wilson(int(g.side_win.sum()), len(g))
        mrows.append({"market": "all", "gap_pts": keys[0] if isinstance(keys, tuple) else keys, "n": len(g),
                      "games": g.game_id.nunique(), "fair": g.side_fair.mean(), "hit": g.side_win.mean(), "lo": lo,
                      "hi": hi, "roi": g.profit.mean(), "over_share": (g.side == "over").mean()})
    pd.DataFrame(mrows).to_csv(f"{a.rd}/main_w13_sides.csv", index=False)
    res["main_w13_info"] = {}
    for mk, g in [("all", M)] + list(M.groupby("market")):
        d = g.rename(columns={"p_fair_over": "be", "over_win": "win"}).assign(p_model=g.p_model_over)
        res["main_w13_info"][mk] = info_test(d, "p_model")

    json.dump(res, open(f"{a.rd}/results.json", "w"), indent=1, default=float)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    fmt = lambda t: t.round(3).to_string(index=False)  # noqa: E731
    print("RAW engine gap buckets\n", fmt(t_raw[t_raw.period == "all wk8-13"]))
    print("RECAL engine gap buckets\n", fmt(t_cal))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
