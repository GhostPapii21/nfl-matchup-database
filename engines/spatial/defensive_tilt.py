"""Built-in defensive tilt for spatial opportunity and completion.

This module exposes the existing Equation B (opportunity zone-share tilt)
and Equation D (defensive completion tilt) as a clean, ready-to-use interface
for defensive analysis.

It does not re-implement the fitting logic. It wraps the functions already
present in engines.spatial.fit so the defensive path is explicit and documented.

Usage:
    from engines.spatial.defensive_tilt import apply_opportunity_tilt, apply_completion_tilt

    tilted_P = apply_opportunity_tilt(qb_zone_profile, defense_residual, beta=0.7)
    completion_logit = apply_completion_tilt(base_logit, defense_band_effect)
"""

from __future__ import annotations

import numpy as np

from engines.spatial.fit import tilt, DefParams, CompletionModel
from engines.spatial.zones import NZ, UNK


# Default parameters taken from the chronological fit in params_spatial.json
DEFAULT_OPPORTUNITY_BETA = 0.7
DEFAULT_DEF_PARAMS = DefParams(lam_days=800.0, m=40.0, beta=DEFAULT_OPPORTUNITY_BETA)


def apply_opportunity_tilt(
    qb_zone_profile: np.ndarray,
    defense_log_residual: np.ndarray,
    beta: float = DEFAULT_OPPORTUNITY_BETA,
) -> np.ndarray:
    """Apply Equation B opportunity tilt to a QB's 13-zone profile.

    Parameters
    ----------
    qb_zone_profile : array of shape (13,)
        Pregame directional probabilities P(z) from Equation A.
    defense_log_residual : array of shape (13,)
        Opponent-adjusted log ratio X(d, z) from defense_profiles().
        Positive values mean the defense has allowed more targets than expected
        in that zone.
    beta : float
        Tilt strength. 0 = no tilt. Fitted default is 0.7.

    Returns
    -------
    array of shape (13,)
        Tilted zone shares that sum to 1.
    """
    if qb_zone_profile.shape != (NZ,) or defense_log_residual.shape != (NZ,):
        raise ValueError(f"Expected shape ({NZ},) for both inputs")
    return tilt(qb_zone_profile, defense_log_residual, beta)


def apply_completion_tilt(
    base_logit: np.ndarray,
    defense_band_effect: np.ndarray,
) -> np.ndarray:
    """Add the defensive completion random effect to a base logit.

    Parameters
    ----------
    base_logit : array
        Logit from zone + QB + receiver (no defense term).
    defense_band_effect : array
        d_defense,depth values aligned to the same zones/bands.
        Use 0 for unseen defense-band combinations.

    Returns
    -------
    array
        Logit with defensive completion tilt added.
    """
    return np.asarray(base_logit) + np.asarray(defense_band_effect)


def neutral_vs_matchup_zone_shares(
    qb_zone_profile: np.ndarray,
    defense_log_residual: np.ndarray,
    beta: float = DEFAULT_OPPORTUNITY_BETA,
) -> dict[str, np.ndarray]:
    """Return both neutral and tilted zone shares for easy comparison.

    Useful for CRN-style inspection of the opportunity tilt effect.
    """
    neutral = np.asarray(qb_zone_profile, dtype=float)
    tilted = apply_opportunity_tilt(neutral, defense_log_residual, beta)
    return {
        "neutral": neutral,
        "matchup": tilted,
        "delta": tilted - neutral,
    }


def completion_tilt_from_model(
    model: CompletionModel,
    qb: str,
    receiver: str,
    defteam: str,
    use_def: bool = True,
) -> np.ndarray:
    """Convenience wrapper around CompletionModel.logit for a full 13-zone vector.

    Returns the logit vector (length 13) with or without the defensive term.
    """
    zones = np.arange(NZ)
    return model.logit(qb, receiver, defteam, zones=zones, use_def=use_def)


__all__ = [
    "apply_opportunity_tilt",
    "apply_completion_tilt",
    "neutral_vs_matchup_zone_shares",
    "completion_tilt_from_model",
    "DEFAULT_OPPORTUNITY_BETA",
    "DEFAULT_DEF_PARAMS",
]
