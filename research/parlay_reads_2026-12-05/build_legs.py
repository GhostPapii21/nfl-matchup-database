"""Every FanDuel alt-over rung we have (wk8-9 Odds API T-90m, wk10-12 public JSON ~2h pre-KO), with engine chances and results.

Output legs.csv: one row per rung. main_line = FanDuel's two-sided main line (wk10-12) or, for wk8-9 (over-only ladders),
the rung priced closest to even (break-even nearest 0.53).
"""
import math
import numpy as np, pandas as pd
from common import ROOT, OUT, Engines, name2id, be, _norm

E = Engines()
a = pd.read_csv(ROOT / "data/odds_history/alt_ladders_wk8_9/backtest/graded_rungs.csv")
a = a.rename(columns={"gsis_id": "player_id"}).assign(mk=lambda d: d.market.map({"rec": "rec_yds", "rush": "rush_yds"}), src="oddsapi_T-90m")
a = a[["game_id", "week", "player", "player_id", "mk", "rung", "price", "src"]]
def ml(g):
    g = g.assign(d=(g.price.map(be) - .53).abs()); return g.sort_values("d").rung.iloc[0]
a = a.merge(a.groupby(["game_id", "player_id", "mk"]).apply(ml, include_groups=False).rename("main_line").reset_index())
b = pd.read_csv(OUT / "fd_ladders_wk10_12.csv")
n2i = name2id()
b["player_id"] = b.player.map(lambda s: n2i.get(_norm(s)))
print("wk10-12 unmatched names:", b[b.player_id.isna()].player.unique()[:20])
b = b.dropna(subset=["player_id"]).assign(src="fd_public_json")
b["main_line"] = b.main_line.fillna(b.groupby(["game_id", "player", "mk"]).rung.transform(lambda s: np.nan))
b = b[["game_id", "week", "player", "player_id", "mk", "rung", "price", "src", "main_line"]]
L = pd.concat([a, b], ignore_index=True)
rows = []
for r in L.itertuples():
    y = E.actual(r.game_id, r.player_id, r.mk)
    if y is None: continue                                    # no engine row (inactive / unmodelled): bet would void or be unscorable
    t = math.floor(r.rung) + 1
    pm, ps = E.p_mc(r.game_id, r.player_id, r.mk, t), E.p_sp(r.game_id, r.player_id, r.mk, t)
    rows.append(dict(r._asdict(), actual=y, win=int(y > r.rung), be=be(r.price), p_mc=pm, p_sp=ps,
                     p_model=np.nanmean([pm, np.nan if ps is None else ps]), med=E.med(r.game_id, r.player_id, r.mk)))
D = pd.DataFrame(rows).drop(columns="Index")
D["team"] = None
D.to_csv(OUT / "legs.csv", index=False)
print(len(D), "rungs;", D.game_id.nunique(), "games;", D.groupby(["game_id", "player_id", "mk"]).ngroups, "player-markets")
print(D.groupby("week").agg(rungs=("win", "size"), games=("game_id", "nunique"), hit=("win", "mean"), be=("be", "mean")))
