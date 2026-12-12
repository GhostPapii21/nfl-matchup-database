"""Before/after for engine.RB_V3 inside Legacy MC (sim_v7 mc), walk-forward, identical seeds and contexts.
Arms per game:  base       = MC as backtested today (no inactive exclusion, flag off)
                base_act   = flag off, inactive RBs excluded via team_context(exclude=) (what a Sunday run sees)
                v3_act     = flag ON, same exclusions
Inactive = an RB/FB modelled from the last-3 window who has no offensive snap in the target game (snap counts),
the backtest stand-in for the official inactive list. Usage: python3 mc_flag_backtest.py 2025 10-18 OUT.parquet [n]"""
import json, sys, time, numpy as np, pandas as pd
sys.path.insert(0, ".")
from engines.sim_v7 import data as D, engine as E, calibration as C

GRID = np.linspace(0, 1, 101)
import os
season, wk, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
n = int(sys.argv[4]) if len(sys.argv) > 4 else 2000
weeks = range(int(wk.split("-")[0]), int(wk.split("-")[1]) + 1)
if season == 2026:
    D.GAMES_FILE = "runs/simv7_wf/games_fresh_20261201.csv"
D.lock_game_ids = lambda: set()
apps = pd.read_parquet("/tmp/rb_audit/rb_games.parquet")
appeared = set(zip(apps[apps.offense_snaps.fillna(0) > 0].game_id, apps[apps.offense_snaps.fillna(0) > 0].player_id)) | \
           set(zip(apps[(apps.carries + apps.targets) > 0].game_id, apps[(apps.carries + apps.targets) > 0].player_id))
P = D.load_pbp(); sched = pd.read_csv(f"{D.REPO}/{D.GAMES_FILE}")
rows = []
for W in weeks:
    wkp = P[(P.season == season) & (P.week == W)]
    if wkp.empty: continue
    cutoff = wkp.game_date.min(); t0 = time.time()
    for gid in sorted(wkp.game_id.unique()):
        g = wkp[wkp.game_id == gid]; home, away = g.home_team.iloc[0], g.away_team.iloc[0]
        s = sched[sched.game_id == gid]; imp = C.implied_from_schedule(s.iloc[0].to_dict()) if len(s) else None
        try:
            c0 = {t: D.team_context(t, cutoff) for t in (home, away)}
        except Exception as ex:
            print("skip", gid, ex); continue
        excl = {}
        for t, ctx in c0.items():
            rbs = [x for x, p in zip(ctx.players.gsis, ctx.players.pos) if p in ("RB", "FB")]
            excl[t] = {x for x in rbs if (gid, x) not in appeared}
        c1 = {t: D.team_context(t, cutoff, exclude=excl[t]) if excl[t] else c0[t] for t in c0}
        act = D.actual_player_stats(gid)
        res = {}
        for arm, ctxs, flag, keep in (("base", c0, False, True), ("base_act", c1, False, True), ("v3_act", c1, True, False),
                                      ("v3k_act", c1, True, True)):
            E.RB_V3 = flag; E.RB_V3_KEEP_RB_MASS = keep
            plans = {t: E.mc_team_plan(ctxs[t], ctxs[[x for x in ctxs if x != t][0]], (imp or {}).get(t)) for t in ctxs}
            res[arm] = (ctxs, E.mc_batch(ctxs, plans, n, np.random.default_rng(E.seed_for(7, gid, "mc"))))
        E.RB_V3 = False
        for t in (home, away):
            for gs, pos in zip(c0[t].players.gsis, c0[t].players.pos):
                if pos not in ("RB", "FB") or gs not in act.index: continue
                r = dict(season=season, week=W, game_id=gid, team=t, player_id=gs, act_car=float(act.loc[gs, "car"]),
                         act_ry=float(act.loc[gs, "rushyds"]), n_excl_team=len(excl[t]))
                for arm, (ctxs, b) in res.items():
                    if f"{gs}|rushyds" not in b: continue
                    r[f"{arm}_q"] = json.dumps(np.round(np.quantile(b[f"{gs}|rushyds"], GRID), 2).tolist())
                    r[f"{arm}_car"] = float(b[f"{gs}|car"].mean())
                rows.append(r)
    print(f"{season} wk{W} {time.time()-t0:.0f}s rows {len(rows)}", flush=True)
pd.DataFrame(rows).to_parquet(out)
