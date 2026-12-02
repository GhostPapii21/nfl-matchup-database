"""Equations V, W, X (research candidates, OPT-IN, OFF BY DEFAULT).

V  evidence-conditioned returning-player workload (medical availability kept separate from workload)
W  line-relative receiving-yards model: targets x catch rate x ordinary/explosive per-catch mixture
X  game-script-dependent rushing: carries from the simulation's own in-game lead/time/possession path,
   league heavy per-carry tail with a shared game-level shift

Nothing here is wired into sim_v7, spatial, DOOE, the board or pregame. No production weight, frozen historical file
or calibration artifact is read for writing. projection_ready is never set. A caller has to pass enabled=True (or set
NFL_EQ_<V|W|X>=1) to use any of them; the defaults below stay False.
"""
from __future__ import annotations

import os

DEFAULTS = {"V": False, "W": False, "X": False}


def enabled(name: str, override: bool | None = None) -> bool:
    if override is not None:
        return bool(override)
    return os.environ.get(f"NFL_EQ_{name}", "0") == "1" or DEFAULTS[name]
