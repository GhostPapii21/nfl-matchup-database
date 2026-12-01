"""Score the 'model vs the books' callout on every stored pregame price.

A. Main lines, weeks 10-12 2026 (main_lines_pregame.csv from rebuild_main_lines.py): engine chance of the over at the
   books' main line vs the books' no-vig chance; leans at +-8 pts graded at the best real price before kickoff.
B. FanDuel alt-over ladders, weeks 8-9 2026 (data/odds_history/alt_ladders_wk8_9/backtest/graded_rungs.csv, T-90 min):
   engine chance of each rung vs FanDuel's vig-included break-even.
Engine chances come from walk-forward rows only (every input before that week's first kickoff):
sim_v7 mc (runs/simv7_wf/bt26_fresh.parquet, full quantile grid) and spatial (runs/spatial_wf/rows_hinge.parquet,
p10/p50/p90 + priced thresholds, interpolated with engines.board_feed.p_ge). Blend = mean, as on the board.
"""
import json, math, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engines.board_feed import p_ge                       # noqa: E402
from engines.spatial import data as SD                    # noqa: E402
from dashboard.bestbet import _norm                       # noqa: E402

OUT = ROOT / "research/book_edge_backtest_2026-12-01"
GRID = np.linspace(0, 1, 101)
B = pd.read_parquet(ROOT / "runs/simv7_wf/bt26_fresh.parquet")
B = B[B.market.isin(["rec_yds", "rush_yds"])].set_index(["game_id", "player_id", "market"])
S = pd.read_parquet(ROOT / "runs/spatial_wf/rows_hinge.parquet")
S = S[S.season == 2026]
SP = {}
for r in S.to_dict("records"):
    for mk, pre, kind in (("rec_yds", "rec_yds", "recv"), ("rush_yds", "rush_yds", "rush")):
        if r["kind"] != kind: continue
        ex = {float(c.split("_")[-1]) + 0.5: r[c] for c in r if c.startswith(f"{pre}_pover_") and r[c] == r[c]}
        SP[(r["game_id"], r["player_id"], mk)] = ({"p10": r[f"{pre}_p10"], "p50": r[f"{pre}_p50"], "p90": r[f"{pre}_p90"]}, ex)

def mc_p(gid, pid, mk, t):
    try: q = np.asarray(json.loads(B.loc[(gid, pid, mk), "mc_q"]))
    except KeyError: return None, None
    return float(1 - np.interp(t - 1e-9, q, GRID, left=0, right=1)), float(B.loc[(gid, pid, mk), "actual"])
def sp_p(gid, pid, mk, t):
    v = SP.get((gid, pid, mk))
    return None if v is None else p_ge(v[0], t, v[1])
def dec(a): return 1 + (a / 100 if a > 0 else 100 / -a)

name2id = {}
for pid, nm in SD.player_names().items():
    name2id.setdefault(_norm(nm), pid)
res = {}

# ---------------- A. main lines
A = pd.read_csv(OUT / "main_lines_pregame.csv")
A["mk"] = A.market.map({"receiving_yards": "rec_yds", "rushing_yards": "rush_yds"})
A["player_id"] = A.player_norm.map(name2id)
rows = []
for r in A.itertuples():
    if not isinstance(r.player_id, str): continue
    t = math.floor(r.line) + 1
    pm, y = mc_p(r.game_id, r.player_id, r.mk, t)
    if pm is None: continue
    ps = sp_p(r.game_id, r.player_id, r.mk, t)
    if y == r.line: continue                     # push
    rows.append(dict(r._asdict(), p_mc=pm, p_sp=ps, p_blend=np.nanmean([pm, ps if ps is not None else np.nan]), actual=y, over=int(y > r.line)))
A = pd.DataFrame(rows).drop(columns=["Index"])
A["edge"] = A.p_blend - A.fair_over
A.to_csv(OUT / "main_lines_scored.csv", index=False)
def brier(p, y): return round(float(np.mean((p - y) ** 2)), 4)
def roi(d, side):
    col = "best_over" if side == "over" else "best_under"
    d = d[d[col].notna()]
    win = d.over == (1 if side == "over" else 0)
    prof = np.where(win, d[col].map(dec) - 1, -1.0)
    return len(d), int(win.sum()), (round(float(prof.mean()), 3) if len(d) else None), prof, d.game_id.values
rng = np.random.default_rng(11)
def ci(prof, g):
    if len(prof) < 5: return None
    ug = np.unique(g); ix = {u: np.flatnonzero(g == u) for u in ug}
    bs = [prof[np.concatenate([ix[u] for u in rng.choice(ug, len(ug))])].mean() for _ in range(4000)]
    return [round(float(x), 3) for x in np.quantile(bs, [.05, .95])]
resA = {"player_lines": int(len(A)), "games": int(A.game_id.nunique()), "weeks": sorted(map(int, A.week.unique())),
        "over_rate": round(float(A.over.mean()), 3), "market_said_over": round(float(A.fair_over.mean()), 3),
        "engine_said_over": round(float(A.p_blend.mean()), 3),
        "brier": {"books_no_vig": brier(A.fair_over, A.over), "blend": brier(A.p_blend, A.over), "sim_v7": brier(A.p_mc, A.over),
                  "spatial": brier(A.p_sp.astype(float), A.over) if A.p_sp.notna().all() else brier(A.dropna(subset=["p_sp"]).p_sp, A.dropna(subset=["p_sp"]).over)}}
for lab, m in (("over_leans_edge>=+0.08", (A.edge >= .08) & (A.edge < .25)), ("under_leans_edge<=-0.08", (A.edge <= -.08) & (A.edge > -.25)),
               ("check_news_|edge|>=0.25", A.edge.abs() >= .25)):
    d = A[m]
    side = "over" if "over" in lab else "under"
    n, w, r_, prof, g = roi(d, side) if "check" not in lab else (len(d), None, None, np.array([]), None)
    resA[lab] = {"n": int(len(d)), "won": (int((d.over == (1 if side == "over" else 0)).sum()) if "check" not in lab else None),
                 "hit_rate": round(float((d.over == (1 if side == "over" else 0)).mean()), 3) if len(d) and "check" not in lab else None,
                 "books_said": round(float((d.fair_over if side == "over" else 1 - d.fair_over).mean()), 3) if len(d) else None,
                 "flat_roi_best_price": r_, "roi_ci90_game_bootstrap": ci(prof, g) if "check" not in lab else None,
                 "by_market": {mk: {"n": int(len(x)), "hit": round(float((x.over == (1 if side == "over" else 0)).mean()), 3)} for mk, x in d.groupby("mk")} if "check" not in lab else None}
resA["calibration_blend"] = [dict(bucket=str(b), n=int(len(x)), engine=round(float(x.p_blend.mean()), 3), books=round(float(x.fair_over.mean()), 3), obs=round(float(x.over.mean()), 3))
                             for b, x in A.groupby(pd.cut(A.edge, [-1, -.25, -.15, -.08, .08, .15, .25, 1]), observed=True)]
res["A_main_lines_wk10_12"] = resA

# ---------------- B. FanDuel alt-over ladders wk8-9
L = pd.read_csv(ROOT / "data/odds_history/alt_ladders_wk8_9/backtest/graded_rungs.csv")
L["mk"] = L.market.map({"rec": "rec_yds", "rush": "rush_yds"})
rows = []
for r in L.itertuples():
    t = math.floor(r.rung) + 1
    pm, y = mc_p(r.game_id, r.gsis_id, r.mk, t)
    if pm is None: continue
    ps = sp_p(r.game_id, r.gsis_id, r.mk, t)
    rows.append(dict(game_id=r.game_id, player=r.player, gsis_id=r.gsis_id, mk=r.mk, rung=r.rung, price=r.price, be=r.be,
                     win=r.win, profit=r.profit, p_mc=pm, p_sp=ps, p_blend=np.nanmean([pm, ps if ps is not None else np.nan])))
L = pd.DataFrame(rows); L["edge"] = L.p_blend - L.be
L.to_csv(OUT / "alt_ladders_scored.csv", index=False)
resB = {"rungs": int(len(L)), "player_games": int(L.groupby(["game_id", "gsis_id"]).ngroups), "games": int(L.game_id.nunique()),
        "brier": {"fanduel_break_even_with_vig": brier(L.be, L.win), "blend": brier(L.p_blend, L.win), "sim_v7": brier(L.p_mc, L.win)}}
for lab, lo in (("engine>=BE+0.08", .08), ("engine>=BE+0.15", .15)):
    d = L[(L.edge >= lo) & (L.edge < .25)]
    one = d.sort_values("edge", ascending=False).groupby(["game_id", "gsis_id"]).head(1)   # best rung per player-game
    resB[lab] = {"all_rungs": {"n": int(len(d)), "hit": round(float(d.win.mean()), 3) if len(d) else None, "avg_be": round(float(d.be.mean()), 3) if len(d) else None,
                               "flat_roi": round(float(d.profit.mean()), 3) if len(d) else None},
                 "one_rung_per_player_game": {"n": int(len(one)), "hit": round(float(one.win.mean()), 3) if len(one) else None,
                                              "avg_be": round(float(one.be.mean()), 3) if len(one) else None, "flat_roi": round(float(one.profit.mean()), 3) if len(one) else None,
                                              "roi_ci90_game_bootstrap": ci(one.profit.values, one.game_id.values)}}
res["B_fanduel_alt_ladders_wk8_9"] = resB
json.dump(res, open(OUT / "results.json", "w"), indent=1)
print(json.dumps(res, indent=1))
