"""Test pre-game breakout triggers against FanDuel main lines. Dev = 2024; held out = 2025 and 2026 wk3-13.

python research/breakout_triggers_2026-12-07/triggers.py --rows /tmp/bt/out/rows.parquet --out /tmp/bt/out

Breakout (yards markets): actual >= max(1.5 x line, line + 15). Receptions: actual >= line + 3.
Suppressed: actual <= 0.5 x line.
Triggers are fixed below BEFORE looking at 2025/2026. Thresholds were picked on 2024 only (see DEV_GRID).
For each trigger we report, per season: how often it fired, breakout rate when it fired vs the same market's rows where
it did not, the over hit rate, and flat-stake ROI betting the main-line over at FanDuel's own price.
A trigger "holds" only if the breakout lift is >1 in 2024 AND 2025 AND 2026 and the 2025+2026 lift's 90% CI excludes 1.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

RNG = np.random.default_rng(7)


def payout(a):
    return np.where(a > 0, a / 100, 100 / -a)


def prep(r: pd.DataFrame) -> pd.DataFrame:
    r = r[(r.n_prior >= 3) & r.actual.notna()].copy()
    y = r.market != "player_receptions"
    r["breakout"] = np.where(y, r.actual >= np.maximum(1.5 * r.line, r.line + 15), r.actual >= r.line + 3).astype(int)
    r["supp"] = (r.actual <= 0.5 * r.line).astype(int)
    r["over"] = (r.actual > r.line).astype(int)
    r["push"] = (r.actual == r.line)
    r["ret"] = np.where(r.over == 1, payout(r.american_over), -1.0)
    rush = r.market == "player_rushing_yards"
    stat = r.stat
    med = np.select([stat == "rec_yds", stat == "rush_yds"], [r.rec_yds_med8, r.rush_yds_med8], r.rec_med8)
    mx = np.select([stat == "rec_yds", stat == "rush_yds"], [r.rec_yds_max8, r.rush_yds_max8], r.rec_max8)
    sd = np.select([stat == "rec_yds", stat == "rush_yds"], [r.rec_yds_sd8, r.rush_yds_sd8], r.rec_sd8)
    r["med_gap"] = med / r.line
    r["max_ratio"] = mx / r.line
    r["cv"] = sd / r.line
    r["role_up"] = np.where(rush, r.cshare_l3 - r.cshare_l8, r.tshare_l3 - r.tshare_l8)
    r["vac"] = np.where(rush, r.vac_cshare, r.vac_tshare)
    r["d_idx"] = np.where(rush, r.d_rush_idx, r.d_rec_idx)
    r["line_move"] = r.line - r.open_line
    r["p_move"] = r.p_over - r.open_p_over
    return r


# name -> (rule, applies-to markets). Fixed before the held-out look.
TRIGGERS = {
    "teammate_out_vacated_volume": (lambda r: r.vac >= 0.15, None),
    "qb_change_this_week": (lambda r: r.qb_change == 1, None),
    "role_rising_last3": (lambda r: r.role_up >= np.where(r.market == "player_rushing_yards", .10, .05), None),
    "median_30pct_above_line": (lambda r: r.med_gap >= 1.3, None),
    "has_2x_line_game_last8": (lambda r: r.max_ratio >= 2.0, None),
    "high_variance_player": (lambda r: r.cv >= 0.8, None),
    "team_total_26plus": (lambda r: r.implied_tt >= 26, None),
    "big_underdog_7plus": (lambda r: r.team_spread >= 7, None),
    "big_favorite_7plus": (lambda r: r.team_spread <= -7, None),
    "soft_defense_vs_position": (lambda r: (r.d_idx >= 1.15) & (r.allow_n >= 3), None),
    "lone_back_vs_soft_run_D": (lambda r: (r.cshare_l3 >= .6) & (r.d_rush_idx >= 1.1) & (r.allow_n >= 3),
                                {"player_rushing_yards"}),
    "wind_15plus": (lambda r: r.wind >= 15, None),
    "dome": (lambda r: r.dome == 1, None),
    "line_moved_up_3plus": (lambda r: r.line_move >= 3, None),
    "line_moved_down_3plus": (lambda r: r.line_move <= -3, None),
    "short_rest": (lambda r: r.rest <= 5, None),
}


def boot_lift(on, off, n=2000):
    if len(on) < 5 or len(off) < 5:
        return (np.nan, np.nan)
    a, b = on.values, off.values
    ls = []
    for _ in range(n):
        x = RNG.choice(a, len(a)).mean()
        y = RNG.choice(b, len(b)).mean()
        ls.append(x / y if y > 0 else np.nan)
    return tuple(np.nanpercentile(ls, [5, 95]))


def boot_ci(v, n=2000):
    if len(v) < 5:
        return (np.nan, np.nan)
    v = np.asarray(v)
    m = [RNG.choice(v, len(v)).mean() for _ in range(n)]
    return tuple(np.percentile(m, [5, 95]))


def trigger_table(r: pd.DataFrame) -> pd.DataFrame:
    out = []
    for name, (rule, mk) in TRIGGERS.items():
        for market in ["player_receiving_yards", "player_rushing_yards", "player_receptions"]:
            if mk and market not in mk:
                continue
            d = r[r.market == market]
            fire = rule(d).fillna(False).astype(bool)
            row = {"trigger": name, "market": market.replace("player_", "")}
            for s, lab in [(2024, "dev24"), (2025, "ho25"), (2026, "ho26")]:
                m = d.season == s
                on, off = d[m & fire], d[m & ~fire]
                row[f"{lab}_n"] = len(on)
                row[f"{lab}_br"] = on.breakout.mean() if len(on) else np.nan
                row[f"{lab}_br_off"] = off.breakout.mean()
                row[f"{lab}_lift"] = row[f"{lab}_br"] / row[f"{lab}_br_off"] if row[f"{lab}_br_off"] else np.nan
                nn = on[~on.push]
                row[f"{lab}_over"] = nn.over.mean() if len(nn) else np.nan
                row[f"{lab}_roi"] = nn.ret.mean() if len(nn) else np.nan
                row[f"{lab}_supp"] = on.supp.mean() if len(on) else np.nan
                row[f"{lab}_supp_off"] = off.supp.mean()
            ho = d.season >= 2025
            on, off = d[ho & fire], d[ho & ~fire]
            lo, hi = boot_lift(on.breakout, off.breakout)
            nn = on[~on.push]
            rl, rh = boot_ci(nn.ret)
            row.update({"ho_n": len(on), "ho_lift": on.breakout.mean() / off.breakout.mean() if len(on) else np.nan,
                        "ho_lift_lo": lo, "ho_lift_hi": hi, "ho_over": nn.over.mean() if len(nn) else np.nan,
                        "ho_roi": nn.ret.mean() if len(nn) else np.nan, "ho_roi_lo": rl, "ho_roi_hi": rh})
            same = all((row[f"{l}_lift"] > 1) for l in ("dev24", "ho25", "ho26") if row[f"{l}_n"] >= 10)
            row["holds"] = bool(same and row["ho_n"] >= 30 and lo > 1)
            same_dn = all((row[f"{l}_lift"] < 1) for l in ("dev24", "ho25", "ho26") if row[f"{l}_n"] >= 10)
            row["suppresses"] = bool(same_dn and row["ho_n"] >= 30 and hi < 1)
            out.append(row)
    return pd.DataFrame(out)


FEATS = ["vac", "qb_change", "role_up", "med_gap", "max_ratio", "cv", "implied_tt", "team_spread", "d_idx", "wind", "dome",
         "rest"]


def model_test(r: pd.DataFrame) -> dict:
    """Base = market only (logit FanDuel over prob, log line). Challenger = base + all trigger features. Fit on 2024."""
    res = {}
    for market in ["player_receiving_yards", "player_rushing_yards", "player_receptions"]:
        d = r[r.market == market].copy()
        d["lp"] = np.log(d.p_over.clip(.02, .98) / (1 - d.p_over.clip(.02, .98)))
        d["ll"] = np.log(d.line.clip(lower=.5))
        X = d[FEATS].astype(float)
        X = X.fillna(X[d.season == 2024].median())
        X = X.clip(X[d.season == 2024].quantile(.01), X[d.season == 2024].quantile(.99), axis=1)
        mu, sd = X[d.season == 2024].mean(), X[d.season == 2024].std().replace(0, 1)
        X = (X - mu) / sd
        B = d[["lp", "ll"]]
        tr = d.season == 2024
        mres = {}
        for tgt in ["breakout", "supp"]:
            b = LogisticRegression(C=1.0).fit(B[tr], d[tgt][tr])
            c = LogisticRegression(C=0.3).fit(pd.concat([B, X], axis=1)[tr], d[tgt][tr])
            for s in (2025, 2026):
                te = d.season == s
                pb = b.predict_proba(B[te])[:, 1]
                pc = c.predict_proba(pd.concat([B, X], axis=1)[te])[:, 1]
                yt = d[tgt][te].values
                ll_b, ll_c = log_loss(yt, pb, labels=[0, 1]), log_loss(yt, pc, labels=[0, 1])
                # bootstrap the log-loss gain
                lb = -(yt * np.log(pb) + (1 - yt) * np.log(1 - pb))
                lc = -(yt * np.log(pc) + (1 - yt) * np.log(1 - pc))
                gain = lb - lc
                g = [RNG.choice(gain, len(gain)).mean() for _ in range(1000)]
                top = np.argsort(-pc)[: max(20, len(pc) // 20)]
                mres[f"{tgt}_{s}"] = {"n": int(te.sum()), "rate": float(yt.mean()), "ll_market": ll_b, "ll_triggers": ll_c,
                                      "gain": float(gain.mean()), "gain_ci90": [float(np.percentile(g, 5)), float(np.percentile(g, 95))],
                                      "top5pct_rate": float(yt[top].mean()), "top5pct_n": int(len(top)),
                                      "top5pct_market_pred": float(pb[top].mean())}
            mres[f"{tgt}_coefs"] = dict(zip(["logit_p_over", "log_line"] + FEATS, np.round(c.coef_[0], 3).tolist()))
        res[market] = mres
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", default="/tmp/bt/out/rows.parquet")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    r = prep(pd.read_parquet(a.rows))
    print("rows", len(r), r.groupby(["season", "market"]).breakout.agg(["size", "mean"]).round(3).to_string())
    t = trigger_table(r)
    t.to_csv(f"{a.out}/trigger_table.csv", index=False)
    pd.set_option("display.width", 250)
    cols = ["trigger", "market", "dev24_n", "dev24_lift", "ho25_n", "ho25_lift", "ho26_n", "ho26_lift", "ho_lift_lo",
            "ho_lift_hi", "ho_over", "ho_roi", "holds", "suppresses"]
    print(t[cols].round(2).to_string())
    m = model_test(r)
    json.dump(m, open(f"{a.out}/model_test.json", "w"), indent=1)
    for k, v in m.items():
        for kk, vv in v.items():
            if "coefs" not in kk:
                print(k, kk, {x: (round(y, 4) if isinstance(y, float) else y) for x, y in vv.items()})
    r.to_parquet(f"{a.out}/rows_prepped.parquet")


if __name__ == "__main__":
    main()
