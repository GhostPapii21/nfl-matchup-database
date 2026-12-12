"""Split-half (odd vs even weeks) reliability of public 'boom' rates, 2024-2026 REG, and what 100+/90+ games are made of."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "research/boom_signals_2026-12-02")
from features import load_pbp
p = load_pbp()
tg = p[(p.pass_attempt == 1) & p.receiver_player_id.notna() & (p.sack != 1)].copy()
ru = p[(p.rush_attempt == 1) & p.rusher_player_id.notna() & (p.qb_scramble != 1)].copy()
tg["deep"] = (tg.air_yards >= 20).astype(float); tg["ay"] = tg.air_yards
tg["e20"] = ((tg.complete_pass == 1) & (tg.yards_gained >= 20)).astype(float)
tg["yds"] = np.where(tg.complete_pass == 1, tg.yards_gained, 0)
ru["b15"] = (ru.yards_gained >= 15).astype(float); ru["e10"] = (ru.yards_gained >= 10).astype(float)
ru["b30"] = (ru.yards_gained >= 30).astype(float)
def rel(df, pid, cols, minn):
    df = df.assign(half=df.week % 2)
    out = {}
    for c in cols:
        g = df.groupby(["season", pid, "half"])[c].agg(["mean", "size"]).unstack("half")
        g = g[(g[("size", 0)] >= minn) & (g[("size", 1)] >= minn)]
        r = np.corrcoef(g[("mean", 0)], g[("mean", 1)])[0, 1]
        out[c] = (round(r, 3), len(g), round(2 * r / (1 + r), 3))  # r, players, Spearman-Brown full-season
    return out
print("receivers (>=30 tgts each half):", rel(tg, "receiver_player_id", ["ay", "deep", "e20", "yds"], 30))
print("rushers (>=60 carries each half):", rel(ru, "rusher_player_id", ["yards_gained", "e10", "b15", "b30"], 60))
# what are 100+ rush games made of
g = ru.groupby(["game_id", "rusher_player_id"]).agg(y=("yards_gained", "sum"), c=("yards_gained", "size"), lng=("yards_gained", "max")).reset_index()
h = g[g.y >= 100]
print(f"100+ rush games: {len(h)}; median carries {h.c.median()}, share with a 30+ run {np.mean(h.lng>=30):.2f}, 40+ {np.mean(h.lng>=40):.2f}; "
      f"yards from longest run share {np.median(h.lng/h.y):.2f}")
big = g[g.c >= 15]
print(f"RB games with 15+ carries: P(100+)={np.mean(big.y>=100):.3f}; if longest<20: {np.mean(big[big.lng<20].y>=100):.3f}; if longest>=30: {np.mean(big[big.lng>=30].y>=100):.3f}")
r = tg.groupby(["game_id", "receiver_player_id"]).agg(y=("yds", "sum"), t=("yds", "size"), lng=("yds", "max")).reset_index()
h = r[r.y >= 90]
print(f"90+ rec games: {len(h)}; median targets {h.t.median()}, share with a 40+ catch {np.mean(h.lng>=40):.2f}; share with <=7 targets {np.mean(h.t<=7):.2f}; "
      f"median share of yds from longest {np.median(h.lng/h.y):.2f}")
# per-player 'long run' rate predictive of next-season? season-to-season reliability of b15 for RBs >=120 carries
s = ru.groupby(["rusher_player_id", "season"]).b15.agg(["mean", "size"]).reset_index()
s = s[s["size"] >= 120]; m = s.merge(s.assign(season=s.season - 1), on=["rusher_player_id", "season"], suffixes=("", "_next"))
print("RB breakaway(15+) year-to-year r:", round(np.corrcoef(m["mean"], m["mean_next"])[0, 1], 3), "n", len(m))
