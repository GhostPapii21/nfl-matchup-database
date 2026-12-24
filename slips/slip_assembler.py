"""Layer 2: Cross-game portfolio optimizer for 2-legs-per-game correlated slips.

Research only. Not validated. Not betting advice.
projection_ready = False.

Hard structural constraints:
- 5-leg slip: 2 + 2 + 1 across 3 distinct games (two 2-leg pods + 1 standalone leg from a 3rd game).
- 6-leg slip: 2 + 2 + 2 across 3 distinct games (three 2-leg pods from 3 distinct games).
- 7-leg slip: 2 + 2 + 2 + 1 (three 2-leg pods from 3 distinct games + 1 extra leg that may ONLY
  be a game spread, moneyline, or game total — NEVER a 3rd player prop in any game).
- 8-leg slip: 2 + 2 + 2 + 1 + 1 (three 2-leg pods from 3 distinct games + 2 extra legs that may
  ONLY be game spread, moneyline, or game total — NEVER a 3rd player prop in any game).

Cross-game math:
- Each validated 2-leg pod from a distinct game is treated as an independent super-leg across games.
- Slip joint probability multiplies each pod's Layer 1 true joint probability P(A ∩ B) across
  distinct games (and any extra game-line leg probability).
- Slip independent comparison multiplies each pod's independent product P(A)*P(B) alongside it,
  strictly labeled as comparison only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import combinations
from typing import Sequence

from betmath.ev import ev_per_dollar
from betmath.odds import decimal_to_american
from slips.pod_pricer import (
    DISCLAIMER,
    GAME_LINE_EXTRA_MARKETS,
    PROJECTION_READY,
    RESEARCH_ONLY,
    PodLeg,
    PodPricingResult,
    check_leg_pair_conflicts,
    is_banned_market,
    normalize_game_id,
)

# Rico's call pending: may the 5-leg "+1" slot be a game line (spread/ML/total), or must it be a single player prop?
# Default keeps the prior behavior (either allowed) but every 5-leg slip carries five_leg_plus_one_note.
FIVE_LEG_PLUS_ONE_ALLOWED: frozenset[str] = frozenset({"any", "player_prop", "game_line"})
FIVE_LEG_PLUS_ONE_OPEN_QUESTION = (
    "OPEN_QUESTION_FOR_RICO: 5-leg '+1' slot type (single player prop vs game line) is not settled; "
)

SUPPORTED_TARGET_LEGS: frozenset[int] = frozenset({5, 6, 7, 8})


@dataclass(frozen=True)
class SlipValidationResult:
    valid: bool
    reasons: tuple[str, ...] = ()
    structure_code: str = ""
    cross_game_independence_note: str = ""
    five_leg_plus_one_note: str = ""


@dataclass(frozen=True)
class AssembledSlip:
    """Layer 2 output: ranked multi-leg slip built from 2-leg pods."""

    target_legs: int
    structure_code: str
    pods: tuple[PodPricingResult, ...]
    extra_legs: tuple[PodLeg, ...]
    games: tuple[str, ...]
    p_slip_joint: float
    p_slip_independent: float
    slip_correlation_boost: float
    slip_lift_joint_over_independent: float | None
    slip_decimal_odds: float
    slip_american_odds: float
    slip_implied_prob: float
    ev_per_dollar_joint: float
    ev_per_dollar_independent: float
    edge_joint_vs_implied: float
    probability_basis: str = "cross_game_product_of_intra_game_joint_pods"
    independent_basis_label: str = "cross_game_product_of_independent_marginals_comparison_only"
    cross_game_independence_note: str = "all_components_from_distinct_games"
    five_leg_plus_one_note: str = ""
    estimate_label: str = ""
    research_only: bool = RESEARCH_ONLY
    projection_ready: bool = PROJECTION_READY
    disclaimer: str = DISCLAIMER

    def to_summary_dict(self) -> dict:
        return {
            "target_legs": self.target_legs,
            "structure_code": self.structure_code,
            "games": list(self.games),
            "pods": [
                {
                    "game_id": p.game_id,
                    "archetype": p.archetype,
                    "legs": [l.label for l in p.legs],
                    "p_joint": round(p.p_joint, 6),
                    "p_independent_comparison_only": round(p.p_independent, 6),
                    "sgp_american_odds": round(p.sgp_american_odds, 1),
                }
                for p in self.pods
            ],
            "extra_legs": [l.label for l in self.extra_legs],
            "probability_basis": self.probability_basis,
            "independent_basis_label": self.independent_basis_label,
            "cross_game_independence_note": self.cross_game_independence_note,
            "five_leg_plus_one_note": self.five_leg_plus_one_note,
            "estimate_label": self.estimate_label,
            "p_slip_joint": round(self.p_slip_joint, 6),
            "p_slip_independent_comparison_only": round(self.p_slip_independent, 6),
            "slip_correlation_boost": round(self.slip_correlation_boost, 6),
            "slip_lift_joint_over_independent": (
                round(self.slip_lift_joint_over_independent, 4)
                if self.slip_lift_joint_over_independent is not None
                else None
            ),
            "slip_american_odds": round(self.slip_american_odds, 1),
            "slip_decimal_odds": round(self.slip_decimal_odds, 4),
            "slip_implied_prob": round(self.slip_implied_prob, 6),
            "ev_per_dollar_joint": round(self.ev_per_dollar_joint, 6),
            "ev_per_dollar_independent_comparison_only": round(self.ev_per_dollar_independent, 6),
            "edge_joint_vs_implied": round(self.edge_joint_vs_implied, 6),
            "research_only": self.research_only,
            "projection_ready": self.projection_ready,
            "disclaimer": self.disclaimer,
        }


def validate_slip_structure(
    pods: Sequence[PodPricingResult],
    extra_legs: Sequence[PodLeg],
    target_legs: int,
    *,
    five_leg_plus_one: str = "any",
) -> SlipValidationResult:
    """Enforce the 2-legs-per-game architecture and conflict rules for 5–8 leg slips."""
    reasons: list[str] = []

    if target_legs not in SUPPORTED_TARGET_LEGS:
        return SlipValidationResult(
            valid=False,
            reasons=(f"unsupported_target_legs:{target_legs}",),
        )
    if five_leg_plus_one not in FIVE_LEG_PLUS_ONE_ALLOWED:
        raise ValueError(f"five_leg_plus_one must be one of {sorted(FIVE_LEG_PLUS_ONE_ALLOWED)}")

    expected_pods = 2 if target_legs == 5 else 3
    expected_extras = target_legs - expected_pods * 2

    if len(pods) != expected_pods:
        reasons.append(f"expected_{expected_pods}_pods_got_{len(pods)}")
    if len(extra_legs) != expected_extras:
        reasons.append(f"expected_{expected_extras}_extra_legs_got_{len(extra_legs)}")

    # Standing passing-yards ban on every leg in the slip
    for pod in pods:
        for leg in pod.legs:
            if is_banned_market(leg):
                reasons.append(f"banned_passing_yards_leg:{leg.selection}")
    for extra in extra_legs:
        if is_banned_market(extra):
            reasons.append(f"banned_passing_yards_leg:{extra.selection}")

    # Pods must each contain exactly 2 legs and come from distinct games
    pod_games: list[str] = []
    player_prop_count_by_game: dict[str, int] = {}
    pod_by_game: dict[str, PodPricingResult] = {}

    for pod in pods:
        if len(pod.legs) != 2:
            reasons.append(f"pod_must_have_exactly_2_legs:{pod.game_id}")
        pod_gid = normalize_game_id(pod.game_id)
        if pod_gid in pod_by_game:
            reasons.append(f"overlapping_pod_game:{pod_gid}")
        pod_games.append(pod_gid)
        pod_by_game[pod_gid] = pod
        for leg in pod.legs:
            if normalize_game_id(leg.game_id) != pod_gid:
                reasons.append(f"pod_leg_game_mismatch:{pod_gid}:{leg.game_id}")
            if leg.is_player_prop:
                player_prop_count_by_game[pod_gid] = player_prop_count_by_game.get(pod_gid, 0) + 1

    # Extra-leg rules by slip size
    five_note = ""
    for extra in extra_legs:
        extra_gid = normalize_game_id(extra.game_id)
        if extra.is_player_prop:
            player_prop_count_by_game[extra_gid] = player_prop_count_by_game.get(extra_gid, 0) + 1

        # Every extra multiplier must come from a game not already used by a pod, so the
        # cross-game product never treats same-game legs as independent.
        if extra_gid in pod_by_game:
            if target_legs == 5:
                reasons.append(f"five_leg_extra_must_be_from_distinct_3rd_game:{extra_gid}")
            else:
                reasons.append(f"extra_leg_shares_game_with_pod_not_jointly_priced:{extra_gid}")

        if target_legs == 5:
            # 5-leg = 2 + 2 + 1 across 3 distinct games. Whether the +1 may be a game line is Rico's call.
            kind = "player_prop" if extra.is_player_prop else f"game_line:{extra.market}"
            five_note = FIVE_LEG_PLUS_ONE_OPEN_QUESTION + f"this slip's +1 is {kind}"
            if five_leg_plus_one == "player_prop" and not extra.is_player_prop:
                reasons.append(f"five_leg_plus_one_must_be_player_prop:{extra.market}")
            elif five_leg_plus_one == "game_line" and (
                not extra.is_game_market or extra.market not in GAME_LINE_EXTRA_MARKETS
            ):
                reasons.append(f"five_leg_plus_one_must_be_game_line:{extra.market}")
        elif target_legs in {7, 8}:
            # 7–8 leg slips: extra leg(s) may ONLY be game spread, moneyline, or total
            if not extra.is_game_market or extra.market not in GAME_LINE_EXTRA_MARKETS:
                reasons.append(
                    f"extra_leg_must_be_spread_ml_or_total_only:{extra.market}"
                )

    # 8-leg slips: the two extra legs must come from distinct games (no unpriced same-game dependence)
    for leg_a, leg_b in combinations(extra_legs, 2):
        if normalize_game_id(leg_a.game_id) == normalize_game_id(leg_b.game_id):
            reasons.append(f"extra_legs_must_be_from_distinct_games:{normalize_game_id(leg_a.game_id)}")

    # Hard cap: NEVER more than 2 player props in any single game
    for gid, count in player_prop_count_by_game.items():
        if count > 2:
            reasons.append(f"exceeds_max_2_player_props_in_game:{gid}:{count}")

    structure_code = {5: "2+2+1", 6: "2+2+2", 7: "2+2+2+1(game_line)", 8: "2+2+2+2(game_lines)"}[target_legs]
    ind_note = "all_components_from_distinct_games"

    return SlipValidationResult(
        valid=len(reasons) == 0,
        reasons=tuple(reasons),
        structure_code=structure_code,
        cross_game_independence_note=ind_note,
        five_leg_plus_one_note=five_note,
    )


def _extra_leg_prob(leg: PodLeg) -> float:
    return leg.marginal_prob if leg.marginal_prob is not None else leg.implied_probability


def score_assembled_slip(
    pods: Sequence[PodPricingResult],
    extra_legs: Sequence[PodLeg],
    target_legs: int,
    *,
    five_leg_plus_one: str = "any",
) -> AssembledSlip:
    """Validate and compute cross-game joint vs independent EV for one slip."""
    validation = validate_slip_structure(pods, extra_legs, target_legs, five_leg_plus_one=five_leg_plus_one)
    if not validation.valid:
        raise ValueError(f"invalid slip structure: {', '.join(validation.reasons)}")

    p_joint = 1.0
    p_ind = 1.0
    dec_odds = 1.0

    for pod in pods:
        p_joint *= pod.p_joint
        p_ind *= pod.p_independent
        dec_odds *= pod.sgp_decimal_odds

    for extra in extra_legs:
        p_e = _extra_leg_prob(extra)
        p_joint *= p_e
        p_ind *= p_e
        dec_odds *= extra.decimal_odds

    american = decimal_to_american(dec_odds)
    implied = 1.0 / dec_odds
    ev_joint = ev_per_dollar(p_joint, american)
    ev_ind = ev_per_dollar(p_ind, american)
    lift = (p_joint / p_ind) if p_ind > 0 else None

    games = tuple(dict.fromkeys([normalize_game_id(p.game_id) for p in pods] + [normalize_game_id(e.game_id) for e in extra_legs]))
    labels = {pod.estimate_label for pod in pods}
    if labels == {"EMPIRICAL_SIM_TRIALS"}:
        estimate_label = "EMPIRICAL_SIM_TRIALS"
    elif "UNCALIBRATED_PRIOR_ESTIMATE" in labels:
        estimate_label = "UNCALIBRATED_PRIOR_ESTIMATE (at least one pod priced from hand-set rho prior)"
    else:
        estimate_label = "+".join(sorted(labels))

    return AssembledSlip(
        target_legs=target_legs,
        structure_code=validation.structure_code,
        pods=tuple(pods),
        extra_legs=tuple(extra_legs),
        games=games,
        p_slip_joint=p_joint,
        p_slip_independent=p_ind,
        slip_correlation_boost=p_joint - p_ind,
        slip_lift_joint_over_independent=lift,
        slip_decimal_odds=dec_odds,
        slip_american_odds=american,
        slip_implied_prob=implied,
        ev_per_dollar_joint=ev_joint,
        ev_per_dollar_independent=ev_ind,
        edge_joint_vs_implied=p_joint - implied,
        cross_game_independence_note=validation.cross_game_independence_note,
        five_leg_plus_one_note=validation.five_leg_plus_one_note,
        estimate_label=estimate_label,
    )


def assemble_slips(
    pods: Sequence[PodPricingResult],
    *,
    standalone_legs: Sequence[PodLeg] = (),
    target_legs: int = 6,
    top_n: int = 10,
    min_ev: float | None = None,
    allow_extra_in_pod_game: bool = False,
    five_leg_plus_one: str = "any",
) -> list[AssembledSlip]:
    """Layer 2 optimizer: assemble and rank highest-EV cross-game slips without overlapping pod games."""
    if target_legs not in SUPPORTED_TARGET_LEGS:
        raise ValueError(f"target_legs must be in {sorted(SUPPORTED_TARGET_LEGS)}, got {target_legs}")
    if top_n <= 0:
        raise ValueError(f"top_n must be positive, got {top_n}")

    expected_pods = 2 if target_legs == 5 else 3
    expected_extras = target_legs - expected_pods * 2

    # Pre-filter standalone legs for 7-8 leg slips to spread/moneyline/total ONLY
    if target_legs in {7, 8}:
        eligible_extras = [
            leg
            for leg in standalone_legs
            if leg.is_game_market and leg.market in GAME_LINE_EXTRA_MARKETS
        ]
    else:
        eligible_extras = list(standalone_legs)

    assembled: list[AssembledSlip] = []

    for pod_combo in combinations(pods, expected_pods):
        pod_game_ids = {normalize_game_id(p.game_id) for p in pod_combo}
        if len(pod_game_ids) != expected_pods:
            continue

        if expected_extras == 0:
            slip = score_assembled_slip(pod_combo, (), target_legs)
            if min_ev is None or slip.ev_per_dollar_joint >= min_ev:
                assembled.append(slip)
            continue

        for extra_combo in combinations(eligible_extras, expected_extras):
            extra_games = [normalize_game_id(e.game_id) for e in extra_combo]
            if len(set(extra_games)) != len(extra_games):
                continue
            if not allow_extra_in_pod_game and any(g in pod_game_ids for g in extra_games):
                continue
            validation = validate_slip_structure(
                pod_combo, extra_combo, target_legs, five_leg_plus_one=five_leg_plus_one
            )
            if not validation.valid:
                continue
            slip = score_assembled_slip(pod_combo, extra_combo, target_legs, five_leg_plus_one=five_leg_plus_one)
            if min_ev is None or slip.ev_per_dollar_joint >= min_ev:
                assembled.append(slip)

    assembled.sort(key=lambda s: (s.ev_per_dollar_joint, s.p_slip_joint), reverse=True)
    return assembled[:top_n]
