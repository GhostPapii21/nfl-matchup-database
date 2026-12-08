import unittest

from personnel.ledger import (
    Availability, Conflict, Evidence, GameDesignation, PersonnelError,
    PersonnelPlayer, PracticeParticipation, RosterStatus, WorkloadClass,
    build_snapshot,
)


AS_OF = "2026-12-02T12:00:00Z"
URL = "https://official.example.test/team/player-report"


def evidence(eid, field, value, *, published="2026-12-01T14:00:00Z",
             retrieved="2026-12-01T15:00:00Z", effective="2026-12-01T14:00:00Z",
             source="official_team_report", confidence="high", source_sha256=None):
    return Evidence(eid, field, value, URL, source, published, retrieved, effective,
                    confidence=confidence, source_sha256=source_sha256)


def player(**overrides):
    values = dict(
        player_id="00-0012345", team_id="KC", position="RB", display_name="Example Back",
        roster_status=RosterStatus.ACTIVE,
        evidence=(evidence("team", "team_id", "KC"), evidence("position", "position", "RB"),
                  evidence("display", "display_name", "Example Back"),
                  evidence("roster", "roster_status", "active")),
    )
    values.update(overrides)
    return PersonnelPlayer(**values)


class PersonnelLedgerTests(unittest.TestCase):
    def test_full_workload_needs_separate_workload_evidence_even_after_full_practice(self):
        p = player(practice_participation=PracticeParticipation.FULL,
                   availability=Availability.ACTIVE_FULL_EXPECTED,
                   workload_class=WorkloadClass.FULL_EXPECTED,
                   evidence=player().evidence + (
                       evidence("practice", "practice_participation", "full"),
                       evidence("availability", "availability", Availability.ACTIVE_FULL_EXPECTED.value),
                   ))
        with self.assertRaisesRegex(PersonnelError, "workload_class lacks matching evidence"):
            build_snapshot([p], as_of=AS_OF)

    def test_active_workload_states_are_distinct_and_explicitly_evidenced(self):
        cases = [
            (WorkloadClass.FULL_EXPECTED, Availability.ACTIVE_FULL_EXPECTED),
            (WorkloadClass.LIMITED_EXPECTED, Availability.ACTIVE_LIMITED_EXPECTED),
            (WorkloadClass.UNKNOWN, Availability.ACTIVE_UNKNOWN_WORKLOAD),
        ]
        for idx, (workload, availability) in enumerate(cases):
            with self.subTest(workload=workload):
                facts = player().evidence + (
                    evidence(f"workload{idx}", "workload_class", workload.value),
                    evidence(f"avail{idx}", "availability", availability.value),
                )
                p = player(workload_class=workload, availability=availability, evidence=facts)
                row = build_snapshot([p], as_of=AS_OF).players[0]
                self.assertEqual(row["workload_class"], workload.value)
                self.assertEqual(row["availability"], availability.value)

    def test_practice_participation_does_not_change_unknown_workload(self):
        p = player(practice_participation=PracticeParticipation.FULL,
                   evidence=player().evidence + (evidence("practice", "practice_participation", "full"),))
        row = build_snapshot([p], as_of=AS_OF).players[0]
        self.assertEqual(row["workload_class"], WorkloadClass.UNKNOWN.value)
        self.assertEqual(row["availability"], Availability.UNKNOWN.value)

    def test_expected_return_and_game_time_decision_are_separate(self):
        base = player().evidence
        expected_return = player(
            game_designation=GameDesignation.QUESTIONABLE,
            availability=Availability.EXPECTED_RETURN_UNCONFIRMED,
            returning_from_injury=True,
            evidence=base + (
                evidence("designation", "game_designation", "questionable"),
                evidence("return", "returning_from_injury", True),
                evidence("return_avail", "availability", Availability.EXPECTED_RETURN_UNCONFIRMED.value),
            ),
        )
        gtd = player(
            game_designation=GameDesignation.QUESTIONABLE,
            availability=Availability.GAME_TIME_DECISION,
            evidence=base + (
                evidence("gtd_designation", "game_designation", "questionable"),
                evidence("gtd_avail", "availability", Availability.GAME_TIME_DECISION.value),
            ),
        )
        self.assertEqual(build_snapshot([expected_return], as_of=AS_OF).players[0]["availability"],
                         Availability.EXPECTED_RETURN_UNCONFIRMED.value)
        self.assertEqual(build_snapshot([gtd], as_of=AS_OF).players[0]["availability"],
                         Availability.GAME_TIME_DECISION.value)

    def test_reserve_activation_and_inactive_states_are_distinguished(self):
        cases = [
            (RosterStatus.IR, Availability.IR),
            (RosterStatus.PUP, Availability.PUP),
            (RosterStatus.SUSPENDED, Availability.SUSPENDED),
            (RosterStatus.RESERVE, Availability.OTHER_RESERVE),
            (RosterStatus.PRACTICE_SQUAD, Availability.PRACTICE_SQUAD),
        ]
        for idx, (roster, availability) in enumerate(cases):
            with self.subTest(roster=roster):
                facts = (evidence(f"team{idx}", "team_id", "KC"), evidence(f"pos{idx}", "position", "RB"),
                         evidence(f"roster{idx}", "roster_status", roster.value),
                         evidence(f"avail{idx}", "availability", availability.value))
                p = PersonnelPlayer("00-0012345", "KC", "RB", roster_status=roster,
                                    availability=availability, evidence=facts)
                self.assertEqual(build_snapshot([p], as_of=AS_OF).players[0]["availability"], availability.value)

        active_facts = player().evidence + (
            evidence("activation", "activation_transaction", "activated from IR"),
            evidence("returning", "returning_from_injury", True),
        )
        activated = player(activation_transaction="activated from IR", returning_from_injury=True,
                           evidence=active_facts)
        row = build_snapshot([activated], as_of=AS_OF).players[0]
        self.assertEqual(row["roster_status"], RosterStatus.ACTIVE.value)
        self.assertTrue(row["returning_from_injury"])

        inactive = player(game_day_inactive=True, availability=Availability.INACTIVE,
            evidence=player().evidence + (
                evidence("inactive", "game_day_inactive", True),
                evidence("inactive_avail", "availability", Availability.INACTIVE.value),
            ))
        self.assertEqual(build_snapshot([inactive], as_of=AS_OF).players[0]["availability"],
                         Availability.INACTIVE.value)

    def test_injury_and_practice_details_require_provenance(self):
        p = player(injury_type="ankle", practice_participation=PracticeParticipation.LIMITED,
                   game_designation=GameDesignation.QUESTIONABLE,
                   snap_restriction="rotation only", coaching_statement="monitor workload",
                   evidence=player().evidence + (
                       evidence("injury", "injury_type", "ankle"),
                       evidence("practice", "practice_participation", "limited"),
                       evidence("designation", "game_designation", "questionable"),
                       evidence("restriction", "snap_restriction", "rotation only"),
                       evidence("coach", "coaching_statement", "monitor workload"),
                   ))
        row = build_snapshot([p], as_of=AS_OF).players[0]
        self.assertEqual(row["injury_type"], "ankle")
        self.assertEqual(row["practice_participation"], "limited")
        self.assertEqual(row["snap_restriction"], "rotation only")

    def test_future_and_timezone_free_evidence_are_rejected(self):
        future = player(evidence=player().evidence + (
            evidence("future", "game_designation", "out", published="2026-12-03T10:00:00Z"),))
        with self.assertRaisesRegex(PersonnelError, "future published_at"):
            build_snapshot([future], as_of=AS_OF)
        naive = player(evidence=(evidence("team", "team_id", "KC", published="2026-12-01T14:00:00"),))
        with self.assertRaisesRegex(PersonnelError, "timezone-aware"):
            build_snapshot([naive], as_of=AS_OF)

    def test_source_checksum_is_validated_and_preserved(self):
        sha = "a" * 64
        p = player(evidence=(evidence("team", "team_id", "KC", source_sha256=sha),
                             evidence("position", "position", "RB"),
                             evidence("display", "display_name", "Example Back"),
                             evidence("roster", "roster_status", "active")))
        row = build_snapshot([p], as_of=AS_OF).players[0]
        team_claim = next(item for item in row["evidence"] if item["evidence_id"] == "team")
        self.assertEqual(team_claim["source_sha256"], sha)
        invalid = player(evidence=(evidence("team", "team_id", "KC", source_sha256="bad"),))
        with self.assertRaisesRegex(PersonnelError, "source_sha256"):
            build_snapshot([invalid], as_of=AS_OF)

    def test_unresolved_conflict_remains_unknown_and_is_visible(self):
        facts = player().evidence + (
            evidence("out_report", "game_designation", "out"),
            evidence("q_report", "game_designation", "questionable", source="credible_beat_report",
                     confidence="medium"),
            evidence("gtd", "availability", Availability.GAME_TIME_DECISION.value),
        )
        conflict = Conflict("designation-conflict", "game_designation", ("out_report", "q_report"))
        p = player(game_designation=GameDesignation.QUESTIONABLE,
                   availability=Availability.GAME_TIME_DECISION,
                   evidence=facts, conflicts=(conflict,))
        row = build_snapshot([p], as_of=AS_OF).players[0]
        self.assertEqual(row["game_designation"], GameDesignation.UNKNOWN.value)
        self.assertEqual(row["availability"], Availability.UNKNOWN.value)
        self.assertEqual(row["conflicts"][0]["resolution"], "unresolved")

    def test_source_hierarchy_conflict_requires_explicit_resolved_value(self):
        facts = player().evidence + (
            evidence("old", "game_designation", "questionable", source="credible_beat_report", confidence="medium"),
            evidence("official", "game_designation", "out"),
            evidence("out_avail", "availability", Availability.INACTIVE.value),
        )
        conflict = Conflict("designation-conflict", "game_designation", ("old", "official"),
                            resolution="source_hierarchy", resolved_value="out")
        p = player(game_designation=GameDesignation.OUT, availability=Availability.INACTIVE,
                   evidence=facts, conflicts=(conflict,))
        row = build_snapshot([p], as_of=AS_OF).players[0]
        self.assertEqual(row["game_designation"], "out")

    def test_conflicts_must_reference_existing_claims_for_same_field(self):
        p = player(conflicts=(Conflict("bad", "game_designation", ("missing-a", "missing-b")),))
        with self.assertRaisesRegex(PersonnelError, "references missing evidence"):
            build_snapshot([p], as_of=AS_OF)

    def test_contradictory_claims_require_conflict_record(self):
        p = player(evidence=player().evidence + (
            evidence("out", "game_designation", "out"),
            evidence("questionable", "game_designation", "questionable"),
        ))
        with self.assertRaisesRegex(PersonnelError, "lacks conflict record"):
            build_snapshot([p], as_of=AS_OF)

    def test_snapshot_order_is_deterministic_and_stable_id_drives_invalidation(self):
        p1 = player()
        p2 = PersonnelPlayer("00-0099999", "BUF", "QB", "Other QB", evidence=(
            evidence("team2", "team_id", "BUF"), evidence("pos2", "position", "QB"),
            evidence("display2", "display_name", "Other QB")))
        snap_a = build_snapshot([p1, p2], as_of=AS_OF)
        snap_b = build_snapshot([p2, p1], as_of=AS_OF)
        self.assertEqual(snap_a.fingerprint, snap_b.fingerprint)
        scoped = snap_a.dependency_fingerprint([p1.player_id])
        self.assertTrue(snap_a.artifact_is_current(scoped, [p1.player_id]))
        changed = player(display_name="Renamed Back", evidence=(
            evidence("team", "team_id", "KC"), evidence("position", "position", "RB"),
            evidence("display", "display_name", "Renamed Back"), evidence("roster", "roster_status", "active")))
        snap_changed = build_snapshot([changed, p2], as_of=AS_OF)
        self.assertNotEqual(snap_a.fingerprint, snap_changed.fingerprint)
        self.assertFalse(snap_changed.artifact_is_current(scoped, [p1.player_id]))

    def test_duplicate_stable_player_ids_are_rejected(self):
        duplicate = player(display_name="Duplicate", evidence=(
            evidence("team", "team_id", "KC"), evidence("position", "position", "RB"),
            evidence("display", "display_name", "Duplicate"), evidence("roster", "roster_status", "active")))
        with self.assertRaisesRegex(PersonnelError, "duplicate stable player_id"):
            build_snapshot([player(), duplicate], as_of=AS_OF)

    def test_same_gsis_id_is_not_split_by_name_alias(self):
        p = player(display_name="Alias A", evidence=(
            evidence("team", "team_id", "KC"), evidence("pos", "position", "RB"),
            evidence("name", "display_name", "Alias A"), evidence("roster", "roster_status", "active")))
        row = build_snapshot([p], as_of=AS_OF).players[0]
        self.assertEqual(row["player_id"], "00-0012345")
        self.assertEqual(row["display_name"], "Alias A")

    def test_populated_fact_without_matching_evidence_is_rejected(self):
        p = player(injury_type="hamstring")
        with self.assertRaisesRegex(PersonnelError, "injury_type lacks matching evidence"):
            build_snapshot([p], as_of=AS_OF)


if __name__ == "__main__":
    unittest.main()
