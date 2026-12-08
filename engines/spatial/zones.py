"""Zone taxonomy. Offense-relative left/middle/right x depth bands, plus explicit UNK.

nflverse `pass_location` is the charted direction of the throw and `air_yards` is the depth of the target at the
catch point/intended point. Together they describe the TARGET location. They say nothing about pre-snap alignment or
route path, and catch location differs from target location only by the receiver's adjustment (not charted).
"""
from __future__ import annotations

import numpy as np

SIDES = ("L", "M", "R")
DEPTHS = (0, 1, 2, 3)  # 0: behind LOS (air<0), 1: 0-9, 2: 10-19, 3: 20+
ZONES = tuple(f"{s}{d}" for d in DEPTHS for s in SIDES) + ("UNK",)
NZ = len(ZONES)          # 13
UNK = NZ - 1
KNOWN = NZ - 1
DEPTH_EDGES = (0.0, 10.0, 20.0)  # configurable via depth_band(edges=...)

RUSH_LANES = ("L_end", "L_tackle", "L_guard", "M", "R_guard", "R_tackle", "R_end", "UNK")


def depth_band(air, edges=DEPTH_EDGES):
    air = np.asarray(air, dtype=float)
    out = np.full(air.shape, -1, dtype=int)
    ok = np.isfinite(air)
    out[ok] = np.searchsorted(np.asarray(edges), air[ok], side="right")
    return out


def zone_index(pass_location, air_yards, edges=DEPTH_EDGES) -> np.ndarray:
    """Vector of zone indices 0..12; UNK when direction or depth is missing."""
    loc = np.asarray(pass_location, dtype=object)
    side = np.full(loc.shape, -1, dtype=int)
    for k, name in enumerate(("left", "middle", "right")):
        side[loc == name] = k
    d = depth_band(air_yards, edges)
    z = d * 3 + side
    z[(side < 0) | (d < 0)] = UNK
    return z


def rush_lane_index(run_location, run_gap) -> np.ndarray:
    loc = np.asarray(run_location, dtype=object)
    gap = np.asarray(run_gap, dtype=object)
    out = np.full(loc.shape, len(RUSH_LANES) - 1, dtype=int)
    out[loc == "middle"] = 3
    for side, base in (("left", 0), ("right", 4)):
        m = loc == side
        for g, off in (("end", 0), ("tackle", 1), ("guard", 2)):
            idx = base + (off if side == "left" else 2 - off)
            out[m & (gap == g)] = idx
    return out
