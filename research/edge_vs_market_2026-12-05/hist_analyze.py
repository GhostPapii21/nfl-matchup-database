"""2024-25 FanDuel receiving props: no-vig threshold, market-anchored model, targets test, and the three leads.

Dev = 2024 season, held-out = 2025 season. CIs: 90% game-cluster bootstrap (B=2000, seed 5). Writes hist_results.json.
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
from scipy import optimize, stats

HERE = Path(__file__).resolve().parent
rng = np.random.default_rng(5); B = 2000
d = pd.read_csv(HERE / "hist_rows.csv")
d = d[d.actual.notna() & d.vf_p.notna()].copy()
d["y"] = (d.actual > d.line).astype(float)
d["split"] = np.where(d.season == 2024, "dev", "test")
eps = 1e-4
lg = lambda p: np.log(np.clip(p, eps, 1 - eps) / (1 - np.clip(p, eps, 1 - eps)))
ex = lambda z: 1 / (1 + np.exp(-z))
def payout(a): return np.where(a > 0, a / 100, 100 / -a)

def ci_mean(x, g):
    """90% CI of mean(x) resampling games g (ratio of sums)."""
    df = pd.DataFrame({"x": x, "g": g}).groupby("g").x.agg(["sum", "count"])
    s, n = df["sum"].values, df["count"].values
    idx = rng.integers(0, len(s), (B, len(s)))
    v = s[idx].sum(1) / n[idx].sum(1)
    return [round(float(np.percentile(v, 5)), 4), round(float(np.percentile(v, 95)), 4)]

def bets(x, side_over):
    """Grade a set of bets at FanDuel's actual price."""
    won = np.where(side_over, x.actual > x.line, x.actual < x.line)
    price = np.where(side_over, x.over, x.under)
    prof = np.where(won, payout(price), -1.0)
    if len(x) == 0: return dict(n=0)
    return dict(n=int(len(x)), games=int(x.game_id.nunique()), overs=int(np.sum(side_over)), hit=round(float(won.mean()), 3),
                hit_ci=ci_mean(won.astype(float), x.game_id.values), roi=round(float(prof.mean()), 4), roi_ci=ci_mean(prof, x.game_id.values),
                breakeven=round(float(np.mean(np.where(price > 0, 100 / (price + 100), -price / (-price + 100)))), 3))
def ll(p, y): p = np.clip(p, eps, 1 - eps); return -(y * np.log(p) + (1 - y) * np.log(1 - p))

res = {"rows": int(len(d)), "games": int(d.game_id.nunique()), "by_split": d.groupby("split").agg(rows=("y", "size"), games=("game_id", "nunique")).to_dict("index"),
       "median_minutes_before_kickoff": float(d.mins_to_ko.median())}

# ---------- accuracy vs the book ----------
acc = {}
for (mk, sp), x in d.groupby(["market", "split"]):
    acc[f"{mk}_{sp}"] = dict(n=len(x), over_hit=round(x.y.mean(), 3), book_mean_p=round(x.p_over_nv.mean(), 3), vf_mean_p=round(x.vf_p.mean(), 3),
                             brier_book=round(((x.p_over_nv - x.y) ** 2).mean(), 4), brier_vf=round(((x.vf_p - x.y) ** 2).mean(), 4),
                             vf_minus_book_logloss=round(float((ll(x.vf_p, x.y) - ll(x.p_over_nv, x.y)).mean()), 4),
                             vf_minus_book_logloss_ci=ci_mean(ll(x.vf_p, x.y) - ll(x.p_over_nv, x.y), x.game_id.values))
res["accuracy"] = acc

# ---------- no-vig threshold (from scratch): choose on 2024, read 2025 ----------
THR = [0.03, 0.05, 0.08, 0.12, 0.16]
thr_res = {}
for mk, x in d.groupby("market"):
    thr_res[mk] = {}
    for t in THR:
        for sp in ("dev", "test"):
            z = x[x.split == sp]; e = z.vf_p - z.p_over_nv; s = z[e.abs() >= t]
            thr_res[mk][f"thr{t}_{sp}"] = bets(s, (e[e.abs() >= t] > 0).values)
    best = max(THR, key=lambda t: thr_res[mk][f"thr{t}_dev"].get("roi", -9))
    thr_res[mk]["chosen_on_dev"] = best
    thr_res[mk]["held_out_at_chosen"] = thr_res[mk][f"thr{best}_test"]
res["no_vig_threshold"] = thr_res

# ---------- market-anchored ----------
def feats(x):
    scale = np.where(x.market == "receptions", 1.0, 20.0)
    medgap = np.where(x.market == "receptions", x.med_rec - x.line, x.med_yds - x.line) / scale
    return lg(x.p_over_nv.values), np.column_stack([lg(x.vf_p.values) - lg(x.p_over_nv.values), medgap, x.tgt_trend.fillna(0).values / 3])
NAMES = ["intercept", "model_minus_book_logit", "median_gap", "target_trend"]
anch = {}
for mk, x in d.groupby("market"):
    tr, te = x[x.split == "dev"], x[x.split == "test"].copy()
    b, F = feats(tr); y = tr.y.values
    nll = lambda w: np.mean(ll(ex(b + w[0] + F @ w[1:]), y))
    w = optimize.minimize(nll, np.zeros(4)).x
    # coefficient SEs by game bootstrap on dev
    gids = tr.game_id.unique(); gi = {g: np.where(tr.game_id.values == g)[0] for g in gids}; ws = []
    for _ in range(200):
        ix = np.concatenate([gi[g] for g in rng.choice(gids, len(gids))])
        bb, FF, yy = b[ix], F[ix], y[ix]
        ws.append(optimize.minimize(lambda v: np.mean(ll(ex(bb + v[0] + FF @ v[1:]), yy)), w).x)
    ws = np.array(ws)
    bt, Ft = feats(te); te["pa"] = ex(bt + w[0] + Ft @ w[1:])
    diff = ll(te.pa.values, te.y.values) - ll(te.p_over_nv.values, te.y.values)
    one = {}
    for j, nm in enumerate(NAMES[1:], 1):   # single-feature anchored fits, to see which carries the gain
        w1 = optimize.minimize(lambda v: np.mean(ll(ex(b + v[0] + F[:, j - 1] * v[1]), y)), np.zeros(2)).x
        p1 = ex(bt + w1[0] + Ft[:, j - 1] * w1[1])
        dd = ll(p1, te.y.values) - ll(te.p_over_nv.values, te.y.values)
        one[nm] = dict(coef=round(float(w1[1]), 3), test_logloss_minus_book=round(float(dd.mean()), 5), ci=ci_mean(dd, te.game_id.values))
    e = te.pa - te.p_over_nv
    anch[mk] = dict(coef={n: [round(float(w[i]), 3), [round(float(np.percentile(ws[:, i], 5)), 3), round(float(np.percentile(ws[:, i], 95)), 3)]] for i, n in enumerate(NAMES)},
                    test_n=int(len(te)), test_logloss_minus_book=round(float(diff.mean()), 5), ci=ci_mean(diff, te.game_id.values),
                    single_feature=one,
                    bets_2pt=bets(te[e.abs() >= .02], (e[e.abs() >= .02] > 0).values), bets_4pt=bets(te[e.abs() >= .04], (e[e.abs() >= .04] > 0).values))
res["market_anchored"] = anch

# ---------- targets: model vs line-implied ----------
def implied_mean_rec(L, p, cr, k=13.1):
    t = np.arange(0, 40)
    def surv(mu_r):
        mu_t = mu_r / cr; pt = stats.nbinom.pmf(t, k, k / (k + mu_t)); return float(np.sum(pt * stats.binom.sf(np.floor(L), t, cr)))
    try: return optimize.brentq(lambda m: surv(m) - p, 0.05, 15)
    except ValueError: return np.nan
r = d[d.market == "receptions"].copy()
r["crc"] = r.cr.clip(0.3, 0.95)
r["mkt_rec"] = [implied_mean_rec(L, p, c) for L, p, c in zip(r.line, r.p_over_nv, r.crc)]
r["mkt_tgt"] = r.mkt_rec / r.crc
r = r.dropna(subset=["mkt_rec", "act_tgt"])
tg = {}
for sp, z in r.groupby("split"):
    ae = lambda a, b: np.abs(z[a] - z[b]).values
    sl = lambda a, m, act: float(np.polyfit(z[a] - z[m], z[act] - z[m], 1)[0])
    gids = z.game_id.unique(); gi = {g: np.where(z.game_id.values == g)[0] for g in gids}
    bs = []
    for _ in range(500):
        ix = np.concatenate([gi[g] for g in rng.choice(gids, len(gids))]); zz = z.iloc[ix]
        bs.append([np.polyfit(zz.vf_rec - zz.mkt_rec, zz.act_rec - zz.mkt_rec, 1)[0], np.polyfit(zz.vf_tgt - zz.mkt_tgt, zz.act_tgt - zz.mkt_tgt, 1)[0]])
    bs = np.array(bs)
    tg[sp] = dict(n=int(len(z)), rec_mae_model=round(ae("vf_rec", "act_rec").mean(), 3), rec_mae_market=round(ae("mkt_rec", "act_rec").mean(), 3),
                  rec_mae_diff_ci=ci_mean(ae("vf_rec", "act_rec") - ae("mkt_rec", "act_rec"), z.game_id.values),
                  tgt_mae_model=round(ae("vf_tgt", "act_tgt").mean(), 3), tgt_mae_market=round(ae("mkt_tgt", "act_tgt").mean(), 3),
                  tgt_mae_diff_ci=ci_mean(ae("vf_tgt", "act_tgt") - ae("mkt_tgt", "act_tgt"), z.game_id.values),
                  rec_slope=round(sl("vf_rec", "mkt_rec", "act_rec"), 3), rec_slope_ci=np.percentile(bs[:, 0], [5, 95]).round(3).tolist(),
                  tgt_slope=round(sl("vf_tgt", "mkt_tgt", "act_tgt"), 3), tgt_slope_ci=np.percentile(bs[:, 1], [5, 95]).round(3).tolist())
res["targets"] = tg

# ---------- the three leads from the 2026 test ----------
leads = {}
y_ = d[d.market == "receiving_yards"]
for sp, z in y_.groupby("split"):
    for t in (10, 15, 20, 30):
        gap = z.med_yds - z.line
        o, u = z[gap >= t], z[gap <= -t]
        leads[f"yds_median_gap_{t}_{sp}"] = dict(over=bets(o, np.ones(len(o), bool)), under=bets(u, np.zeros(len(u), bool)),
                                                 both=bets(pd.concat([o, u]), np.r_[np.ones(len(o), bool), np.zeros(len(u), bool)]))
for (mk, sp), z in d.groupby(["market", "split"]):
    for t in (1.5, 2.5):
        up = z[z.tgt_trend >= t]; dn = z[z.tgt_trend <= -t]
        leads[f"{mk}_target_spike_fade_{t}_{sp}"] = dict(spike_under=bets(up, np.zeros(len(up), bool)), drop_over=bets(dn, np.ones(len(dn), bool)))
res["leads"] = leads
res["sample_size_note"] = {f"bets_for_{e}pt_edge": int(np.ceil((1.645 * 0.5 / (e / 100)) ** 2)) for e in (2, 3, 5)}
(HERE / "hist_results.json").write_text(json.dumps(res, indent=1, default=float))
print("ok")
