"""Rico's question (2026-12-02): when the books hang ~60-70, can our data say a player clears it AND reaches the
next rung (~+20 yds)? Tests, on every stored pregame price we have, whether our signals pick players who beat
the book line and reach line+20 more often than the book implies.

A) FanDuel alt-over ladders, 2026 wk8-9 (real price at every rung): main line L = rung whose break-even is nearest
   50%; ceiling rung R = first rung >= L+20. Book's chance at R = break-even (includes vig). Flat-stake ROI on R.
B) Main lines wk10-12 (books' median no-vig line, no ladder): over rate and P(y >= L+20) vs the line-only baseline.

Signals are pregame and walk-forward only (engines: runs/simv7_wf/bt26_fresh, runs/spatial_wf/rows_hinge; features:
features.parquet). Research only.
"""
import json, os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(HERE, "..", ".."))
rng = np.random.default_rng(3)
GRID = np.linspace(0, 1, 101)


def p_ge(qjson, t):
    q = np.array(json.loads(qjson))
    return float(1 - np.interp(t, q, GRID, left=0, right=1)) if q.max() > q.min() else float(q[0] >= t)


def boot_mean(x, g, B=3000):
    df = pd.DataFrame({"x": x, "g": g}).groupby("g").x.agg(["sum", "size"])
    S, C = df["sum"].values, df["size"].values
    st = [S[i].sum() / C[i].sum() for i in (rng.integers(0, len(S), len(S)) for _ in range(B))]
    return float(np.mean(x)), float(np.percentile(st, 5)), float(np.percentile(st, 95))


def engines():
    sv = pd.read_parquet(os.path.join(R, "runs/simv7_wf/bt26_fresh.parquet"))
    sv = sv[sv.market.isin(["rec_yds", "rush_yds"])][["game_id", "player_id", "market", "mc_q"]].rename(columns={"market": "mk"})
    sp = pd.read_parquet(os.path.join(R, "runs/spatial_wf/rows_hinge.parquet"))
    sp = sp[(sp.season == 2026)]
    rec = sp[sp.variant == "V3_plus_def_completion"][["game_id", "player_id", "pos", "targets_mean", "rec_yds_p50", "rec_yds_mean"]]
    feats = pd.read_parquet(os.path.join(HERE, "features.parquet"))
    feats = feats[feats.season == 2026].drop_duplicates(["game_id", "player_id"])[
        ["game_id", "player_id", "wopr", "ay_share", "tgt_share", "adot", "implied_tt", "team_spread", "total_line_f", "opp_pass_expl", "pos"]]
    return sv, rec, feats


def add_signals(df, sv, rec, feats, L, Rr):
    df = df.merge(sv, on=["game_id", "player_id", "mk"], how="left").merge(rec, on=["game_id", "player_id"], how="left")
    df = df.merge(feats.drop(columns="pos"), on=["game_id", "player_id"], how="left")
    df["mc_med"] = [p50(q) for q in df.mc_q]
    df["mc_pR"] = [p_ge(q, r) if isinstance(q, str) else np.nan for q, r in zip(df.mc_q, df[Rr])]
    df["med_blend"] = df[["mc_med", "rec_yds_p50"]].mean(axis=1)
    df["gap"] = df.med_blend - df[L]                       # our median minus the book line
    df["tgt_vs_line"] = df.targets_mean * 8.0 - df[L]     # opportunity: expected targets x ~8 yds/target vs line
    return df


def p50(q):
    return float(np.array(json.loads(q))[50]) if isinstance(q, str) else np.nan


SIGNALS = ["gap", "mc_pR_edge", "tgt_vs_line", "targets_mean", "wopr", "ay_share", "adot", "implied_tt", "team_spread", "opp_pass_expl"]


def ladder_set():
    a = pd.read_csv(os.path.join(R, "research/book_edge_backtest_2026-12-01/alt_ladders_scored.csv"))
    a = a.rename(columns={"gsis_id": "player_id"})
    a["actual_ok"] = True
    rows = []
    for (g, p, mk), d in a.groupby(["game_id", "player_id", "mk"]):
        d = d.sort_values("rung")
        i = (d.be - 0.5).abs().values.argmin()
        L = d.rung.values[i]
        cand = d[d.rung >= L + 20]
        if cand.empty:
            continue
        r = cand.iloc[0]
        over = d.iloc[i]
        rows.append(dict(game_id=g, player_id=p, mk=mk, player=r.player, L=L, R=r.rung, be_L=over.be, win_L=over.win,
                         be_R=r.be, price_R=r.price, win_R=r.win, profit_R=r.profit))
    return pd.DataFrame(rows)


def main():
    sv, rec, feats = engines()
    out = {}
    # ---------- A: ladders wk8-9
    A = add_signals(ladder_set(), sv, rec, feats, "L", "R")
    A["mc_pR_edge"] = A.mc_pR - A.be_R
    A = A[A.mk == "rec_yds"]
    print(f"A) FanDuel ladders wk8-9, receiving: {len(A)} player-games; L median {A.L.median()}, R=L+20ish")
    print(f"   all: over-L hit {A.win_L.mean():.3f} (book {A.be_L.mean():.3f});  rung R hit {A.win_R.mean():.3f} (book {A.be_R.mean():.3f}); flat ROI at R {A.profit_R.mean():+.3f}")
    resA = {}
    for s in SIGNALS:
        d = A.dropna(subset=[s])
        if len(d) < 60:
            continue
        top = d[d[s] >= d[s].quantile(2 / 3)]
        roi = boot_mean(top.profit_R.values, top.game_id.values)
        resA[s] = dict(n=len(top), hit_L=float(top.win_L.mean()), be_L=float(top.be_L.mean()), hit_R=float(top.win_R.mean()),
                       be_R=float(top.be_R.mean()), roi_R=roi)
        print(f"   top third by {s:13s} n={len(top):3d}  over-L {top.win_L.mean():.2f} (book {top.be_L.mean():.2f})  "
              f"rung {top.win_R.mean():.2f} (book {top.be_R.mean():.2f})  ROI at rung {roi[0]:+.2f} [{roi[1]:+.2f},{roi[2]:+.2f}]")
    out["ladders_wk8_9_rec"] = resA
    # ---------- B: main lines wk10-12
    m = pd.read_csv(os.path.join(R, "research/book_edge_backtest_2026-12-01/main_lines_scored.csv"))
    m = m.rename(columns={"line": "L"})
    m["R"] = m.L + 20
    B = add_signals(m, sv, rec, feats, "L", "R")
    B = B[(B.mk == "rec_yds") & (B.L >= 25)].copy()   # real receiving roles (drop tiny RB/TE lines)
    B["rung"] = (B.actual >= B.R).astype(int)
    # what the line alone says: P(y >= L+20) for players at this line, from the same books' ladder shape (set A)
    base = A.be_R.mean() / (1 + 0.0)
    B["mc_pR_edge"] = B.mc_pR - base
    print(f"\nB) Main lines wk10-12, receiving lines >= 25: {len(B)} player-games; over hit {B.over.mean():.3f} (books {B.fair_over.mean():.3f}); "
          f"L+20 hit {B.rung.mean():.3f}")
    resB = {}
    for s in SIGNALS:
        d = B.dropna(subset=[s])
        if len(d) < 60:
            continue
        top, bot = d[d[s] >= d[s].quantile(2 / 3)], d[d[s] <= d[s].quantile(1 / 3)]
        o, r_ = boot_mean(top.over.values, top.game_id.values), boot_mean(top.rung.values, top.game_id.values)
        resB[s] = dict(n=len(top), over_top=o, rung_top=r_, over_bottom=float(bot.over.mean()), rung_bottom=float(bot.rung.mean()))
        print(f"   {s:13s} top third n={len(top):3d}: over {o[0]:.2f} [{o[1]:.2f},{o[2]:.2f}]  L+20 {r_[0]:.2f} [{r_[1]:.2f},{r_[2]:.2f}]   "
              f"bottom third: over {bot.over.mean():.2f}  L+20 {bot.rung.mean():.2f}")
    out["main_lines_wk10_12_rec"] = resB
    # by position for the best usage signal
    for pos in ["WR", "TE", "RB"]:
        d = B[B.pos == pos]
        if len(d):
            print(f"   {pos}: n={len(d)} over {d.over.mean():.2f} L+20 {d.rung.mean():.2f}")
    json.dump(out, open(os.path.join(HERE, "over_to_ceiling.json"), "w"), indent=1)
    A.to_csv(os.path.join(HERE, "over_to_ceiling_ladders.csv"), index=False)
    B.drop(columns=["mc_q"]).to_csv(os.path.join(HERE, "over_to_ceiling_mainlines.csv"), index=False)


if __name__ == "__main__":
    main()
