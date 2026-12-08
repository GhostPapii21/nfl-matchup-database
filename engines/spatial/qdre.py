"""QDRE: quarterback defensive-response layer for the spatial engine (Equations H, M, N, O, Q, S + coverage).

Component tests are chronological walk-forward: for each evaluation week, every statistic is rebuilt from ledger rows
with game_date < that week's first kickoff. Development block (choose shrinkage only here): 2025 wks 10-18.
Final evaluation block (looked at once with dev-chosen settings): 2026 wks 4-12. Coverage features use PRIOR-SEASON
charting only (2024 charting for 2025 games, 2025 charting for 2026 games) because 2026 coverage is not published.

Pressure everywhere in the predictive layer = `pressure_proxy` (sack | qb_hit), the only pressure signal that exists in
every season (measured NGS pressure stops after 2025). Sacks imply proxy pressure, so P(sack | clean) = 0 by
construction; that is a definition, not a fitted effect.

    Eq M   pi_g   = expit(logit p_L + [logit p_off - logit p_L] + [logit p_def - logit p_L])     (shrunk rates, k_m)
    Eq N   P(o)   = pi_g P(o | pressured, QB) + (1 - pi_g) P(o | clean, QB),  o in {sack, scramble, throwaway, pass}
                    QB conditional rates shrunk to league conditional rates with k_n pseudo-dropbacks
    Eq S   P(z|.) proportional to P_A(z) * sum_s w_s r_s(z),   r_s = P(z|s)/P(z) (league, optionally QB-shrunk)
                    s = pressure (w from Eq M via Bayes on targets), blitz (w = opponent blitz rate),
                    coverage man/zone (w = opponent prior-season man rate)
    Eq O   P(pos)  proportional to team_share(pos) * (opp_allowed_ratio(pos))^beta (shrunk, k_o)
Each component is kept only if it beats its baseline on the dev block AND does not lose on the eval block.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.special import expit, logit

from .charting import ledger
from .fit import DirParams, QBGames, league_prior, qb_direction
from .zones import NZ, ZONES

DEV = [(2025, w) for w in range(10, 19)]
EVAL = [(2026, w) for w in range(4, 13)]
OUTS = ("sack", "scramble", "throwaway", "pass")
EPS = 1e-9


def week_cutoffs(L, blocks):
    g = L.groupby(["season", "week"]).game_date.min()
    return [(s, w, g.loc[(s, w)]) for s, w in blocks if (s, w) in g.index]


def _decay_w(dates, cutoff, half_life):
    age = (pd.Timestamp(cutoff) - pd.to_datetime(dates)).dt.days.values
    return 0.5 ** (age / half_life)


def _shrunk_rate(df, key, y, w, prior, k):
    s = df.assign(_w=w, _wy=w * df[y]).groupby(key)[["_w", "_wy"]].sum()
    return (s._wy + k * prior) / (s._w + k)


# ------------------------------------------------------------------------------------------- Eq M
@dataclass
class MParams:
    k: float = 150.0
    half_life: float = 240.0
    off: str = "qb_id"       # offense entity: QB (pressure is partly QB-driven) or posteam


def pressure_model(H: pd.DataFrame, cutoff: str, p: MParams):
    H = H[(H.game_date >= (pd.Timestamp(cutoff) - pd.Timedelta(days=730)).strftime("%Y-%m-%d"))]
    w = _decay_w(H.game_date, cutoff, p.half_life)
    lg = float(np.average(H.pressure_proxy, weights=w))
    off = _shrunk_rate(H, p.off, "pressure_proxy", w, lg, p.k)
    de = _shrunk_rate(H, "defteam", "pressure_proxy", w, lg, p.k)
    return lg, off.to_dict(), de.to_dict()


def predict_pressure(lg, off, de, off_ids, def_ids, use_off=True, use_def=True):
    a = logit(np.clip(lg, EPS, 1 - EPS))
    lo = np.array([logit(np.clip(off.get(o, lg), EPS, 1 - EPS)) - a for o in off_ids]) if use_off else 0.0
    ld = np.array([logit(np.clip(de.get(d, lg), EPS, 1 - EPS)) - a for d in def_ids]) if use_def else 0.0
    return expit(a + lo + ld)


# ------------------------------------------------------------------------------------------- Eq N
def outcome_tables(H: pd.DataFrame, cutoff: str, k: float, half_life: float = 365.0):
    H = H[H.outcome.isin(("sack", "scramble", "throwaway", "target", "untargeted"))].copy()
    H["o"] = H.outcome.replace({"target": "pass", "untargeted": "pass"})
    w = _decay_w(H.game_date, cutoff, half_life)
    H = H.assign(_w=w)
    tabs = {}
    for s in (0, 1):
        x = H[H.pressure_proxy == s]
        lgc = x.groupby("o")._w.sum().reindex(OUTS, fill_value=0.0)
        lgc = (lgc + 0.5) / (lgc.sum() + 0.5 * len(OUTS))
        q = x.pivot_table(index="qb_id", columns="o", values="_w", aggfunc="sum").reindex(columns=OUTS, fill_value=0).fillna(0)
        post = (q.values + k * lgc.values[None, :]) / (q.values.sum(1, keepdims=True) + k)
        tabs[s] = (lgc.values, dict(zip(q.index, post)))
    return tabs


def predict_outcomes(tabs, qb_ids, pi, matchup=True, pi_const=None):
    out = []
    for q, p in zip(qb_ids, pi):
        pp = p if matchup else pi_const
        r1 = tabs[1][1].get(q, tabs[1][0])
        r0 = tabs[0][1].get(q, tabs[0][0])
        out.append(pp * r1 + (1 - pp) * r0)
    return np.vstack(out)


# ------------------------------------------------------------------------------------------- Eq S
def zone_ratio(T: pd.DataFrame, col: str, w, alpha=20.0):
    """League r_s(z) = P(z|s)/P(z) with additive smoothing; returns {value: r[13]}."""
    base = np.bincount(T.zone.values, weights=w, minlength=NZ) + alpha / NZ
    base = base / base.sum()
    out = {}
    for v, x in T.assign(_w=w).groupby(col):
        c = np.bincount(x.zone.values, weights=x._w.values, minlength=NZ) + alpha * base
        out[v] = (c / c.sum()) / base
    return out


def qb_zone_ratio(T, col, w, league_r, k):
    """QB-specific r_s shrunk to league r_s with k pseudo-targets: {(qb, v): r}."""
    out = {}
    T = T.assign(_w=w)
    for (q, v), x in T.groupby(["qb_id", col]):
        if v not in league_r:
            continue
        qb_all = T[T.qb_id == q]
        base = np.bincount(qb_all.zone.values, weights=qb_all._w.values, minlength=NZ) + 1.0
        base = base / base.sum()
        c = np.bincount(x.zone.values, weights=x._w.values, minlength=NZ)
        n = c.sum()
        emp = (c + 1e-3) / (n + 1e-3 * NZ) / base
        out[(q, v)] = (n * emp + k * league_r[v]) / (n + k)
    return out


def _norm_rows(M):
    return M / M.sum(1, keepdims=True)


# ------------------------------------------------------------------------------------------- runner
def _boot(diff_by_game: pd.Series, B=2000, seed=7):
    rng = np.random.default_rng(seed)
    v = diff_by_game.values
    idx = rng.integers(0, len(v), (B, len(v)))
    m = v[idx].mean(1)
    return {"mean": float(v.mean()), "ci90": [float(np.quantile(m, .05)), float(np.quantile(m, .95))], "games": int(len(v))}


def run_block(blocks, grid=None, chosen=None):
    L = ledger()
    L = L[L.qb_id.notna()]
    res = {"M": [], "N": [], "S": [], "O": []}
    cut = week_cutoffs(L, blocks)
    qg_cache = {}
    for season, week, cutoff in cut:
        H = L[L.game_date < cutoff]
        G = L[(L.season == season) & (L.week == week)]
        # ---------------- Eq M (per dropback, Brier + log loss)
        for mp in (grid or {}).get("M", [chosen["M"]] if chosen else []):
            lg, off, de = pressure_model(H, cutoff, mp)
            y = G.pressure_proxy.values
            for lab, uo, ud in (("league", False, False), ("off_only", True, False), ("def_only", False, True), ("off_def", True, True)):
                p = predict_pressure(lg, off, de, G[mp.off].values, G.defteam.values, uo, ud)
                ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
                res["M"].append(pd.DataFrame({"params": str(mp.__dict__), "model": lab, "game_id": G.game_id.values,
                                              "ll": ll, "brier": (p - y) ** 2}))
        # ---------------- Eq N (per dropback outcome)
        mp = chosen["M"] if chosen else MParams()
        lg, off, de = pressure_model(H, cutoff, mp)
        Gd = G[G.outcome.isin(("sack", "scramble", "throwaway", "target", "untargeted"))]
        yo = Gd.outcome.replace({"target": "pass", "untargeted": "pass"}).map({o: i for i, o in enumerate(OUTS)}).values
        pi = predict_pressure(lg, off, de, Gd[mp.off].values, Gd.defteam.values)
        pi_q = predict_pressure(lg, off, de, Gd[mp.off].values, Gd.defteam.values, True, False)
        for kn in (grid or {}).get("N", [chosen["N"]] if chosen else []):
            tabs = outcome_tables(H, cutoff, kn)
            # baseline: QB unconditional outcome mix (what sp/DOOE carry today: QB scramble pool, no sack/throwaway)
            Hh = H[H.outcome.isin(("sack", "scramble", "throwaway", "target", "untargeted"))]
            Hh = Hh.assign(o=Hh.outcome.replace({"target": "pass", "untargeted": "pass"}))
            lgc = Hh.o.value_counts().reindex(OUTS, fill_value=0).values + 0.5
            lgc = lgc / lgc.sum()
            q = Hh.pivot_table(index="qb_id", columns="o", values="game_id", aggfunc="size").reindex(columns=OUTS, fill_value=0).fillna(0)
            qpost = {a: (r + kn * lgc) / (r.sum() + kn) for a, r in zip(q.index, q.values)}
            base = np.vstack([qpost.get(a, lgc) for a in Gd.qb_id.values])
            cand_q = predict_outcomes(tabs, Gd.qb_id.values, pi_q)
            cand = predict_outcomes(tabs, Gd.qb_id.values, pi)
            for lab, P in (("qb_unconditional", base), ("qb_x_pressure_offonly", cand_q), ("qb_x_matchup_pressure", cand)):
                ll = -np.log(np.clip(P[np.arange(len(yo)), yo], EPS, 1))
                res["N"].append(pd.DataFrame({"params": f"k={kn}", "model": lab, "game_id": Gd.game_id.values, "ll": ll}))
        # ---------------- Eq S (target zone) and Eq O (position)
        T = H[H.outcome == "target"]
        Tg = G[G.outcome == "target"]
        key = (season, week)
        tg_hist = T.rename(columns={})[["game_id", "posteam", "passer_player_id", "defteam", "game_date", "season", "zone"]]
        if key not in qg_cache:
            qg_cache[key] = QBGames(tg_hist.assign(passer_player_id=tg_hist.passer_player_id))
        qg = qg_cache[key]
        dp = DirParams(lam=0.0, kappa=400, team_kappa=60.0, rho_team=1.0, sigma_season=0.5, prior="league")
        league = league_prior(tg_hist, cutoff)
        w = _decay_w(T.game_date, cutoff, 365.0)
        r_pr = zone_ratio(T, "pressure_proxy", w)
        Tb = T[T.blitz.notna()]
        r_bl = zone_ratio(Tb, "blitz", _decay_w(Tb.game_date, cutoff, 365.0))
        prev = T[(T.season == season - 1) & (T.man_zone != "unknown")]
        r_mz = zone_ratio(prev, "man_zone", np.ones(len(prev))) if len(prev) else {}
        # opponent tendencies (pregame)
        Hb = H[H.blitz.notna()]
        bw = _decay_w(Hb.game_date, cutoff, 240.0)
        lg_b = float(np.average(Hb.blitz, weights=bw))
        opp_blitz = _shrunk_rate(Hb, "defteam", "blitz", bw, lg_b, 150.0).to_dict()
        Hp = H[(H.season == season - 1) & (H.man_zone != "unknown")]
        opp_man = Hp.groupby("defteam").man_zone.apply(lambda s: (s == "man").mean()).to_dict()
        lg_man = float((Hp.man_zone == "man").mean()) if len(Hp) else np.nan
        # P(pressure | target) by Bayes from Eq M + league P(target | s)
        lgM, offM, deM = pressure_model(H, cutoff, mp)
        Hd = H[H.outcome.isin(("sack", "scramble", "throwaway", "target", "untargeted"))]
        pt1 = (Hd[Hd.pressure_proxy == 1].outcome == "target").mean()
        pt0 = (Hd[Hd.pressure_proxy == 0].outcome == "target").mean()
        for kq in (grid or {}).get("S", [chosen["S"]] if chosen else []):
            q_bl = qb_zone_ratio(Tb, "blitz", _decay_w(Tb.game_date, cutoff, 365.0), r_bl, kq) if kq < 1e8 else {}
            q_mz = qb_zone_ratio(prev, "man_zone", np.ones(len(prev)), r_mz, kq) if (kq < 1e8 and len(prev)) else {}
            rows = []
            for (gid, team, qb, opp), x in Tg.groupby(["game_id", "posteam", "passer_player_id", "defteam"]):
                PA, _ = qb_direction(qg, qb, team, season, cutoff, league, dp)
                pi_db = float(predict_pressure(lgM, offM, deM, [qb if mp.off == "qb_id" else team], [opp])[0])
                pi_t = pi_db * pt1 / (pi_db * pt1 + (1 - pi_db) * pt0)
                mix_pr = pi_t * r_pr[1] + (1 - pi_t) * r_pr[0]
                b = opp_blitz.get(opp, lg_b)
                rb1 = q_bl.get((qb, 1.0), r_bl.get(1.0)); rb0 = q_bl.get((qb, 0.0), r_bl.get(0.0))
                mix_bl = b * rb1 + (1 - b) * rb0
                cands = {"A_baseline": PA, "S_pressure": PA * mix_pr, "S_blitz": PA * mix_bl,
                         "S_pressure_blitz": PA * mix_pr * mix_bl}
                if r_mz and opp in opp_man:
                    m = opp_man[opp]
                    rm1 = q_mz.get((qb, "man"), r_mz["man"]); rm0 = q_mz.get((qb, "zone"), r_mz["zone"])
                    mix_mz = m * rm1 + (1 - m) * rm0
                    # remove league-average coverage mix so only the opponent's deviation tilts the QB's own baseline
                    base_mz = lg_man * rm1 + (1 - lg_man) * rm0
                    cands["S_coverage"] = PA * mix_mz / base_mz
                    cands["S_all"] = PA * mix_pr * mix_bl * mix_mz / base_mz
                z = x.zone.values
                for lab, P in cands.items():
                    P = P / P.sum()
                    rows.append(pd.DataFrame({"params": f"kq={kq}", "model": lab, "game_id": gid,
                                              "ll": -np.log(np.clip(P[z], EPS, 1))}))
            res["S"] += rows
        # ---------------- Eq O position allocation
        T3 = T[T.rec_pos.isin(("WR", "TE", "RB"))]
        G3 = Tg[Tg.rec_pos.isin(("WR", "TE", "RB"))]
        POS = ["WR", "TE", "RB"]
        wt = _decay_w(T3.game_date, cutoff, 120.0)
        lgp = T3.assign(_w=wt).groupby("rec_pos")._w.sum().reindex(POS).values
        lgp = lgp / lgp.sum()
        tm = T3.assign(_w=wt).pivot_table(index="posteam", columns="rec_pos", values="_w", aggfunc="sum").reindex(columns=POS, fill_value=0).fillna(0)
        team_sh = {t: (r + 30 * lgp) / (r.sum() + 30) for t, r in zip(tm.index, tm.values)}
        # defense allowed ratio: observed allowed share vs share those offenses normally get (pregame, decayed)
        ex = np.vstack([team_sh.get(t, lgp) for t in T3.posteam.values])
        oh = (T3.rec_pos.to_numpy(dtype=object)[:, None] == np.array(POS)[None, :]).astype(float)
        dfr = pd.DataFrame(np.hstack([oh * wt[:, None], ex * wt[:, None]]), columns=[f"o{p}" for p in POS] + [f"e{p}" for p in POS])
        dfr["defteam"] = T3.defteam.values
        sd = dfr.groupby("defteam").sum()
        for ko, beta in (grid or {}).get("O", [chosen["O"]] if chosen else []):
            rat = {d: ((r[[f"o{p}" for p in POS]].values + ko * r[[f"e{p}" for p in POS]].values / max(r[[f"e{p}" for p in POS]].values.sum(), 1e-9))
                       / (r[[f"e{p}" for p in POS]].values + ko * r[[f"e{p}" for p in POS]].values / max(r[[f"e{p}" for p in POS]].values.sum(), 1e-9)))
                   for d, r in sd.iterrows()}
            yi = G3.rec_pos.map({p: i for i, p in enumerate(POS)}).values
            B = np.vstack([team_sh.get(t, lgp) for t in G3.posteam.values])
            R = np.vstack([rat.get(d, np.ones(3)) for d in G3.defteam.values]) ** beta
            C = _norm_rows(B * R)
            for lab, P in (("team_share", B), ("team_x_def_allowed", C)):
                res["O"].append(pd.DataFrame({"params": f"k={ko},beta={beta}", "model": lab, "game_id": G3.game_id.values,
                                              "ll": -np.log(np.clip(P[np.arange(len(yi)), yi], EPS, 1))}))
        print(f"  {season} wk{week} done", flush=True)
    return {k: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for k, v in res.items()}


def summarize(res, baselines):
    out = {}
    for eq, df in res.items():
        if df.empty:
            continue
        o = {}
        for prm, d in df.groupby("params"):
            tab = d.groupby("model").ll.mean().to_dict()
            gb = d.groupby(["model", "game_id"]).ll.sum().unstack(0)
            nb = d.groupby(["model", "game_id"]).ll.size().unstack(0)
            b = baselines[eq]
            comp = {}
            for m in gb.columns:
                if m == b:
                    continue
                diff = (gb[b] - gb[m]) / nb[b].mean()        # >0 means candidate better (nats per item, per game)
                comp[m] = _boot(diff.dropna())
            o[prm] = {"mean_logloss": tab, "n": int(nb.iloc[:, 0].sum()), "gain_vs_" + b: comp}
            if "brier" in d:
                o[prm]["brier"] = d.groupby("model").brier.mean().to_dict()
        out[eq] = o
    return out


BASE = {"M": "league", "N": "qb_unconditional", "S": "A_baseline", "O": "team_share"}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    grid = {"M": [MParams(k, h, o) for k in (50, 150, 400) for h in (120, 365) for o in ("qb_id", "posteam")],
            "N": [50.0, 150.0, 400.0], "S": [50.0, 200.0, 1e9], "O": [(k, b) for k in (50.0, 200.0) for b in (0.5, 1.0)]}
    print("dev block", flush=True)
    dev = summarize(run_block(DEV, grid=grid), BASE)
    json.dump(dev, open(os.path.join(a.out, "dev.json"), "w"), indent=1, default=str)
    # choose on dev: best mean log loss for the full candidate of each equation
    def pick(eq, model):
        best = min(dev[eq].items(), key=lambda kv: kv[1]["mean_logloss"].get(model, 9e9))
        return best[0]
    chosen_s = {"M": pick("M", "off_def"), "N": pick("N", "qb_x_matchup_pressure"), "S": pick("S", "S_coverage"),
                "O": pick("O", "team_x_def_allowed")}
    mp = [m for m in grid["M"] if str(m.__dict__) == chosen_s["M"]][0]
    chosen = {"M": mp, "N": float(chosen_s["N"].split("=")[1]), "S": float(chosen_s["S"].split("=")[1]),
              "O": tuple(float(v.split("=")[1]) for v in chosen_s["O"].split(","))}
    print("chosen", chosen, flush=True)
    ev = summarize(run_block(EVAL, chosen=chosen), BASE)
    json.dump({"chosen_on_dev": chosen_s, "eval": ev}, open(os.path.join(a.out, "eval.json"), "w"), indent=1, default=str)
    print(json.dumps({"chosen_on_dev": chosen_s, "eval": ev}, indent=1, default=str)[:6000])


if __name__ == "__main__" and not os.environ.get("QDRE_DOOE"):
    main()


# ------------------------------------------------------------------------------------------- duplicate check vs DOOE
def compare_dooe(blocks, kn=50.0, mp: MParams | None = None):
    """DOOE Eq D already models {target, untargeted, sack, scramble} with QB/offense/defense effects. Before QDRE-N
    may enter any simulation it must beat DOOE Eq D on the same dropbacks (3-class: pass / sack / scramble), else it
    would be a duplicate adjustment."""
    from engines.dooe import data as DD, models as DM
    mp = mp or MParams(k=50, half_life=365, off="qb_id")
    L = ledger()
    L = L[L.qb_id.notna()]
    rows = []
    for season, week, cutoff in week_cutoffs(L, blocks):
        H = L[L.game_date < cutoff]
        G = L[(L.season == season) & (L.week == week)]
        nxt = (pd.Timestamp(cutoff) + pd.Timedelta(days=6)).strftime("%Y-%m-%d")
        P = DM.fit(cutoff, use_personnel=False)
        S = DD.scrimmage(nxt, cutoff)
        B = S[S.is_db & S.dbout.isin(DD.DB_OUT)].copy()
        Xb = DM.feat_db(B.down, B.ydstogo, B.yardline_100, B.margin, B.game_seconds_remaining, B.half_seconds_remaining, B.qtr)
        gb = {"qb": P.dbout.level_index("qb", B.passer_player_id.fillna(B.rusher_player_id).astype(str).values),
              "off": P.dbout.level_index("off", (B.posteam.astype(str) + "_" + B.season.astype(str)).values)}
        if "def" in P.dbout.groups_meta:
            gb["def"] = P.dbout.level_index("def", (B.defteam.astype(str) + "_" + B.season.astype(str)).values)
        pr = P.dbout.proba(Xb, gb)
        d3 = np.column_stack([pr[:, 0] + pr[:, 1], pr[:, 2], pr[:, 3]])
        B["play_id"] = B.play_id.astype(float)
        dd = pd.DataFrame(d3, columns=["d_pass", "d_sack", "d_scr"])
        dd["game_id"], dd["play_id"] = B.game_id.values, B.play_id.values
        lg, off, de = pressure_model(H, cutoff, mp)
        tabs = outcome_tables(H, cutoff, kn)
        Gd = G[G.outcome.isin(("sack", "scramble", "throwaway", "target", "untargeted"))].copy()
        pi = predict_pressure(lg, off, de, Gd[mp.off].values, Gd.defteam.values)
        q = predict_outcomes(tabs, Gd.qb_id.values, pi)
        Gd["q_pass"], Gd["q_sack"], Gd["q_scr"] = q[:, 2] + q[:, 3], q[:, 0], q[:, 1]
        m = Gd.merge(dd, on=["game_id", "play_id"], how="inner")
        y = m.outcome.map({"sack": 1, "scramble": 2}).fillna(0).astype(int).values
        for lab, cols in (("dooe_eqD", ["d_pass", "d_sack", "d_scr"]), ("qdre_N", ["q_pass", "q_sack", "q_scr"])):
            M3 = m[cols].values
            M3 = M3 / M3.sum(1, keepdims=True)
            rows.append(pd.DataFrame({"params": "3class", "model": lab, "game_id": m.game_id.values,
                                      "ll": -np.log(np.clip(M3[np.arange(len(y)), y], EPS, 1))}))
        M3 = 0.5 * m[["d_pass", "d_sack", "d_scr"]].values + 0.5 * m[["q_pass", "q_sack", "q_scr"]].values
        rows.append(pd.DataFrame({"params": "3class", "model": "avg_50_50", "game_id": m.game_id.values,
                                  "ll": -np.log(np.clip(M3[np.arange(len(y)), y], EPS, 1))}))
        print(f"  dooe compare {season} wk{week}: {len(m)} dropbacks", flush=True)
    return summarize({"N_vs_DOOE": pd.concat(rows, ignore_index=True)}, {"N_vs_DOOE": "dooe_eqD"})


if __name__ == "__main__" and os.environ.get("QDRE_DOOE"):
    import sys
    out = sys.argv[-1]
    r = {"dev": compare_dooe(DEV), "eval": compare_dooe(EVAL)}
    json.dump(r, open(out, "w"), indent=1, default=str)
    print(json.dumps(r, indent=1, default=str))
