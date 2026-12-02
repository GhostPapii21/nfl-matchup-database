import pytest

from engines.sim_v7.qb_resolver import QBResolutionError, resolve_starting_qb


ASOF = "2026-12-02T12:00:00Z"
URL = "https://team.example.com/football/quarterbacks"
ROSTER_URL = "https://github.com/nflverse/nflverse-data/releases/tag/weekly_rosters"


def player(pid, name, team="NE", position="QB"):
    return {"player_id": pid, "player_name": name, "team_id": team, "position": position}


def ev(pid, status, source="official_team_starter_announcement", *, team="NE",
       at="2026-12-01T16:00:00Z", probability=None, depth_rank=None,
       url=URL, position="QB", condition=None):
    return {"player_id": pid, "team_id": team, "position": position,
            "source_kind": source, "status": status, "source_url": url,
            "published_at": at, "retrieved_at": at, "effective_at": at,
            "detail": "test evidence fixture", "probability": probability,
            "depth_rank": depth_rank, "condition": condition}


def active(pid, *, team="NE", source="nflverse_roster", status="active", position="QB",
           at="2026-12-01T16:00:00Z"):
    return ev(pid, status, source, team=team, url=ROSTER_URL, position=position, at=at)


def test_excluded_listed_starter_uses_only_verified_replacement_announcement():
    r = resolve_starting_qb(team_id="NE", as_of=ASOF,
        candidates=[player("MAYE", "Drake Maye"), player("DEVITO", "Tommy DeVito")],
        evidence=[active("MAYE"), active("DEVITO"),
                  ev("MAYE", "out", "official_injury_report"),
                  ev("DEVITO", "confirmed_starter")],
        listed_player_id="MAYE", listed_name="Drake Maye")
    assert (r.status, r.starter_player_id, r.starter_name) == ("EXPECTED_STARTER", "DEVITO", "Tommy DeVito")
    assert len(r.fingerprint) == 64


def test_multiple_eligible_backups_are_not_resolved_by_depth_order_or_last_start():
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "Tommy DeVito"), player("D2", "Behren Morton")],
            evidence=[active("D1"), active("D2")])


def test_engine_exclusions_remove_a_rostered_qb_without_fabricating_inactive_source():
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED") as exc:
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("OUT", "Listed QB"), player("D1", "Tommy DeVito"),
                        player("D2", "Behren Morton")],
            evidence=[active("OUT"), active("D1"), active("D2")],
            listed_player_id="OUT", excluded_player_ids={"OUT"})
    assert exc.value.receipt["eligible_ids"] == ["D1", "D2"]
    assert exc.value.receipt["engine_excluded_ids"] == ["OUT"]


def test_two_supported_scenarios_require_explicit_probabilities_summing_to_one():
    r = resolve_starting_qb(team_id="NE", as_of=ASOF,
        candidates=[player("D1", "Tommy DeVito"), player("D2", "Behren Morton")],
        evidence=[active("D1"), active("D2"),
                  ev("D1", "scenario", "official_coach_statement", probability=.7),
                  ev("D2", "scenario", "official_coach_statement", probability=.3)])
    assert r.status == "SUPPORTED_SCENARIOS"
    assert sum(x["probability"] for x in r.scenarios) == pytest.approx(1)


def test_unweighted_conditional_scenarios_are_explicit_and_have_no_probability():
    r = resolve_starting_qb(team_id="SF", as_of=ASOF,
        candidates=[player("PURDY", "Brock Purdy", team="SF"),
                    player("MAC", "Mac Jones", team="SF")],
        evidence=[active("PURDY", team="SF", at="2026-12-01T16:00:00Z"),
                  active("MAC", team="SF", at="2026-12-01T16:00:00Z"),
                  ev("PURDY", "scenario", "official_coach_statement", team="SF",
                     condition="if medically cleared for Week 13"),
                  ev("MAC", "scenario", "official_depth_chart", team="SF",
                     condition="if Purdy is not cleared; conditional fallback, not confirmed")])
    assert r.status == "CONDITIONAL_SCENARIOS"
    assert {s["player_id"] for s in r.scenarios} == {"PURDY", "MAC"}
    assert all(s["probability"] is None and s["condition"] for s in r.scenarios)


def test_scenario_probabilities_cannot_be_invented_or_fail_to_sum_to_one():
    with pytest.raises(QBResolutionError):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "Tommy DeVito"), player("D2", "Behren Morton")],
            evidence=[active("D1"), active("D2"),
                      ev("D1", "scenario", "official_coach_statement", probability=.8),
                      ev("D2", "scenario", "official_coach_statement", probability=.3)])


def test_no_eligible_quarterback_refuses():
    with pytest.raises(QBResolutionError, match="QB_NO_ELIGIBLE_CANDIDATE"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "Tommy DeVito")],
            evidence=[active("D1", source="official_transaction", status="suspended")])


def test_newly_elevated_practice_squad_qb_needs_both_activation_and_start_evidence():
    candidate = player("PSQB", "Call-up QB")
    with pytest.raises(QBResolutionError, match="QB_NO_ELIGIBLE_CANDIDATE"):
        resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[candidate],
            evidence=[ev("PSQB", "practice_squad", "nflverse_roster", url=ROSTER_URL)])
    r = resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[candidate],
        evidence=[ev("PSQB", "elevated", "official_transaction"), ev("PSQB", "starter")])
    assert r.starter_player_id == "PSQB"


def test_returning_starting_qb_can_be_selected_when_currently_eligible_and_announced():
    r = resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[player("QB1", "Returning QB")],
        evidence=[active("QB1"), ev("QB1", "expected_starter", "official_coach_statement")])
    assert r.starter_player_id == "QB1"


def test_trade_or_roster_change_rejects_old_team_roster_evidence():
    candidate = player("QB1", "Traded QB", team="NE")
    with pytest.raises(QBResolutionError, match="QB_NO_ELIGIBLE_CANDIDATE"):
        resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[candidate],
            evidence=[active("QB1", team="BUF")])
    r = resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[candidate],
        evidence=[active("QB1", team="BUF"),
                  ev("QB1", "active", "official_transaction", team="NE"),
                  ev("QB1", "starter", team="NE")])
    assert r.starter_player_id == "QB1"


def test_stale_depth_chart_cannot_select_replacement():
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED"):
        resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[player("D1", "DeVito")],
            evidence=[active("D1"), ev("D1", "depth_one", "official_depth_chart",
                at="2026-11-20T12:00:00Z", depth_rank=1)])


def test_stale_roster_evidence_cannot_establish_current_eligibility():
    with pytest.raises(QBResolutionError, match="QB_NO_ELIGIBLE_CANDIDATE"):
        resolve_starting_qb(team_id="NE", as_of=ASOF, candidates=[player("D1", "DeVito")],
            evidence=[active("D1", at="2026-11-20T12:00:00Z")])


def test_conflicting_equal_authority_start_announcements_refuse():
    with pytest.raises(QBResolutionError, match="QB_CONFLICTING_STARTER_EVIDENCE"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "DeVito"), player("D2", "Morton")],
            evidence=[active("D1"), active("D2"), ev("D1", "starter"), ev("D2", "starter")])


def test_future_publication_or_retrieval_is_excluded_by_historical_cutoff():
    future = ev("D1", "starter", at="2026-12-03T12:00:00Z")
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "DeVito")], evidence=[active("D1"), future])
    late_retrieved = ev("D1", "starter") | {"retrieved_at": "2026-12-03T12:00:00Z"}
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "DeVito")], evidence=[active("D1"), late_retrieved])


def test_official_game_inactive_overrides_earlier_expected_starter():
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("D1", "DeVito"), player("D2", "Morton")],
            evidence=[active("D1"), active("D2"), ev("D1", "starter"),
                      ev("D1", "game_inactive", "official_game_inactives")])


def test_week_12_inactive_roster_membership_does_not_make_week_13_player_inactive():
    r = resolve_starting_qb(team_id="SF", as_of=ASOF,
        candidates=[player("PURDY", "Brock Purdy", team="SF"),
                    player("MAC", "Mac Jones", team="SF")],
        # The weekly roster row is membership evidence. Its INA participation
        # code is deliberately normalized to active_roster by the caller.
        evidence=[active("PURDY", team="SF", at="2026-12-01T16:00:00Z"),
                  active("MAC", team="SF", at="2026-12-01T16:00:00Z"),
                  ev("PURDY", "scenario", "official_coach_statement", team="SF",
                     condition="if medically cleared for Week 13"),
                  ev("MAC", "scenario", "official_depth_chart", team="SF",
                     condition="if Purdy is not cleared")])
    assert "PURDY" in {s["player_id"] for s in r.scenarios}


def test_current_official_inactive_still_vetoes_unweighted_scenario():
    with pytest.raises(QBResolutionError, match="QB_STARTER_UNRESOLVED"):
        resolve_starting_qb(team_id="SF", as_of=ASOF,
            candidates=[player("PURDY", "Brock Purdy", team="SF"),
                        player("MAC", "Mac Jones", team="SF")],
            evidence=[active("PURDY", team="SF"), active("MAC", team="SF"),
                      ev("PURDY", "scenario", "official_coach_statement", team="SF",
                         condition="if medically cleared for Week 13"),
                      ev("MAC", "scenario", "official_depth_chart", team="SF",
                         condition="if Purdy is not cleared"),
                      ev("PURDY", "game_inactive", "official_game_inactives", team="SF")])


def test_unknown_chart_publication_time_uses_observed_cutoff_without_fabricating_it():
    row = ev("D1", "depth_one", "official_depth_chart", at="2026-12-02T11:59:00Z",
             depth_rank=1) | {"published_at": None,
                              "retrieved_at": "2026-12-02T11:59:00Z",
                              "effective_at": "2026-12-02T11:59:00Z"}
    r = resolve_starting_qb(team_id="NE", as_of=ASOF,
        candidates=[player("D1", "DeVito")], evidence=[active("D1"), row])
    assert r.status == "EXPECTED_STARTER"
    chart = next(e for e in r.evidence if e["source_kind"] == "official_depth_chart")
    assert chart["published_at"] is None


def test_identity_must_be_qb_and_team_matched():
    with pytest.raises(QBResolutionError, match="QB_NO_ELIGIBLE_CANDIDATE"):
        resolve_starting_qb(team_id="NE", as_of=ASOF,
            candidates=[player("WR1", "Wrong Pos", position="WR")],
            evidence=[active("WR1", position="WR")])
