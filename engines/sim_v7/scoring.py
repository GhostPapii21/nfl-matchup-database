"""Team scoring for the Monte Carlo, separate from passing and rushing efficiency.

Before this module touchdowns were Poisson around a mean that also carried the yardage shock. Measured on 2025:
  * the simulated margin SD was 16.5 points; the real miss around the closing spread is about 12.3,
  * despite the shared shock, own passing yards and own points correlated -.13 in the simulation. In real games it is
    +.44 (yards per attempt +.60). Extra-wide margins then moved attempts too far, so picking the simulations that
    match the real script made passing yards worse.

Now points come from a limited number of scoring chances and never see the yardage shock. The yardage shock is drawn
afterwards and follows the points already drawn. The link applies to the shock only, which is about a third of the
spread in yards per attempt, so .95 here gives a yards-per-attempt correlation of about .35: still below real games.
SCORING_CHANCES and POINTS_YARDS_LINK were set on 2025 only; 2026 was not used to choose them.
"""
from __future__ import annotations

import math

import numpy as np

SCORING_CHANCES = 9
POINTS_YARDS_LINK = 0.95


def draw_scores(rng, lam_td: float, lam_fg: float, n: int, chances: int = SCORING_CHANCES) -> tuple:
    """Touchdowns and field goals with means lam_td and lam_fg, at most one score per chance."""
    lam_td, lam_fg = float(lam_td), float(lam_fg)
    if not (math.isfinite(lam_td) and math.isfinite(lam_fg)) or lam_td < 0 or lam_fg < 0:
        raise ValueError("scoring means must be finite and non-negative")
    chances = max(int(chances), math.ceil(1.15 * (lam_td + lam_fg)), 1)
    p_td = lam_td / chances
    td = rng.binomial(chances, p_td, n)
    fg = rng.binomial(chances - td, min(lam_fg / chances / (1.0 - p_td), 1.0))
    return td, fg


def efficiency_shock(z, points, sigma: float, link: float = POINTS_YARDS_LINK) -> np.ndarray:
    """Mean-one yardage multiplier whose log correlates `link` with the team's own drawn points."""
    points = np.asarray(points, dtype=float)
    sd = points.std()
    own = (points - points.mean()) / sd if sd > 0 else np.zeros(len(points))
    mixed = link * own + math.sqrt(1.0 - link ** 2) * np.asarray(z, dtype=float)
    return np.exp(sigma * mixed - sigma ** 2 / 2)
