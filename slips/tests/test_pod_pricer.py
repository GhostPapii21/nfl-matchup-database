"""Unit tests for Layer 1: slips/pod_pricer.py (research only, projection_ready=False)."""
import math
import pytest

from slips.pod_pricer import (
    APPROVED_BOOKS,
    DISCLAIMER,
    MatchupContext,
    PodLeg,
    build_candidate_pods,
    normalize_approved_book,
    price_pod_bivariate,
    price_pod_from_sim,
    validate_pod_pair,
)


def _qb_completions(game_id="G1", team="KC", book="FanDuel", prob=0.58):
    return PodLeg(
        game_id=game_id,
        market="pass_completions",
        selection="P.Mahomes",
        team=team,
        side="over",
        line=23.5,
        book=book,
        american_odds=-115,
        role="QB1",
        marginal_prob=prob,
    )


def _slot_receptions(game_id="G1", team="KC", book="FanDuel", prob=0.57):
    return PodLeg(
        game_id=game_id,
        market="receptions",
        selection="R.Rice",
        team=team,
        side="over",
        line=6.5,
        book=book,
        american_odds=-110,
        role="SLOT_WR",
        marginal_prob=prob,
    )


def test_approved_books_enforced_and_prediction_markets_rejected():
    for book in ("FanDuel", "draftkings", "PINNACLE", "betmgm"):
        assert normalize_approved_book(book) in APPROVED_BOOKS

    for bad_book in ("Kalshi", "Polymarket", "BetRivers", "Circa", "PrizePicks", ""):
        with pytest.raises(ValueError):
            normalize_approved_book(bad_book)
        with pytest.raises(ValueError):
            PodLeg("G1", "receptions", "R.Rice", "KC", "over", 6.5, bad_book, -110)


def test_zone_beater_duo_archetype_and_context_boost():
    qb = _qb_completions()
    slot = _slot_receptions()
    base = validate_pod_pair(qb, slot)
    assert base.valid
    assert base.archetype == "zone_beater_duo"
    assert base.estimated_rho >= 0.40

    ctx = MatchupContext(game_id="G1", opp_zone_rate=0.76, pace_tier="fast", trailing_pass_boost=0.5)
    boosted = validate_pod_pair(qb, slot, context=ctx)
    assert boosted.valid
    assert boosted.estimated_rho > base.estimated_rho


def test_conflicts_rejected():
    qb = _qb_completions()
    slot = _slot_receptions()

    # 1. Game-total under + same-game player over
    total_under = PodLeg("G1", "total", "G1 Total", "GAME", "under", 46.5, "Pinnacle", -108, is_game_market=True)
    v = validate_pod_pair(total_under, slot, override_rho=0.20)
    assert not v.valid
    assert "conflict_total_under_vs_player_over" in v.reasons

    # 2. Opposing RB1 rush overs
    rb_home = PodLeg("G1", "rush_yards", "J.Cook", "BUF", "over", 74.5, "DraftKings", -110, role="RB1")
    rb_away = PodLeg("G1", "rush_yards", "D.Swift", "CHI", "over", 62.5, "DraftKings", -110, role="RB1")
    v2 = validate_pod_pair(rb_home, rb_away, override_rho=0.15)
    assert not v2.valid
    assert "conflict_opposing_rb_rush_overs" in v2.reasons

    # 3. Same-team RB1 rush over + own QB pass volume over
    rb_kc = PodLeg("G1", "rush_yards", "I.Pacheco", "KC", "over", 64.5, "FanDuel", -110, role="RB1")
    v3 = validate_pod_pair(rb_kc, qb, override_rho=0.15)
    assert not v3.valid
    assert "conflict_rb_rush_over_vs_own_pass_volume" in v3.reasons

    # 4. Same-player redundant stack (WR receptions + WR rec_yards)
    slot_yds = PodLeg("G1", "rec_yards", "R.Rice", "KC", "over", 68.5, "FanDuel", -110, role="SLOT_WR")
    v4 = validate_pod_pair(slot, slot_yds, override_rho=0.50)
    assert not v4.valid
    assert "conflict_same_player_redundant_stack" in v4.reasons

    # 5. Negative rho rejected
    v5 = validate_pod_pair(qb, slot, override_rho=-0.20)
    assert not v5.valid
    assert "negative_correlation_rejected" in v5.reasons

    # 6. Different game_id rejected
    slot_other_game = _slot_receptions(game_id="G2")
    v6 = validate_pod_pair(qb, slot_other_game)
    assert not v6.valid
    assert "different_game_ids_not_intra_game_pod" in v6.reasons


def test_bivariate_pricer_joint_beats_independent_and_deterministic():
    qb = _qb_completions(prob=0.58)
    slot = _slot_receptions(prob=0.57)
    ctx = MatchupContext(game_id="G1", opp_zone_rate=0.74, pace_tier="fast")

    r1 = price_pod_bivariate(qb, slot, sgp_american_odds=215, sgp_book="FanDuel", context=ctx, n_trials=40_000, seed=12345)
    r2 = price_pod_bivariate(qb, slot, sgp_american_odds=215, sgp_book="FanDuel", context=ctx, n_trials=40_000, seed=12345)
    assert r1 == r2
    assert r1.research_only is True
    assert r1.projection_ready is False
    assert r1.disclaimer == DISCLAIMER
    assert r1.probability_basis == "joint_bivariate_copula"
    assert r1.independent_basis_label == "independent_marginal_product_comparison_only"

    # Positive correlation => p_joint > p_independent
    assert r1.p_joint > r1.p_independent
    assert r1.correlation_boost > 0.0
    assert r1.lift_joint_over_independent > 1.0
    assert abs(r1.p_independent - r1.marginals[0] * r1.marginals[1]) < 1e-12
    assert r1.ev_per_dollar_joint > r1.ev_per_dollar_independent


def test_steep_correlation_tax_flagged():
    qb = _qb_completions(prob=0.55)
    slot = _slot_receptions(prob=0.55)
    # Independent decimal is ~1.87 * 1.91 = 3.57; +110 (2.10) is ~59% (<70%)
    res = price_pod_bivariate(qb, slot, sgp_american_odds=110, sgp_book="FanDuel", n_trials=10_000, seed=7)
    assert res.correlation_tax_ratio < 0.70
    assert any("steep_correlation_tax" in c for c in res.cautions)


def test_price_pod_from_sim_reuses_joint_trials():
    # Paired simulation trials where QB completions and Slot WR receptions move together
    sim = {
        "arrays": {"fg_home": [28, 24, 14, 31, 17, 27, 10, 34], "fg_away": [20, 21, 24, 17, 20, 24, 17, 27]},
        "player_samples": [
            {"pass_completions|KC|P.Mahomes": 27, "receptions|KC|R.Rice": 8},
            {"pass_completions|KC|P.Mahomes": 25, "receptions|KC|R.Rice": 7},
            {"pass_completions|KC|P.Mahomes": 18, "receptions|KC|R.Rice": 4},
            {"pass_completions|KC|P.Mahomes": 29, "receptions|KC|R.Rice": 9},
            {"pass_completions|KC|P.Mahomes": 20, "receptions|KC|R.Rice": 5},
            {"pass_completions|KC|P.Mahomes": 26, "receptions|KC|R.Rice": 7},
            {"pass_completions|KC|P.Mahomes": 16, "receptions|KC|R.Rice": 3},
            {"pass_completions|KC|P.Mahomes": 30, "receptions|KC|R.Rice": 8},
        ],
    }
    qb = _qb_completions()
    slot = _slot_receptions()
    res = price_pod_from_sim(sim, qb, slot, sgp_american_odds=200, sgp_book="FanDuel")
    assert res.probability_basis == "joint_sim_trials"
    assert res.n_trials == 8
    # Both hit together in 5 of 8 trials => p_joint = 5/8 = 0.625, p_independent = (5/8)*(5/8) = 0.390625
    assert math.isclose(res.p_joint, 5 / 8)
    assert math.isclose(res.p_independent, (5 / 8) ** 2)
    assert math.isclose(res.lift_joint_over_independent, 1.6)


def test_build_candidate_pods_filters_and_ranks():
    qb = _qb_completions()
    slot = _slot_receptions()
    total_under = PodLeg("G1", "total", "G1 Total", "GAME", "under", 46.5, "Pinnacle", -108, is_game_market=True)

    valid, rejected = build_candidate_pods(
        [qb, slot, total_under],
        sgp_odds_lookup=lambda a, b: (220.0, "FanDuel"),
        n_trials=10_000,
        seed=99,
    )
    assert len(valid) == 1
    assert valid[0].archetype == "zone_beater_duo"
    assert len(rejected) == 2
    assert all("conflict_total_under_vs_player_over" in r["reasons"] for r in rejected)
