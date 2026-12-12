"""Backtest: how often do our reads and slips hit? FanDuel alt-over ladders 2026 wk8-12 (56 games, lockbox wk13+ untouched).

1. Read model  logit P(rung clears) = a + b*logit(FanDuel break-even) + c*gap, gap = (engine median - FanDuel main line)/max(line,10).
   Fitted wk8-9 -> scored wk10-12 and the reverse, so every graded probability is out of sample.
2. Leg calibration by probability bucket (read vs FanDuel's own price).
3. Actions (actions.py, common.tag): FADE gap<=-.15, AGREE, STEP_UP gap>=+.15.
4. Same-game residual correlations (engine PITs, 2025 wk10-18 + 2026 wk4-12).
5. Slip-probability calibration over random 2-3 leg combos (copula vs independence).
6. Slip strategies per week, graded at FanDuel prices (parlay payout = product of leg prices; SGP payouts are lower).
"""
import json, itertools
import numpy as np, pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from common import ROOT, OUT, Engines, dec, logit, expit, joint_prob, tag, RHO

rng = np.random.default_rng(20261205)
E = Engines()
D = pd.read_csv(OUT / "legs.csv")
D["team"] = [E.team(g, p, m) for g, p, m in zip(D.game_id, D.player_id, D.mk)]
D["half"] = np.where(D.week <= 9, "wk8-9", "wk10-12")
D["profit"] = np.where(D.win == 1, D.price.map(dec) - 1, -1.0)
D["off"] = D.rung - D.main_line
D["g"] = ((D.med - D.main_line) / np.maximum(D.main_line, 10)).clip(-1, 1)
D["lb"] = logit(D.be)
FE = ["lb", "g"]
D["p_read"] = np.nan
coefs = {}
for tr, te in (("wk8-9", "wk10-12"), ("wk10-12", "wk8-9")):
    m = LogisticRegression(C=10).fit(D.loc[D.half == tr, FE], D.loc[D.half == tr, "win"])
    D.loc[D.half == te, "p_read"] = m.predict_proba(D.loc[D.half == te, FE])[:, 1]
    coefs[f"fit_{tr}"] = dict(a=float(m.intercept_[0]), b=float(m.coef_[0][0]), c=float(m.coef_[0][1]))
m = LogisticRegression(C=10).fit(D[FE], D.win)
final = dict(a=float(m.intercept_[0]), b=float(m.coef_[0][0]), c=float(m.coef_[0][1]), fitted_on="2026 wk8-12 FanDuel alt-over rungs", n=int(len(D)))
json.dump(final, open(OUT / "read_model.json", "w"), indent=1)
D["p_devig"] = expit(D.lb + np.mean([c["a"] for c in coefs.values()]))   # FanDuel price with the average vig taken out
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
res = {"data": {"rungs": int(len(D)), "games": int(D.game_id.nunique()), "player_markets": int(D.groupby(["game_id", "player_id", "mk"]).ngroups),
                "weeks": sorted(map(int, D.week.unique()))}, "read_model": {"two_way_fits": coefs, "final": final}}
res["read_model"]["log_loss_out_of_sample"] = {"fanduel_break_even": ll(D.be, D.win), "fanduel_devig_const": ll(D.p_devig, D.win),
                                               "read": ll(D.p_read, D.win), "engine_only": ll(D.p_model.clip(.001, .999), D.win)}

# ---- 2. leg calibration
def cal(d, col):
    out = []
    for b, x in d.groupby(pd.cut(d[col], [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1]), observed=True):
        out.append(dict(bucket=str(b), n=int(len(x)), predicted=round(float(x[col].mean()), 3), hit=round(float(x.win.mean()), 3),
                        fanduel_be=round(float(x.be.mean()), 3), flat_roi=round(float(x.profit.mean()), 3)))
    return out
res["leg_calibration"] = {"read_out_of_sample": cal(D, "p_read"), "fanduel_break_even": cal(D, "be"), "engine_only": cal(D.assign(pm=D.p_model), "p_model")}

# ---- 3. tags at main line and alt rungs
D["p_l20"] = np.nan
for k, x in D.groupby(["game_id", "player_id", "mk"]):
    r = x[x.off.between(15, 25)]
    if len(r): D.loc[x.index, "p_l20"] = r.sort_values("off").p_model.iloc[0]
D["tag"] = [tag(g) for g in D.g]
bands = {"line-20": (-25, -15), "line-10": (-14.9, -5), "main": (0, 0), "line+10": (5, 14.9), "line+20": (15, 25)}
def grp(d):
    pg = d.drop_duplicates(["game_id", "player_id", "mk"])
    return dict(n=int(len(d)), player_games=int(len(pg)), fanduel_be=round(float(d.be.mean()), 3), read=round(float(d.p_read.mean()), 3),
                hit=round(float(d.win.mean()), 3), flat_roi=round(float(d.profit.mean()), 3))
T = {}
for bn, (lo, hi) in bands.items():
    x = D[D.off.between(lo, hi)]
    T[bn] = {t: {**grp(y), "by_half": {h: grp(z) for h, z in y.groupby("half")}, "by_market": {mk: grp(z) for mk, z in y.groupby("mk")}}
             for t, y in x.groupby("tag")}
res["tags"] = T

# ---- 4. residual correlations
B = pd.concat([pd.read_parquet(ROOT / "runs/simv7_wf/bt25.parquet").assign(season=2025), pd.read_parquet(ROOT / "runs/simv7_wf/bt26_fresh.parquet")])
B = B[B.market.isin(["rec_yds", "rush_yds"])].copy()
B["med"] = B.mc_q.map(lambda s: float(np.median(json.loads(s))))
B = B[B.med >= 15]
B["z"] = norm.ppf(B.mc_pit.clip(.005, .995))
pairs = []
for gid, g in B.groupby("game_id"):
    r = g[["team", "player_id", "market", "z", "season"]].to_dict("records")
    for a, b in itertools.combinations(r, 2):
        rl = "same_player" if a["player_id"] == b["player_id"] else ("same" if a["team"] == b["team"] else "opp") + "_" + "_".join(sorted([a["market"], b["market"]]))
        pairs.append((a["season"], rl, a["z"], b["z"]))
P = pd.DataFrame(pairs, columns=["season", "rel", "za", "zb"])
res["residual_correlation"] = {"used": RHO, "measured": {rl: {str(s): dict(n=int(len(y)), r=round(float(np.corrcoef(y.za, y.zb)[0, 1]), 3)) for s, y in x.groupby("season")}
                                                         for rl, x in P.groupby("rel")}}

# ---- 5. slip-probability calibration over random combos (one rung per player-market, legs with read .3-.95)
pool = D[D.p_read.between(.3, .95)]
def sample_combos(k, n, same_game):
    out = []
    by_game = {g: x for g, x in pool.groupby("game_id")}
    by_week = {w: x for w, x in pool.groupby("week")}
    for _ in range(n):
        if same_game:
            g = rng.choice(list(by_game)); x = by_game[g]
        else:
            w = rng.choice(list(by_week)); x = by_week[w]
        pm = x.drop_duplicates(["player_id", "mk"]).sample(min(k * 3, len(x.drop_duplicates(["player_id", "mk"]))), random_state=int(rng.integers(1e9)))
        pm = pm.drop_duplicates("player_id")
        if not same_game: pm = pm.drop_duplicates("game_id")
        if len(pm) < k: continue
        legs = []
        for r in pm.head(k).itertuples():
            rr = x[(x.player_id == r.player_id) & (x.mk == r.mk)].sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            legs.append(rr)
        L = [dict(game_id=l.game_id, team=l.team, player_id=l.player_id, mk=l.mk) for l in legs]
        ps = np.array([l.p_read for l in legs])
        out.append(dict(k=k, same_game=same_game, p_ind=float(np.prod(ps)), p_cop=joint_prob(L, ps), hit=int(all(l.win for l in legs)),
                        be=float(np.prod([l.be for l in legs]))))
    return out
C = pd.DataFrame(sample_combos(2, 6000, True) + sample_combos(3, 4000, True) + sample_combos(2, 4000, False) + sample_combos(3, 4000, False))
res["slip_probability_calibration"] = {}
for (k, sg), x in C.groupby(["k", "same_game"]):
    rows = []
    for b, y in x.groupby(pd.cut(x.p_cop, [0, .05, .1, .2, .3, .4, .5, .6, .8, 1]), observed=True):
        rows.append(dict(bucket=str(b), n=int(len(y)), predicted_copula=round(float(y.p_cop.mean()), 3), predicted_independent=round(float(y.p_ind.mean()), 3),
                         fanduel_be=round(float(y.be.mean()), 3), hit=round(float(y.hit.mean()), 3)))
    res["slip_probability_calibration"][f"{k}_legs_{'same_game' if sg else 'cross_game'}"] = dict(
        n=int(len(x)), mean_pred=round(float(x.p_cop.mean()), 4), mean_hit=round(float(x.hit.mean()), 4),
        brier_copula=round(float(np.mean((x.p_cop - x.hit) ** 2)), 5), brier_independent=round(float(np.mean((x.p_ind - x.hit) ** 2)), 5), buckets=rows)

# ---- 6. slip strategies, per week, K disjoint slips each, graded at FanDuel prices
D["ev"] = D.p_read * D.price.map(dec)
def build(cands, k, K, score, same_game=False):
    """Greedy: best-scoring legs first; one leg per player; cross-game slips use one leg per game."""
    cands = cands.sort_values(score, ascending=False)
    used, slips = set(), []
    if same_game:
        for gid, x in cands.groupby("game_id", sort=False):
            x = x[~x.player_id.isin(used)].drop_duplicates("player_id")
            if len(x) < k: continue
            best = None
            for combo in itertools.combinations(x.head(8).itertuples(), k):
                L = [dict(game_id=c.game_id, team=c.team, player_id=c.player_id, mk=c.mk) for c in combo]
                pj = joint_prob(L, np.array([c.p_read for c in combo]))
                pay = float(np.prod([dec(c.price) for c in combo]))
                v = pj * pay if score == "ev" else pj
                if best is None or v > best[0]: best = (v, combo, pj, pay)
            if best: slips.append(best[1:]); used |= {c.player_id for c in best[1]}
        slips = sorted(slips, key=lambda s: -s[1] * (s[2] if score == "ev" else 1))[:K]
        return [(list(c), pj, pay) for c, pj, pay in slips]
    while len(slips) < K:
        cur, games = [], set()
        for c in cands.itertuples():
            if c.player_id in used or c.game_id in games: continue
            cur.append(c); games.add(c.game_id); used.add(c.player_id)
            if len(cur) == k: break
        if len(cur) < k: break
        slips.append((cur, float(np.prod([c.p_read for c in cur])), float(np.prod([dec(c.price) for c in cur]))))
    return slips
one = lambda d: d  # all rungs are candidates; build() keeps one leg per player
STRATS = {
    "read_2leg (read>=.50, best value)": (lambda d: d[d.p_read >= .5], 2, "ev", False),
    "read_3leg (read>=.50, best value)": (lambda d: d[d.p_read >= .5], 3, "ev", False),
    "anchor_3leg (read>=.75, any player)": (lambda d: d[d.p_read >= .75], 3, "ev", False),
    "anchor_3leg_step_up_players (read>=.75, STEP_UP players only)": (lambda d: d[(d.p_read >= .75) & (d.tag == "STEP_UP")], 3, "ev", False),
    "step_up_2leg_main (main line overs, STEP_UP)": (lambda d: d[(d.off == 0) & (d.tag == "STEP_UP")], 2, "ev", False),
    "step_up_2leg_line+10 (line+5..15 rung, STEP_UP)": (lambda d: d[d.off.between(5, 14.9) & (d.tag == "STEP_UP")], 2, "ev", False),
    "step_up_2leg_line+20 (line+15..25 rung, STEP_UP)": (lambda d: d[d.off.between(15, 25) & (d.tag == "STEP_UP")], 2, "ev", False),
    "same_game_2leg (read>=.60)": (lambda d: d[d.p_read >= .6], 2, "ev", True),
    "CONTROL book_favs_3leg (FanDuel be>=.75, heaviest first, no read)": (lambda d: d[d.be >= .75], 3, "be", False),
}
K = 6
S, slip_rows = {}, []
for name, (flt, k, score, sg) in STRATS.items():
    rows = []
    for w, d in D.groupby("week"):
        for legs, pj, pay in build(flt(d), k, K, score, sg):
            hit = int(all(l.win for l in legs))
            rows.append(dict(strategy=name, week=int(w), legs=" | ".join(f"{l.player} {l.mk} {l.rung}+ ({int(l.price):+d})" for l in legs),
                             pred=pj, fd_be=float(np.prod([l.be for l in legs])), payout=pay, hit=hit, profit=(pay - 1) if hit else -1.0,
                             leg_hits=int(sum(l.win for l in legs)), k=k))
    x = pd.DataFrame(rows); slip_rows += rows
    if x.empty: continue
    bs = [x.sample(len(x), replace=True, random_state=i).profit.mean() for i in range(2000)]
    S[name] = dict(slips=int(len(x)), predicted_hit=round(float(x.pred.mean()), 3), fanduel_implied=round(float(x.fd_be.mean()), 3),
                   actual_hit=round(float(x.hit.mean()), 3), hits=int(x.hit.sum()), avg_payout_decimal=round(float(x.payout.mean()), 2),
                   flat_roi=round(float(x.profit.mean()), 3), roi_ci90=[round(float(q), 3) for q in np.quantile(bs, [.05, .95])],
                   leg_hit_rate=round(float(x.leg_hits.sum() / (x.k.sum())), 3))
# random control for anchor_3: random legs with read>=.75, same structure
rc = []
for i in range(100):
    for w, d in D[D.p_read >= .75].groupby("week"):
        for legs, pj, pay in build(d.assign(r=rng.random(len(d))), 3, K, "r"):
            hit = all(l.win for l in legs); rc.append((pj, hit, (pay - 1) if hit else -1.0))
rc = np.array(rc, float)
S["CONTROL random_3leg (read>=.75, random picks, 100 draws)"] = dict(slips=int(len(rc)), predicted_hit=round(float(rc[:, 0].mean()), 3),
                                                                    actual_hit=round(float(rc[:, 1].mean()), 3), flat_roi=round(float(rc[:, 2].mean()), 3))
res["slip_strategies"] = S
pd.DataFrame(slip_rows).to_csv(OUT / "slips_graded.csv", index=False)
D.to_csv(OUT / "legs_scored.csv", index=False)
json.dump(res, open(OUT / "results.json", "w"), indent=1)
print(json.dumps({k: res[k] for k in ("data", "read_model", "slip_strategies")}, indent=1))
