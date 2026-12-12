"""End-to-end post-game review + walk-forward learning run.

    python -m postgame_review.run --out research/postgame_review_2026-12-06

Steps: grade -> attribute -> features -> walk-forward learn -> score (OOS 2026)
-> lessons (what held up, what did not) -> decision layer (dev-chosen thresholds,
eval on later weeks) -> spread/total -> weekly review markdown.

Dev/eval: everything 2025 wk10-18 and 2026 wk4-7 is "dev" (used to choose the
decision thresholds); 2026 wk8-12 is "eval" and is never used to choose anything.
The learner itself is walk-forward on every week (fit on weeks < w only).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import attribute as AT
from . import boxscore as B
from . import data as D
from . import decide as DC
from . import evaluate as EV
from . import features as FE
from . import grade as GR
from . import learn as L

DEV_MAX_ORD = 202607
ACTIONS = ("TAKE_OVER", "TAKE_UNDER", "STEP_UP")
EV_GRID = (0.0, 0.05, 0.10, 0.15, 0.20)


def build_all():
    G = GR.build()
    Q = dict(zip(range(len(G)), G.q))
    A = AT.attribute(G.drop(columns=["q"]))
    F = FE.build(A)
    assert (F.game_id.values == G.game_id.values).all() and (F.player_id.values == G.player_id.values).all()
    W, C = L.walk_forward(F, log_coefs=True)
    W = L.apply_adj(W, Q)
    return G, Q, W, C


def fast_adj_med(W):
    k = W.market.map(FE.K)
    return np.where(W.market == "anytime_td", np.clip(W.proj_med + W.adj, .01, .95),
                    np.clip((W.proj_med + k) * np.exp(W.adj) - k, 0, None))


def lessons(F: pd.DataFrame, W: pd.DataFrame, C: pd.DataFrame) -> pd.DataFrame:
    """Per feature group x market: does adding the group help OOS (2026), with a bootstrap CI over games?"""
    full = W.assign(adj_med=fast_adj_med(W))
    oos = (full.season == 2026) & full.played.astype(bool)
    rows = []
    stab = EV.coef_stability(C, L.feature_cols())
    for g, cols in FE.GROUPS.items():
        Wd, _ = L.walk_forward(F, drop_groups=(g,))
        Wd = Wd.assign(adj_med=fast_adj_med(Wd))
        for mk in L.CONT:
            m = oos & (full.market == mk)
            if not m.any() or (mk == "pass_yds" and g in ("zone_fit", "market_gap")) or (mk not in ("rec_yds", "receptions") and g == "zone_fit") \
                    or (mk in ("pass_yds", "combined_yds", "anytime_td") and g == "market_gap"):
                continue
            a = full[m]
            if mk == "anytime_td":
                e_full = (a.actual - a.adj_med) ** 2
                e_drop = (a.actual - Wd.loc[m, "adj_med"]) ** 2
            else:
                e_full = (a.actual - a.adj_med).abs()
                e_drop = (a.actual - Wd.loc[m, "adj_med"]).abs()
            d = pd.DataFrame({"game_id": a.game_id, "v": (e_drop - e_full).values})
            gain = float(d.v.mean())
            lo, hi = EV.boot_ci(d, lambda x: x.v.mean())
            s = stab[(stab.market == mk) & stab.feature.isin(cols)]
            # readable effect for the main feature: coefficient per unit of the raw feature
            main = cols[0]
            cl = C[(C.market == mk) & (C.ord >= 202604)]
            eff = float((cl[main] / cl[f"sd_{main}"]).mean()) if main in cl and len(cl) else np.nan
            verdict = "HELD UP" if lo > 0 else ("HURT" if hi < 0 else "NOT PROVEN")
            rows.append(dict(group=g, market=mk, n=int(m.sum()), oos_gain=gain, ci_lo=lo, ci_hi=hi,
                             sign_stable=float(s.same_sign_share.min()) if len(s) else np.nan,
                             effect_per_unit=eff, verdict=verdict))
    return pd.DataFrame(rows)


def choose_thresholds(Dc_by_ev: dict) -> dict:
    """Per action, the EV floor with the best dev ROI (min 30 dev bets); None = action switched off."""
    out = {}
    for act in ACTIONS:
        best = None
        for ev, Dc in Dc_by_ev.items():
            d = Dc[(Dc.action == act) & ((Dc.season * 100 + Dc.week) <= DEV_MAX_ORD) & Dc.win.notna()]
            if len(d) < 30:
                continue
            roi = d.profit.mean()
            if best is None or roi > best[1]:
                best = (ev, roi, len(d))
        out[act] = None if best is None or best[1] <= 0 else dict(ev_min=best[0], dev_roi=best[1], dev_n=best[2])
    return out


def decide_frozen(W, Q, lad, thr):
    """Run once with the loosest floor, then keep each row only if its action's own floor is met."""
    Dc = DC.decide(W, Q, lad, ev_min=0.0, alt_p_min=0.25)
    keep = []
    for r in Dc.itertuples():
        t = thr.get(r.action)
        keep.append(r.action != "PASS" and t is not None and r.ev >= t["ev_min"])
    Dc["final_action"] = np.where(keep, Dc.action, "PASS")
    return Dc


def team_block(F, W):
    e = D.engines()
    tp = e[e.market == "team_points"].copy()
    tp["proj_pts"] = [float(np.median(q)) for q in tp.mc_q]
    tg = pd.concat([B.team_games(s) for s in (2025, 2026)])
    tg["ord"] = AT.order(tg.season, tg.week)
    tg = tg.merge(tp[["game_id", "team", "proj_pts"]], on=["game_id", "team"], how="inner")
    T = L.walk_forward_team(L.team_features(W, tg))
    out = {}
    o = T[T.season == 2026]
    for mk in ("spread", "total"):
        d = o[o.market == mk]
        res = np.sign(d.actual - d.line)
        m = res != 0
        out[mk] = dict(n=int(m.sum()), mae_engine=float((d.actual - d.proj_med).abs().mean()),
                       mae_learned=float((d.actual - d.adj_med).abs().mean()), mae_line=float((d.actual - d.line).abs().mean()),
                       side_hit_engine=float((np.sign(d.proj_med - d.line) == res)[m].mean()),
                       side_hit_learned=float((np.sign(d.adj_med - d.line) == res)[m].mean()))
    return T, out


def weekly_review_md(W: pd.DataFrame, season: int, week: int, names: dict) -> str:
    d = W[(W.season == season) & (W.week == week) & W.played.astype(bool)]
    lines = [f"# Post-game review: {season} week {week}", "",
             "Every projection graded vs outcome and book. 'Why' = biggest error component, then the game facts behind it.", ""]
    for mk in ("rec_yds", "receptions", "rush_yds", "pass_yds", "combined_yds"):
        x = d[d.market == mk]
        if x.empty:
            continue
        lines += [f"## {mk}", "", f"- graded: {len(x)}, engine MAE {x.err.abs().mean():.1f}, learned MAE {(x.actual - x.adj_med).abs().mean():.1f}"]
        L_ = x[x.line.notna() & x.over_hit.notna()]
        if len(L_):
            lines.append(f"- with a FanDuel line: {len(L_)}, book MAE {(L_.actual - L_.line).abs().mean():.1f}, "
                         f"learned side hit {np.mean(np.where(L_.adj_p_over >= .5, L_.over_hit, 1 - L_.over_hit)):.0%}")
        lines += ["", "| player | team | engine | learned | line | actual | result | why |", "|---|---|---:|---:|---:|---:|---|---|"]
        top = x.reindex(x.err.abs().sort_values(ascending=False).index).head(8)
        for r in top.itertuples():
            ln = "" if r.line != r.line else f"{r.line:g}"
            lines.append(f"| {names.get(r.player_id, r.player_id)} | {r.team} | {r.proj_med:.0f} | {r.adj_med:.0f} | {ln} | {r.actual:.0f} | {r.outcome_class} | {r.reasons.replace(';', ', ')} |")
        lines.append("")
    return "\n".join(lines)


def player_names():
    n = {}
    for s in (2025, 2026):
        r = D.roster(s)
        n.update(dict(zip(r.gsis_id, r.full_name)))
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="research/postgame_review_2026-12-06")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    G, Q, W, C = build_all()
    names = player_names()
    W["player"] = W.player_id.map(names)

    # 1. structured attribution store (one row per graded projection)
    keep = ["season", "week", "game_id", "team", "opp", "player_id", "player", "posg", "market", "proj_med", "proj_p10", "proj_p90",
            "line", "line_src", "nv_over", "p_over", "actual", "err", "outcome_class", "vol_proj", "vol_act", "vol_effect",
            "eff_effect", "component", "driver", "reasons", "script_resid", "exp_margin", "team_volume_delta", "snap_delta",
            "share_delta", "absent_tgt_share", "absent_car_share", "qb_change", "def_collapse_z", "big_play", "drops",
            "weather_bad", "early_exit", "y", "adj", "adj_med", "adj_p_over"] + [c for g in FE.GROUPS.values() for c in g]
    W[keep].to_csv(out / "attributions_graded.csv.gz", index=False, float_format="%.4f")
    C.to_csv(out / "learner_refits.csv", index=False, float_format="%.5f")

    # 2. OOS scores
    oos = W[(W.season == 2026) & W.played.astype(bool)]
    scores = {mk: EV.score_market(oos[oos.market == mk]) for mk in L.CONT}

    # 3. lessons
    Ls = lessons(W, W, C)
    Ls.to_csv(out / "lessons.csv", index=False, float_format="%.4f")

    # 4. why tables (2026)
    why = oos[oos.market.isin(["rec_yds", "rush_yds", "receptions", "pass_yds", "combined_yds"])]
    why_tab = (why.groupby(["market", "outcome_class", "driver"]).size().rename("n").reset_index()
               .sort_values(["market", "outcome_class", "n"], ascending=[True, True, False]))
    why_tab.to_csv(out / "why_tables_2026.csv", index=False)

    # 5. decisions
    lad = DC.ladders_with_ids(D.fd_alt_ladders(), D.name_to_id())
    Wd = W[W.line.notna()]
    by_ev = {ev: DC.decide(Wd, Q, lad, ev_min=ev) for ev in EV_GRID}
    thr = choose_thresholds(by_ev)
    Dc = decide_frozen(Wd, Q, lad, thr)
    Dc["player"] = Dc.player_id.map(names)
    Dc.to_csv(out / "decisions_2025_2026.csv.gz", index=False, float_format="%.4f")
    ordv = Dc.season * 100 + Dc.week
    dec_sum = {}
    for nm, m in (("dev", ordv <= DEV_MAX_ORD), ("eval_2026_wk8_12", ordv >= 202608)):
        s = DC.summarize(Dc[m].assign(action=Dc.final_action))
        dec_sum[nm] = s.to_dict("records")
    raw = DC.decide(Wd[Wd.season == 2026], Q, lad, ev_min=0.05, use_adj=False)
    dec_sum["engine_only_no_learning_ev5_eval"] = DC.summarize(raw[raw.week >= 8]).to_dict("records")

    # 6. spreads / totals
    T, team_scores = team_block(W, W)
    T[["season", "week", "game_id", "team", "opp", "market", "proj_med", "adj_med", "line", "actual"]].to_csv(out / "team_markets.csv", index=False)

    # 7. weekly review sample (latest week)
    (out / "weekly_review_2026_w12.md").write_text(weekly_review_md(W, 2026, 12, names))

    summary = dict(markets=scores, team_markets=team_scores, thresholds=thr, decisions=dec_sum,
                   n_rows=len(W), seasons_weeks="2025 wk10-18 + 2026 wk4-12 (engine rows); 2026 wk1-3 used only as history")
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=lambda x: None if x != x else float(x)))
    print(json.dumps(summary, indent=1, default=lambda x: None if x != x else float(x))[:6000])
    print(Ls.round(3).to_string())
    return W, Dc, Ls


if __name__ == "__main__":
    main()
