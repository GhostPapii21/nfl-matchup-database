"""Leak-free walk-forward replay of all three sim_v7 methods (read-only copy of origin/main)."""
import os,sys,json,glob,time
os.chdir('/tmp/ghost6_audit_main'); sys.path.insert(0,'.')
os.environ['OMP_NUM_THREADS']='1'
import numpy as np, pandas as pd
from multiprocessing import Pool
from engines.sim_v7 import data as D, engine as E, bias_repair as B
B.PBP_2026_REPLAY='data/historical/nflverse/pbp_2026_w1_15_pulled_20261222T1406ET.parquet'
D.PBP_FILES[2026]=B.PBP_2026_REPLAY
B.ROSTERS[2026]='data/historical/nflverse/roster_weekly_2026_pulled_20261223T1756Z.parquet'
OUT='/tmp/ghost6_audit_replay'; os.makedirs(OUT,exist_ok=True)
CAL=json.load(open('engines/sim_v7/calibration_v7.json'))
N=4000
def job(a):
    s,w=a
    P=D.load_pbp(); sched=B._schedule(); cat=list(zip(sched.game_id.astype(str),sched.gameday.astype(str),sched.gametime)); locks=D.lock_game_ids(); ina=B._inactives(s,w)
    for gid in sorted(P[(P.season==s)&(P.week==w)].game_id.unique()):
        if os.path.exists(f'{OUT}/{gid}.json'): continue
        row=sched[sched.game_id==gid].iloc[0]
        h,v=D.NV.get(row.home_team,row.home_team),D.NV.get(row.away_team,row.away_team)
        ids,ok=B.completed_before(cat,row.gameday,row.gametime); sl,tl=row.spread_line,row.total_line
        imp=None if pd.isna(sl) or pd.isna(tl) else {h:(tl+sl)/2,v:(tl-sl)/2}
        hist=B._team_history_ids(P,h,v,str(row.gameday))
        ex={t:(hist[t]-(ina.get(t) or {}).get('active',set()))|(ina.get(t) or {}).get('inactive',set()) for t in (h,v)}
        rec=dict(game_id=gid,season=s,week=w,home=h,away=v,gameday=str(row.gameday),gametime=str(row.gametime),implied=imp,lock=gid in locks,ok=ok)
        try: ctx={t:D.team_context(t,str(row.gameday),exclude=ex[t],before_game_ids=frozenset(ids)) for t in (h,v)}
        except Exception as e:
            rec.update(status='SKIP',reason=str(e)); json.dump(rec,open(f'{OUT}/{gid}.json','w')); continue
        try:
            plans={t:E.mc_team_plan(ctx[t],ctx[v if t==h else h],(imp or {}).get(t)) for t in (h,v)}
            X={}
            X['mc']=E.mc_batch(ctx,plans,N,np.random.default_rng(E.seed_for(1,gid,'mc')))
            X['gr']=E.gr_batch(ctx,N,np.random.default_rng(E.seed_for(1,gid,'gr')))
            # production computes bias from its OWN seed stream of the MC sampler, then joint reweight w=0.20
            raw=E.mc_batch(ctx,plans,N,np.random.default_rng(E.seed_for(1,gid,'bias')))
            X['bias'],aud=E.joint_bias_reweight(raw,ctx,CAL,np.random.default_rng(E.seed_for(1,gid,'jr')))
            X['mc2']=raw   # second-seed MC = pure Monte Carlo noise control
        except Exception as e:
            rec.update(status='SKIP',reason='SIM '+repr(e)[:200]); json.dump(rec,open(f'{OUT}/{gid}.json','w')); continue
        act=D.actual_player_stats(gid); ag=D.actual_game(gid); pl=[]
        for t in (h,v):
            for gs,nm,ro,po in zip(ctx[t].players.gsis,ctx[t].players.name,ctx[t].players.role,ctx[t].players.pos):
                pl.append(dict(team=t,pid=str(gs),name=nm,role=ro,pos=po,settled=gs in act.index,actual={k:float(act.loc[gs,k]) for k in D.STATS} if gs in act.index else None))
        rec.update(status='OK',players=pl,pts={h:float(ag['home_pts']),v:float(ag['away_pts'])},bP=float(ctx[h].league['bP']),bR=float(ctx[h].league['bR']),
          unmodelled=[dict(pid=str(i),**{k:float(act.loc[i,k]) for k in D.STATS}) for i in act.index if i not in {p['pid'] for p in pl}],bias_anchor=len(aud['anchors']))
        for m in X: np.savez_compressed(f'{OUT}/{gid}.{m}.npz',**{k:np.asarray(a,np.float32) for k,a in X[m].items()})
        json.dump(rec,open(f'{OUT}/{gid}.json','w'))
    print(s,w,'done',flush=True)
if __name__=='__main__':
    jobs=[(2026,w) for w in range(1,16)]+[(2025,w) for w in range(5,19)]
    with Pool(6,maxtasksperchild=4) as p: p.map(job,jobs,chunksize=1)
