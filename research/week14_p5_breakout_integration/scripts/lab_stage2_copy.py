import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/tmp/pr316')
from engines.matchup12 import features as F, model as M, data, volume_efficiency as V
OUT='/workspace/nfl-database/research/breakout_3160_program/stage2'
PROPC=['rec_line','rush_line','prop_yds_line','prop_vs_base']
def dedup(d):
    d=d.copy(); g=d.groupby(['week','player_id'])
    for c in PROPC: d[c]=g[c].transform('mean')
    return d.drop_duplicates(['week','player_id']).reset_index(drop=True)

def qb_share(d, season, k=60):
    p=data.pbp(season)
    t=p[(p.pass_attempt==1)&(p.sack==0)&(p.two_point_attempt==0)&p.receiver_player_id.notna()&p.passer_player_id.notna()]
    tq=t.groupby(['week','posteam','passer_player_id','receiver_player_id']).size().rename('n').reset_index()
    at=t.groupby(['week','posteam','passer_player_id']).size().rename('a').reset_index()
    out=np.full(len(d),np.nan); nn=np.zeros(len(d))
    for (w,tm,q),idx in d.groupby(['week','team','qb_id']).groups.items():
        a=at[(at.week<w)&(at.posteam==tm)&(at.passer_player_id==q)]
        a=a.sort_values('week').tail(7); A=a.a.sum()
        x=tq[tq.week.isin(a.week)&(tq.posteam==tm)&(tq.passer_player_id==q)].groupby('receiver_player_id').n.sum()
        sub=d.loc[idx]
        cnt=sub.player_id.map(x).fillna(0).values
        out[np.array(idx)]=(cnt+k*sub.tgt_share_l7.fillna(0).values)/(A+k); nn[np.array(idx)]=A
    return out, nn

def derive(d, season):
    d=d.sort_values(['player_id','week']).copy()
    g=d.groupby('player_id')
    d['opps_game']=d.targets_game.fillna(0)+d.carries_game.fillna(0)
    d['ppr_prev1']=g.ppr.shift(1); d['bo_prev1']=g.breakout.shift(1).fillna(0)
    d['opps_prev1']=g.opps_game.shift(1); d['snap_prev1']=g.snap_pct_game.shift(1)
    d['opps_l3p']=g.opps_game.transform(lambda s: s.shift(1).rolling(3,min_periods=1).mean())
    base=d.tgt_pg_l7.fillna(0)+d.car_pg_l7.fillna(0)
    d['spike']=(d.ppr_prev1-d.ppr_l7).fillna(0)
    d['wl_jump1']=(d.opps_prev1-base).fillna(0); d['wl_jump3']=(d.opps_l3p-base).fillna(0)
    d['snap_jump']=(d.snap_prev1-d.snap_pct_l7).fillna(0)
    isw=(d.pos=='WR').astype(float); ist=(d.pos=='TE').astype(float); isr=(d.pos=='RB').astype(float); isrec=isw+ist
    d['wr_tgt']=isw*d.tgt_share_l7; d['wr_air']=isw*d.air_share_l7; d['tgt_trend']=d.tgt_share_l7-d.tgt_share_szn
    d['air_trend']=d.air_share_l7-d.air_share_szn; d['wr_deep']=isw*d.deep_share_l7; d['wr_snap_proxy']=isw*d.snap_pct_l3
    d=d.sort_index()
    s,n=qb_share(d.reset_index(drop=True) if False else d, season)
    d['qbtgt_shr']=s; d['qbtgt_gap']=d.qbtgt_shr-d.tgt_share_l7; d['qbtgt_x_change']=d.qbtgt_gap*d.qb_change.fillna(0)
    d['rb_ryoe']=isr*d.ryoe_att; d['rb_box']=isr*d.box_rush; d['rb_lightbox']=isr*d.opp_light_box_rate
    d['rb_tgt']=isr*d.tgt_share_l7; d['rb_wp']=isr*d.wp_pre; d['rb_rz']=isr*d.rz_carry_share_l7
    d['te_tgt']=ist*d.tgt_share_l7; d['te_air']=ist*d.air_share_l7; d['te_rz']=ist*d.rz_tgt_share_l7; d['te_opp']=ist*d.opp_pos_ppr_rel; d['te_ez']=ist*d.ez_tgt_share_l7
    d['u_db_rec']=isrec*d.rep_def_out_DB.fillna(0); d['u_lb_terb']=(ist+isr)*d.rep_def_out_LB.fillna(0); d['u_front_rb']=isr*d.rep_def_out_front.fillna(0)
    d['rec_wp']=isrec*d.wp_pre; d['vol_gap']=d.ppr_max_l7-d.ppr_l7
    return d

CAND=F.BASE+V.VOL+V.EFF+['dib_secondary','dib_front','dib_lb_checkdown']
COMP={
 'P1_wr_target_alloc(route_participation=snap proxy)':['wr_tgt','wr_air','tgt_trend','air_trend','wr_deep','wr_snap_proxy','vac_tgt_same'],
 'P2_qb_specific_targeting':['qbtgt_shr','qbtgt_gap','qbtgt_x_change','qb_fit','qb_change','qb_epa_rel'],
 'P3_PROXY_lane_alignment(not verified routes/alignment)':['align_match'],
 'P4_position_zone_compat':['mismatch','mismatch_x_vol','deep_overlap_wx','mismatch_wx'],
 'P5_rb_efficiency':['rb_ryoe','rb_box','rb_lightbox','rb_tgt','rb_wp','rb_rz'],
 'P6_te_features':['te_tgt','te_air','te_rz','te_opp','te_ez'],
 'P7_unit_def_injury(report)':['u_db_rec','u_lb_terb','u_front_rb'],
 'P8_fp_elim_script_volatility':['rec_wp','vol_gap','opp_three_out_rel'],
 'L1_recency_prev_breakout':['bo_prev1','spike'],
 'L2_market_agreement(prop features)':['prop_yds_line','prop_vs_base','has_prop'],
 'L3_workload_jump':['wl_jump1','wl_jump3','snap_jump'],
}
ORDER=['P1_wr_target_alloc(route_participation=snap proxy)','P2_qb_specific_targeting','P4_position_zone_compat','P5_rb_efficiency','P6_te_features','P7_unit_def_injury(report)','P8_fp_elim_script_volatility','L1_recency_prev_breakout','L2_market_agreement(prop features)','L3_workload_jump']

def fit_w(tr, feats, w=None, ridge=1.0, iters=50):
    X,mu,sd=M.matrix(tr,feats); y=tr.breakout.values.astype(float)
    w=np.ones(len(y)) if w is None else np.asarray(w,float)
    n,k=X.shape; A=np.hstack([np.ones((n,1)),X]); b=np.zeros(k+1); ym=np.average(y,weights=w)
    b[0]=np.log((ym+1e-3)/(1-ym+1e-3)); R=ridge*np.eye(k+1); R[0,0]=0
    for _ in range(iters):
        p=1/(1+np.exp(-np.clip(A@b,-30,30))); W=w*(p*(1-p)+1e-6)
        g=A.T@(w*(p-y))+R@b; H=(A*W[:,None]).T@A+R; st=np.linalg.solve(H,g); b-=st
        if np.abs(st).max()<1e-7: break
    return feats,mu,sd,b
def pred(par, te):
    feats,mu,sd,b=par; X,_,_=M.matrix(te,feats,mu,sd); return 1/(1+np.exp(-np.clip(b[0]+X@b[1:],-30,30)))

def run(d, weeks, feats, weight_fn=None, extra_train=None, rule=None):
    wk=[]; picks=[]
    for w in weeks:
        tr=d[d.week<w]; te=d[d.week==w]
        wts=None
        if extra_train is not None:
            ex,exw=extra_train(w, tr, te); tr=pd.concat([tr,ex]); wts=np.concatenate([np.ones(len(tr)-len(ex)) if weight_fn is None else weight_fn(w,tr.iloc[:len(tr)-len(ex)]), exw])
        elif weight_fn is not None: wts=weight_fn(w,tr)
        p=pred(fit_w(tr,feats,wts),te)
        x=te.assign(p=p)
        top=rule(x,w) if rule else x.sort_values('p',ascending=False).head(10)
        wk.append(int(top.breakout.sum())); picks.append(top[['week','name','pos','team','breakout']].assign(p=top.p.values))
    return wk, pd.concat(picks)
