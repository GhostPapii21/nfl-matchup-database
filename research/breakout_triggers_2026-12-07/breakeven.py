"""What hit rate does each market and rung need to make money at FanDuel's posted prices, and where is the model now?

python research/breakout_triggers_2026-12-07/breakeven.py --data /tmp/bt --out /tmp/bt/out

Part 1, singles. Every 2026 FanDuel alt-over rung we saved (last snapshot before kickoff) is put at its distance from the
player's main line: line-15, line-10, line+10, line+15 (receptions line-2, -1, +1, +2), using the alt line closest to
main+k within 3 yards. Break-even = 1 / decimal odds of the posted price (no de-vig: Rico bets the posted price).
Needed for +5% ROI = 1.05 x break-even, +10% ROI = 1.10 x break-even. Next to it: the blind hit rate of every over at
that rung, and the pre-game packet's (42 graded games, wk10-13) calls at that exact FanDuel rung, with their real ROI.
FanDuel alt ladders only sell OVERS, so an "under line+10" call cannot be bet there.

Part 2, slips. FanDuel pays a parlay of legs from different games at the product of the leg prices. A slip of n legs
at decimal d each breaks even when every leg hits at 1/d (same as a single). Our measured slips came in below the
product of their legs (same-day correlation and over-confidence): 3 legs 0.93x, 4 legs 0.93x (accuracy.json,
2,000 sampled slips each). Needed per-leg rate with that haircut: (1 / (h * d^n))^(1/n).

Part 3, tiered slips (Rico 12-07): every market stays in, but each market is played at the rung that its own
2024-25 history (out of sample for 2026) says reaches the target hit rate; the most accurate markets are the anchors
at the rung closest to the line, weaker markets step further down. Graded on the 42 packet games at real FanDuel prices.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import norm  # noqa: E402
from markets import payout, wilson  # noqa: E402

MK = {"player_receiving_yards": "rec yds", "player_rushing_yards": "rush yds", "player_receptions": "receptions"}
PK = {"receiving_yards": "player_receiving_yards", "rushing_yards": "player_rushing_yards", "receptions": "player_receptions"}
RUNGS_YD = [-15, -10, 0, 10, 15]
RUNGS_RC = [-2, -1, 0, 1, 2]
HAIRCUT = {2: 0.97, 3: 0.93, 4: 0.93}  # measured slip hit / product of leg reads (accuracy.json)


def dec(american):
    return 1 + payout(np.asarray(american, dtype=float))


def am(decimal):
    d = float(decimal)
    return round((d - 1) * 100) if d >= 2 else round(-100 / (d - 1))


def ladder(data, out):
    r = pd.read_parquet(f"{out}/rows.parquet")
    r = r[r.season == 2026][["game_id", "market", "player", "line", "american_over", "actual", "week"]]
    q = pd.read_csv(f"{data}/quotes_props.csv.gz")
    q = q[(q.book == "fanduel") & q.pregame & (q.season == 2026)]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    alt = q[q.alt & (q.selection == "over") & q.market.isin(MK)]
    alt = alt.sort_values("snapshot_utc").groupby(["game_id", "market", "player", "line"]).tail(1)
    d = alt[["game_id", "market", "player", "line", "american"]].rename(columns={"line": "alt"})
    d = d.merge(r.rename(columns={"line": "main"}), on=["game_id", "market", "player"], how="inner")
    d["off"] = d.alt - d.main
    rows = []
    for mk, g in d.groupby("market"):
        grid = RUNGS_RC if mk == "player_receptions" else RUNGS_YD
        tol = 0.01 if mk == "player_receptions" else 3.0
        for k in grid:
            if k == 0:
                continue
            h = g[(g.off - k).abs() <= tol].copy()
            h["dist"] = (h.off - k).abs()
            h = h.sort_values("dist").groupby(["game_id", "player"]).head(1)
            h["k"] = k
            rows.append(h)
    L = pd.concat(rows, ignore_index=True)
    # main line (k=0) at its own over price
    m = r.rename(columns={"line": "main", "american_over": "american"}).copy()
    m["alt"] = m.main
    m["k"] = 0
    L = pd.concat([L, m[L.columns.intersection(m.columns)]], ignore_index=True)
    L = L.dropna(subset=["american", "actual"])
    L["hit"] = (L.actual > L.alt).astype(int)
    L["dec"] = dec(L.american)
    return L


def rung_name(mk, k):
    return "main line" if k == 0 else f"line{'+' if k > 0 else ''}{k}"


def singles(L, A):
    out = []
    A = A.copy()
    A["mk"] = A.market_type.map(PK)
    A["nk"] = A.player.map(norm)
    L = L.copy()
    L["nk"] = L.player.map(norm)
    P = A.merge(L, left_on=["game_id", "mk", "nk"], right_on=["game_id", "market", "nk"], how="inner", suffixes=("", "_fd"))
    P = P[P.proj > P.alt]  # the packet's number says over at that FanDuel rung
    P["ret"] = np.where(P.hit == 1, P.dec - 1, -1.0)
    for (mk, k), g in L.groupby(["market", "k"]):
        be = (1 / g.dec).median()
        p = P[(P.mk == mk) & (P.k == k)]
        lo, hi = wilson(int(p.hit.sum()), len(p))
        out.append({"market": MK[mk], "rung": rung_name(mk, k), "k": k, "fd_rungs": len(g), "weeks": f"{g.week.min()}-{g.week.max()}",
                    "median_odds": am(1 / be), "odds_p10": am(g.dec.quantile(.9)), "odds_p90": am(g.dec.quantile(.1)),
                    "break_even": be, "need_roi5": 1.05 * be, "need_roi10": 1.10 * be, "blind_hit": g.hit.mean(),
                    "model_over_calls": len(p), "model_hit": p.hit.mean() if len(p) else np.nan, "model_lo": lo, "model_hi": hi,
                    "model_gap_pts": 100 * (p.hit.mean() - (1 / p.dec).mean()) if len(p) else np.nan,
                    "model_roi": p.ret.mean() if len(p) else np.nan,
                    "flag": "too thin" if len(p) < 50 else ("thin" if len(p) < 150 else "")})
    return pd.DataFrame(out), P


def td_prices(data, out):
    q = pd.read_csv(f"{data}/quotes_props.csv.gz")
    q = q[(q.book == "fanduel") & q.pregame & (q.market == "player_anytime_td")]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "player", "line"]).tail(1)
    pg = pd.read_parquet(f"{out}/player_games.parquet")
    pg = pg[pg.grp.isin(["WR", "TE", "RB"]) & (pg.n_prior >= 4)].copy()
    pg["tds"] = pg.rec_td + pg.rush_td
    # same red-zone TD model as sweetspot.py: fit on 2024 only
    from sklearn.linear_model import LogisticRegression
    X = pd.DataFrame({"rz": np.log1p(pg.rz_tgt_l8.fillna(0) + pg.gl_car_l8.fillna(0)), "tgt": pg.targets_l8.fillna(0),
                      "car": pg.carries_l8.fillna(0), "tt": pg.implied_tt.fillna(22), "rb": (pg.grp == "RB").astype(int),
                      "te": (pg.grp == "TE").astype(int)})
    tr = pg.season == 2024
    pg["nk"] = pg.name.map(norm)
    q["nk"] = q.player.map(norm)
    rows = []
    for k, line, lab, thr in [(1, .5, "anytime TD 1+", .4), (2, 1.5, "2+ TDs", .1)]:
        y = (pg.tds >= k).astype(int)
        pg["p"] = LogisticRegression(max_iter=1000).fit(X[tr], y[tr]).predict_proba(X)[:, 1]
        g = q[q.line == line].merge(pg[["game_id", "nk", "tds", "p"]], on=["game_id", "nk"], how="inner")
        g["dec"] = dec(g.american)
        g["hit"] = (g.tds >= k).astype(int)
        be = (1 / g.dec).median()
        s = g[g.p >= thr]
        s_ret = np.where(s.hit == 1, s.dec - 1, -1.0)
        lo, hi = wilson(int(s.hit.sum()), len(s))
        rows.append({"market": lab, "rung": f"line {line}", "fd_rungs": len(g), "weeks": "13", "median_odds": am(1 / be),
                     "odds_p10": am(g.dec.quantile(.9)), "odds_p90": am(g.dec.quantile(.1)), "break_even": be,
                     "need_roi5": 1.05 * be, "need_roi10": 1.10 * be, "blind_hit": g.hit.mean(),
                     "model_over_calls": len(s), "model_hit": s.hit.mean() if len(s) else np.nan, "model_lo": lo, "model_hi": hi,
                     "model_gap_pts": 100 * (s.hit.mean() - (1 / s.dec).mean()) if len(s) else np.nan,
                     "model_roi": s_ret.mean() if len(s) else np.nan, "flag": "too thin",
                     "note": f"model picks = TD model {int(thr*100)}%+ (fit 2024); wk13 is the only week with FanDuel TD prices"})
    return pd.DataFrame(rows)


def combined(data, out):
    q = pd.read_csv(f"{data}/quotes_props.csv.gz")
    q = q[(q.book == "fanduel") & q.pregame & (q.market == "player_rush_rec_yards") & (q.selection == "over") & ~q.alt]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "player"]).tail(1)
    d = dec(q.american)
    be = float(np.median(1 / d))
    s = pd.read_csv(f"{out}/sweetspot.csv")
    s = s[(s.market == "rush+rec yds") & (s.rung == "main line")].iloc[0]
    return pd.DataFrame([{"market": "rush+rec yds", "rung": "main line", "fd_rungs": len(q), "weeks": "3-8, 13",
                          "median_odds": am(1 / be), "odds_p10": am(np.quantile(d, .9)), "odds_p90": am(np.quantile(d, .1)),
                          "break_even": be, "need_roi5": 1.05 * be, "need_roi10": 1.10 * be, "blind_hit": np.nan,
                          "model_over_calls": int(s.calls), "model_hit": s.accuracy, "model_lo": s.acc_lo, "model_hi": s.acc_hi,
                          "model_gap_pts": 100 * (s.accuracy - be), "model_roi": np.nan, "flag": "too thin",
                          "note": "no FanDuel combined alt ladder saved; model hit = packet main-line calls both sides, wk13"}])


def slip_needs(T):
    rows = []
    for _, t in T.iterrows():
        d = 1 / t.break_even
        for n in (3, 4):
            h = HAIRCUT[n]
            rows.append({"market": t.market, "rung": t.rung, "legs": n, "leg_odds": t.median_odds,
                         "slip_odds": am(d ** n), "need_per_leg_no_haircut": 1 / d,
                         "need_per_leg_haircut": (1 / (h * d ** n)) ** (1 / n),
                         "need_per_leg_roi10_haircut": (1.10 / (h * d ** n)) ** (1 / n),
                         "model_hit": t.model_hit, "slip_hit_if_model_rate": (t.model_hit ** n) * h if t.model_hit == t.model_hit else np.nan})
    return pd.DataFrame(rows)


def tier_table(out, target):
    """Per market, the rung closest to the line whose 2024-25 hit rate (players the FanDuel main line leans over or
    even, p_over >= .45) reaches `target`. 2024-25 only: nothing from the 2026 graded games is used to choose."""
    r = pd.read_parquet(f"{out}/rows_prepped.parquet")
    r = r[r.season.isin([2024, 2025])]
    tiers = {}
    for mk, g in r.groupby("market"):
        grid = [0, -1, -2, -3] if mk == "player_receptions" else [0, -5, -10, -15, -20, -25]
        rates = {k: float((g.actual > g.line + k).mean()) for k in grid}
        ok = [k for k in grid if rates[k] >= target]
        tiers[mk] = {"k": ok[0] if ok else grid[-1], "rates_2024_25": rates}
    return tiers


def tiered_slips(P_all, tiers, seed=7, n_slips=3000):
    """P_all: packet legs at real FanDuel rungs (model says over). Legs are picked per market at its tier rung (nearest
    saved FanDuel rung within the window), or at a flat line-10 for comparison. Slips: legs from different games, same week."""
    rng = np.random.default_rng(seed)
    res = []
    plans = {"tiered (rung per market from 2024-25)": {mk: t["k"] for mk, t in tiers.items()},
             "flat line-10 for every market (receptions -1)": {"player_receiving_yards": -10, "player_rushing_yards": -10, "player_receptions": -1},
             "flat main line": {mk: 0 for mk in tiers}}
    legs_used = {}
    for name, plan in plans.items():
        def pick(row):
            k = plan[row.mk]
            return row.k == (max(-15, min(15, k)) if row.mk != "player_receptions" else max(-2, k))
        legs = P_all[P_all.apply(pick, axis=1)].copy()
        # deeper tiers than our saved rung windows (-20, -25) use the -15 rung: say so in the README
        legs = legs.drop_duplicates(["game_id", "player", "mk"])
        legs_used[name] = legs
        for n in (2, 3, 4):
            hits, rets, prods = [], [], []
            for wk, w in legs.groupby("week"):
                games = w.game_id.unique()
                if len(games) < n:
                    continue
                for _ in range(n_slips // 4):
                    gs = rng.choice(games, n, replace=False)
                    sl = [w[w.game_id == gg].sample(1, random_state=int(rng.integers(1e9))).iloc[0] for gg in gs]
                    hit = all(x.hit == 1 for x in sl)
                    D = float(np.prod([x.dec for x in sl]))
                    hits.append(hit)
                    rets.append(D - 1 if hit else -1.0)
                    prods.append(float(np.prod([1 / x.dec for x in sl])))
            if not hits:
                continue
            res.append({"plan": name, "legs": n, "slips_sampled": len(hits), "leg_pool": len(legs), "leg_hit": legs.hit.mean(),
                        "slip_hit": float(np.mean(hits)), "slip_break_even_avg": float(np.mean(prods)),
                        "slip_roi": float(np.mean(rets)), "median_slip_odds": am(1 / np.median(prods))})
    return pd.DataFrame(res), legs_used


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    ap.add_argument("--target", type=float, default=0.70)
    a = ap.parse_args()
    L = ladder(a.data, a.out)
    A = pd.read_csv(f"{a.out}/A_props_graded.csv")
    A["actual"] = pd.to_numeric(A["actual.value"], errors="coerce")
    T, P = singles(L, A)
    T = pd.concat([T, combined(a.data, a.out), td_prices(a.data, a.out)], ignore_index=True)
    S = slip_needs(T)
    tiers = tier_table(a.out, a.target)
    TS, legs = tiered_slips(P, tiers)
    T.to_csv(f"{a.out}/breakeven_singles.csv", index=False)
    S.to_csv(f"{a.out}/breakeven_slips.csv", index=False)
    TS.to_csv(f"{a.out}/tiered_slips.csv", index=False)
    json.dump(tiers, open(f"{a.out}/tiers.json", "w"), indent=1)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(T.drop(columns=["note"], errors="ignore").round(3).to_string(index=False))
    print(S.round(3).to_string(index=False))
    print(json.dumps(tiers, indent=1))
    print(TS.round(3).to_string(index=False))
    for k, v in legs.items():
        print(k, v.groupby(["mk", "k"]).agg(n=("hit", "size"), hit=("hit", "mean"), price=("american", "median")).round(3).to_string())


if __name__ == "__main__":
    main()
