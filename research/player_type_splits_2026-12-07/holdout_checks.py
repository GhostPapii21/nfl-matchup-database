"""Two follow-up checks after splits.py.

python research/player_type_splits_2026-12-07/holdout_checks.py --out /tmp/bt/out --packets <A_props_graded.csv>

1. Role rules, found on one season and checked on the others. For every player type x market x rung type, the board's
   miss (hit rate - stated read) is measured in 2025 (board fit on 2024). Any cell off by 5+ points with 100+ rungs becomes
   a rule ("board over-rates WR_DEEP receptions"). The rule is then checked on 2026 (board fit 2024-25) and 2024 (board
   fit on 2025 only, so 2024 is also unseen). A rule holds only if the miss has the same sign and is still 3+ points in
   both other seasons.
2. The 42 graded games (wk10-13 pre-game packets, packet projection as the engine number): the board's read with the
   engine gap vs. the same read plus each split family (fitted on 2024-25 FanDuel lines, never on these games).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(1, str(HERE))
from splits import KS, MIN_T, ROLES, add_cols, base_z, families, fit_base, fit_offset, ll, long_rows, logit  # noqa: E402
from sweetspot import confidence as C  # noqa: E402
from sweetspot.board import _norm  # noqa: E402

SHORT = {"player_receiving_yards": "rec_yds", "player_rushing_yards": "rush_yds", "player_receptions": "receptions"}


def board_preds(R, train, test):
    out = []
    for mk, ks in KS.items():
        for k in ks:
            tr, te = long_rows(R[R.season.isin(train)], mk, k), long_rows(R[R.season == test], mk, k)
            m = fit_base(tr, k, mk)
            te = te.assign(p_board=1 / (1 + np.exp(-base_z(m, te, mk))))
            out.append(te[["season", "market", "role", "k", "y", "p_board"]])
    P = pd.concat(out)
    P["rung_type"] = np.where(P.k < 0, "step-down", np.where(P.k > 0, "step-up", "main line"))
    return P.groupby(["market", "role", "rung_type"]).agg(n=("y", "size"), said=("p_board", "mean"), hit=("y", "mean")).assign(
        miss=lambda d: d.hit - d.said)


def role_rules(R):
    d25 = board_preds(R, [2024], 2025)
    d26 = board_preds(R, [2024, 2025], 2026)
    d24 = board_preds(R, [2025], 2024)
    T = d25.join(d26, rsuffix="_26").join(d24, rsuffix="_24")
    T = T[T.index.get_level_values("role").isin(ROLES)]
    rules = T[(T.n >= 100) & (T.miss.abs() >= .05)].copy()
    rules["holds"] = (np.sign(rules.miss) == np.sign(rules.miss_26)) & (np.sign(rules.miss) == np.sign(rules.miss_24)) & \
        (rules.miss_26.abs() >= .03) & (rules.miss_24.abs() >= .03)
    return T, rules


def packets(R, path):
    A = pd.read_csv(path)
    A["market"] = A.market_type.map({"receiving_yards": "player_receiving_yards", "rushing_yards": "player_rushing_yards",
                                     "receptions": "player_receptions"})
    A = A[A.market.notna()].copy()
    A["actual"] = pd.to_numeric(A["actual.value"], errors="coerce")
    A["nk"] = A.player.map(_norm)
    R = R.copy()
    R["nk"] = R.player.map(_norm)
    feat = R[R.season == 2026].drop(columns=["line", "actual", "player", "week"], errors="ignore")
    A = A[["game_id", "week", "player", "nk", "market", "line", "proj", "actual"]].merge(feat, on=["game_id", "nk", "market"], how="inner")
    A["season"] = 2026
    print(f"packets matched to features: {len(A)} props, {A.game_id.nunique()} games")
    fam = families("B")
    tr_all = R[R.season.isin([2024, 2025])]
    rows = []
    for mk, ks in KS.items():
        for k in ks:
            tr = long_rows(tr_all, mk, k)
            te = A[(A.market == mk) & (A.line + k >= MIN_T[mk])].dropna(subset=["actual"]).copy()
            if te.empty:
                continue
            te["y"] = (te.actual > te.line + k).astype(float)
            te["k"] = k
            # the board exactly as it runs today: coef.json + engine gap
            pb = C.confidence(SHORT[mk], te.line.values, k, p_over_main=te.p_over.fillna(.5).values, engine_median=te.proj.values)
            te["p_board"] = pb
            z_board = logit(np.atleast_1d(pb))
            m = fit_base(tr, k, mk)
            z_tr = base_z(m, tr, mk)
            for name, cols in fam.items():
                Xtr = tr[cols].astype(float)
                med = Xtr.median()
                Xtr = Xtr.fillna(med)
                mu, sd = Xtr.mean(), Xtr.std().replace(0, 1).fillna(1)
                w = fit_offset(((Xtr - mu) / sd).values, tr.y.values, z_tr)
                Xte = ((te[cols].astype(float).fillna(med) - mu) / sd).fillna(0).values
                te["p_" + name] = 1 / (1 + np.exp(-(z_board + w[0] + Xte @ w[1:])))
            rows.append(te)
    P = pd.concat(rows)
    out = []
    for name in fam:
        d = ll(P["p_" + name].values, P.y.values) - ll(P.p_board.values, P.y.values)
        g = pd.Series(d).groupby(P.game_id.values).sum()
        n = pd.Series(np.ones(len(d))).groupby(P.game_id.values).sum()
        rng = np.random.default_rng(3)
        bs = [g.values[ix].sum() / n.values[ix].sum() for ix in (rng.integers(len(g), size=len(g)) for _ in range(1000))]
        lo, hi = np.percentile(bs, [2.5, 97.5])
        # hit rate of legs the tiered rule would pick at 70%+
        sel = P[P["p_" + name] >= .7].sort_values("k", ascending=False).groupby(["game_id", "nk", "market"]).head(1)
        out.append({"family": name, "rungs": len(P), "games": P.game_id.nunique(), "board_logloss": ll(P.p_board.values, P.y.values).mean(),
                    "d_logloss": d.mean(), "ci_lo": lo, "ci_hi": hi, "legs70": len(sel), "legs70_hit": sel.y.mean(),
                    "legs70_said": sel["p_" + name].mean()})
    sel = P[P.p_board >= .7].sort_values("k", ascending=False).groupby(["game_id", "nk", "market"]).head(1)
    out.append({"family": "board (engine) itself", "rungs": len(P), "games": P.game_id.nunique(),
                "board_logloss": ll(P.p_board.values, P.y.values).mean(), "d_logloss": 0.0, "ci_lo": 0.0, "ci_hi": 0.0,
                "legs70": len(sel), "legs70_hit": sel.y.mean(), "legs70_said": sel.p_board.mean()})
    return pd.DataFrame(out), P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/out")
    ap.add_argument("--packets", default="/mnt/project-files/breakout-triggers-2026-12-07/out/A_props_graded.csv")
    ap.add_argument("--save", default=str(HERE / "out"))
    a = ap.parse_args()
    pd.set_option("display.width", 250)
    R = add_cols(pd.read_parquet(f"{a.out}/rows_splits.parquet"))
    T, rules = role_rules(R)
    T.to_csv(f"{a.save}/role_misses_3_seasons.csv")
    rules.to_csv(f"{a.save}/role_rules.csv")
    print("=== role rules found on 2025, checked on 2026 and 2024 (miss = hit - board read) ===")
    print(rules.round(3).to_string())
    S, P = packets(R, a.packets)
    S.to_csv(f"{a.save}/packets_42_games.csv", index=False)
    print("\n=== 42 graded games: board with engine vs board + splits ===")
    print(S.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
