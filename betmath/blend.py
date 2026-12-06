"""Combine a model probability with the market's fair probability.

The weight is NOT a validated setting. HYPOTHESES.md H1 holds it until a walk-forward
backtest shows the blend beats the de-vigged sharp close on log loss. Until then use the
market alone (weight 0) for staking.
"""
from __future__ import annotations

import math

_EPS = 1e-6


def _logit(p: float) -> float:
    p = min(max(float(p), _EPS), 1 - _EPS)
    return math.log(p / (1 - p))


def blend_log_odds(model_prob: float, market_prob: float, model_weight: float = 0.0) -> float:
    """Log-odds pooling: expit(w * logit(model) + (1 - w) * logit(market)).

    model_weight 0 returns the market, 1 returns the model. Probabilities are clipped to
    [1e-6, 1 - 1e-6] so 0 and 1 stay finite. Default 0: the market until proven otherwise."""
    for name, p in (("model_prob", model_prob), ("market_prob", market_prob)):
        if not 0 <= p <= 1 or math.isnan(p):
            raise ValueError(f"{name} must be in [0, 1]: {p!r}")
    if not 0 <= model_weight <= 1:
        raise ValueError(f"model_weight must be in [0, 1]: {model_weight!r}")
    z = model_weight * _logit(model_prob) + (1 - model_weight) * _logit(market_prob)
    return 1 / (1 + math.exp(-z))
