"""Is sim_v7's per-play yardage law (sum of iid shifted Gammas) too thin-tailed / too player-specific?

Condition on the ACTUAL number of carries (or receptions) so volume is taken out, then compare
P(yards >= T | count) under:
  G  : sim_v7 law  (Gamma sum, player mean/var shrunk k=60, shift 6 for rush / 0 for rec)
  E  : league empirical per-play draws (prior seasons) shifted to the player's shrunk mean
  EG : E plus a shared game-level shift per player-game ~ N(0, s^2) (blocking / defense on the day)
Fit s on 2025, score 2026 (and the reverse). Research only.
"""
import sys, numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, "research/boom_signals_2026-12-02")
from features import load_pbp
rng = np.random.default_rng(11)
N = 3000
p = load_pbp()
ru = p[(p.rush_attempt == 1) & p.rusher_player_id.notna() & (p.qb_scramble != 1)][["season", "week", "game_id", "rusher_player_id", "yards_gained"]].rename(columns={"rusher_player_id": "pid", "yards_gained": "y"})
rc = p[(p.pass_attempt == 1) & (p.complete_pass == 1) & p.receiver_player_id.notna()][["season", "week", "game_id", "receiver_player_id", "yards_gained"]].rename(columns={"receiver_player_id": "pid", "yards_gained": "y"})

def build(df, T, minc, shift, K=60):
    games = df.groupby(["season", "week", "game_id", "pid"]).y.agg(["sum", "size"]).reset_index()
    games = games[(games.season >= 2025) & (games["size"] >= minc)]
    rows = []
    for (s, w), g in games.groupby(["season", "week"]):
        win = df[((df.season == s) & (df.week < w)) | (df.season == s - 1)]
        lg_m, lg_v = win.y.mean(), win.y.var()
        st = win.groupby("pid").y.agg(["mean", "var", "size"])
        g = g.join(st, on="pid", rsuffix="_y").rename(columns={"size": "size_x"})
        k = g["size_y"].fillna(0)
        g["pm"] = (g["mean"].fillna(0) * k + lg_m * K) / (k + K)
        g["pv"] = (g["var"].fillna(lg_v) * k + lg_v * K) / (k + K)
        g["lg_m"] = lg_m
        g["pool"] = [win.y.values] * len(g)
        rows.append(g)
    g = pd.concat(rows, ignore_index=True)
    g["hit"] = (g["sum"] >= T).astype(int)
    n = g["size_x"].values
    m = g.pm.values + shift; v = np.maximum(g.pv.values, 1.0)
    a, th = m * m / v, v / m
    g["pG"] = stats.gamma.sf(T + shift * n, n * a, scale=th)
    return g

def sim_E(g, T, s_game):
    out = np.empty(len(g))
    for i, r in enumerate(g.itertuples()):
        pool = r.pool
        draws = pool[rng.integers(0, len(pool), (N, r.size_x))].sum(1) + r.size_x * (r.pm - r.lg_m)
        if s_game > 0:
            draws = draws + r.size_x * rng.normal(0, s_game, N)
        out[i] = np.mean(draws >= T)
    return out

def ll(y, q):
    q = np.clip(q, 1e-4, 1 - 1e-4); return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))

def boot(g, a, b, B=2000):
    d = pd.DataFrame({"gid": g.game_id.values, "d": a - b}).groupby("gid").d.agg(["sum", "size"])
    S, C = d["sum"].values, d["size"].values
    st = [S[i].sum() / C[i].sum() for i in (rng.integers(0, len(S), len(S)) for _ in range(B))]
    return round(float((a - b).mean()), 4), round(float(np.percentile(st, 5)), 4), round(float(np.percentile(st, 95)), 4)

def llv(y, q):
    q = np.clip(q, 1e-4, 1 - 1e-4); return -(y * np.log(q) + (1 - y) * np.log(1 - q))

for name, df, T, minc, shift in [("rush 100+ | carries>=10", ru, 100, 10, 6.0), ("rec 90+ | receptions>=3", rc, 90, 3, 0.0)]:
    g = build(df, T, minc, shift)
    print(f"\n== {name}: {len(g)} player-games, hit rate {g.hit.mean():.3f}")
    g["pE"] = sim_E(g, T, 0.0)
    grid = [0.5, 1.0, 1.5, 2.0] if T == 100 else [1.0, 2.0, 3.0]
    for s_ in grid:
        g[f"pEG{s_}"] = sim_E(g, T, s_)
    for tr, te in [(2025, 2026), (2026, 2025)]:
        G = g[g.season == tr]
        best = min(grid, key=lambda s_: ll(G.hit.values, G[f"pEG{s_}"].values))
        H = g[g.season == te]; y = H.hit.values
        print(f" fit {tr} -> test {te} (n={len(H)}, hits={y.sum()}, said G {H.pG.mean():.3f} E {H.pE.mean():.3f} EG {H[f'pEG{best}'].mean():.3f}) best s={best}")
        print(f"   logloss G {ll(y,H.pG):.4f}  E {ll(y,H.pE):.4f}  EG {ll(y,H[f'pEG{best}']):.4f}")
        print(f"   E-G  {boot(H, llv(y,H.pE.values), llv(y,H.pG.values))}   EG-G {boot(H, llv(y,H[f'pEG{best}'].values), llv(y,H.pG.values))}")
        for lo, hi in [(0, .02), (.02, .1), (.1, .3), (.3, 1.01)]:
            m = (H.pG >= lo) & (H.pG < hi)
            print(f"   G bin {lo:.2f}-{hi:.2f}: n {m.sum():4d} G said {H.pG[m].mean():.3f} EG said {H[f'pEG{best}'][m].mean():.3f} hit {H.hit[m].mean():.3f}")

# CAR-TB (2026 wk12 MNF) illustration, actual volume given; not used for fitting
pb = pd.read_parquet("data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet", columns=["game_id", "rusher_player_id", "rusher_player_name", "receiver_player_id", "receiver_player_name"])
pb = pb[pb.game_id.str.contains("CAR") & pb.game_id.str.contains("TB") & pb.game_id.str.startswith("2026_12")]
names = {**dict(zip(pb.rusher_player_id, pb.rusher_player_name)), **dict(zip(pb.receiver_player_id, pb.receiver_player_name))}
for name, df, T, minc, shift, s_ in [("rush", ru, 100, 10, 6.0, 1.0), ("rec", rc, 90, 3, 0.0, 2.0)]:
    g = build(df, T, minc, shift); g = g[g.game_id.isin(pb.game_id.unique())]
    g["pEG"] = sim_E(g, T, s_)
    for r in g.itertuples():
        print(f"CAR-TB {name} {names.get(r.pid, r.pid)}: n={r.size_x} actual {r.sum:.0f}  P(>= {T} | n) gamma {r.pG:.3f}  league-tail {r.pEG:.3f}")
