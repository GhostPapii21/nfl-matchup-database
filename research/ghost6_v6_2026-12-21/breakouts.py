"""Breakout detection from SIM V7 joint draws (GHOST6 V6 sec. 11).

Breakout = engines/matchup12/usage.is_breakout (PR 334 definition, unchanged): RB scrimmage > 130 with a TD, or PPR > 22;
WR/TE receiving > 110 or PPR > 22. P(breakout) is computed per player from the SAME joint draws (PPR uses that draw's
catches, yards and TDs together). Universe = every WR/TE/RB with an offensive touch in the game; players the engine did
not model get P = 0 and count as misses. Top-10 per week, plus precision/recall/AUC over the whole universe.

python research/ghost6_v6_2026-12-21/breakouts.py --dirs B=runs/bias_repair D=runs/abcd_D --weeks 2026:9-14
A (old TD allocation) receipts are REFUSED_INTEGRITY by design; they are scored here as the frozen baseline.
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engines.sim_v7 import data as D, bias_repair as B  # noqa: E402

def is_breakout(pos, rec_yds, rush_yds, tds, ppr):
    scrim = rec_yds + rush_yds
    return np.where(pos == "RB", ((scrim > 130) & (tds >= 1)) | (ppr > 22), (rec_yds > 110) | (ppr > 22))

def ppr(rec, recyds, rushyds, tds):
    return rec + 0.1 * (recyds + rushyds) + 6 * tds

def universe(gid, modeled):
    act = D.actual_player_stats(gid)
    pos = D.load_players().set_index("gsis_id").position_group
    rows = []
    for pid, a in act.iterrows():
        p = pos.get(pid)
        if p not in ("WR", "TE", "RB") or (a.tgt + a.car) <= 0:
            continue
        tds = a.rectd + a.rushtd
        pp = ppr(a.rec, a.recyds, a.rushyds, tds)
        rows.append(dict(player_id=pid, pos=p, breakout=bool(is_breakout(np.array(p), a.recyds, a.rushyds, tds, pp)),
                         act_vol=a.tgt + a.car, act_ppr=pp, modeled=pid in modeled))
    return rows

def score_dir(d, weeks):
    out = []
    for jp in sorted(glob.glob(os.path.join(d, "*.json"))):
        r = json.load(open(jp))
        if r.get("status") not in ("OK", "REFUSED_INTEGRITY") or (r["season"], r["week"]) not in weeks:
            continue
        X = np.load(jp.replace(".json", ".npz"))
        modeled = {p["player_id"]: p for p in r["players"] if p["role"] != "QB"}
        pb, vol, ppr_mean = {}, {}, {}
        for pid, p in modeled.items():
            g = lambda s: X[f"{pid}|{s}"].astype(float) if f"{pid}|{s}" in X else 0.0
            tds = g("rectd") + g("rushtd")
            pp = ppr(g("rec"), g("recyds"), g("rushyds"), tds)
            posv = np.array("RB" if p["pos"] == "RB" else "WR")
            pb[pid] = float(is_breakout(posv, g("recyds"), g("rushyds"), tds, pp).mean())
            vol[pid] = float(np.mean(g("tgt") + g("car")))
            ppr_mean[pid] = float(np.mean(pp))
        for u in universe(r["game_id"], modeled):
            out.append(dict(game_id=r["game_id"], season=r["season"], week=r["week"], **u,
                            p_breakout=pb.get(u["player_id"], 0.0), sim_vol=vol.get(u["player_id"], 0.0),
                            sim_ppr=ppr_mean.get(u["player_id"], 0.0)))
    return pd.DataFrame(out)

def auc(y, s):
    y, s = np.asarray(y, bool), np.asarray(s, float)
    pos, neg = s[y], s[~y]
    if not len(pos) or not len(neg):
        return float("nan")
    r = pd.Series(np.r_[pos, neg]).rank().values
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))

def summarize(df, k=10):
    weeks = []
    for (s, w), g in df.groupby(["season", "week"]):
        top = g.sort_values("p_breakout", ascending=False).head(k)
        weeks.append(dict(season=s, week=w, games=g.game_id.nunique(), breakouts=int(g.breakout.sum()),
                          hits_top10=int(top.breakout.sum()),
                          breakouts_unmodeled=int((g.breakout & ~g.modeled).sum())))
    W = pd.DataFrame(weeks)
    y, p = df.breakout.values, df.p_breakout.values
    fn = df[df.breakout & (df.p_breakout < df.groupby(["season", "week"]).p_breakout.transform(lambda x: x.nlargest(k).min()))]
    opp_driven = (df.breakout & (df.act_vol >= 1.25 * df.sim_vol.clip(lower=1))).sum()
    return dict(weeks=W.to_dict("records"), hits=int(W.hits_top10.sum()), picks=int(k * len(W)),
                breakouts=int(W.breakouts.sum()), precision_top10=round(W.hits_top10.sum() / (k * len(W)), 3),
                recall_top10=round(W.hits_top10.sum() / max(W.breakouts.sum(), 1), 3), auc=round(auc(y, p), 3),
                brier=round(float(np.mean((p - y) ** 2)), 4), mean_p=round(float(p.mean()), 4), base_rate=round(float(y.mean()), 4),
                breakouts_unmodeled=int(W.breakouts_unmodeled.sum()),
                breakouts_opportunity_driven=int(opp_driven), breakouts_efficiency_driven=int(df.breakout.sum() - opp_driven),
                missed_top10=int(len(fn)), missed_volume_underpredicted=int((fn.act_vol >= 1.25 * fn.sim_vol.clip(lower=1)).sum()))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="+", required=True)
    ap.add_argument("--weeks", nargs="+", required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "research/ghost6_v6_2026-12-21/breakouts"))
    a = ap.parse_args()
    D.PBP_FILES[2026] = B.PBP_2026_REPLAY
    weeks = {(s, w) for s, w in B._parse_seasons(a.weeks)}
    os.makedirs(a.out, exist_ok=True)
    res = {}
    for spec in a.dirs:
        name, d = spec.split("=")
        df = score_dir(d, weeks)
        df.to_csv(os.path.join(a.out, f"rows_{name}.csv.gz"), index=False)
        res[name] = summarize(df)
        # trailing-average baseline on the same universe: rank by the engine-free sim_ppr proxy is NOT used;
        # baseline = player's mean PPR over prior games in the replay window (from actuals before this week)
        print(name, {k: v for k, v in res[name].items() if k != "weeks"})
    json.dump(res, open(os.path.join(a.out, "breakouts.json"), "w"), indent=1, default=float)
