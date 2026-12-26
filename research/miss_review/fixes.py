"""Could the misses have been seen before kickoff? Every fix is set on 2025 and checked once on 2026. python -m research.miss_review.fixes"""
import glob

import numpy as np
import pandas as pd

from engines.intelligence import history as H, learner as M, line_results as L
from research.miss_review.test import PAIR, ci


def main():
    d = pd.read_csv(glob.glob("research/learning_state/brain/scores/*.gz")[0])
    res = pd.read_csv(H.ROOT / L.STORE / "results.csv.gz")
    x = M.frame(H.load(), M.snaps(), res)
    f = [c for g in ("usage", "recent", "snaps", "teammates", "script", "team", "defense", "qb", "book", "air", "redzone") for c in M.GROUPS[g]]
    z = d.merge(x[[*M.KEY, *[c for c in f if c not in d]]], on=M.KEY)
    dev, chk = z.season == 2025, z.season == 2026
    print("== 1. Is anything left in what we already know? A second model learns our 2025 misses, then tries to correct 2026")
    from sklearn.ensemble import HistGradientBoostingRegressor as T
    for m in ("targets", "carries", "rec_yds", "rush_yds", "pass_yds"):
        a, b = z[dev & (z.market == m)], z[chk & (z.market == m)]
        fix = T(max_iter=60, learning_rate=.05, max_leaf_nodes=6, min_samples_leaf=60, random_state=1).fit(a[f], a.actual - a["mean"]).predict(b[f])
        print(f"   {m:9}", "average miss", f"{(b.actual - b['mean']).abs().mean():.2f}", "better by", ci((b.actual - b["mean"]).abs() - (b.actual - b["mean"] - fix).abs(), b.game_id), "| share of the miss it explains", f"{1 - np.mean((b.actual - b['mean'] - fix) ** 2) / np.mean((b.actual - b['mean']) ** 2):.1%}")
    print("== 2. Lean on the book's line? Average miss of our middle number, the line, and a mix")
    for m in ("receptions", "rec_yds", "rush_yds", "rush_rec_yds", "pass_yds"):
        g = z[(z.market == m) & z.line.notna()]
        e = lambda s, w: (s.actual - (1 - w) * s.q50 - w * s.line).abs()
        a, b = g[g.season == 2025], g[g.season == 2026]
        w = min(np.arange(0, 1.01, .1), key=lambda w: e(a, w).mean())
        print(f"   {m:12} 2025 ours {e(a, 0).mean():.2f} line {e(a, 1).mean():.2f} best mix {w:.0%} line | 2026 ours {e(b, 0).mean():.2f} line {e(b, 1).mean():.2f} mix {e(b, w).mean():.2f}, better by", ci(e(b, 0) - e(b, w), b.game_id))
    print("== 3. When the line sits far from us, who is right? 2025 | 2026")
    g = z[z.market.isin([*PAIR, "receptions", "pass_yds"]) & z.line.notna()].copy()
    g["r"] = g.line / g.q50.clip(lower=.5)
    for lo, hi in ((0, .8), (.8, .9), (.9, 1.1), (1.1, 1.25), (1.25, 9)):
        o = []
        for s in (2025, 2026):
            k = g[(g.r > lo) & (g.r <= hi) & (g.season == s) & g.market.isin([*PAIR])]
            o.append(f"n={len(k)} got/ours {k.actual.sum() / k.q50.sum():.2f} got/line {k.actual.sum() / k.line.sum():.2f} beat the line {(k.actual > k.line).mean():.0%}")
        print(f"   line is {lo:g} to {hi:g} of ours:", " | ".join(o))
    print("== 4. Breakouts: do these signs add to the chance we already give? said, hit; 2025 | 2026")
    b = z[z.market.isin(PAIR) & z.breakout_chance.notna()].copy()
    b["bar"] = np.maximum(1.5 * b.usual, 60)
    b["hit"] = (b.actual >= b.bar) * 1.0
    sh = b.market.map({"rec_yds": "ts", "rush_yds": "cs"})
    pick = lambda p: np.where(sh == "ts", b[f"ts_{p}"], b[f"cs_{p}"])
    signs = {"line at least 1.25x his usual": b.line >= 1.25 * b.usual, "line at least 0.75 of the bar": b.line >= .75 * b.bar, "no line posted": b.line.isna(), "snaps up 10 points or more": b.snap_trend >= .10, "share rising": pick("trend") >= .04, "last game was a career-type share": pick("1") >= 1.5 * pick("e8"),
             "teammates out (active shares sum under .75)": np.where(sh == "ts", b.sum_ts_e8, b.sum_cs_e8) < .75, "under 10 games": b.games < 10, "new quarterback": b.new_qb == 1, "favored by 6 or more": b.spread >= 6, "underdog by 6 or more": b.spread <= -6, "soft defense (worst fifth, yards per chance)": np.where(sh == "ts", b.dv_rec_yds >= b.dv_rec_yds.quantile(.8), b.dv_rush_yds >= b.dv_rush_yds.quantile(.8))}
    for n, k in signs.items():
        o = [f"{q.breakout_chance.mean():.1%}, {q.hit.mean():.1%}, extra {ci(q.hit - q.breakout_chance, q.game_id)}" for s in (2025, 2026) for q in [b[np.asarray(k, bool) & (b.season == s)]]]
        print(f"   {n:45}", " | ".join(o))
    print("== 5. A learned breakout ranking against the chance we already give")
    from sklearn.linear_model import LogisticRegression as R
    b["lg"], b["lr"] = M.logit(b.breakout_chance), (b.line / b.bar).fillna(0)
    b["has"], b["tr"], b["last"] = b.line.notna() * 1.0, pick("trend"), pick("1") - pick("e8")
    c = ["lg", "lr", "has", "tr", "last", "snap_trend", "new_qb", "total", "spread"]
    a, t = b[b.season == 2025], b[b.season == 2026].copy()
    mu, sd = a[c].mean(), a[c].std()
    t["p2"] = R(C=.1).fit(((a[c] - mu) / sd).fillna(0), a.hit).predict_proba(((t[c] - mu) / sd).fillna(0))[:, 1]
    for n in (1, 3):
        o = {q: t[t.groupby("game_id")[q].rank(ascending=False, method="first") <= n].groupby("game_id").hit.mean() for q in ("breakout_chance", "p2")}
        print(f"   top {n} a game, 2026: ours {o['breakout_chance'].mean():.1%}, learned {o['p2'].mean():.1%}, gain", ci(o["p2"] - o["breakout_chance"], o["p2"].index))
    br = lambda p: (p - t.hit) ** 2
    print("   squared error gain", ci((br(t.breakout_chance) - br(t.p2)) * 100, t.game_id), "(x100)")


if __name__ == "__main__":
    main()
