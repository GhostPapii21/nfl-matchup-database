"""Opt-in switches for the round-2 equation candidates (eq_x2, eq_w2, eq_v2). All OFF by default.

Kept out of engines/equations/__init__.py on purpose: that file is hash-locked by the round-1 freeze
(CANDIDATES_FROZEN_WX.json), so editing it would trip the round-1 prospective code-drift check.
Nothing in sim_v7, spatial, DOOE, the board or pregame imports the round-2 modules. projection_ready is never set.
"""
from __future__ import annotations

import os

DEFAULTS_R2 = {"X2": False, "W2": False, "V2": False}


def enabled(name: str, override: bool | None = None) -> bool:
    if override is not None:
        return bool(override)
    return os.environ.get(f"NFL_EQ_{name}", "0") == "1" or DEFAULTS_R2[name]
