"""Research-only gradient descent.

One weight per intelligence engine. The step is accepted only when the record
is complete and holdout loss does not rise. Production calibration is never
opened and projection_ready cannot be set.
"""
from __future__ import annotations

import math

from engines.learning_memory import MAX_SHIFT, MIN_HOLDOUT, MIN_SUPPORT, SHRINK_K

LOSS_NAMES = ("log_loss", "brier")
INTELLIGENCE_ROLES = {
    "passing_yards": ("quarterback", "weather"),
    "touchdowns": ("quarterback",),
    "receiving_yards": ("receiver", "tight_end"),
    "receptions": ("receiver", "tight_end"),
    "rushing_yards": ("rusher", "quarterback"),
    "combined_yards": ("receiver", "rusher", "tight_end"),
    "defense": ("defense",),
}


def registered_pairs():
    return [(engine, role) for engine, roles in INTELLIGENCE_ROLES.items() for role in roles]


def accept_engine(engine, role):
    roles = INTELLIGENCE_ROLES.get(engine)
    if roles is None or role not in roles:
        raise ValueError(f"unknown intelligence engine {engine}/{role}")
    return {"engine": engine, "role": role, "accepted": True, "projection_ready": False}


def completeness(record):
    missing = []
    if len(record.get("examples") or []) < MIN_SUPPORT:
        missing.append("examples")
    if record.get("loss") not in LOSS_NAMES:
        missing.append("loss")
    if record.get("optimizer") != "gradient_descent":
        missing.append("optimizer")
    if record.get("capacity") != "one_weight":
        missing.append("capacity")
    if len(record.get("holdout") or []) < MIN_HOLDOUT:
        missing.append("holdout")
    return {"complete": not missing, "missing": missing, "projection_ready": False}


def _sigmoid(value):
    if value >= 0:
        ez = math.exp(-value)
        return 1.0 / (1.0 + ez)
    ez = math.exp(value)
    return ez / (1.0 + ez)


def _logit(probability):
    probability = min(1.0 - 1e-6, max(1e-6, float(probability)))
    return math.log(probability / (1.0 - probability))


def _raw_probability(weight, example):
    baseline = float(example.get("baseline", 0.5))
    feature = float(example["x"])
    return _sigmoid(_logit(baseline) + float(weight) * feature), feature


def predict(weight, example):
    raw, _feature = _raw_probability(weight, example)
    return min(0.98, max(0.02, raw))


def _mean_loss(weight, examples, loss_name):
    total = 0.0
    for example in examples:
        y = float(example["y"])
        if y not in (0.0, 1.0):
            raise ValueError("binary outcomes only")
        p = predict(weight, example)
        if loss_name == "brier":
            total += (p - y) ** 2
        else:
            p = min(1.0 - 1e-12, max(1e-12, p))
            total += -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))
    return total / len(examples)


def parameter_gradient(weight, examples, loss_name):
    """Mean d(loss)/d(weight), plus shrinkage toward zero."""
    total = 0.0
    for example in examples:
        y = float(example["y"])
        if y not in (0.0, 1.0):
            raise ValueError("binary outcomes only")
        raw, feature = _raw_probability(weight, example)
        clipped = raw <= 0.02 or raw >= 0.98
        slope = 0.0 if clipped else raw * (1.0 - raw) * feature
        probability = min(0.98, max(0.02, raw))
        if loss_name == "brier":
            total += 2.0 * (probability - y) * slope
        else:
            total += (probability - y) * feature if not clipped else 0.0
    return total / len(examples) + float(weight) / SHRINK_K


def descend(weight, examples, holdout, *, loss, learning_rate):
    gate = completeness({
        "examples": examples,
        "loss": loss,
        "optimizer": "gradient_descent",
        "capacity": "one_weight",
        "holdout": holdout,
    })
    if not gate["complete"]:
        return {
            "accepted": False,
            "reason": "incomplete",
            "missing": gate["missing"],
            "weight_before": weight,
            "weight": weight,
            "projection_ready": False,
            "production_weight_changed": False,
        }
    if not math.isfinite(learning_rate) or learning_rate <= 0 or learning_rate > 1:
        raise ValueError("learning rate must be in (0, 1]")
    before = _mean_loss(weight, holdout, loss)
    grad = parameter_gradient(weight, examples, loss)
    train_loss = _mean_loss(weight, examples, loss)
    if not math.isfinite(grad) or not math.isfinite(train_loss) or not math.isfinite(before):
        raise ValueError("non-finite gradient")
    updated = max(-MAX_SHIFT, min(MAX_SHIFT, weight - learning_rate * grad))
    if abs(updated - weight) < 1e-12:
        return {
            "accepted": False,
            "reason": "flat",
            "weight_before": weight,
            "weight": weight,
            "gradient": grad,
            "train_loss": train_loss,
            "holdout_before": before,
            "holdout_after": before,
            "projection_ready": False,
            "production_weight_changed": False,
        }
    after = _mean_loss(updated, holdout, loss)
    if after > before + 1e-12:
        return {
            "accepted": False,
            "reason": "holdout_loss_rose",
            "weight_before": weight,
            "weight": weight,
            "gradient": grad,
            "train_loss": train_loss,
            "holdout_before": before,
            "holdout_after": after,
            "projection_ready": False,
            "production_weight_changed": False,
        }
    return {
        "accepted": True,
        "reason": "holdout_loss_did_not_rise",
        "weight_before": weight,
        "weight": updated,
        "gradient": grad,
        "train_loss": train_loss,
        "holdout_before": before,
        "holdout_after": after,
        "learning_rate": learning_rate,
        "projection_ready": False,
        "production_weight_changed": False,
    }


def fit(engine, role, examples, holdout, *, loss="log_loss", learning_rate=0.05, steps=20, weight=0.0):
    accept_engine(engine, role)
    current = float(weight)
    taken = []
    reason = "not_run"
    for _ in range(steps):
        result = descend(current, examples, holdout, loss=loss, learning_rate=learning_rate)
        reason = result["reason"]
        if not result["accepted"]:
            break
        taken.append(result)
        current = result["weight"]
    return {
        "engine": engine,
        "role": role,
        "loss": loss,
        "learning_rate": learning_rate,
        "weight": current,
        "updated": bool(taken),
        "reason": reason,
        "steps": len(taken),
        "projection_ready": False,
        "production_weight_changed": False,
    }
