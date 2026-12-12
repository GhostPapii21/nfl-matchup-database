"""Evidence-backed point-in-time roster, injury, starter, and workload ledger.

This module validates and fingerprints personnel snapshots. It does not collect
facts or infer playing time from practice status. Missing or conflicting facts
remain explicit, and future evidence is rejected for historical cutoffs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from typing import Any, Iterable, Mapping


class PersonnelError(ValueError):
    """Personnel record failed identity, provenance, or time validation."""


class RosterStatus(str, Enum):
    ACTIVE = "active"
    PRACTICE_SQUAD = "practice_squad"
    IR = "ir"
    PUP = "pup"
    SUSPENDED = "suspended"
    RELEASED = "released"
    RESERVE = "other_reserve"
    UNKNOWN = "unknown"


class PracticeParticipation(str, Enum):
    FULL = "full"
    LIMITED = "limited"
    DNP = "did_not_practice"
    UNKNOWN = "unknown"


class GameDesignation(str, Enum):
    ACTIVE = "active"
    OUT = "out"
    DOUBTFUL = "doubtful"
    QUESTIONABLE = "questionable"
    PROBABLE = "probable"
    UNKNOWN = "unknown"


class WorkloadClass(str, Enum):
    FULL_EXPECTED = "full_expected"
    LIMITED_EXPECTED = "limited_expected"
    UNKNOWN = "unknown"


class Availability(str, Enum):
    ACTIVE_FULL_EXPECTED = "active_full_expected_workload"
    ACTIVE_LIMITED_EXPECTED = "active_limited_expected_workload"
    ACTIVE_UNKNOWN_WORKLOAD = "active_unknown_workload"
    EXPECTED_RETURN_UNCONFIRMED = "expected_return_not_confirmed_active"
    GAME_TIME_DECISION = "game_time_decision"
    INACTIVE = "inactive"
    IR = "ir"
    PUP = "pup"
    SUSPENDED = "suspended"
    OTHER_RESERVE = "other_reserve"
    PRACTICE_SQUAD = "practice_squad"
    UNKNOWN = "unknown"


CONFIDENCE = {"high", "medium", "low", "unknown"}
EVIDENCE_FIELDS = {
    "display_name", "team_id", "position", "roster_status", "depth_chart_position",
    "depth_chart_rank", "expected_starter", "official_starter_confirmed", "injury_type",
    "practice_participation", "game_designation", "game_day_inactive", "activation_transaction",
    "returning_from_injury", "workload_class", "snap_restriction", "coaching_statement",
    "availability",
}


def _timestamp(value: str | datetime, field_name: str) -> datetime:
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise PersonnelError(f"{field_name}: invalid timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise PersonnelError(f"{field_name}: timezone-aware timestamp required")
    return parsed.astimezone(timezone.utc)


def _iso(value: str | datetime) -> str:
    return _timestamp(value, "timestamp").isoformat().replace("+00:00", "Z")


def _enum_value(enum_type: type[Enum], value: Any, field_name: str):
    try:
        return enum_type(value)
    except (ValueError, TypeError) as exc:
        raise PersonnelError(f"{field_name}: unsupported value {value!r}") from exc


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    field: str
    value: Any
    source_url: str
    source_kind: str
    published_at: str
    retrieved_at: str
    effective_at: str
    confidence: str = "unknown"
    source_updated_at: str | None = None
    source_sha256: str | None = None
    detail: str = ""

    def normalized(self) -> dict[str, Any]:
        if not isinstance(self.evidence_id, str) or not self.evidence_id.strip():
            raise PersonnelError("evidence_id is required")
        if self.field not in EVIDENCE_FIELDS:
            raise PersonnelError(f"unsupported evidence field {self.field!r}")
        if not isinstance(self.source_url, str) or not self.source_url.startswith("https://"):
            raise PersonnelError(f"{self.evidence_id}: HTTPS source_url required")
        if not isinstance(self.source_kind, str) or not self.source_kind.strip():
            raise PersonnelError(f"{self.evidence_id}: source_kind is required")
        if self.confidence not in CONFIDENCE:
            raise PersonnelError(f"{self.evidence_id}: unsupported confidence {self.confidence!r}")
        result = asdict(self)
        if result["source_sha256"] is not None:
            checksum = str(result["source_sha256"]).lower()
            if len(checksum) != 64 or any(ch not in "0123456789abcdef" for ch in checksum):
                raise PersonnelError(f"{self.evidence_id}: source_sha256 must be 64 hexadecimal characters")
            result["source_sha256"] = checksum
        for key in ("published_at", "retrieved_at", "effective_at"):
            result[key] = _iso(result[key])
        if result["source_updated_at"] is not None:
            result["source_updated_at"] = _iso(result["source_updated_at"])
        result["value"] = _json_value(self.value)
        return result


@dataclass(frozen=True)
class Conflict:
    conflict_id: str
    field: str
    evidence_ids: tuple[str, ...]
    resolution: str = "unresolved"
    resolved_value: Any = None
    detail: str = ""

    def normalized(self) -> dict[str, Any]:
        if not self.conflict_id.strip() or self.field not in EVIDENCE_FIELDS:
            raise PersonnelError("conflict requires id and supported field")
        if len(set(self.evidence_ids)) < 2:
            raise PersonnelError(f"{self.conflict_id}: conflict must cite at least two distinct evidence rows")
        if self.resolution not in {"unresolved", "source_hierarchy", "manual_review"}:
            raise PersonnelError(f"{self.conflict_id}: unsupported resolution")
        return {
            "conflict_id": self.conflict_id,
            "field": self.field,
            "evidence_ids": sorted(self.evidence_ids),
            "resolution": self.resolution,
            "resolved_value": _json_value(self.resolved_value),
            "detail": self.detail,
        }


@dataclass(frozen=True)
class PersonnelPlayer:
    player_id: str
    team_id: str
    position: str
    display_name: str = ""
    roster_status: RosterStatus = RosterStatus.UNKNOWN
    depth_chart_position: str | None = None
    depth_chart_rank: int | None = None
    expected_starter: bool | None = None
    official_starter_confirmed: bool | None = None
    injury_type: str | None = None
    practice_participation: PracticeParticipation = PracticeParticipation.UNKNOWN
    game_designation: GameDesignation = GameDesignation.UNKNOWN
    game_day_inactive: bool | None = None
    activation_transaction: str | None = None
    returning_from_injury: bool | None = None
    workload_class: WorkloadClass = WorkloadClass.UNKNOWN
    snap_restriction: str | None = None
    coaching_statement: str | None = None
    availability: Availability = Availability.UNKNOWN
    evidence: tuple[Evidence, ...] = field(default_factory=tuple)
    conflicts: tuple[Conflict, ...] = field(default_factory=tuple)

    def normalized(self, as_of: datetime) -> dict[str, Any]:
        if any(not isinstance(value, str) or not value.strip()
               for value in (self.player_id, self.team_id, self.position)):
            raise PersonnelError("stable player_id, team_id, and position are required")
        enums = {
            "roster_status": _enum_value(RosterStatus, self.roster_status, "roster_status").value,
            "practice_participation": _enum_value(PracticeParticipation, self.practice_participation,
                                                   "practice_participation").value,
            "game_designation": _enum_value(GameDesignation, self.game_designation, "game_designation").value,
            "workload_class": _enum_value(WorkloadClass, self.workload_class, "workload_class").value,
            "availability": _enum_value(Availability, self.availability, "availability").value,
        }
        if self.depth_chart_rank is not None and self.depth_chart_rank < 1:
            raise PersonnelError(f"{self.player_id}: depth_chart_rank must be positive")
        evidence_rows = [e.normalized() for e in self.evidence]
        evidence_ids = [e["evidence_id"] for e in evidence_rows]
        if len(set(evidence_ids)) != len(evidence_ids):
            raise PersonnelError(f"{self.player_id}: duplicate evidence_id")
        by_id = {e["evidence_id"]: e for e in evidence_rows}
        for row in evidence_rows:
            for tfield in ("published_at", "retrieved_at", "effective_at"):
                if _timestamp(row[tfield], tfield) > as_of:
                    raise PersonnelError(f"{self.player_id}: future {tfield} in {row['evidence_id']}")
            if row["source_updated_at"] and _timestamp(row["source_updated_at"], "source_updated_at") > as_of:
                raise PersonnelError(f"{self.player_id}: future source_updated_at in {row['evidence_id']}")
        conflicts = [c.normalized() for c in self.conflicts]
        conflict_ids = [c["conflict_id"] for c in conflicts]
        if len(set(conflict_ids)) != len(conflict_ids):
            raise PersonnelError(f"{self.player_id}: duplicate conflict_id")
        for conflict in conflicts:
            if any(eid not in by_id for eid in conflict["evidence_ids"]):
                raise PersonnelError(f"{conflict['conflict_id']}: references missing evidence")
            if any(by_id[eid]["field"] != conflict["field"] for eid in conflict["evidence_ids"]):
                raise PersonnelError(f"{conflict['conflict_id']}: cited evidence fields do not match")
            cited_values = {_digest(_json_value(by_id[eid]["value"])) for eid in conflict["evidence_ids"]}
            if len(cited_values) < 2:
                raise PersonnelError(f"{conflict['conflict_id']}: cited evidence does not actually conflict")

        # A resolved record must cite a claim for every non-unknown status
        # field. Full practice is deliberately not considered workload evidence.
        values = asdict(self)
        values.update(enums)
        values["player_id"] = self.player_id.strip()
        values["team_id"] = self.team_id.strip()
        values["position"] = self.position.strip().upper()
        values["display_name"] = self.display_name.strip()
        values["evidence"] = sorted(evidence_rows, key=lambda e: (e["field"], e["evidence_id"]))
        values["conflicts"] = sorted(conflicts, key=lambda c: c["conflict_id"])
        for key in ("expected_starter", "official_starter_confirmed", "game_day_inactive", "returning_from_injury"):
            values[key] = getattr(self, key)
        for key in ("depth_chart_position", "injury_type", "activation_transaction", "snap_restriction", "coaching_statement"):
            values[key] = getattr(self, key)
        # Verify conflict-bearing fields cannot silently be treated as clean.
        unresolved_fields = {c["field"] for c in conflicts if c["resolution"] == "unresolved"}
        unresolved_defaults = {
            "display_name": "", "roster_status": RosterStatus.UNKNOWN.value,
            "depth_chart_position": None, "depth_chart_rank": None,
            "expected_starter": None, "official_starter_confirmed": None, "injury_type": None,
            "practice_participation": PracticeParticipation.UNKNOWN.value,
            "game_designation": GameDesignation.UNKNOWN.value, "game_day_inactive": None,
            "activation_transaction": None, "returning_from_injury": None,
            "workload_class": WorkloadClass.UNKNOWN.value, "snap_restriction": None,
            "coaching_statement": None, "availability": Availability.UNKNOWN.value,
        }
        for key in unresolved_fields:
            if key in {"player_id", "team_id", "position"}:
                raise PersonnelError(f"{self.player_id}: unresolved identity conflict in {key}")
            if key in unresolved_defaults:
                values[key] = unresolved_defaults[key]
        if unresolved_fields & {"roster_status", "game_designation", "game_day_inactive",
                                "workload_class", "expected_starter", "official_starter_confirmed"}:
            values["availability"] = Availability.UNKNOWN.value
        _validate_fact_provenance(values, evidence_rows, conflicts)
        _validate_status_consistency(values, by_id)
        return values


def _validate_fact_provenance(row: Mapping[str, Any], evidence_rows: list[dict[str, Any]],
                              conflicts: list[dict[str, Any]]) -> None:
    """Require evidence for every populated fact and an explicit conflict ledger."""
    always_required = {"team_id", "position"}
    optional_unknown = {"roster_status": RosterStatus.UNKNOWN.value,
                        "practice_participation": PracticeParticipation.UNKNOWN.value,
                        "game_designation": GameDesignation.UNKNOWN.value,
                        "workload_class": WorkloadClass.UNKNOWN.value,
                        "availability": Availability.UNKNOWN.value}
    claims: dict[str, set[str]] = {}
    for evidence in evidence_rows:
        claims.setdefault(evidence["field"], set()).add(_digest(_json_value(evidence["value"])))
    required_values = {key: row.get(key) for key in EVIDENCE_FIELDS}
    required_values["team_id"] = row["team_id"]
    required_values["position"] = row["position"]
    for key, value in required_values.items():
        if key in optional_unknown and value == optional_unknown[key]:
            continue
        if value is None and key not in always_required:
            continue
        if key == "display_name" and not value:
            continue
        encoded = _digest(_json_value(value))
        if encoded not in claims.get(key, set()):
            raise PersonnelError(f"{row['player_id']}: populated {key} lacks matching evidence")

    conflict_fields = {c["field"] for c in conflicts}
    for conflict in conflicts:
        if conflict["resolution"] == "unresolved":
            if conflict["resolved_value"] is not None:
                raise PersonnelError(f"{conflict['conflict_id']}: unresolved conflict cannot name resolved_value")
        elif _digest(_json_value(row.get(conflict["field"]))) != _digest(_json_value(conflict["resolved_value"])):
            raise PersonnelError(f"{conflict['conflict_id']}: resolved_value does not match normalized snapshot fact")
    for key, values in claims.items():
        if len(values) > 1 and key not in conflict_fields:
            raise PersonnelError(f"{row['player_id']}: contradictory {key} evidence lacks conflict record")


def _validate_status_consistency(row: Mapping[str, Any], evidence_by_id: Mapping[str, dict[str, Any]]) -> None:
    pid = row["player_id"]
    roster = row["roster_status"]
    availability = row["availability"]
    designation = row["game_designation"]
    workload = row["workload_class"]
    if row["game_day_inactive"] and availability != Availability.INACTIVE.value:
        raise PersonnelError(f"{pid}: official game-day inactive must map to inactive availability")
    if row["game_day_inactive"] and designation == GameDesignation.ACTIVE.value:
        raise PersonnelError(f"{pid}: official inactive conflicts with active game designation")
    reserve_map = {
        RosterStatus.IR.value: Availability.IR.value,
        RosterStatus.PUP.value: Availability.PUP.value,
        RosterStatus.SUSPENDED.value: Availability.SUSPENDED.value,
        RosterStatus.RESERVE.value: Availability.OTHER_RESERVE.value,
        RosterStatus.PRACTICE_SQUAD.value: Availability.PRACTICE_SQUAD.value,
    }
    if roster in reserve_map and availability != reserve_map[roster]:
        raise PersonnelError(f"{pid}: roster status conflicts with availability")
    if availability in {
        Availability.ACTIVE_FULL_EXPECTED.value, Availability.ACTIVE_LIMITED_EXPECTED.value,
        Availability.ACTIVE_UNKNOWN_WORKLOAD.value,
    } and roster != RosterStatus.ACTIVE.value:
        raise PersonnelError(f"{pid}: active availability requires active roster status")
    if designation == GameDesignation.OUT.value and availability in {
        Availability.ACTIVE_FULL_EXPECTED.value, Availability.ACTIVE_LIMITED_EXPECTED.value,
        Availability.ACTIVE_UNKNOWN_WORKLOAD.value,
    }:
        raise PersonnelError(f"{pid}: OUT designation conflicts with active availability")
    if workload == WorkloadClass.FULL_EXPECTED.value:
        if row["practice_participation"] == PracticeParticipation.FULL.value:
            # Explicit independent workload evidence is required. Full practice
            # participation alone can never produce full expected workload.
            supporting = [e for e in evidence_by_id.values() if e["field"] == "workload_class"
                          and e["value"] == WorkloadClass.FULL_EXPECTED.value]
            if not supporting:
                raise PersonnelError(f"{pid}: full practice does not establish full expected workload")
    if availability == Availability.ACTIVE_FULL_EXPECTED.value and workload != WorkloadClass.FULL_EXPECTED.value:
        raise PersonnelError(f"{pid}: active full-workload availability needs explicit full workload classification")
    if availability == Availability.ACTIVE_LIMITED_EXPECTED.value and workload != WorkloadClass.LIMITED_EXPECTED.value:
        raise PersonnelError(f"{pid}: active limited-workload availability needs limited workload classification")
    if availability == Availability.GAME_TIME_DECISION.value and designation not in {
        GameDesignation.QUESTIONABLE.value, GameDesignation.UNKNOWN.value,
    }:
        raise PersonnelError(f"{pid}: game-time decision requires questionable or unknown designation")
    if availability == Availability.EXPECTED_RETURN_UNCONFIRMED.value and row["game_day_inactive"]:
        raise PersonnelError(f"{pid}: confirmed inactive cannot be an unconfirmed expected return")
    if row["official_starter_confirmed"] and row["expected_starter"] is not True:
        raise PersonnelError(f"{pid}: confirmed starter must also be marked expected starter")


def _json_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return _iso(value)
    if isinstance(value, Mapping):
        return {str(k): _json_value(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_json_value(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
            raise PersonnelError("non-finite evidence value")
        return value
    raise PersonnelError(f"evidence value is not JSON-compatible: {type(value).__name__}")


@dataclass(frozen=True)
class PersonnelSnapshot:
    as_of: str
    players: tuple[dict[str, Any], ...]
    fingerprint: str
    player_fingerprints: Mapping[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "nfl-personnel-snapshot/1",
            "as_of": self.as_of,
            "players": list(self.players),
            "fingerprint": self.fingerprint,
            "player_fingerprints": dict(sorted(self.player_fingerprints.items())),
        }

    def artifact_is_current(self, fingerprint: str, player_ids: Iterable[str] | None = None) -> bool:
        """Check global or scoped dependency fingerprint for artifact invalidation."""
        if player_ids is None:
            expected = self.fingerprint
        else:
            ids = sorted(set(player_ids))
            missing = [pid for pid in ids if pid not in self.player_fingerprints]
            if missing:
                return False
            payload = {pid: self.player_fingerprints[pid] for pid in ids}
            expected = _digest(payload)
        return fingerprint == expected

    def dependency_fingerprint(self, player_ids: Iterable[str] | None = None) -> str:
        if player_ids is None:
            return self.fingerprint
        ids = sorted(set(player_ids))
        if any(pid not in self.player_fingerprints for pid in ids):
            raise PersonnelError("unknown player id in dependency fingerprint")
        return _digest({pid: self.player_fingerprints[pid] for pid in ids})


def _digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_snapshot(players: Iterable[PersonnelPlayer], *, as_of: str | datetime) -> PersonnelSnapshot:
    cutoff = _timestamp(as_of, "as_of")
    cutoff_iso = cutoff.isoformat().replace("+00:00", "Z")
    rows = [p.normalized(cutoff) for p in players]
    ids = [r["player_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise PersonnelError("duplicate stable player_id in personnel snapshot")
    rows.sort(key=lambda r: (r["team_id"], r["player_id"]))
    per_player = {r["player_id"]: _digest(r) for r in rows}
    payload = {"schema": "nfl-personnel-snapshot/1", "as_of": cutoff_iso, "players": rows}
    return PersonnelSnapshot(cutoff_iso, tuple(rows), _digest(payload), per_player)

