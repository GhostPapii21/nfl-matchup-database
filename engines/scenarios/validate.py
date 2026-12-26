"""Historical replay of the trial store: calibration, scenario forecasts, joint outcomes, method disagreement,
narrow-assumption flags, market-anchoring ablation, conservation and receipt verification.

Blocks (same split as the DOOE walk-forward): development 2025 weeks 10-18, evaluation 2026 weeks 4-12. Nothing
is tuned on the evaluation block: every threshold in engines.scenarios.scenarios is a fixed constant.

Market benchmark: nflverse spread_line / total_line. These are near-closing numbers, i.e. the best public estimate
at kickoff, so they are a *benchmark* for "do we beat the market's own score" and the input to the market tilt.
They are not a bet-time price (that is data/odds_history, timestamped; see market_integrity()).

    python -m engines.scenarios.validate --dir runs/scenarios_wf --out research/ghost6_v51/validation.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from collections import defaultdict

import numpy as np
import pandas as pd

from . import conservation as C
from . import scenarios as S
from .market import line_as_of
from .trials import verify_receipts

BLOCKS = {"development_2025_w10_18": lambda s, w: s == 2025, "evaluation_2026_w4_12": lambda s, w: s == 2026}
METHODS = ("dooe", "dooe_tilt", "dooe_tilt_ts", "sp", "bp")
INACTIVES_LEAD_MIN = 90      # timestamped line = newest quote at least 90 min before kickoff (inactives time)


def crps(x, y, w=None):
    """CRPS of a (weighted) empirical distribution: E|X - y| - 0.5 E|X - X'|."""
    x = np.asarray(x, float)
    w = np.full(len(x), 1.0 / len(x)) if w is None else np.asarray(w, float) / np.sum(w)
    o = np.argsort(x)
    xs, ws = x[o], w[o]
    below = np.cumsum(ws) - ws
    return float(ws @ np.abs(xs - y) - ws @ (xs * (2 * below + ws - 1)))


def pit(x, y, u, w=None):
    x = np.asarray(x, float)
    w = np.ones(len(x)) / len(x) if w is None else np.asarray(w, float) / np.sum(w)
    lo, hi = w[x < y].sum(), w[x <= y].sum()
    return float(lo + u * (hi - lo))


def _ll(p, k):
    return -np.log(np.clip(p[k], 1e-4, 1))


def _brier(p, k):
    e = np.zeros(len(p))
    e[k] = 1
    return float(((p - e) ** 2).sum())


def load_games(d):
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        if os.path.basename(f).startswith("manifest"):
            continue
        meta = json.load(open(f))
        z = dict(np.load(f.replace(".json", ".npz")))
        yield meta, z


class Climatology:
    """Pre-cutoff historical frequencies of each environment (the no-information benchmark)."""

    def __init__(self):
        from engines.dooe import data as D
        p = D.raw()
        g = p.groupby("game_id").agg(date=("game_date", "first"), h=("total_home_score", "max"),
                                     a=("total_away_score", "max"), sl=("spread_line", "first"),
                                     tl=("total_line", "first"))
        self.g = g.dropna(subset=["h", "a"])

    def probs(self, cutoff):
        h = self.g[self.g.date < cutoff]
        m, t = h.h - h.a, h.h + h.a
        sc, so = S.weights_of(S.script_class(m), 5), S.weights_of(S.scoring_class(t), 3)
        # market-normal residual sds from the same history
        msd = float(np.std(m - h.sl)) if h.sl.notna().any() else 13.5
        tsd = float(np.std(t - h.tl)) if h.tl.notna().any() else 13.5
        return sc, so, msd, tsd


def market_normal_probs(spread_home, total, msd, tsd, n=20000, seed=1):
    rng = np.random.default_rng(seed)
    m = np.round(spread_home + msd * rng.standard_normal(n))
    t = np.round(total + tsd * rng.standard_normal(n))
    return S.weights_of(S.script_class(m), 5), S.weights_of(S.scoring_class(t), 3), m, t


def run(d, B=2000):
    clim = Climatology()
    rows_team, rows_env, rows_play, rows_joint, cons, receipts = [], [], [], [], defaultdict(list), []
    ts_rows = []
    rng_u = np.random.default_rng(17)
    for meta, z in load_games(d):
        s, w, gid = meta["season"], meta["week"], meta["game_id"]
        block = next(b for b, f in BLOCKS.items() if f(s, w))
        receipts.append(dict(game_id=gid, **{m: v["verified"] for m, v in verify_receipts(d, gid).items()}))
        a = C.audit_game(z)
        for path, v, n in C.failures(a):
            cons[path].append((gid, v, n))
        cons["_games"].append(gid)
        cons["_gap_ge2"].append(a["dooe"]["game"]["possession_gap_ge2_share"])
        yh, ya = meta["points"][meta["home"]], meta["points"][meta["away"]]
        ym, yt = yh - ya, yh + ya
        sl, tl = meta.get("spread_line_home"), meta.get("total_line")
        mh = z["dooe_h_points"] - z["dooe_a_points"]
        tot = z["dooe_h_points"] + z["dooe_a_points"]
        wt, info = (S.market_tilt(mh, tot, sl, tl) if sl is not None and tl is not None
                    else (np.full(len(mh), 1 / len(mh)), dict(ok=False)))
        sc_c, so_c, msd, tsd = clim.probs(meta["cutoff"])
        # timestamped sharp line (odds history) at inactives time, where captured
        wts, ts_line = None, None
        try:
            from .market import quotes
            ko = quotes().loc[quotes().game_id == gid, "ko"]
            if len(ko):
                ts_line = line_as_of(gid, ko.iloc[0] - pd.Timedelta(minutes=INACTIVES_LEAD_MIN))
        except FileNotFoundError:
            ts_line = None
        if ts_line:
            wts, info_ts = S.market_tilt(mh, tot, ts_line["home_margin"], ts_line["total"])
            if not info_ts.get("ok"):
                wts = None
            ts_rows.append(dict(game_id=gid, **{k: ts_line[k] for k in ("book", "home_margin", "total",
                                                                          "spread_snapshot_utc", "kickoff_utc")},
                                ess_frac=info_ts.get("ess_frac")))
        # ---------------- team points per method
        u = rng_u.random(2)
        for side, y in (("h", yh), ("a", ya)):
            for m in METHODS:
                if m == "sp":
                    continue
                key = f"{'dooe' if m.startswith('dooe') else m}_{side}_points"
                if key not in z or (m == "dooe_tilt_ts" and wts is None):
                    continue
                ww = wt if m == "dooe_tilt" else wts if m == "dooe_tilt_ts" else None
                x = z[key]
                rows_team.append(dict(block=block, game_id=gid, side=side, method=m, y=y, crps=crps(x, y, ww),
                                      med=float(S.wquantile(x, 0.5, ww)), pit=pit(x, y, u[0 if side == "h" else 1], ww)))
            if info.get("ok"):
                # single-script ablation: keep only trials of the most likely (tilted) script, as a one-script
                # projection would; the full mixture must beat this for scenario weighting to matter
                scl = S.script_class(mh)
                modal = int(np.argmax(S.weights_of(scl, 5, wt)))
                msk = scl == modal
                x = z[f"dooe_{side}_points"][msk]
                rows_team.append(dict(block=block, game_id=gid, side=side, method="single_script", y=y,
                                      crps=crps(x, y, wt[msk]), med=float(S.wquantile(x, .5, wt[msk])),
                                      pit=pit(x, y, u[0 if side == "h" else 1], wt[msk])))
            if sl is not None and tl is not None:
                mu = tl / 2 + (sl / 2 if side == "h" else -sl / 2)
                xs = mu + (tsd / 2 ** 0.5) * np.random.default_rng(3).standard_normal(4000)
                rows_team.append(dict(block=block, game_id=gid, side=side, method="market_normal", y=y,
                                      crps=crps(xs, y), med=mu, pit=pit(xs, y, u[0])))
        # ---------------- environment forecasts
        k_sc, k_so = int(S.script_class([ym])[0]), int(S.scoring_class([yt])[0])
        fc = {"climatology": (sc_c, so_c)}
        fc["dooe"] = (S.weights_of(S.script_class(mh), 5), S.weights_of(S.scoring_class(tot), 3))
        if info.get("ok"):
            fc["dooe_tilt"] = (S.weights_of(S.script_class(mh), 5, wt), S.weights_of(S.scoring_class(tot), 3, wt))
        if wts is not None:
            fc["dooe_tilt_ts"] = (S.weights_of(S.script_class(mh), 5, wts), S.weights_of(S.scoring_class(tot), 3, wts))
            a_, b_, _, _ = market_normal_probs(ts_line["home_margin"], ts_line["total"], msd, tsd)
            fc["market_normal_ts"] = (a_, b_)
        if sl is not None and tl is not None:
            a_, b_, _, _ = market_normal_probs(sl, tl, msd, tsd)
            fc["market_normal"] = (a_, b_)
        fc["sp"] = (S.weights_of(S.script_class(np.round(z["sp_margin_home"])), 5), None)
        if "bp_h_points" in z:
            bm, bt = z["bp_h_points"] - z["bp_a_points"], z["bp_h_points"] + z["bp_a_points"]
            fc["bp"] = (S.weights_of(S.script_class(bm), 5), S.weights_of(S.scoring_class(bt), 3))
        hm = meta.get("half_margin_home")
        for m, (psc, pso) in fc.items():
            r = dict(block=block, game_id=gid, method=m, has_bp="bp_h_points" in z,
                     script_ll=float(_ll(psc, k_sc)), script_brier=_brier(psc, k_sc), script_p_true=float(psc[k_sc]),
                     script_pred=psc.tolist(), script_y=k_sc)
            if pso is not None:
                r.update(scoring_ll=float(_ll(pso, k_so)), scoring_brier=_brier(pso, k_so))
            rows_env.append(r)
        if hm is not None:
            hf_y = bool(S.half_flip([hm], [ym])[0])
            for m, ww in (("dooe", None), ("dooe_tilt", wt if info.get("ok") else None)):
                if m == "dooe_tilt" and not info.get("ok"):
                    continue
                hf = S.half_flip(z["dooe_half_margin_home"], mh)
                wv = np.ones(len(hf)) / len(hf) if ww is None else ww
                p_ = float(wv[hf].sum())
                rows_env.append(dict(block=block, game_id=gid, method=m + "_halfflip", has_bp=False,
                                     hf_p=p_, hf_y=hf_y, hf_brier=(p_ - hf_y) ** 2))
        # ---------------- players: dooe / dooe_tilt / sp / bp on the same ids
        pa = meta["player_actual"]
        bp_ids = {p: i for i, p in enumerate(meta.get("bp_players", []))}
        for side in ("h", "a"):
            scr_team = S.team_script(S.script_class(mh), side)
            for stat, idkey, col in (("targets", "players", "p_targets"), ("rec_yds", "players", "p_rec_yds"),
                                     ("carries", "rushers", "p_carries"), ("rush_yds", "rushers", "p_rush_yds")):
                ids = meta[idkey][side]
                for i, pid in enumerate(ids[:-1]):                     # last slot is the OTHER bucket
                    y = float(pa[stat].get(pid, 0.0))
                    xd = z[f"dooe_{side}_{col}"][:, i].astype(float)
                    xs = z[f"sp_{side}_{col}"][:, i].astype(float)
                    if xd.mean() < (1.0 if stat in ("targets", "carries") else 8.0):
                        continue                                       # fringe players: no market, no signal
                    uu = rng_u.random()
                    base = dict(block=block, game_id=gid, side=side, player=pid, stat=stat, y=y)
                    out = {"dooe": (xd, None), "dooe_tilt": (xd, wt if info.get("ok") else None), "sp": (xs, None)}
                    if wts is not None:
                        out["dooe_tilt_ts"] = (xd, wts)
                    if pid in bp_ids and f"bp_p_{stat}" in z:
                        out["bp"] = (z[f"bp_p_{stat}"][:, bp_ids[pid]].astype(float), None)
                    if info.get("ok"):
                        modal = int(np.argmax(S.weights_of(scr_team, 5, wt)))
                        msk = scr_team == modal
                        out["single_script"] = (xd[msk], wt[msk])
                    i_d = len(rows_play)                               # the dooe row is appended first
                    for m, (x, ww) in out.items():
                        if (m.startswith("dooe_tilt") or m == "single_script") and ww is None:
                            continue
                        rows_play.append(dict(base, method=m, crps=crps(x, y, ww), med=float(S.wquantile(x, .5, ww)),
                                              mean=float(np.average(x, weights=ww)), sd=float(x.std()),
                                              pit=pit(x, y, uu, ww)))
                    # disagreement among native methods (medians, scaled by the DOOE sd)
                    meds = [np.median(xd), np.median(xs)] + ([np.median(out["bp"][0])] if "bp" in out else [])
                    sdd = max(xd.std(), 1e-6)
                    rows_play[i_d]["disagree"] = float((max(meds) - min(meds)) / sdd)
                    rows_play[i_d]["n_methods"] = len(meds)
                    # narrow-assumption flag on the upper-tail event x > p75 (DOOE)
                    c = float(np.quantile(xd, 0.75))
                    sens = S.sensitivity(xd, c, scr_team, 5)
                    rows_play[i_d].update(tail_p=sens["p"], tail_y=float(y > c), narrow=sens["narrow"], span=sens["span"])
            # joint: WR1 rec yds over median AND team targets over median; lead RB rush yds over median AND team win
            pl = meta["players"][side][:-1]
            if pl:
                i1 = int(np.argmax(z[f"dooe_{side}_p_targets"][:, :-1].mean(0)))
                A = z[f"dooe_{side}_p_rec_yds"][:, i1]
                Bv = z[f"dooe_{side}_targets"]
                ya_ = pa["rec_yds"].get(pl[i1], 0.0)
                yb_ = meta["actual"][side].get("targets")
                if yb_ is not None:
                    rows_joint.append(_joint(block, gid, "wr1_yds_x_team_targets", A, Bv, ya_, yb_))
            rs = meta["rushers"][side][:-1]
            qb = meta["qb"][side]
            rb = [j for j, p in enumerate(rs) if p != qb]
            if rb:
                j1 = max(rb, key=lambda j: z[f"dooe_{side}_p_carries"][:, j].mean())
                A = z[f"dooe_{side}_p_rush_yds"][:, j1]
                win = (mh > 0) if side == "h" else (mh < 0)
                rows_joint.append(_joint(block, gid, "rb1_yds_x_team_win", A, win.astype(float), pa["rush_yds"].get(rs[j1], 0.0),
                                         float((ym > 0) if side == "h" else (ym < 0)), b_thr=0.5))
        rows_joint.append(_joint(block, gid, "home_pts_x_away_pts", z["dooe_h_points"], z["dooe_a_points"], yh, ya))
    return summarize(pd.DataFrame(rows_team), pd.DataFrame(rows_env), pd.DataFrame(rows_play), pd.DataFrame(rows_joint),
                     cons, pd.DataFrame(receipts), B, pd.DataFrame(ts_rows))


def _joint(block, gid, kind, A, Bv, ya, yb, b_thr=None):
    ta = float(np.median(A))
    tb = float(np.median(Bv)) if b_thr is None else b_thr
    ea, eb = A > ta, Bv > tb
    pj = float((ea & eb).mean())
    pi = float(ea.mean() * eb.mean())
    yj = float((ya > ta) and (yb > tb))
    return dict(block=block, game_id=gid, kind=kind, p_joint=pj, p_indep=pi, y=yj,
                brier_joint=(pj - yj) ** 2, brier_indep=(pi - yj) ** 2, sim_corr=float(np.corrcoef(A, Bv)[0, 1]))


def _paired(d, a, b, col, key="game_id", B=2000, seed=11):
    x = d[d.method == a].groupby(key)[col].sum()
    y = d[d.method == b].groupby(key)[col].sum()
    j = pd.concat([x, y], axis=1, keys=["a", "b"]).dropna()
    if len(j) < 5:
        return None
    diff = (j.a - j.b).values
    cnt = d[d.method == a].groupby(key).size().reindex(j.index).values
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(B):
        i = rng.integers(0, len(j), len(j))
        bs.append(diff[i].sum() / cnt[i].sum())
    lo, hi = np.quantile(bs, [0.05, 0.95])
    return dict(diff=round(float(diff.sum() / cnt.sum()), 4), ci90=[round(float(lo), 4), round(float(hi), 4)],
                n_units=int(len(j)), significant=bool(lo > 0 or hi < 0))


def _cal(p, y, bins=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001)):
    p, y = np.asarray(p), np.asarray(y)
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append(dict(bin=f"{lo:.1f}-{min(hi, 1):.1f}", n=int(m.sum()), pred=round(float(p[m].mean()), 3),
                            actual=round(float(y[m].mean()), 3)))
    return out


def summarize(T, E, P, J, cons, R, B, TS=None):
    out = {"notes": {"market": "nflverse spread_line/total_line = near-closing benchmark, not a bet-time price",
                     "evaluation_rule": "constants fixed a priori; evaluation block never used to choose anything"}}
    for blk in BLOCKS:
        o = {}
        t = T[T.block == blk]
        e = E[E.block == blk]
        p = P[P.block == blk]
        j = J[J.block == blk]
        o["n_games"] = int(t.game_id.nunique())
        # team points
        o["team_points"] = {m: dict(n=int(len(g)), crps=round(float(g.crps.mean()), 3),
                                    mae_median=round(float((g.med - g.y).abs().mean()), 3),
                                    cov80=round(float(g.pit.between(.1, .9).mean()), 3),
                                    bias_median=round(float((g.med - g.y).mean()), 3))
                            for m, g in t.groupby("method")}
        o["team_points_paired"] = {f"{a}_minus_{b}": _paired(t, a, b, "crps", B=B)
                                   for a, b in (("dooe", "market_normal"), ("dooe_tilt", "dooe"),
                                                ("dooe_tilt", "market_normal"), ("bp", "dooe"),
                                                ("dooe_tilt_ts", "dooe"), ("dooe_tilt_ts", "market_normal"),
                                                ("dooe_tilt", "single_script"))}
        # environments
        env = {}
        for m, g in e[~e.method.str.endswith("_halfflip")].groupby("method"):
            env[m] = dict(n=int(len(g)), script_logloss=round(float(g.script_ll.mean()), 4),
                          script_brier=round(float(g.script_brier.mean()), 4))
            if "scoring_ll" in g and g.scoring_ll.notna().any():
                env[m].update(scoring_logloss=round(float(g.scoring_ll.mean()), 4),
                              scoring_brier=round(float(g.scoring_brier.mean()), 4))
        o["environments"] = env
        ee = e[~e.method.str.endswith("_halfflip")].rename(columns={"script_ll": "v"})
        o["environments_paired_logloss"] = {f"{a}_minus_{b}": _paired(ee, a, b, "v", B=B) for a, b in
                                            (("dooe", "climatology"), ("dooe", "market_normal"),
                                             ("dooe_tilt", "market_normal"), ("dooe_tilt", "dooe"), ("sp", "dooe"),
                                             ("dooe_tilt_ts", "dooe"), ("dooe_tilt_ts", "market_normal_ts"))}
        hf = e[e.method.str.endswith("_halfflip")]
        o["half_flip"] = {m: dict(n=int(len(g)), pred=round(float(g.hf_p.mean()), 3), actual=round(float(g.hf_y.mean()), 3),
                                  brier=round(float(g.hf_brier.mean()), 4),
                                  brier_base_rate=round(float(((g.hf_y.mean() - g.hf_y) ** 2).mean()), 4))
                          for m, g in hf.groupby("method")}
        # script reliability for dooe_tilt (per-class predicted vs realized)
        rel = {}
        g = e[e.method == "dooe_tilt"]
        if len(g):
            pr = np.vstack(g.script_pred.values)
            yy = np.eye(5)[g.script_y.values.astype(int)]
            for k, nm in enumerate(S.SCRIPTS):
                rel[nm] = dict(pred=round(float(pr[:, k].mean()), 3), actual=round(float(yy[:, k].mean()), 3))
        o["script_reliability_dooe_tilt"] = rel
        # players
        pm = {}
        for (st, m), g in p.groupby(["stat", "method"]):
            pm.setdefault(st, {})[m] = dict(n=int(len(g)), crps=round(float(g.crps.mean()), 3),
                                            mae_median=round(float((g.med - g.y).abs().mean()), 3),
                                            bias_mean=round(float((g["mean"] - g.y).mean()), 3),
                                            cov80=round(float(g.pit.between(.1, .9).mean()), 3))
        o["players"] = pm
        pp = {}
        for st in ("targets", "rec_yds", "carries", "rush_yds"):
            q = p[p.stat == st].assign(k=lambda d: d.game_id + "|" + d.player)
            pp[st] = {f"{a}_minus_{b}": _paired(q, a, b, "crps", key="k", B=B)
                      for a, b in (("dooe_tilt", "dooe"), ("sp", "dooe"), ("bp", "dooe"), ("dooe_tilt_ts", "dooe"),
                                   ("dooe_tilt", "single_script"))}
        o["players_paired"] = pp
        # same-row three-method comparison (rows where all three ran)
        three = {}
        for st in ("rec_yds", "rush_yds"):
            q = p[p.stat == st]
            ks = q.groupby(["game_id", "player"]).method.nunique()
            full = ks[ks >= 4].index
            qq = q.set_index(["game_id", "player"]).loc[lambda d: d.index.isin(full)].reset_index()
            if len(qq):
                three[st] = {m: dict(n=int(len(g)), crps=round(float(g.crps.mean()), 3),
                                     mae_median=round(float((g.med - g.y).abs().mean()), 3))
                             for m, g in qq.groupby("method")}
        o["three_methods_same_rows"] = three
        # disagreement: does high native-method disagreement mean bigger error?
        dg = p[(p.method == "dooe") & p.disagree.notna()]
        dis = {}
        for st, g in dg.groupby("stat"):
            q = pd.qcut(g.disagree.rank(method="first"), 3, labels=["low", "mid", "high"])
            dis[st] = {str(k): dict(n=int(len(h)), mae_median=round(float((h.med - h.y).abs().mean()), 3),
                                    crps=round(float(h.crps.mean()), 3), disagree=round(float(h.disagree.mean()), 3))
                       for k, h in g.groupby(q, observed=True)}
        o["method_disagreement"] = dis
        # narrow-assumption flag: is the upper-tail event (> DOOE p75) worse calibrated when flagged?
        nf = {}
        for st, g in dg.groupby("stat"):
            nf[st] = {("narrow" if k else "not_narrow"): dict(n=int(len(h)), pred=round(float(h.tail_p.mean()), 3),
                                                                actual=round(float(h.tail_y.mean()), 3),
                                                                span=round(float(h.span.mean()), 3))
                      for k, h in g.groupby("narrow")}
        o["narrow_assumption_flag"] = nf
        sp_ = {}
        for st, g in dg.groupby("stat"):
            q = pd.qcut(g.span.rank(method="first"), 3, labels=["low", "mid", "high"])
            sp_[st] = {str(k): dict(n=int(len(h)), span=round(float(h.span.mean()), 3),
                                    tail_pred=round(float(h.tail_p.mean()), 3), tail_actual=round(float(h.tail_y.mean()), 3),
                                    crps=round(float(h.crps.mean()), 3))
                       for k, h in g.groupby(q, observed=True)}
        o["script_sensitivity_terciles"] = sp_
        tt = t[t.method == "dooe_tilt"].pivot_table(index="game_id", columns="side", values="pit")
        if len(tt) > 10:
            o["home_away_points_pit_corr_dooe_tilt"] = round(float(tt.corr(method="spearman").loc["h", "a"]), 3)
        o["sim_home_away_points_corr_mean"] = round(float(j[j.kind == "home_pts_x_away_pts"].sim_corr.mean()), 3) \
            if len(j) else None
        # joint outcomes
        jo = {}
        for kd, g in j.groupby("kind"):
            jo[kd] = dict(n=int(len(g)), pred_joint=round(float(g.p_joint.mean()), 3),
                          pred_indep=round(float(g.p_indep.mean()), 3), actual=round(float(g.y.mean()), 3),
                          brier_joint=round(float(g.brier_joint.mean()), 4),
                          brier_indep=round(float(g.brier_indep.mean()), 4),
                          sim_corr=round(float(g.sim_corr.mean()), 3))
        o["joint_outcomes"] = jo
        o["calibration_team_points_dooe_tilt_pit_deciles"] = (
            np.histogram(t[t.method == "dooe_tilt"].pit, bins=10, range=(0, 1))[0].tolist())
        out[blk] = o
    out["conservation"] = {"games": len(cons["_games"]),
                           "violations": {k: dict(games=len(v), trials=int(sum(x[1] for x in v)),
                                                  of_trials=int(sum(x[2] for x in v)), examples=[x[0] for x in v[:3]])
                                          for k, v in cons.items() if not k.startswith("_")},
                           "possession_gap_ge2_share_sim": round(float(np.mean(cons["_gap_ge2"])), 4),
                           "possession_gap_ge2_share_real_2024_26": 0.093,
                           "routes": C.ROUTES_NOTE}
    if TS is not None and len(TS):
        out["timestamped_lines"] = dict(games=int(len(TS)), books=TS.book.value_counts().to_dict(),
                                        mean_ess_frac=round(float(TS.ess_frac.mean()), 3),
                                        rule=f"newest pinnacle (else fanduel...) quote >= {INACTIVES_LEAD_MIN} min "
                                             "before kickoff; snapshot < as_of asserted")
    out["receipts"] = {m: dict(games=int(R[m].notna().sum()), verified=int(R[m].fillna(False).sum()))
                       for m in ("dooe", "sp", "bp") if m in R}
    return out


def market_integrity() -> dict:
    """Timestamp checks on the stored odds history: every pregame quote must be strictly before kickoff."""
    path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "odds_history", "clean", "quotes_props.csv.gz")
    if not os.path.exists(path):
        return {"status": "missing", "path": path}
    q = pd.read_csv(path, usecols=["season", "snapshot_utc", "kickoff_utc", "pregame"])
    snap = pd.to_datetime(q.snapshot_utc, utc=True, errors="coerce")
    ko = pd.to_datetime(q.kickoff_utc, utc=True, errors="coerce")
    pre = q.pregame.astype(bool)
    return dict(rows=int(len(q)), missing_snapshot_ts=int(snap.isna().sum()), missing_kickoff_ts=int(ko.isna().sum()),
                pregame_rows=int(pre.sum()), pregame_at_or_after_kickoff=int((pre & (snap >= ko)).sum()),
                status="ok" if int((pre & (snap >= ko)).sum()) == 0 else "violations")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=2000)
    a = ap.parse_args(argv)
    res = run(a.dir, a.B)
    res["market_integrity"] = market_integrity()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in res.items() if k in ("conservation", "receipts", "market_integrity")}, indent=1))


if __name__ == "__main__":
    main()
