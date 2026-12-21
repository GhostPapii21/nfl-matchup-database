"""Unit tests for Layer 2: slips/slip_assembler.py (2-legs-per-game hard constraint)."""
import math
import pytest

from slips.example_2leg_pods import run_example
from slips.pod_pricer import DISCLAIMER, PodLeg, price_pod_bivariate
from slips.slip_assembler import assemble_slips, score_assembled_slip, validate_slip_structure


def _make_pod(game_id: str, team: str, sgp_odds: float = 215.0, prob_a: float = 0.58, prob_b: float = 0.57):
    qb = PodLeg(
        game_id=game_id,
        market="pass_completions",
        selection=f"QB_{team}",
        team=team,
        side="over",
        line=23.5,
        book="FanDuel",
        american_odds=-115,
        role="QB1",
        marginal_prob=prob_a,
    )
    slot = PodLeg(
        game_id=game_id,
        market="receptions",
        selection=f"SLOT_{team}",
        team=team,
        side="over",
        line=6.5,
        book="FanDuel",
        american_odds=-110,
        role="SLOT_WR",
        marginal_prob=prob_b,
    )
    return price_pod_bivariate(qb, slot, sgp_american_odds=sgp_odds, sgp_book="FanDuel", n_trials=20_000, seed=42)


def test_5_6_7_8_leg_structures_and_joint_vs_independent_math():
    p1 = _make_pod("G1", "KC", sgp_odds=220)
    p2 = _make_pod("G2", "BUF", sgp_odds=230)
    p3 = _make_pod("G3", "DET", sgp_odds=210)

    extra_total_g4 = PodLeg(
        "G4", "total", "G4 Total", "GAME", "over", 46.5, "Pinnacle", -105, is_game_market=True, marginal_prob=0.55
    )
    extra_ml_g4 = PodLeg(
        "G4", "moneyline", "SF ML", "SF", "away", 0.0, "DraftKings", -120, is_game_market=True, marginal_prob=0.58
    )

    # 5-leg = 2+2+1 across 3 distinct games
    slips_5 = assemble_slips([p1, p2, p3], standalone_legs=[extra_total_g4], target_legs=5, top_n=5)
    assert len(slips_5) == 3
    top5 = slips_5[0]
    assert top5.structure_code == "2+2+1"
    assert len(top5.pods) == 2 and len(top5.extra_legs) == 1
    assert len(set(top5.games)) == 3
    assert top5.p_slip_joint > top5.p_slip_independent
    assert top5.research_only is True and top5.projection_ready is False
    assert top5.disclaimer == DISCLAIMER

    # 6-leg = 2+2+2 across 3 distinct games
    slips_6 = assemble_slips([p1, p2, p3], target_legs=6, top_n=5)
    assert len(slips_6) == 1
    top6 = slips_6[0]
    assert top6.structure_code == "2+2+2"
    assert math.isclose(top6.p_slip_joint, p1.p_joint * p2.p_joint * p3.p_joint)
    assert math.isclose(top6.p_slip_independent, p1.p_independent * p2.p_independent * p3.p_independent)
    assert top6.ev_per_dollar_joint > top6.ev_per_dollar_independent

    # 7-leg = 2+2+2 + 1 game line only
    slips_7 = assemble_slips([p1, p2, p3], standalone_legs=[extra_total_g4, extra_ml_g4], target_legs=7, top_n=5)
    assert len(slips_7) == 2
    assert slips_7[0].structure_code == "2+2+2+1(game_line)"
    assert slips_7[0].ev_per_dollar_joint >= slips_7[1].ev_per_dollar_joint

    # 8-leg = 2+2+2 + 2 game lines only
    extra_ml_g5 = PodLeg(
        "G5", "moneyline", "SEA ML", "SEA", "home", 0.0, "DraftKings", -150, is_game_market=True, marginal_prob=0.58
    )
    slips_8 = assemble_slips([p1, p2, p3], standalone_legs=[extra_total_g4, extra_ml_g5], target_legs=8, top_n=5)
    assert len(slips_8) == 1
    assert slips_8[0].structure_code == "2+2+2+2(game_lines)"


def test_7_and_8_leg_reject_third_player_prop():
    p1 = _make_pod("G1", "KC")
    p2 = _make_pod("G2", "BUF")
    p3 = _make_pod("G3", "DET")

    third_prop_same_game = PodLeg(
        "G1", "rec_yards", "T.Kelce", "KC", "over", 54.5, "FanDuel", -110, role="TE1", marginal_prob=0.55
    )
    third_prop_other_game = PodLeg(
        "G4", "rush_yards", "C.McCaffrey", "SF", "over", 82.5, "FanDuel", -110, role="RB1", marginal_prob=0.55
    )

    v_same = validate_slip_structure([p1, p2, p3], [third_prop_same_game], target_legs=7)
    assert not v_same.valid
    assert any("extra_leg_must_be_spread_ml_or_total_only" in r for r in v_same.reasons)
    assert any("exceeds_max_2_player_props_in_game" in r for r in v_same.reasons)

    v_other = validate_slip_structure([p1, p2, p3], [third_prop_other_game], target_legs=7)
    assert not v_other.valid
    assert any("extra_leg_must_be_spread_ml_or_total_only" in r for r in v_other.reasons)

    # assemble_slips also filters out non-game-line extras for 7-leg slips
    assert assemble_slips([p1, p2, p3], standalone_legs=[third_prop_same_game, third_prop_other_game], target_legs=7) == []


def test_overlapping_pod_games_and_total_under_conflict_rejected():
    p1a = _make_pod("G1", "KC")
    p1b = _make_pod("G1", "NE")
    p2 = _make_pod("G2", "BUF")
    p3 = _make_pod("G3", "DET")

    v_overlap = validate_slip_structure([p1a, p1b, p2], [], target_legs=6)
    assert not v_overlap.valid
    assert any("overlapping_pod_game" in r for r in v_overlap.reasons)

    # Extra game-total UNDER in G1 conflicts with G1 player OVER pod
    g1_total_under = PodLeg(
        "G1", "total", "G1 Total", "GAME", "under", 46.5, "Pinnacle", -108, is_game_market=True, marginal_prob=0.52
    )
    v_conflict = validate_slip_structure([p1a, p2, p3], [g1_total_under], target_legs=7)
    assert not v_conflict.valid
    # Stricter after Ghost6 vet: an extra leg may not share a game with a pod at all (not jointly priced)
    assert any("extra_leg_shares_game_with_pod_not_jointly_priced" in r for r in v_conflict.reasons)

    with pytest.raises(ValueError):
        score_assembled_slip([p1a, p2, p3], [g1_total_under], target_legs=7)


def test_example_script_smoke(capsys):
    out = run_example()
    captured = capsys.readouterr().out
    assert DISCLAIMER in captured
    assert "zone_beater_duo" in captured
    assert "conflict_total_under_vs_player_over" in captured
    assert "conflict_opposing_rb_rush_overs" in captured
    assert len(out["valid_pods"]) == 3
    for size in (5, 6, 7, 8):
        assert len(out["slips_by_size"][size]) >= 1
