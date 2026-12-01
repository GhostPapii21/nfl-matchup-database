"""Conservative GR missing-carry attribution; do not infer unavailable role or TD data.

The GR drive sampler stores unmodeled rush attempts and yards separately. This
function moves ONLY a capped fraction to identifiable active rushers, preserving
the rest in an explicit OTHER bucket. It does not invent goal-line TD ownership.
"""
from __future__ import annotations
import numpy as np

def redistribute(rng, missing_carries, missing_yards, weights, existing_carries,
                 max_uplift_fraction=.12):
    mc=np.asarray(missing_carries,dtype=float)
    my=np.asarray(missing_yards,dtype=float)
    ec=np.asarray(existing_carries,dtype=float)
    w=np.asarray(weights,dtype=float)
    if mc.ndim!=1 or my.shape!=mc.shape or ec.ndim!=2 or ec.shape[0]!=len(mc) or len(w)!=ec.shape[1]:
        raise ValueError("incompatible GR shapes")
    if (not np.isfinite(mc).all() or not np.isfinite(my).all() or
        not np.isfinite(ec).all() or not np.isfinite(w).all() or
        (mc<0).any() or (ec<0).any() or (w<0).any() or
        not np.all(mc==np.floor(mc)) or
        not np.isfinite(max_uplift_fraction) or not 0<=max_uplift_fraction<=1):
        raise ValueError("invalid GR redistribution inputs")
    n,k=ec.shape
    assign=np.zeros((n,k),dtype=np.int64)
    if k and w.sum()>0 and (mc>0).any():
        share=w/w.sum()
        proposal=rng.multinomial(mc.astype(np.int64),share)
        # Cap *individual* added carries relative to the full team rushing budget.
        limit=np.floor(max_uplift_fraction*(mc+ec.sum(axis=1))+1e-9).astype(np.int64)
        assign=np.minimum(proposal,limit[:,None])
    residual_car=mc.astype(np.int64)-assign.sum(axis=1)
    frac=np.divide(assign,mc[:,None],out=np.zeros((n,k)),where=mc[:,None]>0)
    assigned_yds=frac*my[:,None]
    residual_yds=my-assigned_yds.sum(axis=1)
    if (residual_car<0).any():
        raise AssertionError("carry conservation violated")
    if not np.allclose(assigned_yds.sum(axis=1)+residual_yds,my,rtol=0,atol=1e-8):
        raise AssertionError("yard conservation violated")
    return {"carries":assign,"yards":assigned_yds,
            "other_carries":residual_car,"other_yards":residual_yds,
            "unassigned_probability_known":False}

def stat_scalers(keys, yard_factor):
    """Pressure/defense yard adjustments must never change event COUNTS."""
    if not np.isfinite(yard_factor) or yard_factor<=0:
        raise ValueError("invalid yard multiplier")
    YARD_STATS={"recyds","rushyds","passyds"}
    return np.asarray([yard_factor if stat in YARD_STATS else 1.0
                       for _,stat in keys],dtype=np.float32)
