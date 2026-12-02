"""Research-only GR opportunity allocation; preserve replayed team counts and scores."""
import numpy as np

def shares(base, ids, workload, kind):
    base=np.asarray(base,dtype=float)
    if not np.isfinite(base).all() or (base<0).any() or base.sum()<=0:
        raise ValueError("invalid opportunity baseline")
    base=base/base.sum()
    out=base.copy()
    fixed=[]
    for i,pid in enumerate(ids):
        w=workload.get(pid,{})
        if kind not in w and kind+"_share" not in w:
            continue
        if kind in w and kind+"_share" in w:
            raise ValueError("ambiguous workload")
        v=float(w[kind+"_share"] if kind+"_share" in w else base[i]*float(w[kind]))
        if not np.isfinite(v) or not 0<=v<=1:
            raise ValueError("invalid workload share")
        out[i]=v
        fixed.append(i)
    free=[i for i in range(len(ids)) if i not in fixed]
    left=1-out[fixed].sum()
    if left < -1e-10 or (not free and abs(left)>1e-10):
        raise ValueError("infeasible workload")
    if free:
        mass=base[free].sum()
        if mass<=0 and left>1e-10:
            raise ValueError("no historical allocation support")
        out[free]=base[free]*max(left,0)/mass if mass else 0
    return out/out.sum()

def allocate(total, probabilities, rng):
    total=np.asarray(total)
    if not np.isfinite(total).all() or (total<0).any() or (total!=np.floor(total)).any():
        raise ValueError("invalid replay opportunity count")
    return rng.multinomial(total.astype(int), probabilities)

def allocate_success(capacity, total, rng):
    """Assign successes without replacement; each cell is bounded by capacity."""
    capacity=np.asarray(capacity,dtype=int)
    left=np.asarray(total,dtype=int).copy()
    remaining=capacity.sum(axis=1)
    if (left<0).any() or (left>remaining).any():
        raise ValueError("successes exceed opportunities")
    out=np.zeros_like(capacity)
    for i in range(capacity.shape[1]-1):
        good=capacity[:,i]
        bad=remaining-good
        valid=left>0
        out[valid,i]=rng.hypergeometric(good[valid],bad[valid],left[valid])
        left-=out[:,i]
        remaining-=good
    out[:,-1]=left
    return out

def empirical_sum(count, samples, rng):
    count=np.asarray(count,dtype=int)
    samples=np.asarray(samples,dtype=float)
    samples=samples[np.isfinite(samples)]
    if not len(samples) and count.sum():
        raise ValueError("missing empirical efficiency sample")
    out=np.zeros(len(count))
    for k in range(int(count.max(initial=0))):
        mask=count>k
        out[mask]+=rng.choice(samples,size=int(mask.sum()))
    return out
