import pytest
from engines.breakout_inputs import assess_matchup_context, estimate_role_prior

SHA = "d" * 64
AS_OF = "2026-12-06T18:00:00Z"


def row(pid, play, **kwargs):
    return {
        "game_id": "2026_12_ATL_MIN", "play_id": str(play), "player_id": pid,
        "event_utc": "2026-11-29T18:30:00Z", "available_utc": "2026-11-29T22:00:00Z",
        "source_kind": "charted_route_participation", "source_id": "test_fixture", "source_sha256": SHA,
        "route_observed": True, "alignment": "slot", "personnel": "11", "role": "WR", **kwargs,
    }


def test_complete_dropbacks_alignments_and_leave_player_out_empirical_bayes():
    rows = [
        row("p", 1, targeted=True, receiving_yards=8),
        row("p", 2, targeted=False, alignment="wide", personnel=12),
        row("p", 3, targeted=False, alignment=None, route_observed=False),
        row("peer", 5, targeted=True, receiving_yards=3),
        row("peer", 6, targeted=True, receiving_yards=-5),
        row("other", 9, targeted=True, receiving_yards=99, role="TE"),
    ]
    r = estimate_role_prior(rows, player_id="p", as_of_utc=AS_OF, prior_strength=2)
    assert r["route_opportunity"]["overall"]["routes_per_dropback"] == 2 / 3
    assert r["route_opportunity"]["by_personnel"]["11"]["routes_per_dropback_by_alignment"]["slot"] == .5
    assert r["route_opportunity"]["by_personnel"]["12"]["routes_by_alignment"]["wide"] == 1
    assert r["route_opportunity"]["by_personnel"]["13"]["routes_per_dropback"] is None
    assert r["target_per_route_run"]["estimate"] == .75
    assert r["yards_per_route_run"]["estimate"] == 1.5
    assert r["peer_players"] == 1


def test_unknown_not_zero_and_unverified_snaps_rejected():
    r = estimate_role_prior([
        row("p", 1, alignment=None, targeted=True),
        row("p", 2, source_kind="snaps"),
        row("p", 3, route_observed=None),
        row("p", 4, event_utc="2026-11-29"),
    ], player_id="p", as_of_utc=AS_OF)
    assert r["route_opportunity"]["overall"]["routes_per_dropback"] == 1
    assert r["route_opportunity"]["overall"]["routes_by_alignment"] == dict.fromkeys(("inline","slot","wide"))
    assert r["target_per_route_run"]["estimate"] == 1
    assert r["yards_per_route_run"]["estimate"] is None
    assert r["rejected"] == {"invalid_provenance_clock": 1, "unknown_route_opportunity": 1, "wrong_source_kind": 1}
    r = estimate_role_prior([], player_id="p", as_of_utc=AS_OF)
    assert r["route_opportunity"]["overall"]["routes_per_dropback"] is None
    assert r["target_per_route_run"]["estimate"] is None


def test_future_data_corruption_invariant_and_conflicts_not_counted():
    actual = row("p", 1, targeted=False)
    same = row("p", 2, targeted=False)
    conflict = row("p", 2, targeted=True, receiving_yards=53)
    late = row("p", 1, targeted=True, receiving_yards=4000, available_utc=AS_OF)
    out = estimate_role_prior([actual, actual, same, conflict, late], player_id="p", as_of_utc=AS_OF)
    baseline = estimate_role_prior([actual], player_id="p", as_of_utc=AS_OF)
    assert {k:v for k,v in out.items() if k!="rejected"} == {k:v for k,v in baseline.items() if k!="rejected"}
    assert out["rejected"] == {"conflicting_row": 2, "exact_duplicate": 1, "not_available_before_cutoff": 1}


def test_scope_cutoff_and_causal_audit_fails_closed():
    meta = {"team":"ATL", "event_utc":"2026-12-01T00:00:00Z",
            "available_utc":"2026-12-01T01:00:00Z", "source_sha256": SHA}
    coverage = dict(meta, source_id="public", source_kind="published_team_coverage", scope="team_aggregate",
                    man_rate=.33, zone_rate=.62, one_high_rate=None)
    causal = dict(meta, source_id="study", player_id="p", market="target", source_kind="verified_causal_suppression",
                  effect_ci=[-.5,-.2], estimated_effect=-.25, sample_size=500,
                  method="preregistered_quasi_experiment", independent_validation_passed=True,
                  validation_receipt_sha256=SHA)
    r = assess_matchup_context([coverage, causal, dict(causal, source_id="unsafe", effect_ci=[-.1,.1])],
                               team="ATL", player_id="p", market="target", as_of_utc=AS_OF)
    assert r["coverage_observations"] == [coverage]
    assert r["player_assignment_status"] == "unknown"
    assert r["causal_suppression_status"] == "candidate_receipt_requires_independent_audit"
    assert r["applied_multiplier"] is None
    assert r["rejected"]["suppression"] == {"causal_suppression_unverified":1}
    assert assess_matchup_context([coverage, causal], team="ATL", as_of_utc=AS_OF)["causal_suppression_status"] == "unknown"
    with pytest.raises(ValueError):
        assess_matchup_context([], team="ATL", as_of_utc="2026-12-06")
