"""Research-only competitive opportunity adapter for native breakout features.

A team target budget must be externally measured/projected before kickoff.
It is not inferred from targets of selected breakout candidates. All modeled
players must be covered by the input manifest. Any unmodeled volume stays in
an explicit residual bucket. The adapter never emits a probability of breakout.
"""
from datetime import datetime
import math
from numbers import Real

BUDGET_FEATURES = ["ox_budget_targets", "ox_budget_delta_targets",
                   "ox_budget_expected_20", "ox_budget_expected_30",
                   "ox_budget_expected_yds"]

TEAM_KEY = ("season", "week", "game_id", "team")


def number(value, *, low=0, high=None):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("numeric evidence required")
    val = float(value)
    if not math.isfinite(val) or val < low or (high is not None and val > high):
        raise ValueError("invalid numeric evidence")
    return val


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp required")
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if ts.utcoffset() is None:
        raise ValueError("timezone required")
    return ts


def evidence(row, field, source, cutoff):
    if not isinstance(row.get(source), str) or not row[source].strip():
        raise ValueError("missing evidence source: " + source)
    if timestamp(row.get(field)) > cutoff:
        raise ValueError("evidence after forecast cutoff")


def optional(value, *, high=None, low=0):
    try:
        return number(value, low=low, high=high)
    except ValueError:
        return None


def allocate_team(rows, manifest):
    """Expected opportunity, not paired trials or an independent probability.

    Baseline modeled shares are capped to the team budget; residual is
    preserved as a competing category. Measured opportunity factors modify
    only target weights, once. Efficiency stays separate. Refuse incomplete
    or duplicate allocation manifests rather than reallocating unknown roles.
    """
    cutoff = timestamp(manifest["forecast_at_utc"])
    if cutoff >= timestamp(manifest["kickoff_utc"]):
        raise ValueError("forecast must be strictly pregame")
    evidence(manifest, "budget_asof_utc", "budget_source", cutoff)
    evidence(manifest, "feature_asof_utc", "feature_source", cutoff)
    budget = number(manifest["team_target_budget"])
    factors = {}
    for p in manifest["players"]:
        pid = p["player_id"]
        if pid in factors:
            raise ValueError("duplicate manifest player")
        evidence(p, "asof_utc", "allocation_source", cutoff)
        if p.get("active_verified") is not True:
            raise ValueError("unverified availability")
        factors[pid] = number(p["allocation_factor"])
    ids = [r["player_id"] for r in rows]
    if not ids or len(ids) != len(set(ids)) or set(ids) != set(factors):
        raise ValueError("manifest must cover exactly the modeled players")
    key = tuple(manifest[k] for k in TEAM_KEY)
    if any(tuple(r[k] for k in TEAM_KEY) != key for r in rows):
        raise ValueError("team identity mismatch")
    raw = [number(r["exp_targets"]) for r in rows]
    total = sum(raw)
    scale = min(1.0, budget / total) if total else 1.0
    baseline = [x * scale for x in raw]
    residual = max(0.0, budget - sum(baseline))
    weighted = [x * factors[r["player_id"]] for x, r in zip(baseline, rows)]
    denom = sum(weighted) + residual
    if not math.isfinite(denom):
        raise ValueError("invalid weighted budget")
    if budget and not denom:
        raise ValueError("no measured target allocation")
    allocated = [budget * (x / denom) if denom else 0.0 for x in weighted]
    remaining = max(0.0, budget - sum(allocated))
    out = []
    for r, expected, before in zip(rows, allocated, baseline):
        p20 = optional(r.get("ox_p20_per_target"), high=1)
        p30 = optional(r.get("ox_p30_per_target"), high=1)
        if p20 is not None and p30 is not None and p30 > p20:
            raise ValueError("non-nested explosive rates")
        ypt = optional(r.get("ox_zone_ypt"), low=-math.inf)
        # The native zone feature is per target. Do not apply pressure or
        # matchup efficiency a second time to the allocated target count.
        out.append({
            "ox_budget_targets": expected,
            "ox_budget_delta_targets": expected - before,
            "ox_budget_baseline_targets": before,
            "ox_budget_team_targets": budget,
            "ox_budget_unallocated_targets": remaining,
            "ox_budget_expected_20": expected * p20 if p20 is not None else None,
            "ox_budget_expected_30": expected * p30 if p30 is not None else None,
            "ox_budget_expected_yds": expected * ypt if ypt is not None else None,
            "ox_budget_forecast_at": manifest["forecast_at_utc"],
            "ox_budget_source": manifest["budget_source"],
            "ox_budget_allocation_source": next(p["allocation_source"] for p in manifest["players"] if p["player_id"] == r["player_id"]),
        })
    return out


def add_budget_features(frame, manifests):
    """Pandas bridge: exact IDs, no silent incomplete-team fallback."""
    result = frame.copy()
    groups = {}
    for index, row in enumerate(frame.to_dict("records")):
        groups.setdefault(tuple(row[k] for k in TEAM_KEY), []).append((index, row))
    inputs = {}
    for manifest in manifests:
        key = tuple(manifest[k] for k in TEAM_KEY)
        if key in inputs:
            raise ValueError("duplicate team budget")
        inputs[key] = manifest
    if set(groups) != set(inputs):
        raise ValueError("manifest must cover exactly the modeled teams")
    vals = [None] * len(frame)
    for key, group in groups.items():
        for (index, _), row in zip(group, allocate_team([r for _, r in group], inputs[key])):
            vals[index] = row
    for col in vals[0] if vals else ():
        result[col] = [r[col] for r in vals]
    return result
