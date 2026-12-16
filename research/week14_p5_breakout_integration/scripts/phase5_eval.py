# Phase 5 (Week 14 P0 learning mission): breakout integration of Week 14 lessons + coverage features
# Research only. Not validated. Not betting advice. projection_ready=false. Production weights unchanged.
import sys, json, hashlib, numpy as np, pandas as pd
sys.path.insert(0,'/tmp/b3160')
from lab import *          # fit_w, pred, run, CAND, COMP (stage2 lab, sha256 recorded in outputs)
REPO='/tmp/w14p5/repo'; OUT=REPO+'/research/week14_p5_breakout_integration'
d26=pd.read_parquet('/tmp/b3160/d26x.parquet'); d25=pd.read_parquet('/tmp/b3160/d25x.parquet')

# ---------- point-in-time defensive context from play-by-play (weeks < w only) ----------
def def_context(season):
    p=data.pbp(season)
    db=p[(p.pass_attempt==1)|(p.sack==1)]
    db=db[db.two_point_attempt==0]
    ru=p[(p.rush_attempt==1)&(p.two_point_attempt==0)&(p.qb_kneel==0)]
    g=db.assign(ex=((db.complete_pass==1)&(db.receiving_yards.fillna(0)>=20)).astype(int)).groupby(['defteam','week']).agg(db=('ex','size'),ex=('ex','sum'),pepa=('epa','sum')).reset_index()
    r=ru.groupby(['defteam','week']).agg(ru=('epa','size'),repa=('epa','sum')).reset_index()
    g=g.merge(r,on=['defteam','week'],how='outer').fillna(0)
    rows=[]
    for w in range(2,19):
        h=g[g.week<w]
        if h.empty: continue
        lg_ex=h.ex.sum()/h.db.sum(); lg_p=h.pepa.sum()/h.db.sum(); lg_r=h.repa.sum()/h.ru.sum()
        s=h.groupby('defteam').sum(numeric_only=True)
        k1,k2=150.0,100.0
        ex_rate=(s.ex+k1*lg_ex)/(s.db+k1); pe=(s.pepa+k2*lg_p)/(s.db+k2); re_=(s.repa+k2*lg_r)/(s.ru+k2)
        rows.append(pd.DataFrame({'opp':s.index,'week':w,'opp_expl_rel':(ex_rate/lg_ex).values,
                                  'opp_pass_minus_rush_epa':((pe-lg_p)-(re_-lg_r)).values}))
    return pd.concat(rows)

# ---------- coverage shell compatibility (Sharp public team table x player 2023-25 shell splits) ----------
snap=pd.read_csv(REPO+'/analysis/receiver_breakdown/coverage_snapshots.csv')
hist=pd.read_csv(REPO+'/analysis/receiver_breakdown/history_route_coverage_2023_25.csv')
def snap_for_week(w):
    # point-in-time: 2026-11-03 table (through Wk8) for Wks 9-10; 2026-11-17 table for Wk 11+; none before Wk 9
    if w<9: return None
    s=snap[snap.source_date==('2026-11-03' if w<=10 else '2026-11-17')].drop_duplicates('team').set_index('team')
    return s
def shell_compat(d):
    out=np.zeros(len(d)); has=np.zeros(len(d))
    h=hist.set_index('gsis_id'); K=40.0
    for w,idx in d.groupby('week').groups.items():
        s=snap_for_week(w)
        if s is None: continue
        lm,lh=s.man_pct.mean(),s.mofc_pct.mean()
        sub=d.loc[idx]
        for i,(pid,opp,pos) in zip(idx,sub[['player_id','opp','pos']].values):
            if pos not in ('WR','TE') or pid not in h.index or opp not in s.index: continue
            r=h.loc[pid]
            if isinstance(r,pd.DataFrame): r=r.iloc[0]
            me=0 if pd.isna(r.man_edge_ypt) else r.man_edge_ypt*min(r.n_tgt_vs_man,r.n_tgt_vs_zone)/(min(r.n_tgt_vs_man,r.n_tgt_vs_zone)+K)
            oe=0 if pd.isna(r.one_high_edge_ypt) else r.one_high_edge_ypt*min(r.n_tgt_vs_one_high,r.n_tgt_vs_two_high)/(min(r.n_tgt_vs_one_high,r.n_tgt_vs_two_high)+K)
            out[d.index.get_loc(i)]=me*(s.loc[opp,'man_pct']-lm)/100+oe*(s.loc[opp,'mofc_pct']-lh)/100; has[d.index.get_loc(i)]=1
    return out,has

def add(d,season):
    d=d.reset_index(drop=True).copy()
    c=def_context(season); d=d.merge(c,on=['opp','week'],how='left')
    d['opp_expl_rel']=d.opp_expl_rel.fillna(1.0); d['opp_pass_minus_rush_epa']=d.opp_pass_minus_rush_epa.fillna(0)
    isw=(d.pos=='WR').astype(float); isr=(d.pos=='RB').astype(float)
    d['h2_deep_x_expl']=isw*d.deep_share_l7.fillna(0)*(d.opp_expl_rel-1)
    d['h4_rb_pass_vs_run_split']=isr*d.opp_pass_minus_rush_epa
    d['h4_rb_trail']=isr*(0.5-d.wp_pre.fillna(0.5))
    wr1=d[d.pos=='WR'].groupby(['week','team']).tgt_share_l7.transform('max')
    d['is_wr1']=0.0; d.loc[wr1.index,'is_wr1']=(d.loc[wr1.index,'tgt_share_l7']==wr1).astype(float)
    d['h7_qbchg_wr1_deep']=d.qb_change.fillna(0)*d.is_wr1*d.deep_share_l7.fillna(0)
    if season==2026:
        s,h=shell_compat(d); d['cov_shell_compat']=s; d['cov_has_shell']=h
    else:
        d['cov_shell_compat']=0.0; d['cov_has_shell']=0.0  # 2025 not testable: player splits include 2025 (leak) and no 2025 team snapshot
    return d
d26=add(d26,2026); d25=add(d25,2025)

LESSON={
 'H2_deep_x_opp_explosive(V6)':['h2_deep_x_expl'],
 'H4_rb_opp_pass_vs_run_split+trail(V5)':['h4_rb_pass_vs_run_split','h4_rb_trail'],
 'H7_qbchange_x_wr1_deep(V3/H7)':['h7_qbchg_wr1_deep'],
 'COV_shell_compat(man/zone,1-high/2-high; 2026 only)':['cov_shell_compat'],
}
W26=range(9,15); W26pre=range(9,14); W25=range(9,19)

# ---- A. mechanism lift on weeks NOT used to form the lesson (2026 Wk4-13, 2025 Wk4-18). Descriptive. ----
mech={}
def lift(d,f,mask,weeks):
    x=d[mask & d.week.isin(weeks)]
    x=x[x[f]!=0] if f!='h4_rb_trail' else x
    if len(x)<40: return {'n':int(len(x)),'note':'too few nonzero rows'}
    q=pd.qcut(x[f].rank(method='first'),5,labels=False)
    br=x.groupby(q).breakout.mean()
    return {'n':int(len(x)),'nonzero_breakouts':int(x.breakout.sum()),'breakout_rate_by_quintile_low_to_high':[round(v,3) for v in br.values],
            'top_minus_bottom':round(float(br.iloc[-1]-br.iloc[0]),3),'spearman_with_breakout':round(float(x[f].corr(x.breakout,method='spearman')),3)}
for nm,f,pos in [('H2','h2_deep_x_expl','WR'),('H4_split','h4_rb_pass_vs_run_split','RB'),('H4_trail','h4_rb_trail','RB'),('H7','h7_qbchg_wr1_deep','WR'),('COV','cov_shell_compat',None)]:
    m26=(d26.pos==pos) if pos else d26.pos.isin(['WR','TE']); m25=(d25.pos==pos) if pos else d25.pos.isin(['WR','TE'])
    mech[nm]={'2026_wk4_13(not formation weeks; candidate tuning window overlaps)':lift(d26,f,m26,range(4,14)),
              '2026_wk14(formation week, circular)':lift(d26,f,m26,[14]),
              '2025_wk4_18':(lift(d25,f,m25,range(4,19)) if nm!='COV' else 'not testable')}
# continuous yards residual check for H2 (rec yds minus own l7 avg), WR, out-of-formation
def resid_corr(d,f,weeks,pos):
    x=d[(d.pos==pos)&d.week.isin(weeks)&(d[f]!=0)]
    r=x.rec_yds.fillna(0)-x.yds_l7.fillna(0)
    return {'n':int(len(x)),'corr_with_yds_above_l7':round(float(x[f].corr(r)),3)}
mech['H2']['resid_2026_wk4_13']=resid_corr(d26,'h2_deep_x_expl',range(4,14),'WR'); mech['H2']['resid_2025_wk4_18']=resid_corr(d25,'h2_deep_x_expl',range(4,19),'WR')
mech['COV']['resid_2026_wk9_13_WR']=resid_corr(d26,'cov_shell_compat',range(9,14),'WR'); mech['COV']['resid_2026_wk9_13_TE']=resid_corr(d26,'cov_shell_compat',range(9,14),'TE')
mech['COV']['coverage_rows']={'2026_wk9_14_WRTE_rows':int(d26[d26.week.between(9,14)&d26.pos.isin(['WR','TE'])].shape[0]),'with_shell_feature':int(d26[d26.week.between(9,14)].cov_has_shell.sum())}

# ---- B. walk-forward top-10 (same breakout def, same count). 2026 Wk9-14 = IN-SAMPLE/descriptive. ----
rows=[]; picks={}
def ev(name,feats,rule=None,do25=True):
    a,pa=run(d26,W26,feats,rule=rule); b,pb=(run(d25,W25,feats,rule=rule) if do25 else (None,None))
    rows.append({'config':name,'hits_2026_wk9_14_INSAMPLE':sum(a),'weekly_2026':a,'hits_2026_wk9_13':sum(a[:5]),'hits_2026_wk14_formation_week':a[5],
                 'hits_2025_wk9_18_mechanism_check':(sum(b) if b else None),'weekly_2025':b})
    picks[name]=pa; print(rows[-1],flush=True)
ev('candidate_31_dedup',CAND)
for k,f in LESSON.items(): ev('candidate+'+k,CAND+f,do25=('COV' not in k))
ev('candidate+all_lessons(H2,H4,H7)',CAND+LESSON['H2_deep_x_opp_explosive(V6)']+LESSON['H4_rb_opp_pass_vs_run_split+trail(V5)']+LESSON['H7_qbchange_x_wr1_deep(V3/H7)'])
# a-priori false-positive rule from V5 (threshold fixed before scoring, not tuned): skip RB picks with wp_pre<0.40
def rule_v5(x,w):
    t=x.sort_values('p',ascending=False); keep=t[~((t.pos=='RB')&(t.wp_pre<0.40))]
    return keep.head(10)
ev('candidate+RULE_V5_skip_RB_wp<0.40',CAND,rule=rule_v5)
res=pd.DataFrame(rows); C=res.iloc[0]
res['delta_2026']=res.hits_2026_wk9_14_INSAMPLE-C.hits_2026_wk9_14_INSAMPLE
res['delta_2026_wk9_13']=res.hits_2026_wk9_13-C.hits_2026_wk9_13
res['delta_2025']=res.hits_2025_wk9_18_mechanism_check-C.hits_2025_wk9_18_mechanism_check
res['label']='descriptive/in-sample for 2026 (Wk9-14 chose the candidate; Wk14 formed the lessons). 2025 = mechanism check, not validation.'

# ---- C. Board: all 60 candidate selections, with lesson/coverage flags; challenger swaps shown, nobody dropped ----
base=picks['candidate_31_dedup'].copy(); key=['week','name','team']
flags=d26[['week','name','team','pos','opp','wp_pre','qb_change','qb_name','deep_share_l7','opp_expl_rel','h2_deep_x_expl','opp_pass_minus_rush_epa','cov_shell_compat','cov_has_shell','rec_yds','rush_yds','ppr','breakout']]
board=base.merge(flags.drop(columns=['pos','breakout']),on=key,how='left')
board['rank']=board.groupby('week').p.rank(ascending=False).astype(int)
board['flag_V5_RB_trailing_script']=((board.pos=='RB')&(board.wp_pre<0.40))
board['flag_H2_deep_vs_explosive_D']=(board.pos=='WR')&(board.deep_share_l7>=0.20)&(board.opp_expl_rel>=1.15)
board['flag_QB_change']=board.qb_change.fillna(0)>0
board['flag_shell_compat_neg']=(board.cov_has_shell==1)&(board.cov_shell_compat<-0.1)
board['flag_shell_compat_pos']=(board.cov_has_shell==1)&(board.cov_shell_compat>0.1)
def inn(name): 
    s=picks[name].set_index(key).index; return board.set_index(key).index.isin(s)
for nm in res.config[1:]: board['kept_by['+nm+']']=inn(nm)
# players the challengers would add (kept visible, labelled; not added to the primary board)
adds=[]
for nm in res.config[1:]:
    pa=picks[nm]; ext=pa[~pa.set_index(key).index.isin(base.set_index(key).index)]
    for _,r in ext.iterrows(): adds.append({'challenger':nm,'week':r.week,'name':r['name'],'pos':r.pos,'team':r.team,'breakout':int(r.breakout)})
adds=pd.DataFrame(adds)
board['status']='SELECTED (primary 31/60 candidate)'; board['result']=np.where(board.breakout==1,'HIT','MISS')
return_cols=['week','rank','name','pos','team','opp','p','result','rec_yds','rush_yds','ppr','status','wp_pre','qb_change','qb_name','deep_share_l7','opp_expl_rel','opp_pass_minus_rush_epa','cov_shell_compat','cov_has_shell','flag_V5_RB_trailing_script','flag_H2_deep_vs_explosive_D','flag_QB_change','flag_shell_compat_neg','flag_shell_compat_pos']+[c for c in board.columns if c.startswith('kept_by')]
board=board[return_cols].sort_values(['week','rank'])
# flag hit-rate among the 60 (descriptive; in-sample)
fl={}
for f in ['flag_V5_RB_trailing_script','flag_H2_deep_vs_explosive_D','flag_QB_change','flag_shell_compat_neg','flag_shell_compat_pos']:
    x=board[board[f]]; fl[f]={'n':int(len(x)),'hits':int((x.result=='HIT').sum())}
fl['all_60']={'n':60,'hits':int((board.result=='HIT').sum())}
import os; os.makedirs(OUT,exist_ok=True)
res.to_csv(OUT+'/topk_eval_descriptive.csv',index=False); board.to_csv(OUT+'/board_all60_with_lesson_flags.csv',index=False); adds.to_csv(OUT+'/challenger_swap_ins_visible.csv',index=False)
json.dump({'mechanism_lift':mech,'flag_hit_rates_on_60_descriptive':fl},open(OUT+'/mechanism_checks.json','w'),indent=1,default=str)
print(json.dumps(mech,indent=1,default=str)); print(fl); print(len(adds))
