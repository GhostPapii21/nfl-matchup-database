"""Regression tests for every Ghost6 vet blocker and smaller bug on the 2-leg pod architecture.

Research only. Not validated. Not betting advice.
"""
import math

import numpy as np
import pytest

from slips.pod_pricer import (
    SGPQuote,
    MatchupContext,
    PodLeg,
    build_candidate_pods,
    price_pod_bivariate,
    price_pod_from_sim,
    sim_leg_hits,
    validate_pod_pair,
)
from slips.slip_assembler import assemble_slips, validate_slip_structure


def qb(game="G1", team="KC", book="FanDuel", market="pass_completions"):
    return PodLeg(game, market, "QB_" + team, team, "over", 23.5, book, -115, role="QB1", marginal_prob=0.58)


def slot(game="G1", team="KC", book="FanDuel"):
    return PodLeg(game, "receptions", "SLOT_" + team, team, "over", 6.5, book, -110, role="SLOT_WR", marginal_prob=0.57)


def pod(game, team="KC"):
    return price_pod_bivariate(qb(game, team), slot(game, team), 215, sgp_book="FanDuel", n_trials=10_000, seed=5)


# ---------------- Blocker 1: passing-yards ban ----------------
@pytest.mark.parametrize("market", ["pass_yards", "passing_yards", "alt_passing_yards"])
def test_blocker1_passing_yards_leg_rejected(market):
    q = PodLeg("G1", market, "QB_KC", "KC", "over", 250.5, "FanDuel", -115, role="QB1", marginal_prob=0.55)
    wr = PodLeg("G1", "receiving_yards", "WR1_KC", "KC", "over", 70.5, "FanDuel", -110, role="WR1", marginal_prob=0.55)
    v = validate_pod_pair(q, wr)
    assert not v.valid and "banned_passing_yards_leg" in v.reasons
    with pytest.raises(ValueError, match="banned_passing_yards_leg"):
        price_pod_bivariate(q, wr, 250, sgp_book="FanDuel", n_trials=1000)


def test_blocker1_passing_yards_ban_not_bypassed_by_manual_rho():
    q = PodLeg("G1", "passing_yards", "QB_KC", "KC", "over", 250.5, "FanDuel", -115, role="QB1")
    wr = PodLeg("G1", "rec_yards", "WR1_KC", "KC", "over", 70.5, "FanDuel", -110, role="WR1")
    v = validate_pod_pair(q, wr, override_rho=0.6)
    assert not v.valid and "banned_passing_yards_leg" in v.reasons


def test_blocker1_passing_yards_extra_leg_rejected_in_assembler():
    pods = [pod("G1", "KC"), pod("G2", "BUF")]
    extra = PodLeg("G3", "passing_yards", "QB_X", "X", "over", 240.5, "DraftKings", -110, marginal_prob=0.5)
    v = validate_slip_structure(pods, [extra], 5)
    assert not v.valid and any("banned_passing_yards_leg" in r for r in v.reasons)


def test_market_aliases_normalized():
    assert PodLeg("G1", "receiving_yards", "A", "KC", "over", 1.5, "FanDuel", -110).market == "rec_yards"
    assert PodLeg("G1", "rushing_yards", "A", "KC", "over", 1.5, "FanDuel", -110).market == "rush_yards"


# ---------------- Blocker 2: sim-trial spread / ML grading ----------------
# 10 synthetic trials: (home, away)
_H = np.array([24, 20, 27, 17, 21, 30, 13, 23, 28, 16], dtype=float)
_A = np.array([20, 23, 24, 17, 14, 31, 20, 23, 17, 19], dtype=float)
# margins home: +4, -3, +3, 0, +7, -1, -7, 0, +11, -3


def _sim():
    return {
        "arrays": {"fg_home": _H, "fg_away": _A},
        "player_samples": [{"receptions|H|SLOT_H": float(x)} for x in [7, 5, 8, 6, 9, 4, 3, 7, 8, 6]],
    }


def test_blocker2_home_spread_graded_from_home_perspective():
    m = _H - _A
    leg = PodLeg("G1", "spread", "H -3.5", "H", "home", -3.5, "DraftKings", -110, is_game_market=True)
    hits = sim_leg_hits(_sim(), leg)
    assert hits.sum() == int((m > 3.5).sum()) == 3
    assert not math.isclose(hits.mean(), float((m >= -3.5).mean()))  # the old inverted grading


def test_blocker2_away_spread_graded_from_away_perspective():
    m = _A - _H
    leg = PodLeg("G1", "spread", "A +3.5", "A", "away", 3.5, "DraftKings", -110, is_game_market=True)
    hits = sim_leg_hits(_sim(), leg)
    assert hits.sum() == int((m + 3.5 > 0).sum()) == 7
    dog = PodLeg("G1", "spread", "A +2.5", "A", "away", 2.5, "DraftKings", -110, is_game_market=True)
    assert sim_leg_hits(_sim(), dog).sum() == int((m + 2.5 > 0).sum())


def test_blocker2_spread_push_is_not_a_hit():
    leg = PodLeg("G1", "spread", "H -3", "H", "home", -3.0, "DraftKings", -110, is_game_market=True)
    m = _H - _A
    assert sim_leg_hits(_sim(), leg).sum() == int((m > 3).sum())
    assert (m == 3).sum() == 1  # one push exists and is excluded


def test_blocker2_moneyline_ties_are_not_wins():
    home = PodLeg("G1", "moneyline", "H ML", "H", "home", 0.0, "FanDuel", -150, is_game_market=True)
    away = PodLeg("G1", "moneyline", "A ML", "A", "away", 0.0, "FanDuel", 130, is_game_market=True)
    hh, ah = sim_leg_hits(_sim(), home), sim_leg_hits(_sim(), away)
    assert hh.sum() == int((_H > _A).sum()) == 4
    assert ah.sum() == int((_A > _H).sum()) == 4
    assert (hh & ah).sum() == 0 and (hh | ah).sum() == 8  # 2 ties counted for neither side


def test_blocker2_spread_requires_home_or_away_side():
    leg = PodLeg("G1", "spread", "H -3.5", "H", "over", -3.5, "DraftKings", -110, is_game_market=True)
    with pytest.raises(ValueError, match="home"):
        sim_leg_hits(_sim(), leg)


def test_blocker2_price_pod_from_sim_spread_marginal_exact():
    sp = PodLeg("G1", "spread", "H -3.5", "H", "home", -3.5, "DraftKings", -110, is_game_market=True)
    rb = PodLeg("G1", "receptions", "SLOT_H", "H", "over", 6.5, "DraftKings", -110, role="SLOT_WR")
    r = price_pod_from_sim(_sim(), sp, rb, 240, sgp_book="DraftKings", override_rho=0.2)
    assert math.isclose(r.marginals[0], 0.3)
    assert r.estimate_label == "EMPIRICAL_SIM_TRIALS"


# ---------------- Blocker 3: 5-leg +1 slot flag (Rico's call) ----------------
def test_blocker3_five_leg_plus_one_flag_and_note():
    pods = [pod("G1", "KC"), pod("G2", "BUF"), pod("G3", "DET")]
    gl = PodLeg("G4", "total", "G4 Total", "GAME", "over", 45.5, "Pinnacle", -105, is_game_market=True, marginal_prob=0.52)
    pp = PodLeg("G4", "receptions", "WR_X", "X", "over", 4.5, "FanDuel", -120, role="WR1", marginal_prob=0.58)
    # default "any": both allowed, but flagged as open question
    v_gl = validate_slip_structure(pods[:2], [gl], 5)
    assert v_gl.valid and "OPEN_QUESTION_FOR_RICO" in v_gl.five_leg_plus_one_note and "game_line" in v_gl.five_leg_plus_one_note
    # strict player-prop mode rejects a game line in the +1 slot
    v_strict = validate_slip_structure(pods[:2], [gl], 5, five_leg_plus_one="player_prop")
    assert not v_strict.valid and any("five_leg_plus_one_must_be_player_prop" in r for r in v_strict.reasons)
    slips = assemble_slips(pods, standalone_legs=[pp, gl], target_legs=5, five_leg_plus_one="player_prop")
    assert slips and all(s.extra_legs[0].is_player_prop for s in slips)
    assert all("OPEN_QUESTION_FOR_RICO" in s.five_leg_plus_one_note for s in slips)
    with pytest.raises(ValueError):
        validate_slip_structure(pods[:2], [gl], 5, five_leg_plus_one="bogus")


# ---------------- Blocker 4: uncalibrated prior labeling ----------------
def test_blocker4_bivariate_labeled_uncalibrated_prior():
    r = price_pod_bivariate(qb(), slot(), 215, sgp_book="FanDuel", n_trials=5000)
    assert r.estimate_label == "UNCALIBRATED_PRIOR_ESTIMATE"
    assert any("UNCALIBRATED_PRIOR_ESTIMATE" in c for c in r.cautions)
    assert any("zone_beater_duo is not in CORRELATED_LEG_RULES.md" in c for c in r.cautions)
    assert r.to_summary_dict()["estimate_label"] == "UNCALIBRATED_PRIOR_ESTIMATE"
    s = assemble_slips([pod("G1"), pod("G2", "BUF"), pod("G3", "DET")], target_legs=6)
    assert s[0].estimate_label.startswith("UNCALIBRATED_PRIOR_ESTIMATE")


# ---------------- Smaller bug: 8-leg extras must be distinct games ----------------
def test_small_extra_legs_same_game_rejected():
    pods = [pod("G1"), pod("G2", "BUF"), pod("G3", "DET")]
    t = PodLeg("G4", "total", "G4 Total", "GAME", "over", 45.5, "Pinnacle", -105, is_game_market=True, marginal_prob=0.52)
    ml = PodLeg("G4", "moneyline", "X ML", "X", "home", 0.0, "FanDuel", -150, is_game_market=True, marginal_prob=0.58)
    v = validate_slip_structure(pods, [t, ml], 8)
    assert not v.valid and any("extra_legs_must_be_from_distinct_games" in r for r in v.reasons)
    assert assemble_slips(pods, standalone_legs=[t, ml], target_legs=8) == []


def test_small_extra_leg_sharing_pod_game_rejected():
    pods = [pod("G1"), pod("G2", "BUF"), pod("G3", "DET")]
    t = PodLeg("g1", "total", "G1 Total", "GAME", "over", 45.5, "Pinnacle", -105, is_game_market=True, marginal_prob=0.52)
    v = validate_slip_structure(pods, [t], 7)
    assert not v.valid and any("extra_leg_shares_game_with_pod_not_jointly_priced" in r for r in v.reasons)


# ---------------- Smaller bug: manual rho never bypasses conflicts ----------------
@pytest.mark.parametrize(
    "a,b,reason",
    [
        (PodLeg("G1", "receptions", "R.Rice", "KC", "over", 6.5, "FanDuel", -110),
         PodLeg("G1", "rec_yards", "R.Rice", "KC", "over", 60.5, "FanDuel", -110), "conflict_same_player_redundant_stack"),
        (PodLeg("G1", "team_total", "KC TT", "KC", "under", 23.5, "FanDuel", -110, is_game_market=True),
         PodLeg("G1", "receptions", "R.Rice", "KC", "over", 6.5, "FanDuel", -110), "conflict_team_total_under_vs_player_over"),
        (PodLeg("G1", "total", "G1 Total", "GAME", "under", 45.5, "Pinnacle", -110, is_game_market=True),
         PodLeg("G1", "receptions", "R.Rice", "KC", "over", 6.5, "FanDuel", -110), "conflict_total_under_vs_player_over"),
        (PodLeg("G1", "rush_yards", "RB_A", "KC", "over", 60.5, "FanDuel", -110, role="RB1"),
         PodLeg("G1", "rush_yards", "RB_B", "BUF", "over", 60.5, "FanDuel", -110, role="RB1"), "conflict_opposing_rb_rush_overs"),
        (PodLeg("G1", "rush_yards", "RB_A", "KC", "over", 60.5, "FanDuel", -110, role="RB1"),
         PodLeg("G1", "pass_completions", "QB_KC", "KC", "over", 22.5, "FanDuel", -110, role="QB1"), "conflict_rb_rush_over_vs_own_pass_volume"),
    ],
)
def test_small_manual_rho_never_bypasses_conflicts(a, b, reason):
    v = validate_pod_pair(a, b, override_rho=0.7)
    assert not v.valid and reason in v.reasons
    with pytest.raises(ValueError):
        price_pod_bivariate(a, b, 250, sgp_book="FanDuel", rho=0.7, n_trials=1000)


# ---------------- Smaller bug: favorite + RB only when actually favored ----------------
def test_small_underdog_not_labeled_favorite_rb():
    dog = PodLeg("G1", "spread", "NE +6.5", "NE", "away", 6.5, "DraftKings", -110, is_game_market=True)
    rb = PodLeg("G1", "rush_yards", "RB_NE", "NE", "over", 55.5, "DraftKings", -110, role="RB1")
    v = validate_pod_pair(dog, rb)
    assert v.archetype != "favorite_rb_script"
    assert any("favorite_rb_not_confirmed" in c for c in v.cautions)
    fav = PodLeg("G1", "spread", "BUF -6.5", "BUF", "home", -6.5, "DraftKings", -110, is_game_market=True)
    rb2 = PodLeg("G1", "rush_yards", "RB_BUF", "BUF", "over", 70.5, "DraftKings", -110, role="RB1")
    assert validate_pod_pair(fav, rb2).archetype == "favorite_rb_script"
    dog_ml = PodLeg("G1", "moneyline", "NE ML", "NE", "away", 0.0, "DraftKings", 240, is_game_market=True)
    assert validate_pod_pair(dog_ml, rb).archetype != "favorite_rb_script"
    fav_ml = PodLeg("G1", "moneyline", "BUF ML", "BUF", "home", 0.0, "DraftKings", -300, is_game_market=True)
    assert validate_pod_pair(fav_ml, rb2).archetype == "favorite_rb_script"


# ---------------- Smaller bug: game_id case normalization ----------------
def test_small_game_id_case_normalized_everywhere():
    a = qb("g1")
    b = slot(" G1 ")
    assert a.game_id == b.game_id == "G1"
    assert validate_pod_pair(a, b).valid
    assert MatchupContext(game_id="g1").game_id == "G1"
    p_lower = pod("g1")
    p_upper = pod("G1", "NE")
    v = validate_slip_structure([p_lower, p_upper, pod("G2")], [], 6)
    assert not v.valid and any("overlapping_pod_game" in r for r in v.reasons)


# ---------------- Smaller bug: SGP quote book validation ----------------
@pytest.mark.parametrize("bad", ["Kalshi", "BetRivers", "Circa", "bet365", "Polymarket"])
def test_small_sgp_quote_unapproved_book_rejected(bad):
    with pytest.raises(ValueError):
        SGPQuote(215, bad)
    with pytest.raises(ValueError):
        price_pod_bivariate(qb(), slot(), 215, sgp_book=bad, n_trials=1000)
    with pytest.raises(TypeError):
        price_pod_bivariate(qb(), slot(), 215, n_trials=1000)  # sgp_book is required
    valid, rejected = build_candidate_pods([qb(), slot()], lambda a, b: (215.0, bad), n_trials=1000)
    assert valid == [] and any(r["reasons"][0].startswith("unapproved_sgp_book") for r in rejected)


def test_small_sgp_quote_without_book_rejected_and_with_book_accepted():
    valid, rejected = build_candidate_pods([qb(), slot()], lambda a, b: 215.0, n_trials=1000)
    assert valid == [] and rejected[0]["reasons"] == ["missing_sgp_book"]
    valid, _ = build_candidate_pods([qb(), slot()], lambda a, b: SGPQuote(215.0, "fanduel"), n_trials=1000)
    assert len(valid) == 1 and valid[0].sgp_book == "FanDuel"
    valid, _ = build_candidate_pods([qb(), slot()], lambda a, b: {"american_odds": 215.0, "book": "BetMGM"}, n_trials=1000)
    assert len(valid) == 1 and valid[0].sgp_book == "BetMGM"
