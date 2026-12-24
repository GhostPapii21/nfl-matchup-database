"""The execution contract: fourteen ordered intelligence stages, then projection and decision stages, with receipts.

A receipt says which stage ran, for which game, run and evidence cutoff, on which inputs, and what it produced. The
chain check recomputes every artifact hash from the stored bytes. A receipt is not trusted because it looks right:
`pipeline.audit` also re-runs the deterministic stages from the frozen inputs, and the run manifest on the durable
branch is the final identity. Nothing here can certify a forecast on its own; it can only refuse one.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

VERSION = "ghost6-intelligence/1"


class Stage(str, Enum):
    RECALL = "historical_recall"
    PERSONNEL = "team_personnel"
    WEATHER = "environment"
    DEFENSE = "positional_defense"
    TACTICAL = "tactical_v5"
    RUSHING = "rushing_v4"
    SITUATIONAL = "situational_football"
    BREAKOUT = "breakout_environment"
    SCRIPT = "game_script"
    COACHING = "coaching_decisions"
    OPPORTUNITY = "opportunity"
    RANDOMNESS = "game_randomness_intelligence"
    REQUIREMENTS = "production_requirements"
    COUNTEREVIDENCE = "historical_counterevidence"


class After(str, Enum):
    """Stages after the pre-projection gate, in order."""
    ANALYST = "independent_analyst_projections"
    SIMULATIONS = "three_independent_simulations"
    RECONCILIATION = "projection_reconciliation"
    RESILIENCE = "scenario_resilience"
    PRICING = "probability_and_pricing"
    EXPOSURE = "portfolio_exposure"
    DECISION = "weighted_decision"
    ELIGIBILITY = "slip_eligibility"
    SLIPS = "slip_generator"


MANDATORY_PRE_PROJECTION = tuple(Stage)
DECISION_CHAIN = MANDATORY_PRE_PROJECTION + tuple(After)
SEQUENCE = {s: i + 1 for i, s in enumerate(DECISION_CHAIN)}


@dataclass(frozen=True)
class StageReceipt:
    stage: Stage | After
    game_id: str
    run_id: str
    evidence_cutoff: str
    executed: bool
    evidence_complete: bool
    critical_blockers: tuple[str, ...]
    input_hash: str
    output_hash: str
    upstream_hashes: tuple[str, ...]
    sequence: int = 0
    artifact: str = ""
    artifact_sha256: str = ""
    source_timestamps: dict = field(default_factory=dict)
    upstream_receipt_hashes: tuple[str, ...] = ()
    component_version: str = VERSION
    code_sha256: str = ""
    model_version: str | None = None
    status: str = "EXECUTED"
    missing_evidence: tuple[str, ...] = ()
    unavailable_disclosed: tuple[str, ...] = ()
    blocking_reasons: tuple[str, ...] = ()
    players: tuple[str, ...] = ()
    markets: tuple[str, ...] = ()
    research_only: bool = True
    attempt: int = 1
    certification_eligible: bool = False
    executed_at: str = ""


class IntelligenceGateError(RuntimeError):
    pass


def canonical(x) -> bytes:
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(x) -> str:
    return hashlib.sha256(x if isinstance(x, bytes) else canonical(x)).hexdigest()


def receipt_hash(r: StageReceipt) -> str:
    return digest(as_dict(r))


def as_dict(r: StageReceipt) -> dict:
    return json.loads(json.dumps(asdict(r) | {"stage": r.stage.value}))


def from_dict(d: dict) -> StageReceipt:
    d = dict(d)
    try:
        name = d["stage"]
        d["stage"] = Stage(name) if name in {s.value for s in Stage} else After(name)
        for k, f in StageReceipt.__dataclass_fields__.items():
            if str(f.type).startswith("tuple") and k in d:
                d[k] = tuple(d[k])
        return StageReceipt(**d)
    except (KeyError, TypeError, ValueError) as exc:
        raise IntelligenceGateError(f"Unreadable receipt: {exc}") from exc


def _utc(v):
    t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def code_hash() -> str:
    here = Path(__file__).resolve().parent
    slips = here.parents[1] / "rico_slips"
    return digest(b"".join(p.name.encode() + p.read_bytes() for p in [*sorted(here.glob("*.py")), slips / "eligibility.py", slips / "exposure.py"]))


def _check(receipts, expected, game_id, run_id, evidence_cutoff, root, protected):
    if tuple(r.stage for r in receipts) != tuple(expected):
        raise IntelligenceGateError("Missing, duplicated or out-of-order intelligence stage")
    cutoff = _utc(evidence_cutoff)
    for i, r in enumerate(receipts):
        if r.game_id != game_id or r.run_id != run_id or r.evidence_cutoff != evidence_cutoff:
            raise IntelligenceGateError("Incompatible intelligence receipt")
        if not r.executed or r.status not in ("EXECUTED", "ABSTAINED"):
            raise IntelligenceGateError(f"Stage not executed: {r.stage.value}")
        if not r.input_hash or not r.output_hash:
            raise IntelligenceGateError("Missing artifact identity")
        if r.sequence != SEQUENCE[r.stage]:
            raise IntelligenceGateError(f"Wrong sequence number: {r.stage.value}")
        if r.upstream_hashes != tuple(x.output_hash for x in receipts[:i]):
            raise IntelligenceGateError("Invalid upstream dependency chain")
        if r.upstream_receipt_hashes != tuple(receipt_hash(x) for x in receipts[:i]):
            raise IntelligenceGateError("Invalid upstream receipt chain")
        for name, at in r.source_timestamps.items():
            if at and _utc(at) > cutoff:
                raise IntelligenceGateError(f"Source after the evidence cutoff: {r.stage.value}/{name}")
        if i and _utc(r.executed_at) < _utc(receipts[i - 1].executed_at):
            raise IntelligenceGateError(f"Executed before its upstream stage: {r.stage.value}")
        if root is not None:
            path = Path(root) / r.artifact
            if not r.artifact or not path.is_file():
                raise IntelligenceGateError(f"Missing artifact: {r.stage.value}")
            raw = path.read_bytes()
            doc = json.loads(raw)
            if digest(raw) != r.artifact_sha256 or digest(doc.get("data")) != r.output_hash:
                raise IntelligenceGateError(f"Artifact changed after its receipt: {r.stage.value}")
            if (doc.get("stage"), doc.get("game_id"), doc.get("run_id")) != (r.stage.value, game_id, run_id):
                raise IntelligenceGateError(f"Artifact belongs to another run: {r.stage.value}")
        if protected and r.stage in MANDATORY_PRE_PROJECTION and (not r.evidence_complete or r.critical_blockers):
            raise IntelligenceGateError(f"Certification blocked: {r.stage.value}")
    return True


def require_pre_projection_chain(receipts, game_id, run_id, evidence_cutoff, *, protected=True, root=None):
    """The gate before any projection or simulation. `root` is the run folder; pass it to verify stored bytes too."""
    return _check(tuple(receipts), MANDATORY_PRE_PROJECTION, game_id, run_id, evidence_cutoff, root, protected)


def require_decision_chain(receipts, game_id, run_id, evidence_cutoff, *, through=After.ELIGIBILITY, protected=True, root=None):
    """The gate before the slip generator: every stage up to and including `through`."""
    expected = DECISION_CHAIN[:SEQUENCE[through]]
    return _check(tuple(receipts), expected, game_id, run_id, evidence_cutoff, root, protected)


def blockers(receipts):
    """Why a protected (certified) result is refused, by stage."""
    return {r.stage.value: list(r.critical_blockers) or list(r.missing_evidence) for r in receipts
            if r.stage in MANDATORY_PRE_PROJECTION and (r.critical_blockers or not r.evidence_complete)}


class Recorder:
    """Runs stages in order and writes each artifact and receipt. It refuses to skip, repeat or reorder."""

    def __init__(self, root, game_id, run_id, evidence_cutoff, receipts=()):
        self.root, self.game_id, self.run_id, self.cutoff = Path(root), game_id, run_id, evidence_cutoff
        self.receipts, self.out, self.code = list(receipts), {}, code_hash()
        for r in self.receipts:
            self.out[r.stage.value] = json.loads((self.root / r.artifact).read_text())["data"]

    def record(self, stage, data, *, inputs, missing=(), critical=(), unavailable=(), sources=None, players=(), markets=(), status="EXECUTED", model=None):
        want = DECISION_CHAIN[len(self.receipts)]
        if stage is not want:
            raise IntelligenceGateError(f"Out of order: expected {want.value}, got {stage.value}")
        data = json.loads(canonical(data))
        rel = f"intelligence/stages/{SEQUENCE[stage]:02d}_{stage.value}.json"
        doc = {"schema": VERSION, "stage": stage.value, "game_id": self.game_id, "run_id": self.run_id, "evidence_cutoff": self.cutoff, "missing_evidence": list(missing),
               "critical_blockers": list(critical), "unavailable_disclosed": list(unavailable), "data": data, "projection_ready": False}
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = canonical(doc)
        path.write_bytes(raw)
        r = StageReceipt(stage, self.game_id, self.run_id, self.cutoff, True, not missing and not critical, tuple(critical), digest(inputs), digest(data),
                         tuple(x.output_hash for x in self.receipts), SEQUENCE[stage], rel, digest(raw), dict(sources or {}), tuple(receipt_hash(x) for x in self.receipts),
                         code_sha256=self.code, model_version=model, status=status, missing_evidence=tuple(missing), unavailable_disclosed=tuple(unavailable), blocking_reasons=tuple(critical),
                         players=tuple(players), markets=tuple(markets), certification_eligible=not missing and not critical,
                         executed_at=datetime.now(timezone.utc).isoformat(timespec="microseconds"))
        self.receipts.append(r)
        self.out[stage.value] = data
        (self.root / "intelligence/receipts.json").write_text(json.dumps([as_dict(x) for x in self.receipts], indent=1) + "\n")
        return data


def load_receipts(run):
    p = Path(run) / "intelligence/receipts.json"
    if not p.is_file():
        raise IntelligenceGateError("NO_INTELLIGENCE_RECEIPTS")
    try:
        return [from_dict(d) for d in json.loads(p.read_text())]
    except ValueError as exc:
        raise IntelligenceGateError(f"Unreadable receipts: {exc}") from exc
