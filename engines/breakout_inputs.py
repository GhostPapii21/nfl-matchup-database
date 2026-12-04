"""Point-in-time descriptive breakout input estimates. No projection adjustment."""
from collections import Counter
from datetime import datetime
import math
import re

ALIGNMENTS = ("inline", "slot", "wide")
PERSONNEL = ("11", "12", "13")
ROUTE_SOURCE = "charted_route_participation"
COVERAGE_SOURCE = "published_team_coverage"
SUPPRESSION_SOURCE = "verified_causal_suppression"


def _utc(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError, TypeError):
        return None
    return result if result.utcoffset() is not None else None


def _num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _gate(row, cutoff):
    if not isinstance(row, dict):
        return "invalid_row"
    event, available = (_utc(row.get(k)) for k in ("event_utc", "available_utc"))
    if not event or not available or available < event:
        return "invalid_provenance_clock"
    if event >= cutoff or available >= cutoff:
        return "not_available_before_cutoff"
    if not isinstance(row.get("source_id"), str) or not row["source_id"].strip() or not _sha(row.get("source_sha256")):
        return "missing_source_provenance"
    return None


def _eligible(rows, cutoff, kind, keys, validate):
    rejected, unique, conflicts = Counter(), {}, set()
    for row in rows:
        reason = _gate(row, cutoff)
        if not reason and row.get("source_kind") != kind:
            reason = "wrong_source_kind"
        if not reason and any(not isinstance(row.get(k), str) or not row[k].strip() for k in keys):
            reason = "missing_identity"
        if not reason:
            reason = validate(row)
        if reason:
            rejected[reason] += 1
            continue
        key = tuple(row[k] for k in keys)
        if key in conflicts:
            rejected["conflicting_row"] += 1
        elif key in unique:
            if unique[key] == row:
                rejected["exact_duplicate"] += 1
            else:
                del unique[key]
                conflicts.add(key)
                rejected["conflicting_row"] += 2
        else:
            unique[key] = row
    return sorted(unique.items()), dict(sorted(rejected.items()))


def _route_check(row):
    if type(row.get("route_observed")) is not bool:
        return "unknown_route_opportunity"
    if row.get("alignment") not in (*ALIGNMENTS, None) or not row["route_observed"] and row.get("alignment") is not None:
        return "invalid_alignment"
    if row.get("targeted") is not None and type(row["targeted"]) is not bool:
        return "invalid_target"
    if not row["route_observed"] and row.get("targeted") is True:
        return "target_without_route"
    if row.get("receiving_yards") is not None and (not _num(row["receiving_yards"]) or
            row.get("targeted") is not True and row["receiving_yards"] != 0):
        return "invalid_receiving_yards"
    return None


def _prior(observed_sum, n, prior_sum, prior_n, strength):
    # No personal estimate is fabricated when that player's numerator is not charted.
    value = ((observed_sum + strength * prior_sum / prior_n) / (n + strength)
             if n and prior_n and strength else observed_sum / n if n else None)
    return {"estimate": value, "observations": n, "empirical_prior_observations": prior_n,
            "empirical_prior_mean": prior_sum / prior_n if prior_n else None,
            "method": "empirical_bayes_fixed_strength" if n and prior_n and strength else
                      "observed_only" if n else "unknown"}


def _situations(sample):
    def group(rows):
        routes = [r for r in rows if r["route_observed"]]
        unknown_alignment = sum(r.get("alignment") is None for r in routes)
        return {"dropbacks": len(rows), "routes": len(routes),
                "routes_per_dropback": len(routes) / len(rows) if rows else None,
                "routes_with_unknown_alignment": unknown_alignment,
                "routes_by_alignment": {a: (sum(r.get("alignment") == a for r in routes)
                                             if rows and not unknown_alignment else None) for a in ALIGNMENTS},
                "routes_per_dropback_by_alignment": {a: (sum(r.get("alignment") == a for r in routes) / len(rows)
                                                           if rows and not unknown_alignment else None) for a in ALIGNMENTS}}
    return {"overall": group(sample),
            "by_personnel": {p: group([r for r in sample if str(r.get("personnel")) == p]) for p in PERSONNEL},
            "unknown_personnel_dropbacks": sum(r.get("personnel") is None for r in sample),
            "other_personnel_dropbacks": sum(r.get("personnel") is not None and str(r["personnel"]) not in PERSONNEL
                                            for r in sample)}


def _rates(routes):
    t = [r for r in routes if type(r.get("targeted")) is bool]
    # Only a labeled non-target implies zero received yards. A targeted dropback
    # needs an explicit yardage label (including documented zero/incompletion).
    y = [r for r in t if not r["targeted"] or _num(r.get("receiving_yards"))]
    return sum(r["targeted"] for r in t), len(t), sum((r.get("receiving_yards") or 0) for r in y), len(y)


def estimate_role_prior(rows, *, player_id, as_of_utc, prior_strength=25.0, role=None):
    """Estimate route exposure and TPRR/YPRR from authenticated historical observations.

    Rows are complete eligible player × team dropback observations, including
    false route participation, not receiver targets or snaps alone. SHA is the
    upstream receipt identifier, and authorization/integrity must be established
    by the caller. A single snapshot must not mix overlapping source rows.
    """
    cutoff = _utc(as_of_utc)
    if (not cutoff or not isinstance(player_id, str) or not player_id
            or not _num(prior_strength) or prior_strength < 0):
        raise ValueError("valid cutoff, player_id and nonnegative prior_strength required")
    good, rejected = _eligible(rows, cutoff, ROUTE_SOURCE, ("game_id", "play_id", "player_id"), _route_check)
    data = [r for _, r in good]
    sample = [r for r in data if r["player_id"] == player_id]
    roles = {r["role"] for r in sample if isinstance(r.get("role"), str) and r["role"]}
    role = role if isinstance(role, str) and role else (next(iter(roles)) if len(roles) == 1 else None)
    # Snapshot all non-subject rates from validated same-role peer exposures only.
    peers = [r for r in data if role and r["player_id"] != player_id and r.get("role") == role and r["route_observed"]]
    routes = [r for r in sample if r["route_observed"]]
    t, nt, y, ny = _rates(routes)
    pt, pnt, py, pny = _rates(peers)
    # Missing labels leave the corresponding personal rate unknown rather than
    # pretending the labeled subset comprised the full observed route sample.
    a = _prior(t, nt if nt == len(routes) else 0, pt, pnt, prior_strength)
    b = _prior(y, ny if ny == len(routes) else 0, py, pny, prior_strength)
    return {"player_id": player_id, "role": role, "as_of_utc": as_of_utc,
            "status": "observed_route_sample" if sample else "missing_charted_route_sample",
            "route_opportunity": _situations(sample),
            "target_per_route_run": a, "yards_per_route_run": b,
            "labeled_target_routes": nt, "labeled_yardage_routes": ny,
            "prior_strength": prior_strength,
            "peer_players": len({r["player_id"] for r in peers}),
            "input_sources": sorted({(r["source_id"], r["source_sha256"]) for r in sample + peers}),
            "rejected": rejected, "projection_ready": False}


def _coverage_check(row):
    if row.get("scope") != "team_aggregate":
        return "not_team_aggregate"
    keys = ("man_rate", "zone_rate", "one_high_rate", "two_high_rate")
    for k in keys:
        v = row.get(k)
        if v is not None and (not _num(v) or not 0 <= v <= 1):
            return "invalid_coverage_rate"
    if not any(row.get(k) is not None for k in keys):
        return "missing_coverage_rates"
    return None


def _suppression_check(row):
    bounds = row.get("effect_ci")
    if (row.get("method") not in ("randomized", "preregistered_quasi_experiment")
            or row.get("independent_validation_passed") is not True
            or not _sha(row.get("validation_receipt_sha256"))
            or not isinstance(bounds, (list, tuple)) or len(bounds) != 2
            or not all(_num(x) for x in bounds)
            or not _num(row.get("estimated_effect")) or not bounds[0] <= row["estimated_effect"] <= bounds[1] < 0
            or type(row.get("sample_size")) is not int or row["sample_size"] < 1):
        return "causal_suppression_unverified"
    return None


def assess_matchup_context(rows, *, team, as_of_utc, player_id=None, market=None):
    """Expose cited team trends and eligible causal receipt metadata, never a boost.

    An evidence claim is still not authentication; caller verifies the receipt
    hash and causal study methodology. No assignment or multiplier is derived.
    """
    cutoff = _utc(as_of_utc)
    if not cutoff or not isinstance(team, str) or not team:
        raise ValueError("valid team and cutoff required")
    rows = [r for r in rows if isinstance(r, dict) and r.get("team") == team]
    cover, cr = _eligible([r for r in rows if r.get("source_kind") != SUPPRESSION_SOURCE],
                          cutoff, COVERAGE_SOURCE, ("team", "source_id", "event_utc"), _coverage_check)
    causal, sr = _eligible([r for r in rows if player_id is not None and market is not None and
                            r.get("source_kind") == SUPPRESSION_SOURCE and r.get("player_id") == player_id
                            and r.get("market") == market], cutoff, SUPPRESSION_SOURCE,
                           ("team", "player_id", "market", "source_id", "event_utc"), _suppression_check)
    return {"team": team,
            "coverage_status": "published_team_aggregate" if cover else "unknown",
            "coverage_observations": [r for _, r in cover],
            "player_assignment_status": "unknown",
            "causal_suppression_status": "candidate_receipt_requires_independent_audit" if causal else "unknown",
            "causal_suppression_receipts": [r for _, r in causal],
            "applied_multiplier": None, "projection_ready": False,
            "rejected": {"coverage": cr, "suppression": sr}}
