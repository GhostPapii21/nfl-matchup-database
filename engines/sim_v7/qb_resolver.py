"""Point-in-time quarterback identity, eligibility, and starter resolution.

The resolver intentionally fails closed when a listed starter is unavailable and
the available evidence does not identify a replacement. An ``active`` roster
entry, an old depth chart, or the last game starter is not itself a start
announcement.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Iterable


class QBResolutionError(ValueError):
    """Starter cannot be selected from valid, point-in-time evidence."""

    def __init__(self, code: str, message: str, receipt: dict[str, Any] | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.receipt = receipt or {}


# Lower number means stronger evidence. Inactives are handled as hard
# eligibility overrides before starter claims are ranked.
SOURCE_RANK = {
    "official_game_inactives": 0,
    "official_team_inactives": 0,
    "official_nfl_starter_announcement": 1,
    "official_team_starter_announcement": 1,
    "official_coach_statement": 1,
    "official_transaction": 2,
    "official_roster": 3,
    "official_depth_chart": 4,
    "official_injury_report": 5,
    "credible_beat_report": 6,
    "nflverse_roster": 7,
    "nflverse_depth_chart": 8,
    "espn_depth_chart": 9,
    "secondary_depth_chart": 10,
}
HARD_INACTIVE = {"inactive", "game_inactive", "out", "ir", "suspended", "released"}
ACTIVE_ROSTER = {"active", "act", "active_roster", "elevated", "practice_squad_elevated"}


def _dt(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        result = value
    else:
        result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return result.astimezone(timezone.utc)


def _canon(value: Any) -> str:
    return " ".join(str(value or "").strip().casefold().split())


@dataclass(frozen=True)
class QBEvidence:
    player_id: str
    team_id: str
    position: str
    source_kind: str
    status: str
    source_url: str
    published_at: str | None
    retrieved_at: str
    effective_at: str
    detail: str = ""
    probability: float | None = None
    depth_rank: int | None = None
    condition: str | None = None

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> "QBEvidence":
        return cls(**{k: row[k] for k in cls.__dataclass_fields__ if k in row})


@dataclass(frozen=True)
class QBResolution:
    status: str
    team_id: str
    as_of: str
    starter_player_id: str | None
    starter_name: str | None
    evidence: tuple[dict[str, Any], ...]
    scenarios: tuple[dict[str, Any], ...]
    fingerprint: str
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evidence_is_valid(e: QBEvidence, *, team_id: str, as_of: str,
                      max_chart_age_days: int = 7) -> tuple[bool, str]:
    if e.source_kind not in SOURCE_RANK:
        return False, "unknown_source_kind"
    if not e.source_url.startswith("https://"):
        return False, "missing_https_source_url"
    if _canon(e.team_id) != _canon(team_id):
        return False, "wrong_team"
    if _canon(e.position) not in {"qb", "quarterback"}:
        return False, "not_a_quarterback"
    try:
        asof = _dt(as_of)
        published = _dt(e.published_at) if e.published_at else None
        retrieved = _dt(e.retrieved_at)
        effective = _dt(e.effective_at)
    except (ValueError, TypeError):
        return False, "invalid_or_timezone_free_timestamp"
    if (published is not None and published > asof) or retrieved > asof or effective > asof:
        return False, "evidence_after_cutoff"
    if e.source_kind in {"official_depth_chart", "nflverse_depth_chart", "espn_depth_chart",
                         "secondary_depth_chart"}:
        if published is not None and (asof - published).total_seconds() > max_chart_age_days * 86400:
            return False, "stale_depth_chart"
    freshness_days = {
        "official_roster": 30,
        "nflverse_roster": 10,
        "official_transaction": 7,
        "official_nfl_starter_announcement": 14,
        "official_team_starter_announcement": 14,
        "official_coach_statement": 14,
        "credible_beat_report": 7,
    }.get(e.source_kind)
    if freshness_days is not None and published is not None and (asof - published).total_seconds() > freshness_days * 86400:
        return False, "stale_evidence"
    if e.probability is not None and not 0 <= float(e.probability) <= 1:
        return False, "invalid_probability"
    return True, ""


def resolve_starting_qb(*, team_id: str, candidates: Iterable[dict[str, Any]],
                        evidence: Iterable[QBEvidence | dict[str, Any]], as_of: str,
                        listed_player_id: str | None = None, listed_name: str | None = None,
                        excluded_player_ids: Iterable[str] = (),
                        max_chart_age_days: int = 7) -> QBResolution:
    """Resolve one expected starter, return sourced scenarios, or refuse.

    Candidate records must carry a stable ``player_id``, current ``team_id``,
    position and roster status. Current roster identity and starter evidence are
    separate: roster membership alone never selects the starter.
    """
    candidate_rows = [dict(c) for c in candidates]
    by_id: dict[str, dict[str, Any]] = {}
    for c in candidate_rows:
        pid = str(c.get("player_id") or c.get("gsis_id") or "")
        if not pid or _canon(c.get("team_id")) != _canon(team_id):
            continue
        if _canon(c.get("position")) not in {"qb", "quarterback"}:
            continue
        c["player_id"] = pid
        by_id[pid] = c

    ev_rows = [e if isinstance(e, QBEvidence) else QBEvidence.from_dict(e) for e in evidence]
    valid: list[QBEvidence] = []
    rejected: list[str] = []
    for e in ev_rows:
        ok, reason = evidence_is_valid(e, team_id=team_id, as_of=as_of,
                                       max_chart_age_days=max_chart_age_days)
        (valid if ok else rejected).append(e) if ok else rejected.append(f"{e.player_id}:{reason}")
    # Only roster/transaction evidence current to the target team establishes
    # availability. A traded player on an old team's depth chart is ignored.
    roster_ids = {
        e.player_id for e in valid
        if e.source_kind in {"official_roster", "official_transaction", "nflverse_roster"}
        and _canon(e.status) in ACTIVE_ROSTER
    }
    eligible = {pid for pid in by_id if pid in roster_ids}
    # Engine-level exclusions are carried separately from source claims. They
    # prevent a QB already removed by the frozen game packet from being chosen
    # as a replacement, without misrepresenting that packet as an official
    # inactive report.
    engine_excluded = {str(pid) for pid in excluded_player_ids}
    eligible -= engine_excluded
    hard_inactive = {
        e.player_id for e in valid
        if _canon(e.status) in HARD_INACTIVE
        and e.source_kind in {"official_game_inactives", "official_team_inactives",
                              "official_transaction", "official_injury_report"}
    }
    eligible -= hard_inactive

    def refusal(code: str, reason: str) -> QBResolution:
        body = {"team_id": team_id, "as_of": as_of, "listed_player_id": listed_player_id,
                "listed_name": listed_name, "eligible_ids": sorted(eligible),
                "hard_inactive_ids": sorted(hard_inactive),
                "engine_excluded_ids": sorted(engine_excluded), "rejected_evidence": rejected,
                "reason": reason}
        fp = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        raise QBResolutionError(code, reason, body | {"fingerprint": fp})

    if not eligible:
        return refusal("QB_NO_ELIGIBLE_CANDIDATE", "no QB has current, team-matched eligible-roster evidence")

    # A current official inactive list is a hard veto, even when an earlier
    # team announcement/depth chart named the same player.
    claims = [e for e in valid if e.player_id in eligible and _canon(e.status) in
              {"confirmed_starter", "expected_starter", "starter", "depth_one"}]
    ranked: dict[str, list[QBEvidence]] = {}
    for e in claims:
        if e.source_kind in {"official_roster", "official_transaction", "nflverse_roster"}:
            continue
        if e.status.casefold() == "depth_one" and e.depth_rank != 1:
            continue
        ranked.setdefault(e.player_id, []).append(e)

    # A single current, highest-authority non-depth starter claim is sufficient.
    non_depth = {pid: [e for e in items if _canon(e.status) != "depth_one"] for pid, items in ranked.items()}
    non_depth = {pid: items for pid, items in non_depth.items() if items}
    if non_depth:
        best_rank = min(SOURCE_RANK[e.source_kind] for items in non_depth.values() for e in items)
        winners = {pid: [e for e in items if min(SOURCE_RANK[x.source_kind] for x in items) == best_rank]
                   for pid, items in non_depth.items()}
        winners = {pid: items for pid, items in winners.items() if items and
                   min(SOURCE_RANK[e.source_kind] for e in items) == best_rank}
        if len(winners) == 1:
            pid, items = next(iter(winners.items()))
            roster_evidence = [e for e in valid if e.player_id == pid and
                e.source_kind in {"official_roster", "official_transaction", "nflverse_roster"} and
                _canon(e.status) in ACTIVE_ROSTER]
            evidence_out = tuple(asdict(e) for e in sorted(
                roster_evidence + items, key=lambda x: (SOURCE_RANK[x.source_kind], x.published_at)))
            result = {"team_id": team_id, "as_of": as_of, "starter_player_id": pid,
                      "evidence": evidence_out, "status": "EXPECTED_STARTER"}
            fp = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
            c = by_id[pid]
            return QBResolution("EXPECTED_STARTER", team_id, as_of, pid,
                                str(c.get("player_name") or c.get("name") or ""), evidence_out, (), fp)
        return refusal("QB_CONFLICTING_STARTER_EVIDENCE", "equally ranked sources name multiple eligible starters")

    # Weighted mixtures need explicit probabilities; counterfactual branches
    # can instead be preserved as named, conditional scenarios with no weight.
    # Never derive probabilities from depth order, injury labels, or past snaps.
    scenario_evidence = [e for e in valid if e.player_id in eligible and
                         _canon(e.status) == "scenario"]
    scenario_by_id = {e.player_id: e for e in scenario_evidence}
    if len(scenario_by_id) > 1:
        weighted = all(e.probability is not None for e in scenario_by_id.values())
        unweighted = all(e.probability is None and bool((e.condition or "").strip())
                         for e in scenario_by_id.values())
        probs = [float(e.probability) for e in scenario_by_id.values()] if weighted else []
        if weighted and abs(sum(probs) - 1.0) <= 1e-9 or unweighted:
            status = "SUPPORTED_SCENARIOS" if weighted else "CONDITIONAL_SCENARIOS"
            scenarios = tuple({"player_id": pid, "player_name": str(by_id[pid].get("player_name") or by_id[pid].get("name") or ""),
                               "probability": (float(e.probability) if weighted else None),
                               "condition": e.condition, "evidence": asdict(e)}
                              for pid, e in sorted(scenario_by_id.items()))
            body = {"team_id": team_id, "as_of": as_of, "status": status, "scenarios": scenarios}
            fp = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            roster_evidence = tuple(asdict(e) for e in sorted(
                [e for e in valid if e.player_id in eligible and
                 e.source_kind in {"official_roster", "official_transaction", "nflverse_roster"} and
                 _canon(e.status) in ACTIVE_ROSTER],
                key=lambda x: (x.player_id, SOURCE_RANK[x.source_kind], x.published_at)))
            return QBResolution(status, team_id, as_of, None, None,
                                roster_evidence, scenarios, fp)

    # Depth-one claims are lower authority. A current depth chart can support an
    # expected starter only when it does not conflict with a stronger report.
    depth_one = {pid: [e for e in items if _canon(e.status) == "depth_one" and e.depth_rank == 1]
                 for pid, items in ranked.items()}
    depth_one = {pid: items for pid, items in depth_one.items() if items}
    if len(depth_one) == 1:
        pid, items = next(iter(depth_one.items()))
        highest = min(SOURCE_RANK[e.source_kind] for e in items)
        tied = {p for p, es in depth_one.items() if min(SOURCE_RANK[e.source_kind] for e in es) == highest}
        if len(tied) == 1:
            roster_evidence = [e for e in valid if e.player_id == pid and
                e.source_kind in {"official_roster", "official_transaction", "nflverse_roster"} and
                _canon(e.status) in ACTIVE_ROSTER]
            evidence_out = tuple(asdict(e) for e in sorted(
                roster_evidence + items, key=lambda x: (SOURCE_RANK[x.source_kind], x.published_at)))
            body = {"team_id": team_id, "as_of": as_of, "starter_player_id": pid, "evidence": evidence_out,
                    "status": "EXPECTED_STARTER"}
            fp = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            c = by_id[pid]
            return QBResolution("EXPECTED_STARTER", team_id, as_of, pid,
                                str(c.get("player_name") or c.get("name") or ""), evidence_out, (), fp,
                                ("starter comes from depth-one chart evidence; monitor for a newer announcement",))

    if listed_player_id and listed_player_id in eligible:
        # Eligibility is not starter confirmation. Do not use it as a selection.
        reason = "listed QB is eligible, but no point-in-time starter evidence is available"
    elif listed_name:
        reason = f"listed QB {listed_name!r} is absent/ineligible and no verified replacement starter is identified"
    else:
        reason = "eligible candidates exist, but no source identifies the starter"
    return refusal("QB_STARTER_UNRESOLVED", reason)
