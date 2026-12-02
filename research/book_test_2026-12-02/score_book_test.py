"""Real pregame book lines test, 2026 (Rico t565u). EXPLORATORY: 2026 weeks 4-12 were already viewed by earlier PRs.

Inputs (all stored; no Odds API):
  main lines wk10-12: main_lines_pregame_3mk.csv (rebuild_main_lines_3mk.py: last commit before kickoff, rows retrieved
                      before kickoff, median-across-books fair line, best Over/Under price at that line)
  FanDuel alt-over ladders wk8-9 (T-90): research/book_edge_backtest_2026-12-01/alt_ladders_scored.csv
Models (point-in-time, no refit): sim_v7 mc (runs/simv7_wf/bt26_fresh.parquet, cutoff = first game date of the week),
  W_vol and X_script (round-1 frozen code/config, rebuilt with run_wx.py build --block explore; inputs = weeks < week),
  spatial sp as stored in book_edge_backtest main_lines_scored.csv (P(over main line) only).
  PYTHONPATH=. python3 research/book_test_2026-12-02/score_book_test.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research", "eq_vwx_r2_2026-12-02"))
from engines.equations import common as CM  # noqa: E402
from dashboard.bestbet import _norm  # noqa: E402
import run_tiers as RT  # noqa: E402
from engines.equations import eq_w as W  # noqa: E402

MK = {"receiving_yards": "rec_yds", "rushing_yards": "rush_yds", "receptions": "receptions"}
LABEL = "EXPLORATORY (2026 weeks 4-12 already viewed by earlier PRs); small sample (<= 30 games)"


def dec(a):
    return 1 + (a / 100 if a > 0 else 100 / -a)


def boot(gid, x):
    return CM.paired_boot(gid, x, np.zeros(len(x)))


def load():
    L = pd.read_csv(os.path.join(HERE, "main_lines_pregame_3mk.csv"))
    L["mk"] = L.market.map(MK)
    old = pd.read_csv(os.path.join(ROOT, "research/book_edge_backtest_2026-12-01/main_lines_scored.csv"))
    pid = dict(zip(zip(old.game_id, old.player_norm), old.player_id))
    b = pd.read_parquet(os.path.join(ROOT, "runs/simv7_wf/bt26_fresh.parquet"))
    pl = pd.read_parquet(os.path.join(ROOT, "fixtures/players.parquet"), columns=["gsis_id", "display_name", "position"])
    nm = dict(zip(pl.gsis_id, pl.display_name.map(lambda s: _norm(s or ""))))
    ingame = b.groupby("game_id").player_id.apply(set).to_dict()
    def find(g, n):
        if (g, n) in pid:
            return pid[(g, n)]
        c = [p for p in ingame.get(g, ()) if nm.get(p) == n]
        return c[0] if len(c) == 1 else None
    L["player_id"] = [find(g, n) for g, n in zip(L.game_id, L.player_norm)]
    bb = b.set_index(["game_id", "player_id", "market"])
    L["actual"] = [bb.actual.get((g, p, m), np.nan) if p else np.nan for g, p, m in zip(L.game_id, L.player_id, L.mk)]
    L["mc_q"] = [bb.mc_q.get((g, p, m)) if p else None for g, p, m in zip(L.game_id, L.player_id, L.mk)]
    L["proxy_line"] = [bb.proxy_line.get((g, p, m), np.nan) if p else np.nan for g, p, m in zip(L.game_id, L.player_id, L.mk)]
    sp = dict(zip(zip(old.game_id, old.player_norm, old.mk), old.p_sp))
    L["p_sp"] = [sp.get((g, n, m), np.nan) for g, n, m in zip(L.game_id, L.player_norm, L.mk)]
    qr = pd.read_parquet(os.path.join(ROOT, "runs/eq_vwx/q_explore_rec.parquet"))
    qu = pd.read_parquet(os.path.join(ROOT, "runs/eq_vwx/q_explore_rush.parquet"))
    wq = {(g, p): (y, r) for g, p, y, r in zip(qr.game_id, qr.player_id, qr["W_vol|yds"], qr["W_vol|rec"])}
    xq = {(g, p): y for g, p, y in zip(qu.game_id, qu.player_id, qu["X_script|yds"])}
    L["eq_q"] = [(wq.get((g, p), (None, None))[0] if m == "rec_yds" else wq.get((g, p), (None, None))[1] if m == "receptions" else xq.get((g, p)))
                 for g, p, m in zip(L.game_id, L.player_id, L.mk)]
    L["pos"] = L.player_id.map(dict(zip(pl.gsis_id, pl.position)))
    return L


def tiers(L):
    pbp = CM.load_pbp()
    tg = W.targets_frame(pbp)
    rb = RT.rb_tiers(pbp, 2026, range(8, 13))
    rc = RT.rec_tiers(tg, 2026, range(8, 13))
    return [(rb if m == "rush_yds" else rc)[w][0].get(p, "C") if p else None for m, w, p in zip(L.mk, L.week, L.player_id)]


def score_line(D, models):
    gid, y = D.game_id.values, (D.actual > D.line).astype(float).values
    P = {"book_novig": D.fair_over.values.astype(float)}
    for m in models:
        P[m] = D[f"p_{m}"].values.astype(float)
    out = {"n_props": int(len(D)), "n_games": int(len(set(gid))), "over_hit_rate": round(float(y.mean()), 4),
           "LOW_N": bool(len(D) < 60 or len(set(gid)) < 30)}
    for m, p in P.items():
        ok = ~np.isnan(p)
        e = {"n": int(ok.sum()), "mean_p_over": round(float(p[ok].mean()), 4), "brier": round(float(CM.brier(p[ok], y[ok]).mean()), 5),
             "logloss": round(float(CM.logloss(p[ok], y[ok]).mean()), 5)}
        if m != "book_novig":
            pb = P["book_novig"][ok]
            e["brier_minus_book"] = CM.paired_boot(gid[ok], CM.brier(p[ok], y[ok]), CM.brier(pb, y[ok]))
            e["logloss_minus_book"] = CM.paired_boot(gid[ok], CM.logloss(p[ok], y[ok]), CM.logloss(pb, y[ok]))
            e["hit_minus_pred"] = boot(gid[ok], y[ok] - p[ok])
        out[m] = e
    return out


def buckets(D, models, bins=(0, .3, .4, .5, .6, .7, 1.0001)):
    y = (D.actual > D.line).astype(float).values
    res = {}
    for m in ["book_novig"] + models:
        p = (D.fair_over if m == "book_novig" else D[f"p_{m}"]).values.astype(float)
        ok = ~np.isnan(p)
        rows = []
        for lo, hi in zip(bins[:-1], bins[1:]):
            k = ok & (p >= lo) & (p < hi)
            if k.sum():
                rows.append({"bin": f"{lo:.1f}-{min(hi, 1):.1f}", "n": int(k.sum()), "predicted": round(float(p[k].mean()), 3), "actual": round(float(y[k].mean()), 3)})
        res[m] = rows
    return res


def ladder_k(D, models):
    """P(> line + k) calibration for yards markets (no book price at these points: model vs outcome only)."""
    res = {}
    for k in (10, 20, 30):
        y = (D.actual > D.line + k).astype(float).values
        gid = D.game_id.values
        e = {"n": int(len(D)), "actual_hit": round(float(y.mean()), 4)}
        for m in models:
            p = np.array([CM.p_over_q(CM.q_from_json(q) if isinstance(q, str) else np.asarray(q, float), L + k) for q, L in zip(D[f"q_{m}"], D.line)])
            e[m] = {"predicted": round(float(p.mean()), 4), "hit_minus_pred": boot(gid, y - p), "logloss": round(float(CM.logloss(p, y).mean()), 5),
                    "slope": CM.logit_recal(p, y)["slope"]}
        if "eq" in models:
            pm = np.array([CM.p_over_q(CM.q_from_json(q), L + k) for q, L in zip(D["q_mc"], D.line)])
            pe = np.array([CM.p_over_q(np.asarray(q, float), L + k) for q, L in zip(D["q_eq"], D.line)])
            e["eq_minus_mc_logloss"] = CM.paired_boot(gid, CM.logloss(pe, y), CM.logloss(pm, y))
        res[f"line+{k}"] = e
    return res


def roi(D, models, prices="best"):
    y = D.actual.values
    res = {}
    for m in models:
        p = D[f"p_{m}"].values.astype(float)
        for t in (0.03, 0.05):
            edge = p - D.fair_over.values
            side = np.where(edge >= t, 1, np.where(edge <= -t, -1, 0))
            prof, g, sides = [], [], []
            for s, yo, L, bo, bu, gi in zip(side, y, D.line.values, D.best_over.values, D.best_under.values, D.game_id.values):
                if s == 0 or np.isnan(yo):
                    continue
                pr = (bo if s == 1 else bu) if prices == "best" else -110.0
                win = (yo > L) if s == 1 else (yo < L)
                prof.append(0.0 if yo == L else (dec(pr) - 1 if win else -1.0)); g.append(gi); sides.append(s)
            prof, sides = np.array(prof), np.array(sides)
            e = {"bets": int(len(prof)), "overs": int((sides == 1).sum()), "unders": int((sides == -1).sum()),
                 "games": int(len(set(g))), "wins": int((prof > 0).sum())}
            if len(prof):
                e["roi"] = boot(np.array(g), prof)
                for s_, nm in ((1, "over_roi"), (-1, "under_roi")):
                    k = sides == s_
                    if k.sum():
                        e[nm] = boot(np.array(g)[k], prof[k])
            res[f"{m}|edge>={int(t * 100)}%"] = e
    return res


def alt_ladders():
    a = pd.read_csv(os.path.join(ROOT, "research/book_edge_backtest_2026-12-01/alt_ladders_scored.csv"))
    b = pd.read_parquet(os.path.join(ROOT, "runs/simv7_wf/bt26_fresh.parquet")).set_index(["game_id", "player_id", "market"])
    qr = pd.read_parquet(os.path.join(ROOT, "runs/eq_vwx/q_explore_rec.parquet"))
    qu = pd.read_parquet(os.path.join(ROOT, "runs/eq_vwx/q_explore_rush.parquet"))
    wq = {(g, p): y for g, p, y in zip(qr.game_id, qr.player_id, qr["W_vol|yds"])}
    xq = {(g, p): y for g, p, y in zip(qu.game_id, qu.player_id, qu["X_script|yds"])}
    out = {"source": "FanDuel alt-over ladders, 2026 wk8-9, T-90 min (data/odds_history/alt_ladders_wk8_9); one-sided prices, so the book number is the VIG-INCLUSIVE break-even (no no-vig possible)"}
    for mk, eq, nm in (("rec_yds", wq, "W_vol"), ("rush_yds", xq, "X_script")):
        x = a[a.mk == mk].copy()
        x["q_mc"] = [b.mc_q.get((g, p, mk)) for g, p in zip(x.game_id, x.gsis_id)]
        x["q_eq"] = [eq.get((g, p)) for g, p in zip(x.game_id, x.gsis_id)]
        x = x[x.q_mc.notna() & x.q_eq.notna()]
        y, gid = x.win.values.astype(float), x.game_id.values
        pm = np.array([CM.p_over_q(CM.q_from_json(q), r) for q, r in zip(x.q_mc, x.rung)])
        pe = np.array([CM.p_over_q(np.asarray(q, float), r) for q, r in zip(x.q_eq, x.rung)])
        be = x.be.values
        e = {"rungs": int(len(x)), "player_games": int(len(set(zip(x.game_id, x.gsis_id)))), "games": int(len(set(gid))), "actual_hit": round(float(y.mean()), 4)}
        for m, p in (("book_breakeven_vig", be), ("mc", pm), (nm, pe)):
            e[m] = {"predicted": round(float(p.mean()), 4), "brier": round(float(CM.brier(p, y).mean()), 5), "logloss": round(float(CM.logloss(p, y).mean()), 5)}
            if m != "book_breakeven_vig":
                e[m]["brier_minus_book"] = CM.paired_boot(gid, CM.brier(p, y), CM.brier(be, y))
        for m, p in (("mc", pm), (nm, pe)):
            for t in (0.03, 0.05):
                k = (p - be) >= t
                prof = np.where(y[k] == 1, x.price.values[k].astype(float) / 100 * 0 + np.array([dec(v) - 1 for v in x.price.values[k]]), -1.0) if k.sum() else np.array([])
                e[f"{m}|edge>={int(t * 100)}%_over_vs_breakeven"] = {"bets": int(k.sum()), "games": int(len(set(gid[k]))), "wins": int(y[k].sum()) if k.sum() else 0,
                                                                     **({"roi": boot(gid[k], prof)} if k.sum() else {})}
        out[mk] = e
    return out


def main():
    L = load()
    inv = {"label": LABEL, "games_with_stored_pregame_lines": int(L.game_id.nunique()),
           "games_by_week": L.groupby("week").game_id.nunique().to_dict(), "props_by_market": L.market.value_counts().to_dict(),
           "snapshot_before_kickoff_all": bool((pd.to_datetime(L.snapshot_commit_utc, utc=True) < pd.to_datetime(L.kickoff_utc, utc=True)).all()),
           "snapshot_lead_minutes_min": round(float(((pd.to_datetime(L.kickoff_utc, utc=True) - pd.to_datetime(L.snapshot_commit_utc, utc=True)).dt.total_seconds() / 60).min()), 1),
           "snapshot_lead_hours_max": round(float(((pd.to_datetime(L.kickoff_utc, utc=True) - pd.to_datetime(L.snapshot_commit_utc, utc=True)).dt.total_seconds() / 3600).max()), 1),
           "books_per_line_median": float(L.n_books.median()),
           "sources": "pregame/direct_lines + pregame/grok_lines, last git commit before kickoff (origin/main history), rows with retrieved_utc < kickoff",
           "model_inputs": "sim_v7 mc cutoff = first game date of the week (game_date < cutoff); W_vol/X_script states use weeks < week; no refit"}
    L["matched"] = L.player_id.notna() & L.actual.notna() & L.mc_q.notna() & L.eq_q.notna()
    inv["props_matched_to_model_rows_by_market"] = L[L.matched].market.value_counts().to_dict()
    inv["unmatched_by_reason"] = {"no_player_id": int(L.player_id.isna().sum()),
                                  "no_engine_row_(e.g._below_10.5_proxy_or_non-RB_rush)": int((L.player_id.notna() & (L.mc_q.isna() | L.eq_q.isna())).sum())}
    D = L[L.matched].copy()
    pushes = (D.actual == D.line)
    inv["pushes_removed"] = int(pushes.sum())
    D = D[~pushes].copy()
    D["tier"] = tiers(D)
    D["q_mc"] = D.mc_q
    D["q_eq"] = D.eq_q
    D["p_mc"] = [CM.p_over_q(CM.q_from_json(q), L_) for q, L_ in zip(D.mc_q, D.line)]
    D["p_eq"] = [CM.p_over_q(np.asarray(q, float), L_) for q, L_ in zip(D.eq_q, D.line)]
    res = {"inventory": inv, "eq_model_by_market": {"rec_yds": "W_vol", "receptions": "W_vol", "rush_yds": "X_script"},
           "blend": "The frozen QDRE-N+DOOE blend (e47b91a8) starts at 2026 Week 13 (prospective); NOT APPLICABLE to weeks 10-12. sp = stored spatial P(over) shown instead.",
           "markets": {}}
    for mk in ("rec_yds", "receptions", "rush_yds"):
        X = D[D.mk == mk]
        models = ["mc", "eq"] + (["sp"] if mk != "receptions" else [])
        blk = {"at_line": score_line(X, models), "calibration_buckets": buckets(X, models),
               "roi_best_price": roi(X, ["mc", "eq"]), "roi_at_-110_assumption": roi(X, ["mc", "eq"], prices="-110")}
        if mk != "receptions":
            blk["line+k_calibration"] = ladder_k(X, ["mc", "eq"])
            blk["by_tier"] = {t: {"at_line": score_line(X[X.tier == t], ["mc", "eq"]), **({"line+20": ladder_k(X[X.tier == t], ["mc", "eq"])["line+20"]} if len(X[X.tier == t]) >= 5 else {})}
                              for t in ("A", "B", "C") if (X.tier == t).sum()}
        blk["by_position"] = {pp: {"at_line": score_line(X[X.pos == pp], ["mc", "eq"]), **({"line+20": ladder_k(X[X.pos == pp], ["mc", "eq"])["line+20"]} if mk != "receptions" and (X.pos == pp).sum() >= 5 else {})}
                              for pp in sorted(X.pos.dropna().unique()) if (X.pos == pp).sum() >= 5}
        res["markets"][mk] = blk
    res["alt_ladders_wk8_9"] = alt_ladders()
    json.dump(res, open(os.path.join(HERE, "results_book_test.json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    D[["game_id", "week", "player_norm", "player_id", "pos", "tier", "market", "line", "fair_over", "best_over", "best_under", "actual", "p_mc", "p_eq", "p_sp"]].to_csv(
        os.path.join(HERE, "scored_props.csv"), index=False)
    print(json.dumps(inv, indent=1))


if __name__ == "__main__":
    main()
