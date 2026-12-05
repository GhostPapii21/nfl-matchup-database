"""Opt-in switches for the round-3 tier-conditioned candidates (tiers_r3, eq_w3, eq_x3). All OFF by default.

Separate from __init__.py / flags_r2.py so the round-1 and round-2 hash locks are not disturbed. Nothing in sim_v7,
spatial, DOOE, the board or pregame imports the round-3 modules. projection_ready is never set.
"""
from __future__ import annotations

import os

DEFAULTS_R3 = {"W3": False, "X3": False}


def enabled(name: str, override: bool | None = None) -> bool:
    if override is not None:
        return bool(override)
    return os.environ.get(f"NFL_EQ_{name}", "0") == "1" or DEFAULTS_R3[name]
