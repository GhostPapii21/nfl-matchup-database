"""Held-out checks: do the team / quarter trends this package reports carry signal for the NEXT game?

Dev seasons 2018-2023 (fit), held-out 2024-2026 (score). Every feature for a game uses only that
team's earlier games in the same season (known before kickoff). Targets are graded against the
closing line where one exists, so a trend only "holds" if it adds to what the market already priced.

    python -m analytics.week_intel.validate --out research/week_intel_2026-12-20/validation.json
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from analytics.week_intel import data, quarters, team

DEV = list(range(2018, 2024))
HELD = [2024, 2025, 2026]
MIN_PRIOR = 4


def frame() -> pd.DataFrame:
    tg = data.team_games(pd.Timestamp("2100-01-01", tz="UTC"), seasons=range(2018, 2027))
    tg = tg[tg.game_type == "REG"]
    tg = team.opponent_adjusted(tg)
    t = quarters.team_quarters(tg)
    t = t[t.has_periods].sort_values(["team", "season", "kickoff_ts"]).copy()
    t["ats"] = team.ats_flags(t.margin, t.team_spread)
    t["ou"] = team.ou_flags(t.game_total, t.total_line)
    t["ats_w"] = (t.ats == 1).astype(float).where(t.ats.notna() & (t.ats != 0))
    t["ou_w"] = (t.ou == 1).astype(float).where(t.ou.notna() & (t.ou != 0))
    t["implied_pts"] = (t.total_line - t.team_spread) / 2
    t["pts_resid"] = t.pf - t.implied_pts
    t["cover_by"] = t.margin + t.team_spread
    grp = t.groupby(["team", "season"], sort=False)
    def prior(col, fn="mean", n=None):
        s = grp[col].shift(1)
        g2 = s.groupby([t.team, t.season])
        if n:
            return g2.transform(lambda x: x.rolling(n, min_periods=1).mean())
        return g2.transform(lambda x: x.expanding().mean())
    t["n_prior"] = grp.cumcount()
    t["l5_ats_rate"] = prior("ats_w", n=5)
    t["std_over_rate"] = prior("ou_w")
    t["std_q2_margin"] = prior("q2_margin")
    t["std_h1_margin"] = prior("h1_margin")
    t["std_h2_adj"] = (grp["h2_margin"].shift(1) - grp["h1_margin"].shift(1)).groupby([t.team, t.season]).transform(lambda x: x.expanding().mean())
    t["l5_adj_off"] = prior("adj_off", n=5)
    t["l5_pts_resid"] = prior("pts_resid", n=5)
    t["std_q1_pf"] = prior("q1_pf")
    t["h2_adj"] = t.h2_margin - t.h1_margin
    return t[t.n_prior >= MIN_PRIOR]


def _ols_gain(d, y, base, extra):
    """Fit y ~ base (+ extra) on dev, return held-out MAE for both and the coefficient on extra."""
    dev, held = d[d.season.isin(DEV)].dropna(subset=[y] + base + [extra]), d[d.season.isin(HELD)].dropna(subset=[y] + base + [extra])
    def fit(cols, df):
        X = np.column_stack([np.ones(len(df))] + [df[c].values for c in cols])
        b, *_ = np.linalg.lstsq(X, df[y].values, rcond=None)
        return b
    def mae(b, cols, df):
        X = np.column_stack([np.ones(len(df))] + [df[c].values for c in cols])
        return float(np.mean(np.abs(df[y].values - X @ b)))
    b0, b1 = fit(base, dev), fit(base + [extra], dev)
    m0, m1 = mae(b0, base, held), mae(b1, base + [extra], held)
    # bootstrap CI on MAE improvement (by game rows) on held-out
    rng = np.random.default_rng(7)
    Xh0 = np.column_stack([np.ones(len(held))] + [held[c].values for c in base])
    Xh1 = np.column_stack([np.ones(len(held))] + [held[c].values for c in base + [extra]])
    e0, e1 = np.abs(held[y].values - Xh0 @ b0), np.abs(held[y].values - Xh1 @ b1)
    diffs = [float(np.mean((e0 - e1)[idx])) for idx in (rng.integers(0, len(held), len(held)) for _ in range(500))]
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {"n_dev": int(len(dev)), "n_held": int(len(held)), "held_mae_base": round(m0, 4), "held_mae_with": round(m1, 4),
            "mae_gain": round(m0 - m1, 4), "gain_ci95": [round(float(lo), 4), round(float(hi), 4)],
            "dev_coef_extra": round(float(b1[-1]), 4),
            "holds": bool(lo > 0)}


def _rate_split(d, feat, target, hi_cut, lo_cut):
    out = {}
    for name, seasons in (("dev", DEV), ("held", HELD)):
        x = d[d.season.isin(seasons) & d[target].notna() & (d[target] != 0)]
        hi, lo = x[x[feat] >= hi_cut], x[x[feat] <= lo_cut]
        base = float((x[target] == 1).mean())
        z = lambda g: round(float(((g[target] == 1).mean() - base) / np.sqrt(base * (1 - base) / len(g))), 2) if len(g) else None
        out[name] = {"hot_z_vs_all": z(hi), "cold_z_vs_all": z(lo), "hot_n": int(len(hi)), "hot_rate": round(float((hi[target] == 1).mean()), 3) if len(hi) else None,
                     "cold_n": int(len(lo)), "cold_rate": round(float((lo[target] == 1).mean()), 3) if len(lo) else None,
                     "all_rate": round(float((x[target] == 1).mean()), 3)}
    return out


def run() -> dict:
    t = frame()
    res = {"dev_seasons": DEV, "held_seasons": HELD, "min_prior_games": MIN_PRIOR,
           "line_source": data.LINE_SOURCE}
    res["H1_last5_ats_streak_next_ats"] = {
        "idea": "Teams 4-1 or better ATS over their last 5 keep covering; 1-4 or worse keep failing.",
        "result": _rate_split(t, "l5_ats_rate", "ats", 0.8, 0.2)}
    res["H2_season_over_rate_next_over"] = {
        "idea": "Teams whose games went over 60%+ of the time keep going over the closing total.",
        "result": _rate_split(t, "std_over_rate", "ou", 0.6, 0.4)}
    res["H3_q2_margin_persistence"] = {
        "idea": "Season-to-date Q2 scoring margin predicts next-game Q2 margin beyond the closing spread.",
        "result": _ols_gain(t, "q2_margin", ["team_spread"], "std_q2_margin")}
    res["H4_second_half_adjustment_persistence"] = {
        "idea": "Teams that outscore their first half after the break keep doing it (2H margin - 1H margin).",
        "result": _ols_gain(t, "h2_adj", ["team_spread"], "std_h2_adj")}
    res["H5_opp_adjusted_offense_vs_implied_total"] = {
        "idea": "Last-5 opponent-adjusted scoring predicts points vs the market-implied team total.",
        "result": _ols_gain(t, "pts_resid", [], "l5_adj_off")}
    res["H6_points_vs_implied_streak"] = {
        "idea": "Teams beating their implied team total over the last 5 keep beating it.",
        "result": _ols_gain(t, "pts_resid", [], "l5_pts_resid")}
    res["H7_q1_scoring_persistence"] = {
        "idea": "Season-to-date Q1 points predicts next-game Q1 points beyond the implied team total.",
        "result": _ols_gain(t.assign(implied=t.implied_pts), "q1_pf", ["implied"], "std_q1_pf")}
    # structural fact: how first-half totals compare with half the full-game close
    g = t.drop_duplicates("game_id")
    rows = []
    for s, x in g.groupby("season"):
        x = x[x.total_line.notna()]
        half = x.total_line.map(quarters.half_line)
        rows.append({"season": int(s), "games": int(len(x)), "h1_share_of_points": round(float(x.h1_total.sum() / x.game_total.sum()), 3),
                     "h1_over_half_close": round(float((x.h1_total > half).mean()), 3),
                     "h1_under_half_close": round(float((x.h1_total < half).mean()), 3),
                     "q2_share_of_h1": round(float((x.q2_pf + x.q2_pa).sum() / x.h1_total.sum()), 3)})
    x = g[g.total_line.notna()]
    half = x.total_line.map(quarters.half_line)
    over, under = int((x.h1_total > half).sum()), int((x.h1_total < half).sum())
    pooled = {"games": int(len(x)), "over": over, "under": under, "push": int(len(x) - over - under),
              "under_share_of_decided": round(under / max(1, over + under), 3),
              "z_vs_50": round((under / max(1, over + under) - 0.5) / np.sqrt(0.25 / max(1, over + under)), 2),
              "seasons_under_gt_over": int(sum(r["h1_under_half_close"] > r["h1_over_half_close"] for r in rows)),
              "h1_median_minus_half_close": float((x.h1_total - half).median())}
    res["F1_first_half_vs_half_of_close"] = {"idea": "Half of the full-game closing total is a fair first-half total.",
                                             "by_season": rows, "pooled": pooled}
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = run()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
