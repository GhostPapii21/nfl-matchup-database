"""Anytime TD and 2+ TDs: our chance vs FanDuel's price, week 13 (the only week with saved FanDuel TD prices).

python research/rung_disagreement_2026-12-07/td_gap.py --data /tmp/bt --out /tmp/bt/rd

Our chance: Poisson TD model fitted on 2024-25 only (trailing 8-game red-zone targets, goal-line carries, targets,
carries, team implied total), so week 13 2026 is fully out of sample. P(1+) = 1 - e^-lambda, P(2+) = 1 - e^-l (1 + l).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

sys.path.insert(0, os.path.dirname(__file__))
from common import be, dec, ll, norm, wilson  # noqa: E402

F = ["rz_tgt_l8", "gl_car_l8", "targets_l8", "carries_l8", "implied_tt"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/rd")
    a = ap.parse_args()
    pg = pd.read_parquet(f"{a.data}/out/player_games.parquet")
    pg["tds"] = pg.rec_td.fillna(0) + pg.rush_td.fillna(0)
    pg = pg.dropna(subset=F)
    tr = pg[pg.season.isin([2024, 2025]) & (pg.n_prior >= 3)]
    m = PoissonRegressor(alpha=1e-4, max_iter=500).fit(tr[F], tr.tds)
    te = pg[(pg.season == 2026) & (pg.week == 13)].copy()
    te["lam"] = m.predict(te[F])
    te["nkey"] = te.name.map(norm)
    q = pd.read_csv(f"{a.data}/quotes_props.csv.gz")
    q = q[q.pregame & (q.book == "fanduel") & (q.market == "player_anytime_td") & (q.season == 2026)]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "player", "line"]).tail(1).assign(nkey=lambda d: d.player.map(norm))
    j = q.merge(te[["game_id", "nkey", "lam", "tds"]], on=["game_id", "nkey"])
    j["ours"] = np.where(j.line < 1, 1 - np.exp(-j.lam), 1 - np.exp(-j.lam) * (1 + j.lam))
    j["win"] = (j.tds > j.line).astype(int)
    j["fd"] = be(j.american)
    j["gap"] = j.ours - j.fd
    j["profit"] = np.where(j.win == 1, dec(j.american) - 1, -1.0)
    j["mkt"] = np.where(j.line < 1, "anytime TD", "2+ TDs")
    j["bucket"] = pd.cut(j.gap, [-1, -0.10, -0.03, 0.03, 0.10, 1],
                         labels=["we lower 10+", "we lower 3-10", "within 3", "we higher 3-10", "we higher 10+"])
    rows = []
    for (mk, b), g in j.groupby(["mkt", "bucket"], observed=True):
        lo, hi = wilson(int(g.win.sum()), len(g))
        rows.append({"market": mk, "gap": b, "players": len(g), "games": g.game_id.nunique(), "fd_implied": g.fd.mean(),
                     "ours": g.ours.mean(), "hit": g.win.mean(), "lo": lo, "hi": hi, "roi": g.profit.mean()})
    T = pd.DataFrame(rows)
    T.to_csv(f"{a.out}/td_gap.csv", index=False)
    res = {mk: {"n": len(g), "games": int(g.game_id.nunique()), "ll_fd": ll(g.fd, g.win), "ll_ours": ll(g.ours, g.win),
                "hit": float(g.win.mean()), "fd_implied": float(g.fd.mean()), "ours": float(g.ours.mean())}
           for mk, g in j.groupby("mkt")}
    json.dump(res, open(f"{a.out}/td_gap.json", "w"), indent=1)
    j.to_csv(f"{a.out}/td_rows.csv", index=False)
    print(T.round(3).to_string(index=False))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
