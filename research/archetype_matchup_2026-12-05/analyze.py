"""Archetype x defense backtest on FanDuel receiving-yards main lines and alt-over ladders (2026 wk8-12).

    python3 research/archetype_matchup_2026-12-05/analyze.py   -> results.json, analyze.log (stdout)
Dev = wk8-10, held-out = wk11-12. 2026 wk13-16 (lockbox) is never read.
CIs are 90% game-cluster bootstraps.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
RNG = np.random.default_rng(7)
NB = 1000
DEV = [8, 9, 10]
HELD = [11, 12]


def dec(am):
    am = np.asarray(am, float)
    return np.where(am > 0, 1 + am / 100, 1 + 100 / np.abs(am))


def boot(df, stat, nb=NB):
    games = df.game_id.unique()
    idx = {g: np.flatnonzero(df.game_id.values == g) for g in games}
    vals = []
    for _ in range(nb):
        pick = RNG.choice(games, len(games))
        ii = np.concatenate([idx[g] for g in pick])
        vals.append(stat(df.iloc[ii]))
    return np.nanpercentile(vals, [5, 95]).round(3).tolist()


def side_stats(df, side):
    """Hit rate and ROI of betting `side` at the main line, flat 1u."""
    d = df.dropna(subset=[side]) if side == "under" else df
    if len(d) == 0:
        return {"n": 0}
    win = (d.actual > d.line) if side == "over" else (d.actual < d.line)
    push = d.actual == d.line
    pay = dec(d[side])
    prof = np.where(push, 0, np.where(win, pay - 1, -1))
    be = (1 / pay).mean()
    t = d.assign(_p=prof, _w=win.astype(float))
    return {"n": int(len(d)), "games": int(d.game_id.nunique()), "hit": round(float(win.mean()), 3), "priced": round(float(be), 3),
            "roi": round(float(prof.mean()), 3), "roi_ci": boot(t, lambda x: x._p.mean()) if len(d) >= 15 else None}


def block(df, label):
    return {"label": label, "over": side_stats(df, "over"), "under": side_stats(df, "under"),
            "mean_actual_minus_line": round(float((df.actual - df.line).mean()), 1) if len(df) else None,
            "median_actual_minus_line": round(float((df.actual - df.line).median()), 1) if len(df) else None}


def wk_split(df, label):
    return {"all": block(df, label), "dev": block(df[df.week.isin(DEV)], label), "held": block(df[df.week.isin(HELD)], label)}


def main():
    m = pd.read_csv(HERE / "main_rows.csv")
    y = m[(m.market == "receiving_yards") & (m.archetype.isin(["ALPHA", "DEEP", "SHORT", "MID"]))].copy()
    y["avg_gap"] = (y.line - y.ypg) / y.ypg               # line vs season average (negative = line below average)
    y["mean_minus_med"] = y.ypg - y.med_g
    y["eng_gap"] = (y.engine_med - y.line) / y.line.clip(lower=10)
    R = {"n_lines": int(len(y)), "weeks": sorted(y.week.unique().tolist())}
    print(f"Receiving-yards main lines with an archetype: {len(y)} ({y.game_id.nunique()} games); dev wk8-10 {y.week.isin(DEV).sum()}, held wk11-12 {y.week.isin(HELD).sum()}")

    # --- 1. archetype alone -------------------------------------------------------------
    R["by_archetype"] = {}
    print("\n== 1. By archetype (main line) ==")
    for a, g in y.groupby("archetype"):
        R["by_archetype"][a] = wk_split(g, a)
        s = R["by_archetype"][a]
        print(f"{a:6s} n={len(g):3d} over {s['all']['over']['hit']:.0%} (dev {s['dev']['over']['hit']:.0%} / held {s['held']['over']['hit']:.0%}) "
              f"over ROI {s['all']['over']['roi']:+.0%} {s['all']['over']['roi_ci']}  under ROI {s['all']['under'].get('roi')} {s['all']['under'].get('roi_ci')} "
              f"median act-line {s['all']['median_actual_minus_line']:+.1f}; mean-minus-median of season games {g.mean_minus_med.mean():.1f}")

    # --- 2. line below season average, per archetype (the Tee Higgins case) -------------
    print("\n== 2. Line 10%+ BELOW season average, per archetype ==")
    R["line_below_avg"] = {}
    for a, g in y.groupby("archetype"):
        lo = g[g.avg_gap <= -0.10]
        R["line_below_avg"][a] = wk_split(lo, a)
        s = R["line_below_avg"][a]["all"]
        print(f"{a:6s} n={len(lo):3d} over hit {s['over']['hit']} roi {s['over'].get('roi')} {s['over'].get('roi_ci')} | "
              f"line below MEDIAN too: {(lo.line < lo.med_g).mean():.0%}")
    lo = y[y.avg_gap <= -0.10]
    for lab, g in [("line also below season median", lo[lo.line < lo.med_g]), ("line at/above season median", lo[lo.line >= lo.med_g])]:
        b = wk_split(g, lab); R["line_below_avg"][lab] = b
        print(f"  {lab}: n={len(g)} over {b['all']['over']['hit']} roi {b['all']['over']['roi']} {b['all']['over']['roi_ci']} (dev {b['dev']['over']['hit']} held {b['held']['over']['hit']})")

    # --- 3. defense conditions, overall and within archetype ----------------------------
    conds = {
        "lane_soft (top third: defense weak where this archetype lives)": lambda d: d.lane_z >= d.lane_z.quantile(2 / 3),
        "lane_tough (bottom third)": lambda d: d.lane_z <= d.lane_z.quantile(1 / 3),
        "pass_yds_allowed_pg >= 240": lambda d: d.d_pass_yds_pg >= 240,
        "pass_yds_allowed_pg < 200": lambda d: d.d_pass_yds_pg < 200,
        "wrte_yds_allowed_pg >= 200": lambda d: d.d_wrte_yds_pg >= 200,
        "explosive_rate_allowed top third": lambda d: d.d_expl_rate >= y.d_expl_rate.quantile(2 / 3),
        "deep yds/target allowed top third": lambda d: d.d_ypt_deep >= y.d_ypt_deep.quantile(2 / 3),
        "1+ starting CB/S out": lambda d: d.db_out >= 1,
        "2+ starting CB/S out": lambda d: d.db_out >= 2,
        "1+ starting LB out": lambda d: d.lb_out >= 1,
        "CB/S out AND soft lane": lambda d: (d.db_out >= 1) & (d.lane_z >= d.lane_z.quantile(2 / 3)),
        "man_pct >= 30 (snapshot)": lambda d: d.man_pct >= 30,
        "mofo_pct >= 55, two-high shell (snapshot)": lambda d: d.mofo_pct >= 55,
    }
    R["conditions"] = {}
    print("\n== 3. Defense conditions: over hit at main line (all / dev / held), n ==")
    cells = 0
    for cname, f in conds.items():
        R["conditions"][cname] = {}
        row = [f"{cname[:44]:44s}"]
        for a in ["ALL", "ALPHA", "DEEP", "MID", "SHORT"]:
            g = y if a == "ALL" else y[y.archetype == a]
            sel = g[f(g).fillna(False)] if a == "ALL" else g[f(g).fillna(False)]
            b = wk_split(sel, cname); R["conditions"][cname][a] = b
            cells += a != "ALL"
            o = b["all"]["over"]
            row.append(f"{a}:{o.get('hit', float('nan')):.0%} n{o['n']} ({b['dev']['over'].get('hit', float('nan')):.0%}/{b['held']['over'].get('hit', float('nan')):.0%})" if o["n"] else f"{a}: -")
        print("  ".join(row))
    R["n_archetype_condition_cells"] = cells
    print(f"({cells} archetype x condition cells tested; at 90% CIs expect ~{cells // 10} false 'hits' by chance)")

    # --- 4. does archetype x defense add to the market + engine read? (held-out log loss) ----
    print("\n== 4. Model check: P(over) held-out log loss ==")
    z = y.dropna(subset=["over", "lane_z"]).copy()
    pay = dec(z.over)
    be_o = 1 / pay
    be_u = np.where(z.under.notna(), 1 / dec(z.under.fillna(-110)), np.nan)
    nv = np.where(np.isnan(be_u), be_o - 0.024, be_o / (be_o + be_u))   # one-sided wk8-9: flat 2.4pt vig
    z["mkt"] = logit(np.clip(nv, 0.03, 0.97))
    z["eg"] = z.eng_gap.fillna(0).clip(-1, 1)
    z["has_eng"] = z.engine_med.notna().astype(float)
    z["o"] = (z.actual > z.line).astype(float)
    for a in ["ALPHA", "DEEP", "MID", "SHORT"]:
        z["A_" + a] = (z.archetype == a).astype(float)
        z["Z_" + a] = z["A_" + a] * z.lane_z.clip(-2.5, 2.5)
        z["DB_" + a] = z["A_" + a] * (z.db_out >= 1)
    specs = {
        "market only": ["mkt"],
        "market + engine gap": ["mkt", "eg"],
        "+ archetype": ["mkt", "eg", "A_DEEP", "A_MID", "A_SHORT"],
        "+ archetype + lane softness (one slope)": ["mkt", "eg", "A_DEEP", "A_MID", "A_SHORT", "lane_z"],
        "+ archetype x lane softness": ["mkt", "eg", "A_DEEP", "A_MID", "A_SHORT", "Z_ALPHA", "Z_DEEP", "Z_MID", "Z_SHORT"],
        "+ archetype x lane + archetype x CB/S out": ["mkt", "eg", "A_DEEP", "A_MID", "A_SHORT", "Z_ALPHA", "Z_DEEP", "Z_MID", "Z_SHORT",
                                                     "DB_ALPHA", "DB_DEEP", "DB_MID", "DB_SHORT"],
    }
    from sklearn.linear_model import LogisticRegression
    R["logloss"] = {}
    for name, cols in specs.items():
        ll = []
        for tr, te in [(DEV, HELD), (HELD, DEV)]:
            a_, b_ = z[z.week.isin(tr)], z[z.week.isin(te)]
            lr = LogisticRegression(C=1.0, max_iter=2000).fit(a_[cols], a_.o)
            p = np.clip(lr.predict_proba(b_[cols])[:, 1], 1e-4, 1 - 1e-4)
            ll.append(-(b_.o * np.log(p) + (1 - b_.o) * np.log(1 - p)).mean())
        R["logloss"][name] = [round(v, 4) for v in ll]
        print(f"  {name:45s} train dev->test held {ll[0]:.4f} | train held->test dev {ll[1]:.4f}")
    raw = -(z.o * np.log(expit(z.mkt)) + (1 - z.o) * np.log(1 - expit(z.mkt)))
    R["logloss"]["FanDuel no-vig as-is"] = [round(raw[z.week.isin(HELD)].mean(), 4), round(raw[z.week.isin(DEV)].mean(), 4)]
    print(f"  {'FanDuel no-vig as-is':45s} held {R['logloss']['FanDuel no-vig as-is'][0]:.4f} | dev {R['logloss']['FanDuel no-vig as-is'][1]:.4f}")

    # --- 5. alt-over ladders: hit vs priced by archetype x lane softness ----------------
    print("\n== 5. Alt-over rungs (FanDuel ladders): hit vs FanDuel break-even ==")
    r = pd.read_csv(HERE / "rung_rows.csv")
    r = r[r.archetype.isin(["ALPHA", "DEEP", "MID", "SHORT"])].copy()
    r["off"] = r.rung - r.main_line
    r["band"] = pd.cut(r.off, [-1e9, -15, -5, 5, 15, 1e9], labels=["line-20", "line-10", "main", "line+10", "line+20"])
    q_hi, q_lo = y.lane_z.quantile(2 / 3), y.lane_z.quantile(1 / 3)
    r["lane"] = np.where(r.lane_z >= q_hi, "soft", np.where(r.lane_z <= q_lo, "tough", "mid"))
    R["rungs"] = {}
    for (a, lane, band), g in r.groupby(["archetype", "lane", "band"], observed=True):
        if len(g) < 10:
            continue
        pay = dec(g.price)
        prof = np.where(g.win == 1, pay - 1, -1)
        R["rungs"][f"{a}|{lane}|{band}"] = {"n": int(len(g)), "players": int(g.groupby(['game_id', 'player_id']).ngroups),
                                            "hit": round(float(g.win.mean()), 3), "priced": round(float(g.be.mean()), 3),
                                            "roi": round(float(prof.mean()), 3),
                                            "dev_hit": round(float(g[g.week.isin(DEV)].win.mean()), 3) if g.week.isin(DEV).any() else None,
                                            "held_hit": round(float(g[g.week.isin(HELD)].win.mean()), 3) if g.week.isin(HELD).any() else None}
    tab = pd.DataFrame(R["rungs"]).T
    tab.index = pd.MultiIndex.from_tuples([tuple(i.split("|")) for i in tab.index])
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(tab)

    json.dump(R, open(HERE / "results.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
