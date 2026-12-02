"""Equations W and X: build per-row distributions for every candidate and score them at line-relative thresholds.

Blocks (chronological, every input point-in-time):
  fit      2025 weeks 10-18   settings chosen here only (this block was the dev block of earlier PRs too)
  explore  2026 weeks 4-12    EXPLORATORY: already examined by PRs #179-#189, so it is not evidence for new hypotheses
  indep    2024 weeks 10-18   RESERVED INDEPENDENT block: scored once, after CANDIDATES_FROZEN.json is committed
Prospective block: 2026 weeks 13-16 (see PREREGISTRATION_WX.md).

Baselines: sim_v7 mc (production engine draws), sim_v7 gr (drive resampling), and spatial sp (whole-play resampling)
where its walk-forward rows exist (2025/2026; sp stored only P10/P50/P90 + fixed thresholds, so it is scored only at
those). Lines: the stored proxy line (player's point-in-time median + 0.5, from the walk-forward rows) because no book
line is stored for most of these games; real book lines are scored separately on the subset that has them.

Usage:
  PYTHONPATH=. python research/eq_vwx_2026-12-02/run_wx.py fit                 # choose settings on 2025 -> fit_choices.json
  PYTHONPATH=. python research/eq_vwx_2026-12-02/run_wx.py build --block explore|indep|fit
  PYTHONPATH=. python research/eq_vwx_2026-12-02/run_wx.py score --block explore|indep|fit
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from engines.equations import common as CM, eq_w as W, eq_x as X  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(CM.REPO, "runs", "eq_vwx")
BT = {"fit": "runs/simv7_wf/bt25.parquet", "explore": "runs/simv7_wf/bt26_fresh.parquet", "indep": "research/eq_vwx_2026-12-02/inputs/bt24.parquet"}
SEASON = {"fit": 2025, "explore": 2026, "indep": 2024}
SP = "runs/spatial_wf/rows_hinge.parquet"
N = 2000
MIN_LINE = 10.5
KS_Y = (0, 10, 20, 30)
KS_R = (0, 1, 2)
KS_C = (0, 3)


def rng_for(*parts):
    return np.random.default_rng(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def load_rows(block: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    b = pd.read_parquet(os.path.join(CM.REPO, BT[block]))
    pos = CM.positions()
    b["pos"] = b.player_id.map(pos)
    piv = {}
    for mk in ("rec_yds", "targets", "receptions", "rush_yds", "rush_att"):
        x = b[b.market == mk].set_index(["game_id", "player_id"])
        piv[mk] = x
    g = CM.load_games().set_index("game_id")
    def env(df):
        df = df.copy()
        gg = g.reindex(df.game_id)
        home = (df.team.values == gg.home_team.values)
        df["opp"] = np.where(home, gg.away_team.values, gg.home_team.values)
        df["spread"] = np.where(home, gg.spread_line.values, -gg.spread_line.values)
        df["total"] = gg.total_line.values
        return df
    r = piv["rec_yds"].reset_index()
    r = r[r.pos.isin(["WR", "TE", "RB", "FB"]) & (r.proxy_line >= MIN_LINE)]
    for mk, col in (("targets", "t"), ("receptions", "r")):
        s = piv[mk][["actual", "proxy_line", "mc_q", "gr_q"]].add_prefix(col + "_")
        r = r.join(s, on=["game_id", "player_id"])
    r = env(r.dropna(subset=["t_mc_q"]))
    u = piv["rush_yds"].reset_index()
    u = u[u.pos.isin(["RB", "FB"]) & (u.proxy_line >= MIN_LINE)]
    s = piv["rush_att"][["actual", "proxy_line", "mc_q", "gr_q"]].add_prefix("c_")
    u = env(u.join(s, on=["game_id", "player_id"]).dropna(subset=["c_mc_q"]))
    return r.reset_index(drop=True), u.reset_index(drop=True)


def margin_sigma(season_fit=2025) -> float:
    g = CM.load_games()
    g = g[(g.season < season_fit) & g.result.notna() & g.spread_line.notna() & (g.game_type == "REG")]
    return float(np.std(g.result - g.spread_line))


def plays_b_total(pbp, season_fit=2025) -> float:
    RP = X.run_plays(pbp[pbp.season == season_fit])
    tg = RP.groupby(["game_id", "posteam"]).size().rename("plays").reset_index()
    g = CM.load_games().set_index("game_id")
    tg["total"] = g.total_line.reindex(tg.game_id).values
    tg["tm"] = tg.groupby("posteam").plays.transform("mean")
    y = np.log(tg.plays / tg.tm)
    x = (tg.total - 44) / 10
    return float(np.polyfit(x, y, 1)[0])


def volume_fit(tg_all, season_fit=2025) -> dict:
    """Team-target volume law, fitted on season_fit games with point-in-time team rates."""
    rows = []
    g = CM.load_games().set_index("game_id")
    for wk in range(4, 19):
        ws_rate = tg_all[((tg_all.season == season_fit) & (tg_all.week < wk)) | (tg_all.season == season_fit - 1)]
        tt = ws_rate.groupby(["season", "week", "game_id", "posteam"]).size().rename("t").reset_index().sort_values(["season", "week"])
        l8 = tt.groupby("posteam").tail(8).groupby("posteam").t.agg(["mean", "size"])
        lg = tt.t.mean()
        rate = ((l8["mean"] * l8["size"] + lg * 3) / (l8["size"] + 3))
        cur = tg_all[(tg_all.season == season_fit) & (tg_all.week == wk)].groupby(["game_id", "posteam"]).size().rename("t").reset_index()
        gg = g.reindex(cur.game_id)
        home = cur.posteam.values == gg.home_team.values
        cur["spread"] = np.where(home, gg.spread_line.values, -gg.spread_line.values)
        cur["total"] = gg.total_line.values
        cur["rate"] = cur.posteam.map(rate).fillna(lg).values
        rows.append(cur)
    return W.fit_volume(pd.concat(rows).dropna())


def fit_pi(tg_all, season_fit=2025) -> list:
    """Per-catch logistic for P(20+ | catch) on season_fit weeks 4-18 catches, features point-in-time."""
    Xs, ys = [], []
    for wk in range(4, 19):
        ws = W.WeekState(tg_all, season_fit, wk)
        C = tg_all[(tg_all.season == season_fit) & (tg_all.week == wk) & (tg_all.rec == 1)]
        cache = {}
        for pid, y in zip(C.receiver_player_id, C.yds):
            if pid not in cache:
                cache[pid] = W.pi_features(ws.player(pid))
            Xs.append(cache[pid])
            ys.append(float(y >= W.EXPL))
    b = W.fit_pi_logistic(np.array(Xs), np.array(ys))
    return [float(v) for v in b]


# ------------------------------------------------------------------------------------------------ build
def build(block: str, cfg: dict, only=None, out_tag=None):
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    rec, rush = load_rows(block)
    season = SEASON[block]
    vol, pi_b = cfg["W"]["volume"], np.array(cfg["W"]["pi_coef"])
    Q = {"rec": [], "rush": []}
    t0 = time.time()
    for wk in sorted(set(rec.week) | set(rush.week)):
        wsw = W.WeekState(tg_all, season, wk)
        wsx = {h: X.WeekState(pbp, season, wk, None if h == "pooled" else cfg["X"]["hier_ridge"])
               for h in ("pooled", "hier")}
        for r in rec[rec.week == wk].itertuples():
            rng = rng_for(block, r.game_id, r.player_id, "W")
            d = wsw.player(r.player_id)
            Tmc = np.round(CM.sample_q(CM.q_from_json(r.t_mc_q), N, rng)).astype(int)
            pi0 = d["expl"]
            piF = float(1 / (1 + np.exp(-W.pi_features(d) @ pi_b)))
            out = {}
            R = W._catches(rng, Tmc, d["cr"])
            out["W_gamma"] = (W.yards_gamma(rng, R, wsw, r.player_id, d), R)
            out["W_wholeplay"] = (W.yards_wholeplay(rng, R, wsw, r.player_id, d), R)
            out["W_mix0"] = (W.yards_mixture(rng, R, wsw, r.player_id, d, pi0), R)
            out["W_mixF"] = (W.yards_mixture(rng, R, wsw, r.player_id, d, piF), R)
            for tag, use_env, lam in (("W_vol", True, cfg["W"]["lam_def"]), ("W_vol_noenv", False, 0.0)):
                Tv = W.draw_targets_vol(rng, N, wsw, r.player_id, r.team, r.opp, r.total, r.spread, vol,
                                        cfg["W"]["kappa"], lam, use_env)
                Rv = W._catches(rng, Tv, d["cr"])
                law = cfg["W"]["vol_law"]
                y = {"gamma": lambda: W.yards_gamma(rng, Rv, wsw, r.player_id, d),
                     "wholeplay": lambda: W.yards_wholeplay(rng, Rv, wsw, r.player_id, d),
                     "mix0": lambda: W.yards_mixture(rng, Rv, wsw, r.player_id, d, pi0),
                     "mixF": lambda: W.yards_mixture(rng, Rv, wsw, r.player_id, d, piF)}[law]()
                out[tag] = (y, Rv, Tv)
            row = dict(game_id=r.game_id, player_id=r.player_id, week=r.week, pos=d["pos"], pi0=pi0, piF=piF)
            for k, v in out.items():
                row[f"{k}|yds"] = np.quantile(v[0], CM.GRID).astype(np.float32)
                row[f"{k}|rec"] = np.quantile(v[1], CM.GRID).astype(np.float32)
                if len(v) > 2:
                    row[f"{k}|tgt"] = np.quantile(v[2], CM.GRID).astype(np.float32)
            Q["rec"].append(row)
        for r in rush[rush.week == wk].itertuples():
            rng = rng_for(block, r.game_id, r.player_id, "X")
            ws = wsx["pooled"]
            Cmc = np.round(CM.sample_q(CM.q_from_json(r.c_mc_q), N, rng)).astype(int)
            out = {"X_tail": (X.rush_yards(rng, Cmc, ws, r.player_id, cfg["X"]["s_game"]), Cmc)}
            out["X_tail_noshift"] = (X.rush_yards(rng, Cmc, ws, r.player_id, 0.0), Cmc)
            for tag, h in (("X_script", "pooled"), ("X_script_hier", "hier")):
                sc = X.simulate_script(rng, N, wsx[h], r.team, r.spread, r.total, cfg["X"]["sigma"], cfg["X"]["plays_b_total"])
                C = X.carries_from_runs(rng, sc["runs"], wsx[h], r.player_id, cfg["X"]["kappa"])
                out[tag] = (X.rush_yards(rng, C, wsx[h], r.player_id, cfg["X"]["s_game"]), C, sc["lead_share"])
            row = dict(game_id=r.game_id, player_id=r.player_id, week=r.week)
            for k, v in out.items():
                row[f"{k}|yds"] = np.quantile(v[0], CM.GRID).astype(np.float32)
                row[f"{k}|car"] = np.quantile(v[1], CM.GRID).astype(np.float32)
                if len(v) > 2:   # carries by simulated lead share (diagnostic of script dependence)
                    ls = v[2]
                    row[f"{k}|car_lead_hi"] = float(v[1][ls >= 0.75].mean()) if (ls >= 0.75).any() else np.nan
                    row[f"{k}|car_lead_lo"] = float(v[1][ls <= 0.25].mean()) if (ls <= 0.25).any() else np.nan
            Q["rush"].append(row)
        print(f"{block} wk{wk}: {time.time() - t0:.0f}s", flush=True)
    os.makedirs(RUNS, exist_ok=True)
    tag = out_tag or block
    for k, rows in Q.items():
        df = pd.DataFrame(rows)
        for c in df.columns:
            if isinstance(df[c].iloc[0], np.ndarray):
                df[c] = df[c].map(lambda a: a.tolist())
        df.to_parquet(os.path.join(RUNS, f"q_{tag}_{k}.parquet"), compression="gzip")
    rec.drop(columns=[c for c in rec.columns if c.endswith("_q") and c not in ("mc_q", "gr_q", "t_mc_q", "r_mc_q", "r_gr_q", "t_gr_q")]).to_parquet(os.path.join(RUNS, f"rows_{tag}_rec.parquet"), compression="gzip")
    rush.to_parquet(os.path.join(RUNS, f"rows_{tag}_rush.parquet"), compression="gzip")


# ------------------------------------------------------------------------------------------------ score
def _probs(qs, lines):
    lines = np.broadcast_to(np.asarray(lines, float), (len(qs),))
    return np.array([CM.p_over_q(q, L) for q, L in zip(qs, lines)])


def score_market(rows, Q, methods, y, line, ks, qkey, base="mc", sp=None):
    res = {}
    gid = rows.game_id.values
    qset = {}
    for m in methods:
        if m in ("mc", "gr"):
            qset[m] = np.stack([CM.q_from_json(s) for s in rows[f"{qkey[m]}"]])
        else:
            qset[m] = np.stack(Q[f"{m}|{qkey['suffix']}"].values)
    crps = {m: np.array([CM.crps_q(q, a) for q, a in zip(qset[m], y)]) for m in methods}
    res["crps"] = {m: round(float(crps[m].mean()), 4) for m in methods}
    res["crps_vs_" + base] = {m: CM.paired_boot(gid, crps[m], crps[base]) for m in methods if m != base}
    res["tail_coverage"] = {m: CM.tail_coverage(qset[m], y) for m in methods}
    res["thresholds"] = {}
    for k in ks:
        t = line + k
        hit = (y > t).astype(float)
        P = {m: _probs(qset[m], t) for m in methods}
        blk = {"base_rate": round(float(hit.mean()), 4), "n": int(len(hit))}
        for m in methods:
            b, l = CM.brier(P[m], hit), CM.logloss(P[m], hit)
            blk[m] = {"said": round(float(P[m].mean()), 4), "brier": round(float(b.mean()), 5), "logloss": round(float(l.mean()), 5),
                      "recal": CM.logit_recal(P[m], hit)}
            if m != base:
                blk[m]["brier_vs_" + base] = CM.paired_boot(gid, b, CM.brier(P[base], hit))
                blk[m]["logloss_vs_" + base] = CM.paired_boot(gid, l, CM.logloss(P[base], hit))
            blk[m]["reliability"] = CM.reliability(P[m], hit)
        res["thresholds"][f"line+{k}"] = blk
    return res, qset


def score(block: str, tag=None):
    tag = tag or block
    rows_r = pd.read_parquet(os.path.join(RUNS, f"rows_{tag}_rec.parquet"))
    rows_u = pd.read_parquet(os.path.join(RUNS, f"rows_{tag}_rush.parquet"))
    Qr = pd.read_parquet(os.path.join(RUNS, f"q_{tag}_rec.parquet"))
    Qu = pd.read_parquet(os.path.join(RUNS, f"q_{tag}_rush.parquet"))
    rows_r = rows_r.merge(Qr, on=["game_id", "player_id", "week"])
    rows_u = rows_u.merge(Qu, on=["game_id", "player_id", "week"])
    Wm = ["mc", "gr", "W_gamma", "W_wholeplay", "W_mix0", "W_mixF", "W_vol", "W_vol_noenv"]
    Xm = ["mc", "gr", "X_tail", "X_tail_noshift", "X_script", "X_script_hier"]
    out = {"block": block, "season": SEASON[block], "n_rec_rows": len(rows_r), "n_rush_rows": len(rows_u),
           "n_rec_games": int(rows_r.game_id.nunique()), "n_rush_games": int(rows_u.game_id.nunique())}
    out["rec_yds"], qrec = score_market(rows_r, rows_r, Wm, rows_r.actual.values, rows_r.proxy_line.values, KS_Y,
                                        {"mc": "mc_q", "gr": "gr_q", "suffix": "yds"})
    out["receptions"], _ = score_market(rows_r, rows_r, Wm, rows_r.r_actual.values, rows_r.r_proxy_line.values, KS_R,
                                        {"mc": "r_mc_q", "gr": "r_gr_q", "suffix": "rec"})
    out["rush_yds"], qrush = score_market(rows_u, rows_u, Xm, rows_u.actual.values, rows_u.proxy_line.values, KS_Y,
                                          {"mc": "mc_q", "gr": "gr_q", "suffix": "yds"})
    out["carries"], _ = score_market(rows_u, rows_u, Xm, rows_u.c_actual.values, rows_u.c_proxy_line.values, KS_C,
                                     {"mc": "c_mc_q", "gr": "c_gr_q", "suffix": "car"})
    # script dependence diagnostic
    for k in ("X_script", "X_script_hier"):
        out.setdefault("script_diag", {})[k] = {"mean_carries_lead_share_ge_0.75": round(float(rows_u[f"{k}|car_lead_hi"].mean()), 3),
                                                "mean_carries_lead_share_le_0.25": round(float(rows_u[f"{k}|car_lead_lo"].mean()), 3)}
    # spatial (whole-play) at its stored fixed thresholds only
    if block in ("fit", "explore"):
        sp = pd.read_parquet(os.path.join(CM.REPO, SP))
        out["spatial_fixed"] = {}
        for mk, rows, qs, cols, ms in (("rec_yds", rows_r, qrec, [29.5, 49.5, 69.5, 89.5], Wm), ("rush_yds", rows_u, qrush, [39.5, 59.5, 79.5], Xm)):
            s = sp[sp.kind == ("recv" if mk == "rec_yds" else "rush")].drop_duplicates(["game_id", "player_id"]).set_index(["game_id", "player_id"])
            key = list(zip(rows.game_id, rows.player_id))
            ok = np.array([k in s.index for k in key])
            blk = {"n_matched": int(ok.sum())}
            for t in cols:
                ps = s.loc[[k for k, o in zip(key, ok) if o], f"{mk}_pover_{t}"].values.astype(float)
                hit = (rows.actual.values[ok] > t).astype(float)
                gid = rows.game_id.values[ok]
                e = {"base_rate": round(float(hit.mean()), 4), "sp": {"brier": round(float(CM.brier(ps, hit).mean()), 5), "logloss": round(float(CM.logloss(ps, hit).mean()), 5)}}
                for m in ms:
                    pm = _probs(qs[m][ok], t)
                    e[m] = {"brier": round(float(CM.brier(pm, hit).mean()), 5), "logloss": round(float(CM.logloss(pm, hit).mean()), 5),
                            "logloss_vs_sp": CM.paired_boot(gid, CM.logloss(pm, hit), CM.logloss(ps, hit))}
                blk[f">{t}"] = e
            out["spatial_fixed"][mk] = blk
    # real stored book lines (2026 only)
    if block == "explore":
        out["book_lines"] = book_lines(rows_r, qrec, rows_u, qrush, Wm, Xm)
    with open(os.path.join(HERE, f"results_{tag}.json"), "w") as f:
        json.dump(out, f, indent=1)
    return out


def book_lines(rows_r, qrec, rows_u, qrush, Wm, Xm):
    res = {}
    ml = pd.read_csv(os.path.join(CM.REPO, "research/book_edge_backtest_2026-12-01/main_lines_scored.csv"))
    for mk, rows, qs, ms in (("rec_yds", rows_r, qrec, Wm), ("rush_yds", rows_u, qrush, Xm)):
        b = ml[ml.mk == mk].drop_duplicates(["game_id", "player_id"]).set_index(["game_id", "player_id"])
        key = list(zip(rows.game_id, rows.player_id))
        ok = np.array([k in b.index for k in key])
        if ok.sum() == 0:
            continue
        L = np.array([b.loc[k, "line"] for k, o in zip(key, ok) if o])
        fair = np.array([b.loc[k, "fair_over"] for k, o in zip(key, ok) if o])
        y = rows.actual.values[ok]
        gid = rows.game_id.values[ok]
        blk = {"n": int(ok.sum()), "n_games": int(len(set(gid))), "note": "2026 wk10-12 stored pregame main lines (research/book_edge_backtest_2026-12-01); exploratory"}
        for k in KS_Y:
            hit = (y > L + k).astype(float)
            e = {"base_rate": round(float(hit.mean()), 4)}
            if k == 0:
                e["book_no_vig"] = {"brier": round(float(CM.brier(fair, hit).mean()), 5), "logloss": round(float(CM.logloss(fair, hit).mean()), 5)}
            for m in ms:
                pm = _probs(qs[m][ok], L + k)
                e[m] = {"said": round(float(pm.mean()), 4), "brier": round(float(CM.brier(pm, hit).mean()), 5),
                        "logloss": round(float(CM.logloss(pm, hit).mean()), 5)}
                if m != "mc":
                    pmc = _probs(qs["mc"][ok], L + k)
                    e[m]["logloss_vs_mc"] = CM.paired_boot(gid, CM.logloss(pm, hit), CM.logloss(pmc, hit))
            blk[f"line+{k}"] = e
        res[mk] = blk
    # FanDuel alt-over ladders wk8-9 (T-90): P(over rung) by method vs the outcome
    al = pd.read_csv(os.path.join(CM.REPO, "research/book_edge_backtest_2026-12-01/alt_ladders_scored.csv"))
    for mk, rows, qs, ms in (("rec_yds", rows_r, qrec, Wm), ("rush_yds", rows_u, qrush, Xm)):
        a = al[al.mk == mk]
        idx = {k: i for i, k in enumerate(zip(rows.game_id, rows.player_id))}
        a = a[[k in idx for k in zip(a.game_id, a.gsis_id)]]
        if a.empty:
            continue
        ii = np.array([idx[k] for k in zip(a.game_id, a.gsis_id)])
        hit = a.win.values.astype(float)
        blk = {"n_rungs": int(len(a)), "n_player_games": int(len(set(zip(a.game_id, a.gsis_id)))),
               "book_breakeven_with_vig": {"brier": round(float(CM.brier(a.be.values, hit).mean()), 5)}}
        for m in ms:
            pm = np.array([CM.p_over_q(qs[m][i], t) for i, t in zip(ii, a.rung.values)])
            blk[m] = {"brier": round(float(CM.brier(pm, hit).mean()), 5), "logloss": round(float(CM.logloss(pm, hit).mean()), 5)}
            if m != "mc":
                pmc = np.array([CM.p_over_q(qs["mc"][i], t) for i, t in zip(ii, a.rung.values)])
                blk[m]["logloss_vs_mc"] = CM.paired_boot(a.game_id.values, CM.logloss(pm, hit), CM.logloss(pmc, hit))
        res[f"alt_ladder_{mk}"] = blk
    return res


# ------------------------------------------------------------------------------------------------ fit (2025 only)
def fit_stage():
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    cfg = {"W": {}, "X": {}}
    cfg["W"]["volume"] = volume_fit(tg_all)
    cfg["W"]["pi_coef"] = fit_pi(tg_all)
    cfg["X"]["sigma"] = margin_sigma()
    cfg["X"]["plays_b_total"] = plays_b_total(pbp)
    # grids, chosen by mean CRPS on the fit block (2025 wk10-18), rows thinned to every other week for speed
    grids = {"kappa_w": [30, 60, 120, 240], "lam_def": [0.0, 0.5, 1.0], "s_game": [0.0, 0.5, 1.0, 1.5, 2.0],
             "kappa_x": [4, 7, 10, 15], "hier_ridge": [25.0, 100.0, 400.0, 1600.0, 6400.0]}
    rec, rush = load_rows("fit")
    rec, rush = rec[rec.week % 2 == 0], rush[rush.week % 2 == 0]
    log = {}
    wss, wsx = {}, {}
    for wk in sorted(set(rec.week) | set(rush.week)):
        wss[wk] = W.WeekState(tg_all, 2025, wk)
    # W per-catch law with engine volume, then W volume settings
    law_crps = {k: [] for k in ("gamma", "wholeplay", "mix0", "mixF")}
    vol_crps = {(k, l): [] for k in grids["kappa_w"] for l in grids["lam_def"]}
    pi_b = np.array(cfg["W"]["pi_coef"])
    for r in rec.itertuples():
        rng = rng_for("fit", r.game_id, r.player_id, "W")
        ws = wss[r.week]
        d = ws.player(r.player_id)
        Tmc = np.round(CM.sample_q(CM.q_from_json(r.t_mc_q), N, rng)).astype(int)
        R = W._catches(rng, Tmc, d["cr"])
        piF = float(1 / (1 + np.exp(-W.pi_features(d) @ pi_b)))
        ys = {"gamma": W.yards_gamma(rng, R, ws, r.player_id, d), "wholeplay": W.yards_wholeplay(rng, R, ws, r.player_id, d),
              "mix0": W.yards_mixture(rng, R, ws, r.player_id, d, d["expl"]), "mixF": W.yards_mixture(rng, R, ws, r.player_id, d, piF)}
        for k, v in ys.items():
            law_crps[k].append(CM.crps_q(np.quantile(v, CM.GRID), r.actual))
        for (kp, lam) in vol_crps:
            Tv = W.draw_targets_vol(rng, N, ws, r.player_id, r.team, r.opp, r.total, r.spread, cfg["W"]["volume"], kp, lam)
            vol_crps[(kp, lam)].append(CM.crps_q(np.quantile(Tv, CM.GRID), r.t_actual))
    log["W_law_crps"] = {k: round(float(np.mean(v)), 4) for k, v in law_crps.items()}
    log["W_vol_targets_crps"] = {f"kappa={k},lam={l}": round(float(np.mean(v)), 4) for (k, l), v in vol_crps.items()}
    cfg["W"]["vol_law"] = min(law_crps, key=lambda k: np.mean(law_crps[k]))
    best = min(vol_crps, key=lambda k: np.mean(vol_crps[k]))
    cfg["W"]["kappa"], cfg["W"]["lam_def"] = float(best[0]), float(best[1])
    # X: s_game with engine carries; then kappa and ridge for the script model
    for wk in sorted(set(rush.week)):
        wsx[(wk, None)] = X.WeekState(pbp, 2025, wk, None)
        for hr in grids["hier_ridge"]:
            wsx[(wk, hr)] = X.WeekState(pbp, 2025, wk, hr)
    s_crps = {s: [] for s in grids["s_game"]}
    k_crps = {k: [] for k in grids["kappa_x"]}
    h_crps = {h: [] for h in grids["hier_ridge"]}
    for r in rush.itertuples():
        rng = rng_for("fit", r.game_id, r.player_id, "X")
        ws = wsx[(r.week, None)]
        Cmc = np.round(CM.sample_q(CM.q_from_json(r.c_mc_q), N, rng)).astype(int)
        for s in s_crps:
            s_crps[s].append(CM.crps_q(np.quantile(X.rush_yards(rng, Cmc, ws, r.player_id, s), CM.GRID), r.actual))
        sc = X.simulate_script(rng, N, ws, r.team, r.spread, r.total, cfg["X"]["sigma"], cfg["X"]["plays_b_total"])
        for k in k_crps:
            C = X.carries_from_runs(rng, sc["runs"], ws, r.player_id, k)
            k_crps[k].append(CM.crps_q(np.quantile(C, CM.GRID), r.c_actual))
    cfg["X"]["s_game"] = float(min(s_crps, key=lambda s: np.mean(s_crps[s])))
    cfg["X"]["kappa"] = float(min(k_crps, key=lambda k: np.mean(k_crps[k])))
    for r in rush.itertuples():
        rng = rng_for("fit", r.game_id, r.player_id, "Xh")
        for h in h_crps:
            ws = wsx[(r.week, h)]
            sc = X.simulate_script(rng, N, ws, r.team, r.spread, r.total, cfg["X"]["sigma"], cfg["X"]["plays_b_total"])
            C = X.carries_from_runs(rng, sc["runs"], ws, r.player_id, cfg["X"]["kappa"])
            h_crps[h].append(CM.crps_q(np.quantile(C, CM.GRID), r.c_actual))
    cfg["X"]["hier_ridge"] = float(min(h_crps, key=lambda h: np.mean(h_crps[h])))
    log["X_s_game_rushyds_crps"] = {str(k): round(float(np.mean(v)), 4) for k, v in s_crps.items()}
    log["X_kappa_carries_crps"] = {str(k): round(float(np.mean(v)), 4) for k, v in k_crps.items()}
    log["X_hier_ridge_carries_crps"] = {str(k): round(float(np.mean(v)), 4) for k, v in h_crps.items()}
    ex = wsx[(sorted(set(rush.week))[-1], None)].run
    log["X_run_model_example_2025wk%d" % sorted(set(rush.week))[-1]] = {k: round(ex[k], 4) for k in ("b0", "b1", "b2", "b3")}
    cfg["grids"] = grids
    cfg["fit_log"] = log
    cfg["fit_rows"] = {"rec": int(len(rec)), "rush": int(len(rush)), "weeks": sorted(int(w) for w in set(rec.week))}
    with open(os.path.join(HERE, "fit_choices.json"), "w") as f:
        json.dump(cfg, f, indent=1)
    print(json.dumps(cfg, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["fit", "build", "score"])
    ap.add_argument("--block", default="explore")
    ap.add_argument("--config", default=os.path.join(HERE, "fit_choices.json"))
    a = ap.parse_args()
    if a.stage == "fit":
        fit_stage()
    elif a.stage == "build":
        build(a.block, json.load(open(a.config)))
    else:
        print(json.dumps(score(a.block), indent=1)[:4000])
