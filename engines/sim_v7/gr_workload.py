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

def reallocate_replay(out, ctx, replay_ra, workload, rng, yard_factor=1.0, *, canonical=False, replay_targets=None):
    """Redistribute independently replayed counts, retaining QB and team TD totals.

    The residual slot represents unmodeled players; do not assign its output to
    an identified player. Receiving completions and touchdowns are assigned
    without replacement. Efficiency samples come from this team's historical
    player context, never from MC. This is an opt-in research candidate.
    """
    qb=str(ctx.players.loc[ctx.players.role=="QB","gsis"].iloc[0])
    skill=[str(p) for p,r in zip(ctx.players.gsis,ctx.players.role) if r!="QB"]
    def run(kind, ids, total, counts, success=None, td=None):
        total=np.asarray(total,dtype=int)
        if not ids:
            return
        hist=np.array([float(ctx.pgame.loc[ctx.pgame.gsis==p,counts].sum()) for p in ids])
        teamcol=("tagged_targets" if canonical else "pa") if kind=="target" else "ra"
        # Estimate residual from the same historical team-game window.
        denominator=float(ctx.games[teamcol].sum())
        if kind=="carry":
            denominator-=float(ctx.pgame.loc[ctx.pgame.gsis==qb,"car"].sum())
        base=np.r_[hist,max(0.,denominator-hist.sum())]
        if base.sum()<=0:
            raise ValueError("no historical workload support")
        if canonical:
            from personnel.workload import probabilities
            probs = probabilities(base / base.sum(), ids + [None], workload, kind)
        else:
            probs=shares(base,ids+[None],workload,kind)
        a=allocate(total,probs,rng)
        b=allocate_success(a,success,rng) if success is not None else a
        d=allocate_success(b,td,rng) if td is not None else np.zeros_like(b)
        samples=ctx.rec_yards if kind=="target" else ctx.rush_yards
        arrays=[np.asarray(samples.get(p,[]),float) for p in ids]
        support=[v[np.isfinite(v)] for v in arrays if len(v)]
        pooled=np.concatenate(support) if support else np.array([])
        y=np.column_stack([empirical_sum(b[:,i],v if np.isfinite(v).any() else pooled,rng)
                           for i,v in enumerate(arrays+[pooled])])*yard_factor
        for i,p in enumerate(ids):
            out[p+"|"+counts]=a[:,i].astype(np.float32)
            if kind=="target":
                out[p+"|rec"]=b[:,i].astype(np.float32)
                out[p+"|recyds"]=y[:,i].astype(np.float32)
                out[p+"|rectd"]=d[:,i].astype(np.float32)
            else:
                out[p+"|rushyds"]=y[:,i].astype(np.float32)
                out[p+"|rushtd"]=d[:,i].astype(np.float32)
        prefix=ctx.team+"|"
        out[prefix+("team_targets" if kind=="target" else "team_skill_designed")]=total.astype(np.float32)
        out[prefix+("other_targets" if kind=="target" else "other_carries")]=a[:,-1].astype(np.float32)
        if kind=="target":
            out[qb+"|passyds"]=y.sum(axis=1).astype(np.float32)
            out[prefix+"other_receptions"]=b[:,-1].astype(np.float32)
            out[prefix+"other_receiving_td"]=d[:,-1].astype(np.float32)
        else:
            out[prefix+"other_rush_td"]=d[:,-1].astype(np.float32)
    if any("target" in workload.get(p,{}) or "target_share" in workload.get(p,{}) for p in skill):
        if canonical and replay_targets is None:
            raise ValueError("canonical GR requires tagged replay targets")
        total = replay_targets if canonical else out[qb+"|att"]
        run("target",skill,total,"tgt",out[qb+"|cmp"],out[qb+"|passtd"])
    if any("carry" in workload.get(p,{}) or "carry_share" in workload.get(p,{}) for p in skill):
        total=np.asarray(replay_ra)-out[qb+"|car"].astype(int)
        # Only observed modeled rushing TDs are available in the drive matrix.
        # Keep their total; do not invent TDs for residual historical players.
        td=sum((out[p+"|rushtd"].astype(int) for p in skill),np.zeros(len(total),dtype=int))
        run("carry",skill,total,"car",td=td)
