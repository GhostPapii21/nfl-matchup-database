"""The two leads from `fixes`, through the same gate the model uses. python -m research.miss_review.confirm"""
import glob
import json

import numpy as np
import pandas as pd

from engines.intelligence import brain as B, history as H, learner as M, line_results as L
from research.miss_review.test import PAIR, ci


def lean(p, line, w):
    """Move the whole range part way to the book's line, keeping its shape."""
    q, line = p[M.QC].to_numpy(float), np.asarray(line, float)
    mid = q[:, 49]
    k = np.where(np.isfinite(line), ((1 - w) * mid + w * np.nan_to_num(line)) / np.maximum(mid, .5), 1.0)
    return p.assign(**{c: q[:, i] * k for i, c in enumerate(M.QC)})


def main():
    cfg = json.loads((H.ROOT / "research/learning_state/brain/state.json").read_text())["champion"]["settings"]
    res = pd.read_csv(H.ROOT / L.STORE / "results.csv.gz")
    x = M.frame(H.load(), M.snaps(), res)
    z = x[x.market == "rush_yds"]
    p = M.walk(z, cfg, M.blocks(x))
    base = B.score(p, z)
    line = p[M.KEY].merge(z[[*M.KEY, "L_rush_yds"]], on=M.KEY).L_rush_yds
    print("== Rushing yards, range moved part way to the line")
    for w in (.25, .5, .75):
        n = B.score(lean(p, line, w), z)
        j = B.judge(base, n)
        m = base.merge(n, on=M.KEY, suffixes=("", "_n"))
        print(f"   {w:.0%}:", {k: j[k] for k in ("gain_2025", "gain_2026_99", "range_holds", "verdict", "why")}, *[f"{s} middle miss {(g.actual - g.q50).abs().mean():.2f} -> {(g.actual - g.q50_n).abs().mean():.2f}" for s, g in m.groupby("season")])
    print("== Breakouts: add points when the line is at least 1.25 times his usual (size from 2025)")
    d = pd.read_csv(glob.glob(str(H.ROOT / "research/learning_state/brain/scores/*.gz"))[0])
    b = d[d.market.isin(PAIR) & d.breakout_chance.notna()].copy()
    b["hit"], b["sign"] = (b.actual >= np.maximum(1.5 * b.usual, 60)) * 1.0, b.line >= 1.25 * b.usual
    a = b[(b.season == 2025) & b.sign]
    add = (a.hit - a.breakout_chance).mean()
    b["new"] = (b.breakout_chance + add * b.sign).clip(0, .95)
    for s, g in b.groupby("season"):
        top = {c: g[g.groupby("game_id")[c].rank(ascending=False, method="first") <= 3].groupby("game_id").hit.mean() for c in ("breakout_chance", "new")}
        print("  ", s, f"add {add:.3f}; top three a game {top['breakout_chance'].mean():.1%} -> {top['new'].mean():.1%}", ci(top["new"] - top["breakout_chance"], top["new"].index), "| squared error gain x100", ci(((g.breakout_chance - g.hit) ** 2 - (g.new - g.hit) ** 2) * 100, g.game_id), f"| with the sign: said {g[g.sign].new.mean():.1%} hit {g[g.sign].hit.mean():.1%}")
    for t in (1.1, 1.15, 1.2, 1.3, 1.4):
        print(f"   other cut, {t:g} times:", *[f"{s} n={len(q)} said {q.breakout_chance.mean():.1%} hit {q.hit.mean():.1%}" for s in (2025, 2026) for q in [b[(b.season == s) & (b.line >= t * b.usual)]]])
    for m in PAIR:
        print(f"   {m}:", *[f"{s} n={len(q)} said {q.breakout_chance.mean():.1%} hit {q.hit.mean():.1%}" for s in (2025, 2026) for q in [b[(b.season == s) & b.sign & (b.market == m)]]])


if __name__ == "__main__":
    main()
