"""Three fixed research-only challenger architectures for Ghost6.

A: position-specific opportunity/efficiency residual learned against frozen
   walk-forward baseline logit (not a refit of champion coefficients).
B: conditional empirical joint-outcome distribution from same-position analogs.
C: shallow regularized nonlinear trees using prior role and matchup/context.

No retrospective tuning, production weight or learning write. Evaluates
previously inspected weeks, so results are development diagnostics only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from . import model as M
from .opportunity_explosive import KEY, RESEARCH, unique
from .opportunity_explosive_replay import BASE, DIB, load, predict
from .three_mechanism_validation import attach_dib, verify_champion, SNAPS, ROSTER, INJURY, REFERENCE

RESIDUAL = ["av_target_error", "av_carry_error", "av_opportunity_upside", "av_efficiency_error"]
GROUPS = [
    (0.40, ["exp_targets", "exp_carries"]),
    (0.25, ["exp_eff", "damp_eff", "expl_rate_l7"]),
    (0.20, ["implied_tt", "wp_pre", "opp_pos_ppr_rel", "def_fit"]),
    (0.15, ["snap_pct_l3", "ppr_max_l7", "av_opportunity_upside"]),
]
TREE_EXTRA = ["blitz_quick", "box_rush", "croe_l7", "ryoe_att", "opp_blitz_rate",
              "opp_light_box_rate", "short_share_l7", "deep_share_l7", "catch_rate_l7",
              "checkdown_rate_l7", "g_l7", "g_szn", "breakouts_szn"] + RESIDUAL
METHODS = ("protected_position_residual", "conditional_joint_analogs", "regularized_nonlinear_trees")
SPEC = {
    "method_a": {"features": RESIDUAL, "min_history_games": 3, "history_window": 7,
                 "history_shrink_games": 5, "min_position_train": 100, "min_positive": 8,
                 "min_feature_observed": 20, "ridge": 25, "logit_cap": .35, "no_intercept": True},
    "method_b": {"groups": GROUPS, "neighbors": 60, "shrink_equiv_games": 15,
                 "min_analog_history": 30, "clip_standardized": 4,
                 "min_group_weight_present": .65},
    "method_c": {"extra": TREE_EXTRA, "max_iter": 100, "learning_rate": .045,
                 "max_leaf_nodes": 7, "min_samples_leaf": 40, "l2_regularization": 8,
                 "min_feature_train_coverage": .65, "early_stopping": False, "random_state": 20261216},
    "fixed_evaluation": {"2026": "weeks 9-14; historical 31/60 champion parity",
                         "2025": "weeks 9-18; common usage/volume efficiency baseline (no DIB)"},
    "top_k": 10,
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prior_residuals(frame, history=None):
    """Player forecast-error history, never actual outcome of current week.
    Uses actual historic targets/carries and PPR only as earlier outcomes."""
    unique(frame)
    h = unique(frame if history is None else history)
    h = h.copy()
    h["te"] = h.targets_game - h.exp_targets
    h["ce"] = h.carries_game - h.exp_carries
    h["oe"] = h.targets_game + h.carries_game - h.exp_opps
    actual = h.targets_game + h.carries_game
    h["ee"] = (h.ppr / actual.where(actual > 0) - h.exp_eff).clip(-4,4)
    h = h.sort_values(["season", "player_id", "week", "game_id"])
    lookup = {k: g for k,g in h.groupby(["season","player_id"],sort=False)}
    out = []
    for r in frame[KEY].itertuples(index=False):
        z = lookup.get((r.season,r.player_id))
        z = z[z.week < r.week].tail(7) if z is not None else h.iloc[:0]
        n = len(z)
        vals = [np.nan] * 4
        if n >= 3:
            sh = n/(n+5)
            vals = [float(z.te.mean()*sh), float(z.ce.mean()*sh),
                    float((z.oe.quantile(.8)-z.oe.median())*sh),
                    float(z.ee.mean()*sh) if z.ee.notna().sum() >=3 else np.nan]
        out.append(dict(zip(KEY,r)) | dict(zip(RESIDUAL,vals)) | {"av_history_games":n})
    return frame.merge(pd.DataFrame(out),on=KEY,validate="one_to_one")


def logit(p):
    p = np.clip(np.asarray(p,float),1e-6,1-1e-6)
    return np.log(p/(1-p))


def sigmoid(x):
    return 1/(1+np.exp(-np.clip(x,-30,30)))


def feature_matrix(train,test,cols):
    """Training-only scaling; unmeasured inputs contribute exactly zero.
    No missingness flags, no penalty for absent evidence."""
    a=train[cols].astype(float).replace([np.inf,-np.inf],np.nan)
    b=test[cols].astype(float).replace([np.inf,-np.inf],np.nan)
    keep=[c for c in cols if a[c].notna().sum() >=20]
    if not keep:
        return np.empty((len(a),0)),np.empty((len(b),0))
    med=a[keep].median()
    spread=a[keep].std().replace(0,np.nan).fillna(1).clip(lower=1e-6)
    return ((a[keep]-med)/spread).clip(-3,3).fillna(0).to_numpy(), ((b[keep]-med)/spread).clip(-3,3).fillna(0).to_numpy()


def offset_fit(x,y,offset,ridge=25):
    """Logistic residual without intercept; preserves original logit offset."""
    if x.shape[1]==0:
        return np.empty(0)
    b=np.zeros(x.shape[1]); reg=ridge*np.eye(len(b))
    for _ in range(50):
        p=sigmoid(offset+x@b)
        v=p*(1-p)+1e-7
        g=x.T@(p-y)+reg@b
        h=(x*v[:,None]).T@x+reg
        db=np.linalg.solve(h,g)
        b-=db
        if np.max(np.abs(db))<1e-7:break
    return b


def walkforward_baseline(d,base):
    """Earlier-week out-of-fold (OOF) forecast per row; first week not trained."""
    result=[]
    for w in sorted(d.week.unique()):
        tr,te=d[d.week<w],d[d.week==w]
        if len(tr)<100 or tr.breakout.nunique()<2:continue
        prob,mean=predict(tr,te,base)
        result.append(te[KEY].assign(frozen_p=prob,frozen_mean=mean))
    return pd.concat(result,ignore_index=True)


def approach_a(tr,te):
    """OOF offset residual fit separately by position; score change cap fixed."""
    result=te.frozen_p.to_numpy(copy=True)
    delta=np.zeros(len(te))
    for pos in ("WR","RB","TE"):
        a=tr[(tr.pos==pos)&tr.frozen_p.notna()]
        index=np.flatnonzero(te.pos.to_numpy()==pos)
        b=te.iloc[index]
        if len(a)<100 or a.breakout.sum()<8 or not len(b):continue
        x,z=feature_matrix(a,b,RESIDUAL)
        coeff=offset_fit(x,a.breakout.to_numpy(float),logit(a.frozen_p))
        change=np.clip(z@coeff,-.35,.35)
        # no input evidence -> exact frozen score
        has=np.any(z!=0,axis=1) if z.shape[1] else np.zeros(len(z),dtype=bool)
        delta[index]=np.where(has,change,0)
        result[index]=np.where(has,sigmoid(logit(b.frozen_p)+change),b.frozen_p)
    return result,te.frozen_mean.to_numpy(),{"adjusted":int((delta!=0).sum()),
         "max_absolute_logit_change":float(np.abs(delta).max(initial=0))}


def approach_b(tr,te):
    """Grouped distance weights avoid multiplying redundant workload metrics.
    Matched historical player-games preserve joint actual yards, TD, receiving
    and workload outcomes; weighted observed outcomes give breakout probability.
    Not a new simulation engine or claim of independent plays."""
    prob=te.frozen_p.to_numpy(copy=True); mean=te.frozen_mean.to_numpy(copy=True)
    sample=np.zeros(len(te),dtype=int); effective=np.zeros(len(te))
    for pos in ("WR","RB","TE"):
        a=tr[tr.pos==pos]; idx=np.flatnonzero(te.pos.to_numpy()==pos); b=te.iloc[idx]
        if len(a)<30 or not len(b):continue
        dist=np.zeros((len(b),len(a))); present=np.zeros_like(dist)
        for weight,names in GROUPS:
            train=a[names].astype(float).replace([np.inf,-np.inf],np.nan)
            test=b[names].astype(float).replace([np.inf,-np.inf],np.nan)
            med=train.median(); sd=train.std().replace(0,np.nan)
            usable=sd.notna()&(train.notna().sum()>=20)
            if not usable.any():continue
            aa=((train.loc[:,usable]-med[usable])/sd[usable]).clip(-4,4).to_numpy()
            bb=((test.loc[:,usable]-med[usable])/sd[usable]).clip(-4,4).to_numpy()
            diff=(bb[:,None,:]-aa[None,:,:])**2
            count=np.isfinite(diff).sum(axis=2)
            group=np.divide(np.nansum(diff,axis=2),count,out=np.zeros_like(dist),where=count>0)
            dist+=weight*group; present+=weight*(count>0)
        dist=np.divide(dist,present,out=np.full_like(dist,np.inf),where=present>=.65-1e-9)
        labels=a.breakout.to_numpy(float); pp=a.ppr.to_numpy(float)
        prior=labels.mean(); prior_mean=pp.mean()
        for j,i in enumerate(idx):
            near=np.argsort(dist[j],kind="stable")[:60]
            near=near[np.isfinite(dist[j,near])]
            if len(near)<30:continue
            w=np.exp(-.5*(dist[j,near]-dist[j,near[0]]))
            ess=w.sum()**2/(w@w)
            w=w/w.sum()*ess
            prob[i]=(w@labels[near]+15*prior)/(ess+15)
            mean[i]=(w@pp[near]+15*prior_mean)/(ess+15)
            sample[i]=len(near);effective[i]=ess
    return prob,mean,{"analog_covered":int((sample>0).sum()),"median_effective_analogs":float(np.median(effective[effective>0])) if np.any(effective>0) else 0.0}


def approach_c(tr,te,base):
    """Nonlinear interactions, intentionally shallow and regularized.
    No new actual-game QB/absence, route or weather features. Baseline historical
    assumptions still present. Native NaN handling, no fabricated inputs."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    cols=list(dict.fromkeys(base+[c for c in TREE_EXTRA if tr[c].notna().mean()>=.65]))
    a=tr[cols].astype(float).replace([np.inf,-np.inf],np.nan)
    b=te[cols].astype(float).replace([np.inf,-np.inf],np.nan)
    params=dict(max_iter=100,learning_rate=.045,max_leaf_nodes=7,min_samples_leaf=40,
                l2_regularization=8,early_stopping=False,random_state=20261216)
    clf=HistGradientBoostingClassifier(**params).fit(a,tr.breakout)
    reg=HistGradientBoostingRegressor(**params).fit(a,tr.ppr)
    return clf.predict_proba(b)[:,1],reg.predict(b),{"feature_count":len(cols)}


def evaluate_one(d,base,weeks,method):
    rows=[];picks=[]
    for w in weeks:
        tr=d[d.week<w];te=d[d.week==w]
        if te.frozen_p.isna().any():raise ValueError("missing frozen prediction")
        if method=="champion":
            p,m,meta=te.frozen_p.to_numpy(),te.frozen_mean.to_numpy(),{}
        elif method==METHODS[0]:p,m,meta=approach_a(tr,te)
        elif method==METHODS[1]:p,m,meta=approach_b(tr,te)
        elif method==METHODS[2]:p,m,meta=approach_c(tr,te,base)
        else:raise ValueError("unknown method")
        if not np.isfinite(p).all() or not ((p>=0)&(p<=1)).all():raise ValueError("bad probability")
        rank=te.assign(score=p).sort_values(["score","game_id","team","player_id"],ascending=[False,True,True,True])
        top=rank.head(10)
        picks.extend(top[KEY+["pos","name","breakout"]].to_dict("records"))
        y=te.breakout.to_numpy()
        pp=np.clip(p,1e-6,1-1e-6)
        rows.append({"week":int(w),"hits":int(top.breakout.sum()),"calls":len(top),
                     "brier":float(np.mean((y-p)**2)),
                     "logloss":float(np.mean(-y*np.log(pp)-(1-y)*np.log(1-pp))),
                     "rmse":float(np.sqrt(np.mean((te.ppr.to_numpy()-m)**2))),**meta})
    q=pd.DataFrame(picks)
    return {"hits":int(q.breakout.sum()),"calls":len(q),
            "mean_weekly_brier":float(np.mean([x["brier"] for x in rows])),
            "mean_weekly_logloss":float(np.mean([x["logloss"] for x in rows])),
            "mean_weekly_rmse":float(np.mean([x["rmse"] for x in rows])),
            "positions":{p:{"hits":int(g.breakout.sum()),"calls":len(g)} for p,g in q.groupby("pos")},
            "weeks":rows,"picks":picks}


def prepare(cache):
    d26,h26=load(cache,2026)
    d26=attach_dib(d26,*[pd.read_parquet(cache/f) for f in (SNAPS,ROSTER,INJURY)])
    parity=verify_champion(d26,pd.read_csv(cache/REFERENCE))
    h26.update({f:sha(cache/f) for f in (SNAPS,ROSTER,INJURY,REFERENCE)})
    d25,h25=load(cache,2025)
    sets={}
    for s,d,base,end in ((2025,d25,BASE,18),(2026,d26,BASE+DIB,14)):
        x=prior_residuals(d)
        x=x.merge(walkforward_baseline(d,base),on=KEY,how="left",validate="one_to_one")
        sets[s]=(x,base,list(range(9,end+1)))
    return sets,parity,{"2025":h25,"2026":h26}


def run(cache,out):
    out.mkdir(parents=True,exist_ok=False)
    from sklearn import __version__ as sklearn_version
    sets,parity,pins=prepare(cache)
    report=RESEARCH|{"spec":SPEC,"input_sha256":pins,"champion_parity":parity,"sklearn_version":sklearn_version,
                     "status":"retrospective_development_only","limitations":[
         "historical candidate eligibility and existing baseline use retrospective inputs",
         "2026 evaluation weeks are already examined; not an untouched holdout",
         "2025 baseline lacks champion DIB; separate common-method diagnostic",
         "no actual pressure coverage or route alignment recovered; no new actual current-game data",
         "three fixed candidates only; no tuning or promotion"]}
    for s,(d,base,weeks) in sets.items():
        report[str(s)]={"champion":evaluate_one(d,base,weeks,"champion")}
    # three independent candidates concurrently, same immutable prepared inputs.
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as ex:
        tasks={ex.submit(evaluate_one,d,base,weeks,name):(s,name)
               for s,(d,base,weeks) in sets.items() for name in METHODS}
        for f in concurrent.futures.as_completed(tasks):
            s,name=tasks[f];report[str(s)][name]=f.result()
            print(s,name,report[str(s)][name]["hits"],flush=True)
    for s in (2025,2026):
        r=report[str(s)]
        base_hits=r["champion"]["hits"]
        for name in METHODS:
            r[name]["delta_hits"]=r[name]["hits"]-base_hits
        # non-production comparison only; preserve all methods and report trade-offs
    (out/"results.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({s:{k:v["hits"] for k,v in report[s].items()} for s in ("2025","2026")},indent=2))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--cache-dir",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    run(args.cache_dir,args.out)
