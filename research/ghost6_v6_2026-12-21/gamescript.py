"""Game-script accuracy from SIM V7 joint draws (GHOST6 V6 sec. 5): both teams jointly, quarter by quarter.

For every replayed game: halftime and final points/margin/total CRPS, scenario probabilities (favorite_controls /
competitive / underdog_chases / residual, engine.classify on halftime and final margin) scored with Brier against the
actual script, home/away points correlation, and whether conditioning on the actual script improves the team
pass/rush volume forecast (does the engine's workload respond to script the way real games do?).

python research/ghost6_v6_2026-12-21/gamescript.py --dirs B=runs/bias_repair C=runs/abcd_rho035 --weeks 2026:3-14
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engines.sim_v7 import data as D, engine as E, bias_repair as B  # noqa: E402

SCEN = ("favorite_controls", "competitive", "underdog_chases", "residual")

def actual_volume(gid, team):
    P = D.load_pbp()
    g = P[(P.game_id == gid) & (P.posteam == team) & (P.two_point_attempt != 1)]
    return float(((g.pass_attempt == 1) & (g.sack != 1)).sum()), float((g.rush_attempt == 1).sum())

def game_rows(r, X):
    h, a = r["home"], r["away"]
    ag = D.actual_game(r["game_id"])
    imp = r.get("implied") or {}
    fav = h if imp.get(h, 0) >= imp.get(a, 0) else a
    dog = a if fav == h else h
    q = {t: {k: float(v) for k, v in (ag["home_q"] if t == h else ag["away_q"]).items()} for t in (h, a)}
    act = dict(H=(q[fav]["q1"] + q[fav]["q2"]) - (q[dog]["q1"] + q[dog]["q2"]),
               F=sum(q[fav].values()) - sum(q[dog].values()))
    sH = (X[f"{fav}|q1"] + X[f"{fav}|q2"]) - (X[f"{dog}|q1"] + X[f"{dog}|q2"])
    sF = X[f"{fav}|pts"] - X[f"{dog}|pts"]
    sim_m = E.classify(sH, sF, include_residual=True)
    act_m = E.classify(np.array([act["H"]]), np.array([act["F"]]), include_residual=True)
    actual_s = next(s for s in SCEN if act_m[s][0])
    row = dict(game_id=r["game_id"], season=r["season"], week=r["week"], actual_script=actual_s,
               sim_home_away_pts=(X[f"{h}|pts"], X[f"{a}|pts"]))
    for s in SCEN:
        p = float(sim_m[s].mean())
        row[f"p_{s}"] = p
        row[f"brier_{s}"] = (p - float(s == actual_s)) ** 2
    rng = np.random.default_rng(1)
    for name, sim, a_ in (("half_margin", sH, act["H"]), ("final_margin", sF, act["F"]),
                          ("half_total", sum(X[f"{t}|q1"] + X[f"{t}|q2"] for t in (h, a)), sum(q[t]["q1"] + q[t]["q2"] for t in (h, a))),
                          ("final_total", X[f"{h}|pts"] + X[f"{a}|pts"], sum(sum(q[t].values()) for t in (h, a)))):
        row[f"crps_{name}"] = B.crps_sample(sim, a_)
        row[f"pit_{name}"] = B.pit_value(sim, a_, rng)
    for qn in ("q1", "q2", "q3", "q4"):
        row[f"crps_{qn}"] = np.mean([B.crps_sample(X[f"{t}|{qn}"], q[t][qn]) for t in (h, a)])
    # workload vs script
    vol = []
    mask = sim_m[actual_s]
    for t in (h, a):
        pa, ra = actual_volume(r["game_id"], t)
        for key, av in ((f"{t}|team_targets", pa), (f"{t}|team_skill_designed", ra)):
            if key not in X:
                continue
            uncond = float(X[key].mean())
            cond = float(X[key][mask].mean()) if mask.sum() >= 50 else uncond
            vol.append(dict(kind="pass" if "targets" in key else "rush", err_uncond=abs(uncond - av), err_cond=abs(cond - av)))
    row["vol"] = vol
    row["act_home"], row["act_away"] = sum(q[h].values()), sum(q[a].values())
    return row

def run(d, weeks):
    rows = []
    for jp in sorted(glob.glob(os.path.join(d, "*.json"))):
        r = json.load(open(jp))
        if r.get("status") not in ("OK", "REFUSED_INTEGRITY") or (r["season"], r["week"]) not in weeks or not r.get("implied"):
            continue
        X = {k: v.astype(float) for k, v in np.load(jp.replace(".json", ".npz")).items()}
        rows.append(game_rows(r, X))
    return rows

def summarize(rows):
    df = pd.DataFrame([{k: v for k, v in r.items() if k not in ("vol", "sim_home_away_pts")} for r in rows])
    v = pd.DataFrame([x for r in rows for x in r["vol"]])
    sim_corr = float(np.mean([np.corrcoef(*r["sim_home_away_pts"])[0, 1] for r in rows]))
    act_corr = float(np.corrcoef(df.act_home, df.act_away)[0, 1])
    rel = {}
    for s in SCEN:
        b = pd.cut(df[f"p_{s}"], [0, .2, .4, .6, .8, 1.0], include_lowest=True)
        g = df.assign(hit=(df.actual_script == s).astype(float)).groupby(b, observed=True)
        rel[s] = [dict(bin=str(k), n=int(len(x)), mean_p=round(float(x[f"p_{s}"].mean()), 3), obs=round(float(x.hit.mean()), 3)) for k, x in g]
    return dict(games=len(df),
                actual_script_freq={s: round(float((df.actual_script == s).mean()), 3) for s in SCEN},
                sim_script_freq={s: round(float(df[f"p_{s}"].mean()), 3) for s in SCEN},
                brier={s: round(float(df[f"brier_{s}"].mean()), 4) for s in SCEN},
                brier_climatology={s: round(float(((df.actual_script == s).mean() - (df.actual_script == s)) .pow(2).mean()), 4) for s in SCEN},
                crps={c[5:]: round(float(df[c].mean()), 3) for c in df.columns if c.startswith("crps_")},
                pit_mean={c[4:]: round(float(df[c].mean()), 3) for c in df.columns if c.startswith("pit_")},
                coverage80={c[4:]: round(float(((df[c] >= .1) & (df[c] <= .9)).mean()), 3) for c in df.columns if c.startswith("pit_")},
                home_away_pts_corr=dict(sim=round(sim_corr, 3), actual=round(act_corr, 3)),
                workload_script_conditioning={k: dict(n=int(len(x)), mae_unconditional=round(float(x.err_uncond.mean()), 3),
                                                      mae_given_actual_script=round(float(x.err_cond.mean()), 3))
                                              for k, x in v.groupby("kind")},
                reliability=rel), df

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="+", required=True)
    ap.add_argument("--weeks", nargs="+", required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "research/ghost6_v6_2026-12-21/gamescript"))
    a = ap.parse_args()
    D.PBP_FILES[2026] = B.PBP_2026_REPLAY
    weeks = set(B._parse_seasons(a.weeks))
    os.makedirs(a.out, exist_ok=True)
    res = {}
    for spec in a.dirs:
        name, d = spec.split("=")
        s, df = summarize(run(d, weeks))
        df.to_csv(os.path.join(a.out, f"games_{name}.csv"), index=False)
        res[name] = s
        print(name, json.dumps({k: v for k, v in s.items() if k != "reliability"}))
    json.dump(res, open(os.path.join(a.out, "gamescript.json"), "w"), indent=1)
