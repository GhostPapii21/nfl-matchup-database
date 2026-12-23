"""Let Game Randomness hear the market, coverage and board opportunity.

Game Randomness (GR) replays real drives. This module changes how often each real drive is picked, never what happened on
it, so whole counts, catches within targets and points tied to yards all survive.

The weights are the smallest change from GR's own weights (maximum entropy) that pulls the average drive toward:
  * the team's implied points,
  * each receiver's target share: GR's own share blended with the board share exactly as Monte Carlo blends it
    (opportunity.blended_share), then tilted by the coverage multiplier. Coverage moves targets between modelled players
    and cannot add any,
  * each rusher's carry share, blended the same way.

The guards below are engineering limits, not fitted values, and no accuracy gain has been measured yet.
"""
from __future__ import annotations

import math

import numpy as np

from .opportunity import blended_share

POINTS_RATIO_LIMITS = (0.5, 2.0)     # most the average drive may move toward the market
RIDGE = 0.02                         # softens targets the drive sample cannot reach
MIN_EFFECTIVE_FRACTION = 0.5         # keep at least half of GR's own effective drive sample
OTHER_PLAYER_RESERVE = 0.03          # same reserve as opportunity.allocate_means


def _effective(w) -> float:
    return float(w.sum() ** 2 / np.square(w).sum())


def checked(value, what: str, low: float, high: float) -> float:
    v = float(value)
    if not math.isfinite(v) or not low <= v <= high:
        raise ValueError(f"{what} is outside its valid range: {value!r}")
    return v


def _shares(ctx, w, ids, stat, team_col, priors, multipliers) -> tuple[dict, dict, list]:
    """Current and wanted share per player, for players with a board share or a coverage multiplier."""
    d = ctx.drives
    team = float((w * d[team_col].to_numpy()).sum())
    if team <= 0:
        return {}, {}, sorted(set(priors) | set(multipliers))
    now = {g: float((w * d[f"{g}|{stat}"].to_numpy()).sum()) / team for g in ids}
    seen = {g: s for g, s in now.items() if s > 0}
    skipped = sorted((set(priors) | set(multipliers)) - set(seen))
    want = {g: blended_share(s, priors.get(g)) for g, s in seen.items()}
    total = sum(want.values())
    limit = max(sum(seen.values()), 1 - OTHER_PLAYER_RESERVE)
    if total > limit:
        want = {g: s * limit / total for g, s in want.items()}
        total = limit
    tilted = {g: s * multipliers.get(g, 1.0) for g, s in want.items()}
    scale = total / sum(tilted.values()) if tilted else 1.0
    want = {g: s * scale for g, s in tilted.items()}
    return seen, want, skipped


def _solve(base, features):
    """Dual of the ridge maximum-entropy problem. Returns the multiplier for each drive."""
    sd = np.sqrt(np.average(np.square(features), axis=0, weights=base))
    use = sd > 1e-9
    f = features[:, use] / sd[use]
    p0 = base / base.sum()
    lam = np.zeros(f.shape[1])

    def objective(x):
        z = f @ x
        top = z.max()
        return top + math.log(float((p0 * np.exp(z - top)).sum())) + RIDGE / 2 * float(x @ x)

    for _ in range(60):
        z = f @ lam
        p = p0 * np.exp(z - z.max())
        p /= p.sum()
        mean = p @ f
        grad = mean + RIDGE * lam
        if np.abs(grad).max() < 1e-8:
            break
        cov = (f * p[:, None]).T @ f - np.outer(mean, mean)
        step = np.linalg.solve(cov + RIDGE * np.eye(len(lam)), grad)
        size, here = 1.0, objective(lam)
        while objective(lam - size * step) > here - 1e-4 * size * float(grad @ step) and size > 1e-6:
            size /= 2
        lam = lam - size * step

    def tilt(scale):
        z = f @ (lam * scale)
        return np.exp(z - np.average(z, weights=base))

    floor = MIN_EFFECTIVE_FRACTION * _effective(base)
    scale = 1.0
    if _effective(base * tilt(1.0)) < floor:
        lo, hi = 0.0, 1.0
        for _ in range(40):
            scale = (lo + hi) / 2
            lo, hi = (scale, hi) if _effective(base * tilt(scale)) >= floor else (lo, scale)
        scale = lo
    return tilt(scale), scale


def build(ctx, base, implied, points_ratio: float, profile: dict | None, *, points_only: bool = False) -> tuple[np.ndarray, dict]:
    """(multiplier per historical drive, receipt).

    base: GR's own drive weights with its pressure factor. points_ratio: how far the average drive has to move for a
    simulated game to land on the implied points (engine.gr_board_tilts measures it with pilot games).
    """
    d, base = ctx.drives, np.asarray(base, dtype=float)
    off = d.off_pts.to_numpy(dtype=float)
    p, features, wanted = profile or {}, [], []
    receipt = {"used": {"market": False, "coverage": False, "opportunity": False}, "validated": False,
               "skipped_no_history": [], "targets": {}, "carries": {}, "market": None}
    if implied is not None:
        value = checked(implied, "implied points", 0.5, 80)
        now = float(np.average(off, weights=base))
        ratio = float(np.clip(points_ratio, *POINTS_RATIO_LIMITS))
        features.append(off - now * ratio)
        receipt["used"]["market"] = True
        receipt["market"] = {"implied_points": value, "drive_points_ratio": round(ratio, 4)}
    if not points_only:
        ids = [str(g) for g in ctx.players.gsis]
        opportunity = p.get("opportunity") or {}
        prior = {k: {g: checked(v["share"], f"{g} board share", 0, 1) for g, v in (opportunity.get(k) or {}).items()
                     if g in ids and v.get("share") is not None} for k in ("receivers", "rushers")}
        multipliers = {g: checked(v["target_share_multiplier"], f"{g} coverage multiplier", 0.05, 5)
                       for g, v in ((p.get("coverage_allocation") or {}).get("receivers") or {}).items()
                       if g in ids[1:] and v.get("target_share_multiplier") is not None}
        prior["receivers"].pop(ids[0], None)
        for stat, team_col, players, board, mult, key in (
                ("tgt", "pa", ids[1:], prior["receivers"], multipliers, "targets"),
                ("car", "ra", ids, prior["rushers"], {}, "carries")):
            if not board and not mult:
                continue
            now, want, skipped = _shares(ctx, base, players, stat, team_col, board, mult)
            receipt["skipped_no_history"] += skipped
            for g, share in want.items():
                features.append(d[f"{g}|{stat}"].to_numpy(dtype=float) - share * d[team_col].to_numpy(dtype=float))
                wanted.append((key, g, stat, team_col, now[g], share))
            receipt["used"]["opportunity"] |= bool(set(board) & set(want))
            receipt["used"]["coverage"] |= bool(set(mult) & set(want))
    if not features:
        return np.ones(len(d)), receipt | {"effective_drive_fraction": 1.0, "strength": 1.0}
    tilt, strength = _solve(base, np.column_stack(features))
    w = base * tilt
    if not np.isfinite(w).all() or w.sum() <= 0:
        raise ValueError("board inputs collapsed the drive weights")
    for key, g, stat, team_col, now, share in wanted:
        got = float((w * d[f"{g}|{stat}"].to_numpy()).sum() / (w * d[team_col].to_numpy()).sum())
        receipt[key][g] = {"history_share": round(now, 4), "wanted_share": round(share, 4), "drive_share": round(got, 4)}
    return tilt, receipt | {"effective_drive_fraction": round(_effective(w) / _effective(base), 4),
                            "strength": round(strength, 4)}
