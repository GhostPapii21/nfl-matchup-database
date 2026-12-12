"""Build and grade the three receiver layers on the 2026 Weeks 6-12 sample (817 FanDuel yards rows).

Research only. Rules fixed in PREREGISTRATION.md (committed before this grading). Usage:
    python -m analysis.receiver_layers.run [--out DIR]
"""
from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import features as F

HERE = Path(__file__).resolve().parent
RNG = np.random.default_rng(20261205)
L2_WEEKS = range(6, 13)   # weeks for which the layer-2 OLS is fit (OOS re-grade overrides)
ODDS = (140, 160, 180)


# ----------------------------------------------------------------------------------------------- grading helpers
def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def boot_mae_diff(a_err, b_err, B=2000):
    a, b = np.abs(np.asarray(a_err)), np.abs(np.asarray(b_err))
    n = len(a)
    if n == 0:
        return (float("nan"),) * 3
    idx = RNG.integers(0, n, size=(B, n))
    d = a[idx].mean(1) - b[idx].mean(1)
    return (float(a.mean() - b.mean()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5)))


def grade(df, proj_col, ref_col=None, label=None, up_mask=None, down_mask=None):
    d = df.dropna(subset=[proj_col])
    err = d[proj_col] - d.actual
    up = (d[proj_col] - d.rec_yds_line >= 10) if up_mask is None else up_mask.loc[d.index]
    dn = (d[proj_col] - d.rec_yds_line <= -10) if down_mask is None else down_mask.loc[d.index]
    hit_up = (d.actual >= d.rec_yds_line + 10)[up]
    hit_dn = (d.actual <= d.rec_yds_line - 10)[dn]
    k, n = int(hit_up.sum()), int(up.sum())
    lo, hi = wilson(k, n)
    r = {"label": label or proj_col, "n": len(d), "mae": err.abs().mean(), "med_ae": err.abs().median(),
         "mean_err": err.mean(), "line_mae_same_rows": (d.rec_yds_line - d.actual).abs().mean(),
         "hi_alt_n": n, "hi_alt_hits": k, "hi_alt_rate": k / n if n else float("nan"), "hi_alt_ci_lo": lo,
         "hi_alt_ci_hi": hi, "base_rate_same_rows": float((d.actual >= d.rec_yds_line + 10).mean()),
         "lo_alt_n": int(dn.sum()), "lo_alt_hits": int(hit_dn.sum()),
         "lo_alt_rate": hit_dn.mean() if dn.sum() else float("nan")}
    r["lo_alt_ci_lo"], r["lo_alt_ci_hi"] = wilson(r["lo_alt_hits"], r["lo_alt_n"])
    for o in ODDS:
        r[f"roi_hi_alt_+{o}"] = (k * o / 100 - (n - k)) / n if n else float("nan")
    if ref_col:
        dd, lo_, hi_ = boot_mae_diff(err, d[ref_col] - d.actual)
        r.update({"ref": ref_col, "ref_mae_same_rows": (d[ref_col] - d.actual).abs().mean(), "mae_diff_vs_ref": dd,
                  "mae_diff_ci_lo": lo_, "mae_diff_ci_hi": hi_})
    return r


# ----------------------------------------------------------------------------------------------- layer 1
def depth_proxy(t):
    """EXPLORATORY (not pre-registered; added after t1241u route-source findings): 2026 target-depth route-tree PROXY.
    Player's prior (week < W, last <= 6 games) target mix by air-yards bucket (<0, 0-14, 15+) x the opponent defense's
    prior yards/target allowed in each bucket (shrunk to league with K = 30 targets) / league mix. factor =
    1 + 0.5*(raw-1), capped 0.90-1.10; needs >= 10 prior targets. Same shape as the pre-registered coverage fit."""
    p = pd.read_csv(F.NV / "play_by_play_2026.csv.gz", usecols=["season_type", "week", "game_id", "posteam", "defteam",
                    "receiver_player_id", "air_yards", "receiving_yards"], low_memory=False)
    p = p[(p.season_type == "REG") & p.receiver_player_id.notna() & p.air_yards.notna()].copy()
    p["b"] = pd.cut(p.air_yards, [-99, -0.5, 14.5, 99], labels=["behind", "short", "deep"]).astype(str)
    p["y"] = p.receiving_yards.fillna(0)
    out = {}
    for W in sorted(t.week.unique()):
        q = p[p.week < W]
        lg = q.groupby("b").y.mean()
        dv = q.groupby(["defteam", "b"]).y.agg(["sum", "count"])
        for i, r in t[t.week == W].iterrows():
            me = q[q.receiver_player_id == r.player_id]
            gids = me.drop_duplicates("game_id").sort_values("week").game_id.tail(6)
            me = me[me.game_id.isin(gids)]
            if len(me) < 10:
                continue
            sh = me.b.value_counts(normalize=True)
            num = den = 0.0
            for b, w in sh.items():
                ss, cc = (dv.loc[(r.opponent, b)].values if (r.opponent, b) in dv.index else (0.0, 0))
                num += w * (ss + 30 * lg[b]) / (cc + 30)
                den += w * lg[b]
            out[i] = {"depth_deep_share": sh.get("deep", 0.0), "depth_behind_share": sh.get("behind", 0.0),
                      "depth_n_tgts": len(me), "depth_factor": float(np.clip(1 + 0.5 * (num / den - 1), 0.90, 1.10))}
    return pd.DataFrame.from_dict(out, orient="index")


def layer1(t, g):
    hist = F.history()
    opp25, lg25 = F.opp_cov_2025()
    snaps = F.sharp_snapshots()
    ypt_pos = F.sharp_ypt_pos_nov24()
    ngs = F.ngs_weekly()
    gdate = g.set_index("game_id").gameday
    out = []
    for i, r in t.iterrows():
        o = {"idx": i}
        gd = pd.Timestamp(gdate.get(r.game_id))
        h = hist.loc[r.player_id] if r.player_id in hist.index else None
        o["hist_n_targets"] = float(h.n_targets) if h is not None else np.nan
        o["hist_route_tree"] = h.route_tree_targeted if h is not None else None
        ok_h = h is not None and h.n_targets >= 30

        def fit(m_opp, m_lg, oh_opp, oh_lg):
            if not ok_h or pd.isna(m_opp):
                return np.nan
            raw = 1.0
            raw *= (m_opp * h.ypt_man + (1 - m_opp) * h.ypt_zone) / (m_lg * h.ypt_man + (1 - m_lg) * h.ypt_zone)
            raw *= (m_opp * h.ts_man + (1 - m_opp) * h.ts_zone) / (m_lg * h.ts_man + (1 - m_lg) * h.ts_zone)
            if not pd.isna(oh_opp):
                raw *= (oh_opp * h.ypt_one_high + (1 - oh_opp) * h.ypt_two_high) / (oh_lg * h.ypt_one_high + (1 - oh_lg) * h.ypt_two_high)
                raw *= (oh_opp * h.ts_one_high + (1 - oh_opp) * h.ts_two_high) / (oh_lg * h.ts_one_high + (1 - oh_lg) * h.ts_two_high)
            return float(np.clip(1 + 0.5 * (raw - 1), 0.90, 1.10))

        # noSharp: opponent's 2025 participation mix
        if r.opponent in opp25.index:
            m, oh = opp25.loc[r.opponent, "man"], opp25.loc[r.opponent, "oh"]
            o.update(opp25_man=m, opp25_oh=oh, cov_factor_nosharp=fit(m, lg25["man"], oh, lg25["oh"]))
        else:
            o["cov_factor_nosharp"] = np.nan
        # Sharp: latest snapshot with 'Updated' date before the game date
        prior = [s for s in snaps if s["date"] < gd]
        if prior and r.opponent in prior[-1]["teams"].index:
            s = prior[-1]
            lgm, lgo = s["teams"].man.mean(), s["teams"].oh.mean()
            m, oh = s["teams"].loc[r.opponent, "man"], s["teams"].loc[r.opponent, "oh"]
            f = fit(m, lgm, oh, lgo)
            o.update(sharp_snapshot=str(s["date"].date()), sharp_man=m, sharp_oh=oh, cov_factor_sharp_only=f)
            pos_f = 1.0
            if ypt_pos is not None and pd.Timestamp("2026-11-24") < gd and r.opponent in ypt_pos.index:
                col = "YPT Allowed WR" if r.position == "WR" else "YPT Allowed TE"
                pos_f = float(np.clip(1 + 0.5 * (ypt_pos.loc[r.opponent, col] / ypt_pos[col].mean() - 1), 0.95, 1.05))
                o["sharp_ypt_pos_factor"] = pos_f
            o["cov_factor_sharp"] = f * pos_f if not pd.isna(f) else np.nan
            o["sharp_m_opp_minus_lg"] = m - lgm
        else:
            o["cov_factor_sharp"] = np.nan
        # NGS separation (weekly rows, week < W, never week 0)
        n = ngs[(ngs.week < r.week)]
        pos = n[n.player_position == r.position]
        me = n[n.player_gsis_id == r.player_id]
        if me.targets.sum() >= 10 and pos.targets.sum() > 0:
            sep = np.average(me.avg_separation, weights=me.targets)
            cush = np.average(me.avg_cushion, weights=me.targets)
            lg_sep = np.average(pos.avg_separation, weights=pos.targets)
            lg_cush = np.average(pos.avg_cushion, weights=pos.targets)
            z = (sep - lg_sep) / 0.5
            o.update(ngs_sep=sep, ngs_cushion=cush, ngs_sep_lg=lg_sep, ngs_cushion_lg=lg_cush, ngs_weeks=len(me),
                     ngs_targets=float(me.targets.sum()), ngs_iay=np.average(me.avg_intended_air_yards, weights=me.targets),
                     ngs_yacoe=np.average(me.avg_yac_above_expectation, weights=me.targets), ngs_sep_z=z)
            neutral = float(np.clip(1 + 0.01 * z, 0.97, 1.03))
            o["ngs_factor_neutral"] = neutral
            for tag, mdiff in (("nosharp", o.get("opp25_man", np.nan) - lg25["man"] if "opp25_man" in o else np.nan),
                               ("sharp", o.get("sharp_m_opp_minus_lg", np.nan))):
                if pd.isna(mdiff):
                    o[f"ngs_factor_{tag}"] = neutral
                else:
                    o[f"ngs_factor_{tag}"] = neutral * float(np.clip(1 + 0.02 * z * mdiff / 0.10, 0.97, 1.03))
        out.append(o)
    L = pd.DataFrame(out).set_index("idx")
    t = t.join(L)
    t["proj_L1_nosharp"] = t.proj_tier * t.cov_factor_nosharp
    t["proj_L1_sharp"] = t.proj_tier * t.cov_factor_sharp
    t["proj_L1_nosharp_ngs"] = t.proj_L1_nosharp * t.ngs_factor_nosharp
    t["proj_L1_sharp_ngs"] = t.proj_L1_sharp * t.ngs_factor_sharp
    t["proj_tier_ngs"] = t.proj_tier * t.ngs_factor_neutral
    t = t.join(depth_proxy(t))
    t["proj_L1_depth"] = t.proj_tier * t.depth_factor
    t["proj_L1_nosharp_depth"] = t.proj_L1_nosharp * t.depth_factor
    return t


# ----------------------------------------------------------------------------------------------- layer 2
def layer2(t, g, st, p):
    tg = F.team_game_pace(p)
    gl = F.game_lines(g)
    gi = g.set_index("game_id")

    def spread_for(gid, team, strict=True):
        if gid not in gl.index:
            return (np.nan, np.nan, None, None)
        r = gl.loc[gid]
        hs, tot, src, ts = (r.home_spread_fav, r.total, r.line_source, r.line_pulled_utc) if strict else (
            r.nv_home_spread_fav, r.nv_total, "nflverse_games_closing_no_pull_time", None)
        if pd.isna(hs):
            return (np.nan, np.nan, None, None)
        return (hs if gi.loc[gid].home_team == team else -hs, tot, src, ts)

    # training table: team-games with their own walk-forward pace features
    rows = []
    for _, r in tg.iterrows():
        pp = F.prior_pace(tg, r.team, r.week)
        if not pp:
            continue
        for strict in (True, False):
            sp, tot, _, _ = spread_for(r.game_id, r.team, strict)
            rows.append({**pp, "week": r.week, "team": r.team, "targets": r.targets, "spread": sp, "total": tot, "strict": strict})
    tr = pd.DataFrame(rows)
    X = ["pr_targets_pg", "pr_plays_pg", "pr_neutral_pass", "pr_sec_play", "spread", "total"]
    coefs = {}
    # Training uses PAST games only, so their nflverse closing spread/total (a pregame number, pull time unknown)
    # is a legal feature for both variants; only the graded game's own line differs (strict = pull-timed FanDuel).
    # Deviation logged in README: the strict odds cache has no Weeks 1-5 spreads, so a strict-only training set
    # was empty for W6 (beta = 0). Minimum 60 training team-games, else unknown.
    for strict in (True, False):
        for W in L2_WEEKS:
            d = tr[(~tr.strict) & (tr.week < W)].dropna(subset=X + ["targets"])
            A = np.column_stack([np.ones(len(d))] + [d[c].values for c in X])
            beta, *_ = np.linalg.lstsq(A, d.targets.values, rcond=None)
            coefs[(strict, W)] = (beta, len(d))
    # player prior share / ypt (weeks < W, last <= 6 games), position league ypt prior
    rec = st[st.position.isin(["WR", "TE"])]
    team_tg = tg.groupby(["team", "week"]).targets.sum()
    out = []
    for i, r in t.iterrows():
        o = {"idx": i}
        pp = F.prior_pace(tg, r.team, r.week)
        o.update({k: v for k, v in pp.items()})
        me = st[(st.player_id == r.player_id) & (st.week < r.week)].sort_values("week").tail(6)
        if len(me):
            tt = [team_tg.get((tm, w), np.nan) for tm, w in zip(me.team, me.week)]
            o["pr_player_tgt_share"] = me.targets.sum() / np.nansum(tt) if np.nansum(tt) else np.nan
            lg = rec[(rec.week < r.week) & (rec.position == r.position)]
            lg_ypt = lg.receiving_yards.sum() / lg.targets.sum()
            o["pr_player_ypt_shrunk"] = (me.receiving_yards.sum() + 20 * lg_ypt) / (me.targets.sum() + 20)
        for strict, tag in ((True, "strict"), (False, "nv")):
            sp, tot, src, ts = spread_for(r.game_id, r.team, strict)
            o[f"spread_{tag}"], o[f"total_{tag}"] = sp, tot
            if strict:
                o["line_source"], o["line_pulled_utc"] = src, ts
            beta, ntr = coefs[(strict, r.week)]
            if ntr < 60:
                continue
            xs = [pp.get("pr_targets_pg"), pp.get("pr_plays_pg"), pp.get("pr_neutral_pass"), pp.get("pr_sec_play"), sp, tot]
            if pp and not any(pd.isna(x) for x in xs):
                exp = float(beta[0] + np.dot(beta[1:], xs))
                o[f"exp_team_targets_{tag}"] = exp
                o[f"script_factor_{tag}"] = float(np.clip(exp / pp["pr_targets_pg"], 0.80, 1.20))
                o[f"n_train_{tag}"] = ntr
        out.append(o)
    L = pd.DataFrame(out).set_index("idx")
    t = t.join(L)
    for tag in ("strict", "nv"):
        t[f"proj_L2_supp_{tag}"] = t.proj_tier * t[f"script_factor_{tag}"]
        t[f"proj_L2_vol_{tag}"] = t[f"exp_team_targets_{tag}"] * t.pr_player_tgt_share * t.pr_player_ypt_shrunk
        t[f"proj_targets_L2_{tag}"] = t[f"exp_team_targets_{tag}"] * t.pr_player_tgt_share
        t[f"proj_targets_trailing"] = t.pr_targets_pg * t.pr_player_tgt_share
    cf = {f"W{W}": {"n_train": int(coefs[(True, W)][1]), "beta": dict(zip(["const"] + X, np.round(coefs[(True, W)][0], 3).tolist()))}
          for W in L2_WEEKS}
    return t, cf


# ----------------------------------------------------------------------------------------------- layer 3
def layer3(t, g, st, p):
    inj = pd.read_csv(F.NV / "injuries_2026.csv")
    inj = inj[inj.report_status.isin(["Out", "Doubtful"])]
    outset = set(zip(inj.gsis_id, inj.week))
    sn = F.snaps_gsis().dropna(subset=["gsis_id"])
    spct = sn.groupby(["gsis_id", "week"]).offense_pct.max()
    sp_w = spct.unstack()
    rec = st[st.position.isin(["WR", "TE"])]
    gi = g.set_index("game_id")
    # S5: previous-game dropback leader per team
    db = p[(p.qb_dropback == 1) & p.passer_player_id.notna()]
    lead = db.groupby(["posteam", "week"]).passer_player_id.agg(lambda s: s.value_counts().idxmax())
    # weather: pregame NWS packet retrieved before kickoff
    wx = {}
    for gid in t.game_id.unique():
        f = F.PREGAME / "packets" / gid / "packet.json"
        if f.exists():
            w = json.load(open(f)).get("weather") or {}
            if w.get("status") == "OK" and w.get("retrieved_utc") and w.get("kickoff_utc"):
                pre = pd.Timestamp(w["retrieved_utc"]) < pd.Timestamp(w["kickoff_utc"])
                k = w.get("at_kickoff") or {}
                wx[gid] = {"pre": pre, "roof": w.get("roof"), "wind": k.get("wind_mph"), "pop": k.get("precip_chance_pct"),
                           "retrieved_utc": w["retrieved_utc"]}
    # observed (postgame) weather for the flagged sensitivity
    wtxt = p.groupby("game_id").weather.first()
    out = []
    for i, r in t.iterrows():
        W, team = r.week, r.team
        o = {"idx": i}
        mates = rec[(rec.team == team) & (rec.week < W) & (rec.player_id != r.player_id)]
        own_snap = [spct.get((r.player_id, w), np.nan) for w in sorted(rec[(rec.player_id == r.player_id) & (rec.week < W)].week)[-6:]]
        own_snap = np.nanmean(own_snap) if len(own_snap) and not np.all(np.isnan(own_snap)) else np.nan
        o["trail_snap_gsis"] = own_snap
        s1 = s4 = 0
        s1_names, s4_names = [], []
        for pid, d in mates.groupby("player_id"):
            d = d.sort_values("week").tail(6)
            if d.team.iloc[-1] != team or (pid, W) not in outset:
                continue
            ts = d.target_share.mean()
            sn_m = np.nanmean([spct.get((pid, w), np.nan) for w in d.week]) if len(d) else np.nan
            if len(d) >= 2 and ts >= 0.15 and not pd.isna(sn_m) and sn_m >= 0.50:
                s1 += 1
                s1_names.append(d.player_display_name.iloc[-1])
            if d.position.iloc[-1] == r.position and not pd.isna(sn_m) and sn_m >= 0.60:
                s4 += 1
                s4_names.append(d.player_display_name.iloc[-1])
        o["S1_n_out"] = s1
        o["S1_names"] = ";".join(s1_names)
        o["S1"] = s1 > 0 and r.feat_tgt_share >= 0.10
        o["S4"] = s4 > 0 and not pd.isna(own_snap) and 0.25 <= own_snap <= 0.60
        o["S4_names"] = ";".join(s4_names)
        # S3 snap jump (Blitz's definition, gsis keyed)
        jump = np.nan
        if r.player_id in sp_w.index:
            s = sp_w.loc[r.player_id]
            last = s.get(W - 1, np.nan)
            hist = [s.get(k, np.nan) for k in range(W - 5, W - 1)]
            hist = [x for x in hist if not pd.isna(x)]
            if not pd.isna(last) and len(hist) >= 2:
                jump = last - np.mean(hist)
        o["snap_jump"] = jump
        o["S3"] = (not pd.isna(jump)) and jump >= 0.15
        # S5 QB out
        tw = [w for (tm, w) in lead.index if tm == team and w < W]
        o["S5"] = False
        if tw:
            q = lead[(team, max(tw))]
            o["S5_qb"] = q
            o["S5"] = (q, W) in outset
        # S2 weather (pregame packet only)
        w = wx.get(r.game_id)
        if w and w["pre"]:
            outdoor = w["roof"] in ("outdoors", "open")
            o["S2_known"] = True
            o["S2"] = bool(outdoor and ((w["wind"] or 0) >= 15 or (w["pop"] or 0) >= 70)) if w["wind"] is not None else False
            o["wx_wind_pre"], o["wx_pop_pre"], o["wx_retrieved_utc"] = w["wind"], w["pop"], w["retrieved_utc"]
        else:
            o["S2_known"], o["S2"] = False, False
        # sensitivity (postgame observed): games.csv wind / pbp weather text
        gr = gi.loc[r.game_id]
        txt = str(wtxt.get(r.game_id, "") or "")
        o["S2_obs_leaky"] = bool(gr.roof in ("outdoors", "open") and ((not pd.isna(gr.wind) and gr.wind >= 15)
                                                                     or re.search(r"\b(rain|snow|showers)\b", txt, re.I)))
        adj = 0.0
        if o["S1"]:
            adj += min(3.0 * s1, 6.0)
        if o["S2"]:
            adj += -3.0 if r.position == "WR" else -2.0
        if o["S3"]:
            adj += 3.0
        if o["S4"]:
            adj += 4.0
        if o["S5"]:
            adj += -4.0
        o["L3_adj"] = float(np.clip(adj, -8, 8))
        adj_s = adj - ((-3.0 if r.position == "WR" else -2.0) if o["S2"] else 0) + (
            (-3.0 if r.position == "WR" else -2.0) if o["S2_obs_leaky"] else 0)
        o["L3_adj_obswx_leaky"] = float(np.clip(adj_s, -8, 8))
        out.append(o)
    L = pd.DataFrame(out).set_index("idx")
    t = t.join(L)
    t["proj_L3"] = t.rec_yds_line + t.L3_adj
    t["proj_L3_obswx_leaky"] = t.rec_yds_line + t.L3_adj_obswx_leaky
    return t


# ----------------------------------------------------------------------------------------------- main
def grade_all(A, sharp_windows=(("W9-12", (9, 12)), ("W8-12", (8, 12)))):
    """All pre-registered comparisons (+ the labelled exploratory depth proxy). Returns (grades df, up mask, down mask)."""
    res = []
    res.append(grade(A, "proj_line", label="FanDuel line (all)"))
    res.append(grade(A, "proj_tier", "proj_line", label="Tiered (frozen) (all)"))
    # ---- layer 1
    c = A[A.cov_factor_nosharp.notna()]
    res.append(grade(c, "proj_tier", "proj_line", label="L1 rows covered (noSharp): tiered"))
    res.append(grade(c, "proj_L1_nosharp", "proj_tier", label="L1 noSharp (2025 opp mix)"))
    for lab, wk in sharp_windows:
        s = A[A.week.between(*wk) & A.cov_factor_sharp.notna() & A.cov_factor_nosharp.notna()]
        res.append(grade(s, "proj_tier", "proj_line", label=f"Sharp ablation {lab}: tiered"))
        res.append(grade(s, "proj_L1_nosharp", "proj_tier", label=f"Sharp ablation {lab}: L1 without Sharp"))
        res.append(grade(s, "proj_L1_sharp", "proj_L1_nosharp", label=f"Sharp ablation {lab}: L1 with Sharp"))
    # ---- EXPLORATORY depth proxy (not pre-registered)
    s = A[A.depth_factor.notna()]
    res.append(grade(s, "proj_tier", "proj_line", label="EXPLORATORY depth proxy rows: tiered"))
    res.append(grade(s, "proj_L1_depth", "proj_tier", label="EXPLORATORY tiered x depth-proxy fit"))
    s = A[A.depth_factor.notna() & A.cov_factor_nosharp.notna()]
    res.append(grade(s, "proj_L1_nosharp_depth", "proj_L1_nosharp", label="EXPLORATORY L1 noSharp + depth proxy"))
    # ---- NGS ablation
    s = A[A.ngs_sep.notna()]
    res.append(grade(s, "proj_tier", "proj_line", label="NGS ablation: tiered (rows with NGS)"))
    res.append(grade(s, "proj_tier_ngs", "proj_tier", label="NGS ablation: tiered + NGS separation"))
    s = A[A.ngs_sep.notna() & A.cov_factor_nosharp.notna()]
    res.append(grade(s, "proj_L1_nosharp", "proj_tier", label="NGS ablation: L1 noSharp without NGS"))
    res.append(grade(s, "proj_L1_nosharp_ngs", "proj_L1_nosharp", label="NGS ablation: L1 noSharp with NGS"))
    # ---- layer 2
    for tag in ("strict", "nv"):
        s = A[A[f"script_factor_{tag}"].notna() & A.pr_player_tgt_share.notna()]
        lab = "strict FanDuel lines w/ pull time" if tag == "strict" else "SENSITIVITY nflverse closing (no pull time)"
        res.append(grade(s, "proj_tier", "proj_line", label=f"L2 [{lab}]: tiered"))
        res.append(grade(s, f"proj_L2_supp_{tag}", "proj_tier", label=f"L2 supp [{lab}]"))
        res.append(grade(s, f"proj_L2_vol_{tag}", "proj_tier", label=f"L2 vol [{lab}]"))
    # ---- layer 3
    up, dn = A.L3_adj >= 3, A.L3_adj <= -3
    res.append(grade(A, "proj_L3", "proj_line", label="L3 line blend (all)", up_mask=up, down_mask=dn))
    f = A[A.L3_adj != 0]
    res.append(grade(f, "proj_L3", "proj_line", label="L3 line blend (fired rows)", up_mask=up, down_mask=dn))
    up2, dn2 = A.L3_adj_obswx_leaky >= 3, A.L3_adj_obswx_leaky <= -3
    res.append(grade(A, "proj_L3_obswx_leaky", "proj_line", label="L3 SENSITIVITY observed weather (leaky)", up_mask=up2, down_mask=dn2))
    for sig in ("S1", "S2", "S3", "S4", "S5"):
        s = A[A[sig]]
        if len(s):
            res.append(grade(s, "proj_L3", "proj_line", label=f"L3 rows with {sig}", up_mask=up, down_mask=dn))
    return pd.DataFrame(res), up, dn


def coverage_meta(A, up, dn):
    return {
                "L1_hist_ge30": int((A.hist_n_targets >= 30).sum()), "L1_nosharp": int(A.cov_factor_nosharp.notna().sum()),
                "L1_sharp": int(A.cov_factor_sharp.notna().sum()),
                "L1_sharp_by_week": A[A.cov_factor_sharp.notna()].week.value_counts().sort_index().to_dict(),
                "sharp_snapshot_used": A.sharp_snapshot.value_counts().to_dict() if "sharp_snapshot" in A else {},
                "NGS": int(A.ngs_sep.notna().sum()), "depth_proxy": int(A.depth_factor.notna().sum()),
                "L2_strict": int(A.script_factor_strict.notna().sum()), "L2_nv": int(A.script_factor_nv.notna().sum()),
                "L2_strict_by_week": A[A.script_factor_strict.notna()].week.value_counts().sort_index().to_dict(),
                "L3_signals": {s: int(A[s].sum()) for s in ("S1", "S2", "S3", "S4", "S5")},
                "L3_S2_known_rows": int(A.S2_known.sum()), "L3_S2_obs_leaky": int(A.S2_obs_leaky.sum()),
                "L3_fired": int((A.L3_adj != 0).sum()), "L3_up_calls": int(up.sum()), "L3_down_calls": int(dn.sum())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "results"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t = pd.read_csv(F.BOX / "tiered_rows.csv")
    g = F.games()
    t["game_id"] = [f"2026_{w:02d}_{x.split('@')[0]}_{x.split('@')[1]}" for w, x in zip(t.week, t.game)]
    t["game_id"] = t.game_id.where(t.game_id.isin(g.game_id), np.nan)
    assert t.game_id.notna().all(), t[t.game_id.isna()].game.unique()
    st, p = F.stats(), F.pbp()
    t["proj_line"] = t.rec_yds_line
    t = layer1(t, g)
    t, cf = layer2(t, g, st, p)
    t = layer3(t, g, st, p)
    A = t
    R, up, dn = grade_all(A)
    R.to_csv(out / "grades.csv", index=False)
    A.to_csv(out / "layer_rows.csv", index=False)
    meta = {"run_et": datetime.now().astimezone().strftime("%Y-%m-%d %I:%M %p %Z"), "n_rows": len(A),
            "L2_ols_by_week_strict": cf, "coverage": coverage_meta(A, up, dn)}
    json.dump(meta, open(out / "meta.json", "w"), indent=1, default=str)
    pd.set_option("display.width", 250)
    print(R[["label", "n", "mae", "med_ae", "line_mae_same_rows", "hi_alt_n", "hi_alt_hits", "hi_alt_rate", "hi_alt_ci_lo",
             "hi_alt_ci_hi", "base_rate_same_rows", "mae_diff_vs_ref", "mae_diff_ci_lo", "mae_diff_ci_hi"]].round(3).to_string())
    print(json.dumps(meta["coverage"], indent=1, default=str))


if __name__ == "__main__":
    main()
