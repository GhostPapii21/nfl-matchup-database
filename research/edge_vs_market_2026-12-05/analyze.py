"""Edge vs the FanDuel market: CLV, probability-vs-no-vig betting, market-anchored model, targets test.

Reads rows.csv (features.py). Writes results.json. Dev = weeks 10-11 (14 games), held-out = week 12 (16 games).
Weeks 13-16 are lockbox and never loaded. CIs: 90% game-cluster bootstrap (B=1000, seed 11).
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats, optimize

HERE = Path(__file__).resolve().parent
B, rng = 1000, np.random.default_rng(11)
d = pd.read_csv(HERE / "rows.csv")
d = d[d.actual.notna() & d.vf_p_o.notna()].copy()
d["split"] = np.where(d.week <= 11, "dev", "test")
eps = 1e-4
lg = lambda p: np.log(np.clip(p, eps, 1 - eps) / (1 - np.clip(p, eps, 1 - eps)))
ex = lambda z: 1 / (1 + np.exp(-z))
def payout(a): return a / 100 if a > 0 else 100 / -a   # profit per 1 unit staked

def boot(df, f):
    """90% CI of statistic f(df) by resampling games."""
    df = df.reset_index(drop=True)
    groups = [np.asarray(ix) for ix in df.groupby("game_id").indices.values()]
    vals = []
    for _ in range(B):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        try: vals.append(f(df.take(idx)))
        except Exception: pass
    return [round(float(np.nanpercentile(vals, 5)), 4), round(float(np.nanpercentile(vals, 95)), 4)]

res = {"n_rows": int(len(d)), "games": int(d.game_id.nunique()),
       "by_split": d.groupby("split").agg(rows=("game_id", "size"), games=("game_id", "nunique")).to_dict("index")}

# ---------- 0. Is the close sharper than the open? ----------
eff = {}
for mk, x in d.groupby("market"):
    yo, yc = (x.actual > x.line_o).astype(int), (x.actual > x.line_c).astype(int)
    eff[mk] = dict(n=len(x), brier_open=round(((x.p_over_nv_o - yo) ** 2).mean(), 4), brier_close=round(((x.p_over_nv_c - yc) ** 2).mean(), 4),
                   line_moved_share=round((x.line_o != x.line_c).mean(), 3), median_hours_open=round(x.hours_to_ko_o.median(), 1),
                   median_hours_close=round(x.hours_to_ko_c.median(), 1))
    # market move toward over (at the open line), translated with the model's survival shift
    mv = (x.p_over_nv_c + x.vf_shift) - x.p_over_nv_o
    big = mv.abs() >= 0.03
    side_over = mv[big] > 0
    won = np.where(side_over, x.actual[big] > x.line_o[big], x.actual[big] < x.line_o[big])
    eff[mk]["follow_the_move_at_open"] = dict(n=int(big.sum()), hit=round(float(won.mean()), 3))
res["0_open_vs_close"] = eff

# ---------- 1 & 2. Model picks: CLV, and results at open vs close prices ----------
def picks(x, pcol, when, thr):
    """Side where model P differs from that snapshot's no-vig by >= thr."""
    p, b = x[f"{pcol}_{when}"] if f"{pcol}_{when}" in x else x[pcol], x[f"p_over_nv_{when}"]
    e = p - b
    s = x[e.abs() >= thr].copy(); s["over_side"] = e[e.abs() >= thr] > 0
    L = s[f"line_{when}"]
    s["win"] = np.where(s.over_side, s.actual > L, s.actual < L).astype(float)
    s["push"] = s.actual == L
    pr = np.where(s.over_side, s[f"over_{when}"], s[f"under_{when}"])
    s["profit"] = np.where(s.push, 0, np.where(s.win == 1, [payout(a) for a in pr], -1.0))
    if when == "o":  # CLV: close no-vig prob of the picked side at the open line minus open no-vig prob
        pc = s.p_over_nv_c + s.vf_shift
        s["clv"] = np.where(s.over_side, pc - s.p_over_nv_o, s.p_over_nv_o - pc)
    return s

def summarize(s, clv=False, ci=True):
    if len(s) == 0: return dict(n=0)
    if not ci: boot_ = lambda *a: None
    else: boot_ = boot
    out = dict(n=int(len(s)), games=int(s.game_id.nunique()), overs=int(s.over_side.sum()),
               hit=round(float(s.win[~s.push].mean()), 3), hit_ci=boot_(s, lambda z: z.win[~z.push].mean()),
               roi=round(float(s.profit.mean()), 4), roi_ci=boot_(s, lambda z: z.profit.mean()))
    if clv:
        out.update(clv_mean=round(float(s.clv.mean()), 4), clv_ci=boot_(s, lambda z: z.clv.mean()), clv_pos_share=round(float((s.clv > 0.005).mean()), 3),
                   clv_neg_share=round(float((s.clv < -0.005).mean()), 3))
    return out

# baselines expressed as a probability-like signal: median over line -> lean
d["med_p"] = np.where(d.market == "receptions", np.where(d.med_rec > d.line_o, .6, np.where(d.med_rec < d.line_o, .4, .5)),
                      np.where(d.med_yds > d.line_o + 15, .6, np.where(d.med_yds < d.line_o - 15, .4, .5)))
d["med_p_o"] = d.med_p
d["med_p_c"] = np.where(d.market == "receptions", np.where(d.med_rec > d.line_c, .6, np.where(d.med_rec < d.line_c, .4, .5)),
                        np.where(d.med_yds > d.line_c + 15, .6, np.where(d.med_yds < d.line_c - 15, .4, .5)))
# engines: only where their pre-kick line equals the snapshot line (otherwise P(over) is for a different number)
for e in ("p_mc", "p_eq", "p_sp"):
    d[f"{e}_o"] = np.where(d.eng_line == d.line_o, d[e], np.nan)
    d[f"{e}_c"] = np.where(d.eng_line == d.line_c, d[e], np.nan)

THR = [0.0, 0.03, 0.05, 0.08, 0.12]
bet = {}
for mk, x in d.groupby("market"):
    bet[mk] = {}
    for m in ("vf_p", "med_p", "p_mc", "p_eq", "p_sp"):
        if m == "p_sp" and mk == "receptions": continue
        r = {}
        for thr in THR if m != "med_p" else [0.05]:
            for when in ("o", "c"):
                xx = x[x[f"{m}_{when}"].notna()]
                r[f"thr{thr}_{'open' if when == 'o' else 'close'}"] = {sp: summarize(picks(xx[xx.split == sp], m, when, thr), clv=when == "o", ci=sp == "test")
                                                                       for sp in ("dev", "test")} | {"all": summarize(picks(xx, m, when, thr), clv=when == "o")}
        bet[mk][m] = r
res["1_2_bets"] = bet

# threshold picked on dev ROI at the open (vf model), then read on held-out
pick = {}
for mk in bet:
    dv = {t: bet[mk]["vf_p"][f"thr{t}_open"]["dev"].get("roi", -9) for t in THR}
    t = max(dv, key=dv.get)
    pick[mk] = dict(chosen_thr=t, dev=bet[mk]["vf_p"][f"thr{t}_open"]["dev"], test=bet[mk]["vf_p"][f"thr{t}_open"]["test"])
res["2_threshold_dev_to_test"] = pick

# ---------- 3. Market-anchored model ----------
def feats(x, when):
    b = lg(x[f"p_over_nv_{when}"])
    L = x[f"line_{when}"]
    scale = np.where(x.market == "receptions", 1.0, 20.0)
    medgap = np.where(x.market == "receptions", x.med_rec - L, x.med_yds - L) / scale
    F = np.column_stack([lg(x[f"vf_p_{when}"]) - b, medgap, x.tgt_trend.fillna(0) / 3, (x.hours_to_ko_o > 48).astype(float) * 0])
    return b.values, F[:, :3]
def fit(x, when):
    b, F = feats(x, when); y = (x.actual > x[f"line_{when}"]).astype(float).values
    def nll(w):
        p = ex(b + w[0] + F @ w[1:]); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)) + 0.5 * 0.05 * np.sum(w[1:] ** 2)
    return optimize.minimize(nll, np.zeros(F.shape[1] + 1)).x
def predict(w, x, when):
    b, F = feats(x, when); return ex(b + w[0] + F @ w[1:])
def ll(p, y): p = np.clip(p, eps, 1 - eps); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
anch = {}
for mk, x in d.groupby("market"):
    anch[mk] = {}
    for when in ("o", "c"):
        tr, te = x[x.split == "dev"], x[x.split == "test"].copy()
        w = fit(tr, when)
        y = (te.actual > te[f"line_{when}"]).astype(float).values
        te["pa"] = predict(w, te, when); te["y"] = y
        te["pv"] = np.clip(te[f"vf_p_{when}"], eps, 1 - eps)
        dl = lambda z: ll(z.pa.values, z.y.values) - ll(z[f"p_over_nv_{when}"].values, z.y.values)
        dv = lambda z: ll(z.pv.values, z.y.values) - ll(z[f"p_over_nv_{when}"].values, z.y.values)
        # bets from the anchored model on held-out: edge >= 3 pts vs no-vig
        te["e"] = te.pa - te[f"p_over_nv_{when}"]
        s = te[te.e.abs() >= 0.03].copy(); s["over_side"] = s.e > 0
        Lw = s[f"line_{when}"]
        s["win"] = np.where(s.over_side, s.actual > Lw, s.actual < Lw).astype(float); s["push"] = s.actual == Lw
        pr = np.where(s.over_side, s[f"over_{when}"], s[f"under_{when}"])
        s["profit"] = np.where(s.win == 1, [payout(a) for a in pr], -1.0)
        anch[mk]["open" if when == "o" else "close"] = dict(
            coef=dict(zip(["intercept", "model_minus_book_logit", "median_gap", "target_trend"], np.round(w, 3).tolist())),
            test_n=int(len(te)), logloss_book=round(ll(te[f"p_over_nv_{when}"].values, y), 4), logloss_anchored=round(ll(te.pa.values, y), 4),
            anchored_minus_book=round(dl(te), 4), anchored_minus_book_ci=boot(te, dl),
            scratch_minus_book=round(dv(te), 4), scratch_minus_book_ci=boot(te, dv),
            bets_3pt=summarize(s) if len(s) else dict(n=0))
res["3_market_anchored"] = anch

# ---------- 4. Targets / receptions: does the model know volume better than the line? ----------
def implied_mean_rec(L, p, cr):
    """Mean receptions so that NegBin(targets)->Binomial(catch) gives P(rec > L) = p. Uses the model's k and the player's catch rate."""
    k = 13.1
    def surv(mu_r):
        mu_t = mu_r / cr; t = np.arange(0, 40)
        pt = stats.nbinom.pmf(t, k, k / (k + mu_t))
        return float(np.sum(pt * stats.binom.sf(np.floor(L), t, cr)))
    try: return optimize.brentq(lambda m: surv(m) - p, 0.05, 15)
    except ValueError: return np.nan
r = d[d.market == "receptions"].copy()
r["cr"] = (r.vf_rec / r.vf_tgt).clip(0.3, 0.95)
r["mkt_rec"] = [implied_mean_rec(L, p, c) for L, p, c in zip(r.line_c, r.p_over_nv_c, r.cr)]
r["mkt_tgt"] = r.mkt_rec / r.cr
r = r.dropna(subset=["mkt_rec", "act_tgt"])
def mae(a, b): return float(np.mean(np.abs(a - b)))
tg = dict(n=int(len(r)), games=int(r.game_id.nunique()),
          rec_mae_model=round(mae(r.vf_rec, r.act_rec), 3), rec_mae_market=round(mae(r.mkt_rec, r.act_rec), 3),
          rec_mae_diff_ci=boot(r, lambda z: mae(z.vf_rec, z.act_rec) - mae(z.mkt_rec, z.act_rec)),
          tgt_mae_model=round(mae(r.vf_tgt, r.act_tgt), 3), tgt_mae_market_implied=round(mae(r.mkt_tgt, r.act_tgt), 3),
          tgt_mae_diff_ci=boot(r, lambda z: mae(z.vf_tgt, z.act_tgt) - mae(z.mkt_tgt, z.act_tgt)))
# does (model - market) predict (actual - market)? slope 0 = no info beyond the line; 1 = market should move all the way
def slope(z, a, m, act):
    xx, yy = z[a] - z[m], z[act] - z[m]; return float(np.polyfit(xx, yy, 1)[0])
tg["rec_residual_slope"] = round(slope(r, "vf_rec", "mkt_rec", "act_rec"), 3)
tg["rec_residual_slope_ci"] = boot(r, lambda z: slope(z, "vf_rec", "mkt_rec", "act_rec"))
tg["tgt_residual_slope"] = round(slope(r, "vf_tgt", "mkt_tgt", "act_tgt"), 3)
tg["tgt_residual_slope_ci"] = boot(r, lambda z: slope(z, "vf_tgt", "mkt_tgt", "act_tgt"))
tg["model_mean_rec_minus_actual"] = round(float((r.vf_rec - r.act_rec).mean()), 3)
tg["market_mean_rec_minus_actual"] = round(float((r.mkt_rec - r.act_rec).mean()), 3)
res["4_targets"] = tg

# ---------- sample size needed ----------
res["sample_size_note"] = {f"n_for_{e}pt_edge_at_-110": int(np.ceil((1.645 * 0.5 / (e / 100)) ** 2)) for e in (2, 3, 5)}

(HERE / "results.json").write_text(json.dumps(res, indent=1, default=float))
print(json.dumps(res, indent=1, default=float)[:200])
