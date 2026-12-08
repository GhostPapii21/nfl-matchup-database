"""Canonical, opt-in allocation on engine opportunity slots.

Target shares are of modeled team target slots including OTHER. Designed carry
shares are of non-QB modeled team designed carry slots including OTHER;
QB designed carries and independently modeled scrambles stay unchanged.
Apply after matchup/role probabilities so clamps and shocks cannot change an
absolute share. Relative multipliers use the engine's pre-intervention share.
"""
import numpy as np

from .ledger import PersonnelError


def has_override(ids, workload, kind):
    return bool(workload) and any(kind in workload.get(p, {}) or kind + "_share" in workload.get(p, {}) for p in ids)


def probabilities(base, ids, workload, kind, qb=None):
    if not has_override(ids, workload, kind):
        return base
    p = np.asarray(base, dtype=float)
    if p.shape[-1] != len(ids) or not np.isfinite(p).all() or (p < 0).any():
        raise PersonnelError("invalid pre-intervention allocation")
    total = p.sum(axis=-1, keepdims=True)
    if (total <= 0).any():
        raise PersonnelError("empty pre-intervention allocation")
    if not np.allclose(total, 1, rtol=0, atol=1e-8):
        raise PersonnelError("pre-intervention allocation is not normalized")
    p = p / total
    out = p.copy()
    reserved = np.array([kind == "carry" and qb is not None and pid == qb for pid in ids])
    cohort = p[..., ~reserved].sum(axis=-1)
    fixed = np.zeros(len(ids), dtype=bool)
    for i, pid in enumerate(ids):
        w = workload.get(pid, {})
        if kind not in w and kind + "_share" not in w:
            continue
        if reserved[i]:
            raise PersonnelError("QB designed workload is outside skill carry scenario")
        fixed[i] = True
        out[..., i] = w[kind + "_share"] * cohort if kind + "_share" in w else p[..., i] * w[kind]
    left = cohort - out[..., fixed].sum(axis=-1)
    if (left < -1e-10).any():
        raise PersonnelError("infeasible personnel workload for opportunity denominator")
    free = ~fixed & ~reserved
    free_mass = p[..., free].sum(axis=-1)
    if ((left > 1e-10) & (free_mass <= 0)).any():
        raise PersonnelError("no unconstrained historical opportunity support")
    factor = np.divide(np.maximum(left, 0), free_mass, out=np.zeros_like(left), where=free_mass > 0)
    out[..., free] = p[..., free] * factor[..., None]
    return out


def mask_zero_td(weights, ids, workload, kind):
    out = weights.copy()
    for i, pid in enumerate(ids):
        w = workload.get(pid, {})
        if w.get(kind + "_share", w.get(kind)) == 0:
            out[i] = 0.0
    return out / out.sum()
