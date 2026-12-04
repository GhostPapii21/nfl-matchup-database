"""Additive research flags; no mutation of model probabilities or production readiness."""
from __future__ import annotations

from math import isfinite

RULE_VERSION = "breakout-radar/1"
THRESHOLDS = ("60+", "80+", "100+")
PRICE = {"active", "verified_no_line", "unknown"}
PRIMARY = {"WR1", "TE1"}
SECONDARY = {"WR2", "WR3", "WR4", "WR5", "TE2", "TE3", "RB", "FB", "SLOT_SECONDARY"}


def number(x, minimum=None, maximum=None):
    if type(x) not in (float, int) or not isfinite(x):
        return None
    if (minimum is not None and x < minimum) or (maximum is not None and x > maximum):
        return None
    return float(x)


def _routes(history, window):
    n = number(history.get(f"routes_{window}"), 0)
    d = number(history.get(f"route_dropbacks_{window}"), 20)
    return (n, n / d) if n is not None and d is not None and n <= d else (None, None)


def evaluate_player(*, prior_targets, price_status, history, defense=None, legacy=None,
                    availability="available"):
    """Evaluate only facts supplied by the caller from eligible pregame evidence.

    Depth takes precedence for low-volume players who also have a DK line.
    Unknown market coverage is never evidence that no line exists.
    Legacy probabilities (including None) remain the only probability outputs.
    """
    if price_status not in PRICE:
        raise ValueError("invalid price evidence status")
    if availability not in {"available", "unknown", "unavailable"}:
        raise ValueError("invalid availability")
    p = number(prior_targets, 0)
    depth = (p is not None and p < 3.5) or price_status == "verified_no_line"
    cohort = "depth" if depth else "primary" if price_status == "active" else "unclassified"
    if legacy and set(legacy) - set(THRESHOLDS):
        raise ValueError("unsupported legacy threshold key")
    for x in (legacy or {}).values():
        if x is not None and number(x, 0, 1) is None:
            raise ValueError("invalid Legacy MC probability")
    legacy_passthrough = {key: (legacy or {}).get(key) for key in THRESHOLDS}
    recent_n, recent = _routes(history, "recent")
    _, earlier = _routes(history, "previous")
    active_routes = recent is not None and recent >= .25 and recent_n >= 10
    personnel_active = history.get("personnel_recent_active") is True
    route_velocity = (recent is not None and earlier is not None and recent_n >= 12 and
                      recent - earlier >= .12 and recent >= 1.25 * earlier)
    n_prior = number(history.get("n_prior_games"), 1)
    tgt = number(history.get("recent_targets"), 8)
    yds = number(history.get("recent_receiving_yards"))
    ypt = yds / tgt if yds is not None and tgt is not None else None
    efficiency = n_prior is not None and ypt is not None and ypt >= 8.
    role = str(history.get("role") or "").upper()
    secondary = role not in PRIMARY and (role in SECONDARY or history.get("is_secondary") is True)
    # Never trust a free-floating textual trigger. Require the numeric
    # relative/share and ranked evidence for the very role being transferred.
    role_evidence = (defense or {}).get("roles") or {}
    raw_scope = history.get("reallocation_from_roles")
    scope = PRIMARY if raw_scope is None else set(raw_scope) & PRIMARY
    matched_roles = sorted(
        pos for pos in scope if (e := role_evidence.get(pos) or {}).get("top_quartile") is True
        and number(e.get("league_minus_defense_share"), 0, 1) not in (None, 0.)
    )
    gate = bool(depth and availability == "available" and secondary and
                (active_routes or personnel_active) and matched_roles)
    reasons = []
    if depth and availability == "available":
        if route_velocity:
            reasons.append("route_velocity")
        if efficiency:
            reasons.append("efficiency_over_volume")
        if gate:
            reasons.append("opponent_primary_suppression")
    return {"cohort": cohort, "price_status": price_status, "availability": availability, "prior_targets": p,
            "depth_evidence": [k for k, yes in (("below_3_5_targets", p is not None and p < 3.5),
                                               ("verified_no_line", price_status == "verified_no_line")) if yes],
            "flag": bool(reasons), "reasons": reasons, "conditional_reallocation_eligible": gate,
            "reallocation_source_roles": matched_roles if gate else [],
            "routes_recent_per_dropback": recent, "routes_previous_per_dropback": earlier,
            "personnel_participation": True if personnel_active else None,
            "yards_per_target_min_8_targets": ypt, "legacy_mc": legacy_passthrough,
            "rule_version": RULE_VERSION, "production_probabilities_changed": False}


def preview_reallocation(draws, *, player_ids, donor_id, donor_role, receivers,
                         fraction, seed):
    """An isolated same-trial *research sensitivity*. None of this feeds Legacy.

    The caller supplies verified roles bound to the same roster and a chosen
    stress fraction. This estimates no coefficient and never invents a baseline.
    """
    import numpy as np

    a = np.asarray(draws)
    ids = list(player_ids)
    f = number(fraction, 0., 1.)
    if (a.ndim != 2 or a.shape[1] != len(ids) or len(set(ids)) != len(ids) or donor_id not in ids
            or a.dtype.kind not in "iu" or (a < 0).any() or (a > 65535).any()
            or f is None or donor_role not in PRIMARY):
        raise ValueError("invalid native budget or sensitivity inputs")
    selected = [ids.index(pid) for pid, row in sorted(receivers.items())
                if pid in ids and pid != donor_id and row.get("conditional_reallocation_eligible") is True
                and donor_role in (row.get("reallocation_source_roles") or [])
                and a[:, ids.index(pid)].sum() > 0]
    result = a.astype(np.int64, copy=True)
    if selected and f:
        rng = np.random.default_rng(seed)
        donor = ids.index(donor_id)
        moved = rng.binomial(result[:, donor], f)
        weights = result[:, selected].sum(0).astype(float)
        result[:, donor] -= moved
        result[:, selected] += rng.multinomial(moved, weights / weights.sum())
    if not np.array_equal(a.sum(1), result.sum(1)):
        raise ValueError("same-trial receiver budget not conserved")
    return result
