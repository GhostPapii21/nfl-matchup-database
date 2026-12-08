"""Before/after of the sim_v7 carry-redistribution fix (engine.RUSH_FILL_RESERVE) on every Week 10-12 board.

For each board the engine is rebuilt strictly as of the board's game date (pbp before kickoff day, the board's
own injury list and opportunity shares), then mc_batch is run twice with the SAME seed: fix off, fix on.
Only the mc method allocates carries through allocate_means (gr resamples whole drives; bias is a PIT map of mc).
Actuals: nflverse 2026 pbp w1-12 (designed carries, scrambles excluded, as in the engine).
Week 12 was already inspected in the spatial forensics, so it is reported separately and is NOT a clean holdout.

    PYTHONPATH=. python research/sim_v7_rb_carry_fix/run.py --n 20000
"""
import argparse, glob, json, os, sys, time
import numpy as np, pandas as pd
from engines.sim_v7 import cli as C, data as D, engine as E, defensive as DEF

OUT = os.path.dirname(os.path.abspath(__file__))
PBP26 = "data/historical/nflverse/pbp_2026_w1_12_pulled_20261130T0230Z.parquet"


def build(gid):
    cfg, b = C.game_config(gid)
    date = b["game"]["date"]
    cfg["cutoff"] = date
    cfg["defensive_profiles"] = {D.NV.get(t, t): p for t, p in DEF.profiles(b, cutoff=date).items()}
    home, away = cfg["home"], cfg["away"]
    ctxs = {t: D.team_context(t, date, exclude=set(cfg["exclude"]), starter_qb=(cfg.get("starter_qbs") or {}).get(t))
            for t in (home, away)}
    imp = cfg.get("implied") or {}
    plans = {t: E.mc_team_plan(ctxs[t], ctxs[[x for x in ctxs if x != t][0]], imp.get(t)) for t in ctxs}
    for t, plan in plans.items():   # same defensive wiring as engine.run_cells
        adj = cfg["defensive_profiles"].get(t, {})
        if adj.get("qb_id") == ctxs[t].players.gsis.iloc[0]:
            plan["defensive"] = adj
        elif adj:
            plan.setdefault("defensive", {}).update({k: adj[k] for k in ("coverage_allocation", "opponent_defense", "scramble",
                                                     "completion", "yards_per_completion", "attempts") if k in adj})
    return cfg, b, ctxs, plans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=20261130)
    a = ap.parse_args()
    p = pd.read_parquet(PBP26, columns=["game_id", "week", "posteam", "rusher_player_id", "rush_attempt", "qb_scramble",
                                         "rushing_yards", "two_point_attempt", "season_type"])
    p = p[(p.season_type == "REG") & (p.rush_attempt == 1) & (p.qb_scramble != 1) & (p.two_point_attempt != 1)]
    act = p.groupby(["week", "posteam", "rusher_player_id"]).agg(car=("rush_attempt", "size"), yds=("rushing_yards", "sum"))
    played = set(zip(p.week, p.posteam))
    rows = []
    boards = sorted(f for w in ("10", "11", "12") for f in glob.glob(f"dashboard/data/2026_{w}_*.json"))
    for f in boards:
        gid = os.path.basename(f)[:-5]
        wk = int(gid.split("_")[1])
        t0 = time.time()
        try:
            cfg, b, ctxs, plans = build(gid)
        except Exception as ex:
            print(f"{gid}: SKIP {ex!r}", flush=True); continue
        res = {}
        for mode in (False, True):
            E.RUSH_FILL_RESERVE = mode
            res[mode] = E.mc_batch(ctxs, plans, a.n, np.random.default_rng(E.seed_for(a.seed, gid, "mc")))
        E.RUSH_FILL_RESERVE = True
        for t, ctx in ctxs.items():
            if (wk, t) not in played:
                continue
            for gs, nm, pos in zip(ctx.players.gsis, ctx.players.name, ctx.players.pos):
                if pos != "RB" or f"{gs}|car" not in res[True]:
                    continue
                key = (wk, t, gs)
                ac = act.loc[key] if key in act.index else None
                rows.append(dict(game_id=gid, week=wk, team=t, gsis=gs, name=nm, n_excluded=len(cfg["exclude"]),
                                 car_before=float(res[False][f"{gs}|car"].mean()), car_after=float(res[True][f"{gs}|car"].mean()),
                                 yds_before=float(res[False][f"{gs}|rushyds"].mean()), yds_after=float(res[True][f"{gs}|rushyds"].mean()),
                                 p50_before=float(np.median(res[False][f"{gs}|rushyds"])), p50_after=float(np.median(res[True][f"{gs}|rushyds"])),
                                 car_actual=float(ac.car) if ac is not None else 0.0, yds_actual=float(ac.yds) if ac is not None else 0.0,
                                 had_carry=ac is not None))
        print(f"{gid}: {time.time()-t0:.1f}s", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "rb_rows.csv"), index=False)
    def summ(d):
        o = {"rb_games": int(len(d))}
        for k in ("car", "yds"):
            for m in ("before", "after"):
                e = d[f"{k}_{m}"] - d[f"{k}_actual"]
                o[f"{k}_bias_{m}"] = round(float(e.mean()), 3)
                o[f"{k}_mae_{m}"] = round(float(e.abs().mean()), 3)
        # paired bootstrap of the change in |error| for rushing yards (negative = fix better)
        rng = np.random.default_rng(0)
        dd = ((d.yds_after - d.yds_actual).abs() - (d.yds_before - d.yds_actual).abs()).values
        bs = [dd[rng.integers(0, len(dd), len(dd))].mean() for _ in range(4000)] if len(dd) else [np.nan]
        o["yds_mae_change"] = round(float(dd.mean()), 3) if len(dd) else None
        o["yds_mae_change_ci90"] = [round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)]
        return o
    lead = df.sort_values("car_after", ascending=False).groupby(["game_id", "team"]).head(1)
    rep = {"n_trials_per_mode": a.n, "seed": a.seed, "boards": len(df.game_id.unique()), "method": "mc only",
           "all_rbs_w10_11": summ(df[df.week < 12]), "all_rbs_w12_not_holdout": summ(df[df.week == 12]),
           "lead_rb_w10_11": summ(lead[lead.week < 12]), "lead_rb_w12_not_holdout": summ(lead[lead.week == 12]),
           "lead_rb_all": summ(lead), "all_rbs_all": summ(df),
           "changed_rows": int(((df.car_after - df.car_before).abs() > 0.05).sum()),
           "note": "week 12 boards were examined in the spatial forensics before this fix; weeks 10-11 were not used to design it"}
    json.dump(rep, open(os.path.join(OUT, "report.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    sys.exit(main())
