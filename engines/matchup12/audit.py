"""Phase 2 audit + held-out feature ablation.

    python -m engines.matchup12.audit --season 2026 --start 4 --end 14 --out runs/matchup12/audit_2026

1. Expanding walk-forward: for each week w, fit on weeks 3..w-1 (no week-w data), predict week w.
2. Misses (FN = breakout outside the top 20, FP = top-10 call that busted) tagged volume vs efficiency and by cause.
3. Ablation: baseline usage model vs baseline + each zone / interaction feature, paired by week. The CI is a week-level
   bootstrap of the difference in top-10 hits (and in q90 loss); a CI that includes 0 means "not proven".
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import features as F
from . import grid, model as M, taxonomy

RNG = np.random.default_rng(7)


def expanding_preds(df: pd.DataFrame, feats, weeks, ridge=1.0) -> pd.DataFrame:
    out = []
    for w in weeks:
        tr, te = df[df.week < w], df[df.week == w]
        if tr.breakout.sum() < 10 or te.empty:
            continue
        out.append(te.join(M.predict(M.fit(tr, feats, ridge), te)))
    return pd.concat(out) if out else pd.DataFrame()


def weekly(pred: pd.DataFrame, k=10) -> pd.DataFrame:
    rows = []
    for w, g in pred.groupby("week"):
        s = M.score_week(g, g[["p_breakout", "q90_ppr", "mean_ppr"]], k)
        rows.append({"week": w, **s})
    return pd.DataFrame(rows)


def boot_ci(diff, n=4000):
    diff = np.asarray(diff, dtype=float)
    if len(diff) < 2:
        return [np.nan, np.nan]
    s = RNG.choice(diff, size=(n, len(diff)), replace=True).sum(axis=1)
    return [float(np.quantile(s, 0.025)), float(np.quantile(s, 0.975))]


def ablation(df, weeks, k=10):
    base = weekly(expanding_preds(df, F.BASE, weeks), k)
    res = {"baseline": {"hits": int(base.hits.sum()), "calls": int(k * len(base)), "q90": float(base.q90_loss.mean()),
                        "rmse": float(base.rmse.mean()), "logloss": float(base.logloss.mean())}}
    for name, extra in [("all zone + interaction", F.MATCHUP + F.INTERACT)] + [(f, [f]) for f in F.MATCHUP + F.INTERACT]:
        wk = weekly(expanding_preds(df, F.BASE + extra, weeks), k)
        m = base.merge(wk, on="week", suffixes=("_b", "_c"))
        dh = (m.hits_c - m.hits_b).values
        dq = (m.q90_loss_c - m.q90_loss_b).values
        res[name] = {"hits": int(m.hits_c.sum()), "hits_minus_baseline": int(dh.sum()), "hits_ci95": boot_ci(dh),
                     "q90_minus_baseline": float(dq.mean()), "q90_ci95": [v / len(dq) for v in boot_ci(dq)],
                     "rmse_minus_baseline": float((m.rmse_c - m.rmse_b).mean()),
                     "logloss_minus_baseline": float((m.logloss_c - m.logloss_b).mean())}
    return res


def miss_audit(season, pred, k=10):
    parts = []
    for w, g in pred.groupby("week"):
        parts.append(taxonomy.tag(g, season, k=k, profiles=grid.player_profiles(season, w),
                                  weak=grid.defense_grid(season, w)))
    m = pd.concat(parts) if parts else pd.DataFrame()
    summ = {}
    if len(m):
        for kind in ("FN", "FP"):
            x = m[m.miss == kind]
            summ[kind] = {"n": int(len(x)), "driver": x.driver.value_counts().to_dict(),
                          "cause": x.cause.value_counts().to_dict(),
                          "by_pos": x.groupby(["pos", "driver"]).size().unstack(fill_value=0).to_dict("index")}
    return m, summ


def run(season, start, end, out, k=10):
    os.makedirs(out, exist_ok=True)
    cache = os.path.join(F.data.REPO, f"runs/matchup12/features_{season}.parquet")
    df = pd.read_parquet(cache) if os.path.exists(cache) else F.build_range(season, range(3, end + 1))
    df = df[df.week <= end]
    weeks = list(range(start, end + 1))
    pred = expanding_preds(df, F.ALL, weeks)
    misses, summ = miss_audit(season, pred, k)
    misses.to_csv(os.path.join(out, "misses.csv"), index=False)
    ab = ablation(df, list(range(max(start, 9), end + 1)), k)
    base_rate = float(df[df.week.isin(weeks)].breakout.mean())
    res = {"season": season, "weeks": [start, end], "players_scored": int(len(pred)),
           "breakouts": int(pred.breakout.sum()), "breakout_rate": base_rate, "miss_summary": summ,
           "ablation_weeks": [max(start, 9), end], "ablation": ab, "thresholds": F.usage.BREAKOUT}
    json.dump(res, open(os.path.join(out, "audit.json"), "w"), indent=1, default=float)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--start", type=int, default=4)
    ap.add_argument("--end", type=int, default=14)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    out = a.out or os.path.join(F.data.REPO, f"runs/matchup12/audit_{a.season}")
    r = run(a.season, a.start, a.end, out)
    print(json.dumps({k: r[k] for k in ("players_scored", "breakouts", "miss_summary")}, indent=1, default=float))
    print(json.dumps(r["ablation"], indent=1, default=float))


if __name__ == "__main__":
    main()
