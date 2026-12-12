"""Opt-in returning-player workload scenario for spatial (sp) and DOOE team specs (research only).

Reads the same personnel evidence sim_v7 writes into its frozen JSON (meta.game.workload, set only by
`engines.sim_v7.cli run --personnel`). No workload key -> spec returned unchanged (production default).
workload = {gsis: {"carry"|"target": ratio} or {"carry_share"|"target_share": absolute share}}.
The share a player gives up (or takes) is redistributed over the other modelled players in proportion to their shares;
OTHER is untouched, so team opportunity is conserved. Zone conditionals P(i|z) are scaled the same way, per zone.
"""
from __future__ import annotations

import numpy as np


def _move(vec: np.ndarray, i: int, new: float, fixed: set) -> np.ndarray:
    v = vec.astype(float).copy()
    old = v[i]
    others = [k for k in range(len(v) - 1) if k != i and k not in fixed]   # last slot = OTHER, never touched
    v[i] = new
    tot = v[others].sum()
    if tot > 0:
        v[others] += (old - new) * v[others] / tot
    return np.clip(v, 0, None)


def apply_workload(spec, workload: dict | None):
    if not workload:
        return spec
    rfix = {spec.rushers.index(p) for p in workload if p in spec.rushers}
    tfix = {spec.players.index(p) for p in workload if p in spec.players}
    for pid, w in workload.items():
        if pid in spec.rushers and ("carry" in w or "carry_share" in w):
            j = spec.rushers.index(pid)
            old = float(spec.rshare[j])
            new = float(w["carry_share"]) if "carry_share" in w else old * float(w["carry"])
            spec.rshare = _move(np.asarray(spec.rshare), j, min(max(new, 1e-4), 0.9), rfix - {j})
        if pid in spec.players and ("target" in w or "target_share" in w):
            i = spec.players.index(pid)
            old = float(spec.share[i]) / max(float(np.sum(spec.share)), 1e-12)
            new = float(w["target_share"]) if "target_share" in w else old * float(w["target"])
            r = new / max(old, 1e-9)
            s = np.asarray(spec.share, float)
            spec.share = _move(s / s.sum(), i, min(max(new, 1e-4), 0.6), tfix - {i}) * s.sum()
            cond = np.asarray(spec.cond, float).copy()
            for z in range(cond.shape[0]):
                cz = cond[z] / max(cond[z].sum(), 1e-12)
                cond[z] = _move(cz, i, min(max(cz[i] * r, 1e-6), 0.95), tfix - {i}) * cond[z].sum()
            spec.cond = cond
    return spec
