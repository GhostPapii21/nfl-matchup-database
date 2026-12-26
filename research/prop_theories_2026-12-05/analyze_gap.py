"""Hit rate / ROI by season-average and season-median gap to the FanDuel line, and by why the line was low.

Reads gap_table.csv. Splits: rec yds dev = wk8-10, held-out = wk11-12; receptions dev = wk10-11, held-out = wk12.
CIs = 90% game-cluster bootstrap. ROI = flat 1u at FanDuel's actual price. Output results.json + printed tables.
"""
import json
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
D = pd.read_csv(HERE / "gap_table.csv")
rng = np.random.default_rng(11)

def dec(a): return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))
def imp(a): return np.where(a > 0, 100 / (a + 100), -a / (-a + 100))
D = D[D.actual != D.line].copy()                                        # pushes void
D["over_win"] = (D.actual > D.line).astype(int)
D["p_over_profit"] = np.where(D.over_win == 1, dec(D.over) - 1, -1.0)
D["p_under_profit"] = np.where(D.under.notna(), np.where(D.over_win == 0, dec(D.under.fillna(-110)) - 1, -1.0), np.nan)
D["nv_over"] = np.where(D.under.notna(), imp(D.over) / (imp(D.over) + imp(D.under.fillna(-110))), np.nan)
yd = D.market == "receiving_yards"
D["szn"] = np.where(yd, D.szn_yds, D.szn_rec); D["med"] = np.where(yd, D.med_yds, D.med_rec); D["l3"] = np.where(yd, D.l3_yds, D.l3_rec)
D["gap_avg"] = D.szn - D.line; D["gap_med"] = D.med - D.line
D["gap_avg_pct"] = D.gap_avg / np.where(yd, np.maximum(D.line, 10), np.maximum(D.line, 1))
D["split"] = np.where(yd, np.where(D.week <= 10, "dev", "eval"), np.where(D.week <= 11, "dev", "eval"))
# why the line sits below the average
D["r_injury"] = (D.inj_status.isin(["Questionable", "Doubtful"]) | (D.missed_last == 1)).astype(int)
D["r_qb_change"] = D.qb_change
D["r_role_drop"] = ((D.l3_snap < D.szn_snap - 0.10) | (D.l3_tshare < 0.8 * D.szn_tshare)).astype(int)
D["r_slump"] = (D.l3 < 0.75 * D.szn).astype(int)
D["r_tough_def"] = (np.where(yd, D.def_rank_yds, D.def_rank_rec) <= 8).astype(int)
D["r_low_team_total"] = (D.implied_tt < 20).astype(int)
D["r_comp_returns"] = D.comp_returns
D["r_avg_inflated"] = (D.med <= D.line).astype(int)                     # one big game props up the mean; the median is at/below the line
R = ["r_injury", "r_qb_change", "r_role_drop", "r_slump", "r_tough_def", "r_low_team_total", "r_comp_returns", "r_avg_inflated"]
D["n_reasons"] = D[R].sum(axis=1)
D["r_none"] = (D.n_reasons == 0).astype(int)
D.to_csv(HERE / "gap_table_scored.csv", index=False)

def stat(d, side="over"):
    win = d.over_win if side == "over" else 1 - d.over_win
    prof = d.p_over_profit if side == "over" else d.p_under_profit
    m = prof.notna(); d, win, prof = d[m], win[m], prof[m]
    if len(d) == 0: return dict(n=0)
    games = d.game_id.unique(); idx = {g: np.where(d.game_id.values == g)[0] for g in games}
    bh, br = [], []
    for _ in range(1000):
        s = np.concatenate([idx[g] for g in rng.choice(games, len(games))])
        bh.append(win.values[s].mean()); br.append(prof.values[s].mean())
    out = dict(n=int(len(d)), hit=round(win.mean(), 3), hit_ci=[round(np.percentile(bh, 5), 3), round(np.percentile(bh, 95), 3)],
               roi=round(prof.mean(), 3), roi_ci=[round(np.percentile(br, 5), 3), round(np.percentile(br, 95), 3)])
    if d.nv_over.notna().any():
        nv = d.nv_over if side == "over" else 1 - d.nv_over
        out["book_said"] = round(nv[d.nv_over.notna()].mean(), 3)
    return out

res = {}
def show(title, tab):
    print(f"\n## {title}")
    for k, v in tab.items():
        if v.get("n", 0): print(f"  {k:<34} n={v['n']:>4} hit={v['hit']:.3f} {v['hit_ci']} roi={v['roi']:+.3f} {v['roi_ci']}" + (f" book={v['book_said']:.3f}" if 'book_said' in v else ""))
    res[title] = tab

BY = {"receiving_yards": [-1e9, -15, -5, 5, 10, 15, 25, 1e9], "receptions": [-1e9, -1, -0.5, 0.5, 1, 1.5, 1e9]}
for mk in ["receiving_yards", "receptions"]:
    M = D[D.market == mk]
    for g in ["gap_avg", "gap_med"]:
        for side in ["over", "under"]:
            cut = pd.cut(M[g], BY[mk])
            show(f"{mk} {g} buckets, {side} (all weeks)", {str(k): stat(M[cut == k], side) for k in cut.cat.categories})
    # does the gap carry information the price doesn't? residual vs no-vig (2-sided lines only)
    T = M[M.nv_over.notna()]
    cut = pd.cut(T.gap_avg, BY[mk])
    res[f"{mk} gap_avg: over rate minus no-vig"] = {str(k): dict(n=int((cut == k).sum()), over=round(T.over_win[cut == k].mean(), 3), nv=round(T.nv_over[cut == k].mean(), 3))
                                                    for k in cut.cat.categories}

# ---------- Rico's case: book well below the season average ----------
THR = {"receiving_yards": 10, "receptions": 1.0}
for mk in ["receiving_yards", "receptions"]:
    M = D[D.market == mk]
    low = M[M.gap_avg >= THR[mk]]
    tab = {"ALL avg >= line+%s" % THR[mk]: stat(low)}
    for r in R + ["r_none"]:
        tab[r] = stat(low[low[r] == 1]); tab[r + " (absent)"] = stat(low[low[r] == 0])
    for k in [0, 1, 2]:
        tab[f"n_reasons=={k}" if k < 2 else "n_reasons>=2"] = stat(low[low.n_reasons == k] if k < 2 else low[low.n_reasons >= 2])
    tab["median ALSO above line"] = stat(low[low.med > low.line]); tab["median at/below line"] = stat(low[low.med <= low.line])
    show(f"{mk}: line {THR[mk]}+ below season avg, OVER, by reason (all weeks)", tab)
    res[f"{mk} reason prevalence when low"] = {r: round(low[r].mean(), 3) for r in R + ["r_none"]}
    res[f"{mk} reason prevalence all lines"] = {r: round(M[r].mean(), 3) for r in R + ["r_none"]}

# ---------- held-out: threshold chosen on dev ----------
GRID = {"receiving_yards": [5, 10, 15, 20, 25], "receptions": [0.5, 1, 1.5, 2]}
ho = {}
for mk in ["receiving_yards", "receptions"]:
    M = D[D.market == mk]
    for g in ["gap_avg", "gap_med"]:
        for filt in ["all", "clean (no reason)"]:
            dv, evl = M[M.split == "dev"], M[M.split == "eval"]
            if filt != "all": dv, evl = dv[dv.r_none == 1], evl[evl.r_none == 1]
            cand = [(t, stat(dv[dv[g] >= t])) for t in GRID[mk]]
            cand = [c for c in cand if c[1].get("n", 0) >= 20]
            if not cand: continue
            t, s = max(cand, key=lambda c: c[1]["roi"])
            ho[f"{mk} {g} {filt}"] = dict(threshold=t, dev=s, eval=stat(evl[evl[g] >= t]))
            # symmetric under side
            candu = [(t, stat(dv[dv[g] <= -t], "under")) for t in GRID[mk]]
            candu = [c for c in candu if c[1].get("n", 0) >= 20]
            if candu:
                tu, su = max(candu, key=lambda c: c[1]["roi"])
                ho[f"{mk} {g} {filt} UNDER"] = dict(threshold=-tu, dev=su, eval=stat(evl[evl[g] <= -tu], "under"))
print("\n## Held-out (threshold picked on dev by ROI, n>=20)")
for k, v in ho.items():
    print(f"  {k:<46} t={v['threshold']:>5}  dev n={v['dev']['n']} hit={v['dev']['hit']} roi={v['dev']['roi']:+.3f} | eval n={v['eval'].get('n')} hit={v['eval'].get('hit')} {v['eval'].get('hit_ci')} roi={v['eval'].get('roi')} {v['eval'].get('roi_ci')}")
res["held_out"] = ho

# ---------- PR 208 lead replication: |median gap| >= 15 yds, close line vs open line ----------
Y = D[(D.market == "receiving_yards") & (D.src == "fd_main_2sided")].copy()
o = Y[Y.gap_med >= 15]; u = Y[Y.gap_med <= -15]
both = pd.concat([o.assign(w=o.over_win, p=o.p_over_profit), u.assign(w=1 - u.over_win, p=u.p_under_profit)])
res["pr208_median15_close"] = dict(over=stat(o), under=stat(u, "under"), n_both=int(len(both)), hit_both=round(both.w.mean(), 3), roi_both=round(both.p.mean(), 3))
print("\n## PR208 lead at the CLOSE line (wk10-12):", res["pr208_median15_close"])
json.dump(res, open(HERE / "gap_results.json", "w"), indent=1, default=str)

# ---------- relative gap (gap / max(line, 10 yds or 1 rec)), the smoother version of the same idea ----------
rel = {}
for mk, fl in [("receiving_yards", 10), ("receptions", 1)]:
    M = D[D.market == mk].copy()
    for g in ["gap_med", "gap_avg"]:
        M["p"] = M[g] / np.maximum(M.line, fl)
        for t in [0.15, 0.3, 0.5]:
            for sp in ["dev", "eval"]:
                rel[f"{mk} {g}/line >= {t} OVER {sp}"] = stat(M[(M.p >= t) & (M.split == sp)])
show("relative gap, OVER, dev vs held-out", rel)
json.dump(res, open(HERE / "gap_results.json", "w"), indent=1, default=str)
