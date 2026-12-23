
import os,sys,json
os.environ['SIMV7_GR_BOARD_INPUTS']='0'; os.environ['OMP_NUM_THREADS']='1'
os.chdir('/workspace/tmp/v732-cal-worktree'); sys.path.insert(0,'.'); sys.dont_write_bytecode=True
import numpy as np
from engines.sim_v7 import data as D, engine as E, bias_repair as B
print(E.ENGINE_VERSION)
import inspect
src=open('/tmp/ghost6_audit_scripts/10_replay.py').read()
D.use_pbp_2026('data/historical/nflverse/pbp_2026_w1_15_pulled_20261222T1406ET.parquet')
B.ROSTERS[2026]='data/historical/nflverse/roster_weekly_2026_pulled_20261223T1756Z.parquet'
CAL=json.load(open('engines/sim_v7/calibration_v7.json')); N=4000
P=D.load_pbp(); sched=B._schedule(); cat=list(zip(sched.game_id.astype(str),sched.gameday.astype(str),sched.gametime)); import pandas as pd
tot=0;bad=0
for gid in ['2025_09_KC_BUF','2025_14_PHI_LAC','2026_05_','2026_11_','2026_13_','2026_15_']:
    c=sorted(x for x in P.game_id.unique() if str(x).startswith(gid) and os.path.exists(f'/tmp/ghost6_audit_replay/{x}.mc.npz'))
    if not c: print('skip',gid); continue
    gid=c[len(c)//2]; s,w=int(gid[:4]),int(gid[5:7]); ina=B._inactives(s,w); row=sched[sched.game_id==gid].iloc[0]; h,v=D.NV.get(row.home_team,row.home_team),D.NV.get(row.away_team,row.away_team)
    ids,ok=B.completed_before(cat,row.gameday,row.gametime); sl,tl=row.spread_line,row.total_line; imp={h:(tl+sl)/2,v:(tl-sl)/2}; hist=B._team_history_ids(P,h,v,str(row.gameday))
    ex={t:(hist[t]-(ina.get(t) or {}).get('active',set()))|(ina.get(t) or {}).get('inactive',set()) for t in (h,v)}
    ctx={t:D.team_context(t,str(row.gameday),exclude=ex[t],before_game_ids=frozenset(ids)) for t in (h,v)}
    plans={t:E.mc_team_plan(ctx[t],ctx[v if t==h else h],imp.get(t)) for t in (h,v)}
    X={'mc':E.mc_batch(ctx,plans,N,np.random.default_rng(E.seed_for(1,gid,'mc'))),'gr':E.gr_batch(ctx,N,np.random.default_rng(E.seed_for(1,gid,'gr')))}
    raw=E.mc_batch(ctx,plans,N,np.random.default_rng(E.seed_for(1,gid,'bias'))); X['bias'],_=E.joint_bias_reweight(raw,ctx,CAL,np.random.default_rng(E.seed_for(1,gid,'jr')))
    # leak check: no later play in context history, target game absent
    q=P[P.game_id.isin(ids)]; assert gid not in set(ids); assert (sched[sched.game_id.isin(ids)].gameday.astype(str)<=str(row.gameday)).all()
    for m in X:
        z=np.load(f'/tmp/ghost6_audit_replay/{gid}.{m}.npz')
        for k in z: tot+=1; bad+=not np.array_equal(z[k],np.asarray(X[m][k],np.float32))
    print(gid,'arrays',tot,'different',bad,flush=True)
