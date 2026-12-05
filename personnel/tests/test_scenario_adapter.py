from copy import deepcopy

import pytest

from engines.sim_v7.cli import apply_personnel
from personnel.ledger import Availability, GameDesignation, PersonnelError, build_snapshot
from personnel.scenario_adapter import scenario_from_snapshot, verified_frozen_personnel
from personnel.tests.test_ledger import AS_OF, evidence, player

RUN = "2026-12-02T20:00:00Z"
KICKOFF = "2026-12-04T01:15:00Z"
PID, OPP = "00-0012345", "00-0098765"
TEAMS = {"KC", "LA"}


def fixture(*, inactive=False):
    active = player(returning_from_injury=True, evidence=player().evidence +
                    (evidence("returning", "returning_from_injury", True),))
    away_claims = (evidence("team", "team_id", "LA"), evidence("position", "position", "RB"),
                   evidence("roster", "roster_status", "active"))
    kwargs = {}
    if inactive:
        kwargs = dict(game_day_inactive=True, availability=Availability.INACTIVE,
                      game_designation=GameDesignation.OUT)
        away_claims += (evidence("inactive", "game_day_inactive", True),
                        evidence("avail", "availability", "inactive"),
                        evidence("out", "game_designation", "out"))
    other = player(player_id=OPP, display_name="", team_id="LA", evidence=away_claims, **kwargs)
    return build_snapshot([active, other], as_of=AS_OF).to_dict()


def adapt(doc, **scenario):
    return scenario_from_snapshot(doc, scenario, TEAMS, RUN, KICKOFF)


def test_returning_admission_and_receipt_binding_preserved_after_json_roundtrip():
    doc = fixture(inactive=True)
    s = adapt(doc, label="conditional", workload={PID: {"carry_share": .5}})
    assert s["returning_add"] == [PID]
    assert s["exclude_add"] == [OPP]
    assert s["ledger_fingerprint"] == doc["fingerprint"]
    cfg = apply_personnel({"exclude": [], "returning": []}, s)
    assert cfg["returning"] == [PID]
    assert cfg["exclude"] == [OPP]
    assert verified_frozen_personnel(cfg) == cfg["personnel_receipt"]
    assert adapt(doc, label="conditional", workload={PID: {"carry_share": .7}})["personnel_scenario_fingerprint"] != s["personnel_scenario_fingerprint"]
    cfg["workload"] = {PID: {"carry_share": .2}}
    with pytest.raises(PersonnelError, match="frozen personnel receipt"):
        verified_frozen_personnel(cfg)


def test_dual_zero_maps_to_hard_exclusion_and_single_zero_is_preserved():
    doc = fixture()
    s = adapt(doc, workload={PID: {"carry_share": 0, "target": 0}})
    cfg = apply_personnel({"exclude": [], "returning": [PID]}, s)
    assert PID in cfg["exclude"] and PID not in cfg["returning"] and not cfg.get("workload")
    assert adapt(doc, workload={PID: {"carry_share": 0}})["workload"][PID]["carry_share"] == 0


@pytest.mark.parametrize("w", [{"carry": True}, {"carry": float("inf")}, {"carry_share": 1.1},
                                {"carry": 1, "carry_share": .2}, {}])
def test_invalid_workload_is_refused(w):
    with pytest.raises(PersonnelError):
        adapt(fixture(), workload={PID: w})


def test_cutoff_tampered_identity_and_base_reserve_conflict_fail_closed():
    doc = fixture()
    with pytest.raises(PersonnelError, match="not pregame"):
        scenario_from_snapshot(doc, {}, TEAMS, KICKOFF, KICKOFF)
    with pytest.raises(PersonnelError, match="after run cutoff"):
        scenario_from_snapshot(doc, {}, TEAMS, "2026-12-02T10:00:00Z", KICKOFF)
    damaged = deepcopy(doc)
    damaged["player_fingerprints"][PID] = "0" * 64
    with pytest.raises(PersonnelError, match="fingerprint mismatch"):
        adapt(damaged)
    with pytest.raises(PersonnelError, match="contradicts base exclusions"):
        apply_personnel({"exclude": [PID]}, adapt(doc, workload={PID: {"carry_share": .5}}))


def test_unavailable_override_rejected_and_nonledger_passthrough_stable():
    with pytest.raises(PersonnelError, match="missing or excluded"):
        adapt(fixture(inactive=True), workload={OPP: {"carry_share": .5}})
    assert not verified_frozen_personnel({"exclude": [], "returning": []})
