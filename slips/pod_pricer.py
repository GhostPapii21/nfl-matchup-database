"""Layer 1: Intra-game 2-leg correlated pod simulator and pricer.

Research only. Not validated. Not betting advice.
projection_ready = False.

Architecture:
- All multi-leg NFL slips are built from validated intra-game 2-leg pods.
- Each candidate pair within one game is checked against approved-book rules
  and negative-correlation / conflict filters before simulation.
- True joint probability P(A ∩ B) is computed either:
    1) directly from paired simulation trials (reusing slips/joint.py), or
    2) via a deterministic bivariate Gaussian-copula Monte Carlo simulation
       parameterized by marginal probabilities and matchup-derived correlation rho.
- Independent product P(A) * P(B) is always reported alongside P(A ∩ B) for
  comparison ONLY and is never presented as the pod probability.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import combinations
from statistics import NormalDist
from typing import Callable, Mapping, Sequence

import numpy as np

from betmath.ev import ev_per_dollar
from betmath.odds import american_to_decimal, decimal_to_american, implied_prob
from slips.joint import GAME_KEYS, OPS, PLAYER_KINDS, Leg, game_values, joint_from_hits, leg_hits, wilson

RESEARCH_ONLY: bool = True
PROJECTION_READY: bool = False
DISCLAIMER: str = "Research only. Not validated. Not betting advice."

APPROVED_BOOKS: frozenset[str] = frozenset({"FanDuel", "DraftKings", "Pinnacle", "BetMGM"})
_APPROVED_BOOK_LOOKUP: dict[str, str] = {b.lower(): b for b in APPROVED_BOOKS}

GAME_LINE_EXTRA_MARKETS: frozenset[str] = frozenset({"spread", "moneyline", "total"})

# Standing rule (CORRELATED_LEG_RULES.md / generator_rules.json banned_markets): QB passing-yards legs stay off slips.
BANNED_MARKETS: frozenset[str] = frozenset({"pass_yards", "passing_yards", "pass_yds", "alt_passing_yards"})

# Market-name aliases used by repo price snapshots (e.g. "receiving_yards") -> internal names.
MARKET_ALIASES: dict[str, str] = {
    "receiving_yards": "rec_yards",
    "rushing_yards": "rush_yards",
    "passing_yards": "pass_yards",
    "passing_tds": "pass_tds",
    "passing_touchdowns": "pass_tds",
    "passing_completions": "pass_completions",
    "completions": "pass_completions",
}

BASIS_SIM_TRIALS: str = "EMPIRICAL_SIM_TRIALS"
BASIS_UNCALIBRATED_PRIOR: str = "UNCALIBRATED_PRIOR_ESTIMATE"
UNCALIBRATED_PRIOR_NOTE: str = (
    "UNCALIBRATED_PRIOR_ESTIMATE: bivariate copula rho is a hand-set prior with no empirical source; "
    "joint probability, boost, lift and EV are prior-based estimates, not measured values"
)


def normalize_market(market: str) -> str:
    m = market.strip().lower()
    return MARKET_ALIASES.get(m, m)


def normalize_game_id(game_id: str) -> str:
    if not isinstance(game_id, str) or not game_id.strip():
        raise ValueError("game_id must be a non-empty string")
    return game_id.strip().upper()


def is_banned_market(leg: "PodLeg") -> bool:
    return leg.market in BANNED_MARKETS


@dataclass(frozen=True)
class SGPQuote:
    """A same-game-parlay price for a 2-leg pod, tagged with the book that posted it (approved books only)."""

    american_odds: float
    book: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "book", normalize_approved_book(self.book))
        american_to_decimal(self.american_odds)
GAME_MARKETS: frozenset[str] = frozenset({"spread", "moneyline", "total", "team_total", "home_pts", "away_pts", "home_margin"})

PASSING_VOLUME_MARKETS: frozenset[str] = frozenset(
    {"pass_completions", "pass_attempts", "team_pass_attempts", "pass_yards", "pass_tds"}
)
RECEIVING_MARKETS: frozenset[str] = frozenset({"receptions", "rec_yards", "anytime_td"})
RUSHING_MARKETS: frozenset[str] = frozenset({"rush_yards", "rush_attempts", "anytime_td"})
SAME_PLAYER_REDUNDANT_MARKETS: frozenset[str] = frozenset(
    {"rec_yards", "receptions", "anytime_td", "rush_yards", "rush_attempts", "pass_yards", "pass_completions", "pass_attempts", "pass_tds"}
)

_STD_NORMAL = NormalDist(0.0, 1.0)


def normalize_approved_book(book: str) -> str:
    """Validate and canonicalize an approved sportsbook name.

    Approved books only: FanDuel, DraftKings, Pinnacle, BetMGM.
    Prediction markets (e.g. Kalshi) and unapproved books are rejected.
    """
    if not isinstance(book, str) or not book.strip():
        raise ValueError("book must be a non-empty string")
    canonical = _APPROVED_BOOK_LOOKUP.get(book.strip().lower())
    if canonical is None:
        raise ValueError(
            f"unapproved book {book!r}; approved books are {sorted(APPROVED_BOOKS)}"
        )
    return canonical


@dataclass(frozen=True)
class PodLeg:
    """Single candidate leg inside a game pod or standalone slot."""

    game_id: str
    market: str
    selection: str
    team: str
    side: str
    line: float
    book: str
    american_odds: float
    role: str = ""
    is_game_market: bool = False
    marginal_prob: float | None = None
    sim_kind: str | None = None
    sim_key: str | None = None
    op: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "game_id", normalize_game_id(self.game_id))
        canonical_book = normalize_approved_book(self.book)
        object.__setattr__(self, "book", canonical_book)
        object.__setattr__(self, "market", normalize_market(self.market))
        object.__setattr__(self, "side", self.side.strip().lower())
        object.__setattr__(self, "role", self.role.strip().upper())
        # Validate American odds early via betmath
        american_to_decimal(self.american_odds)
        if self.side not in {"over", "under", "home", "away", "yes", "no"}:
            raise ValueError(f"unsupported side {self.side!r}")
        if self.marginal_prob is not None:
            p = float(self.marginal_prob)
            if not (0.0 < p < 1.0):
                raise ValueError(f"marginal_prob must be in (0, 1), got {self.marginal_prob!r}")
        if self.op is not None and self.op not in OPS:
            raise ValueError(f"unknown op {self.op!r}")
        if self.market in GAME_MARKETS and not self.is_game_market:
            object.__setattr__(self, "is_game_market", True)

    @property
    def decimal_odds(self) -> float:
        return american_to_decimal(self.american_odds)

    @property
    def implied_probability(self) -> float:
        return implied_prob(self.american_odds)

    @property
    def is_over_like(self) -> bool:
        return self.side in {"over", "yes"}

    @property
    def is_under_like(self) -> bool:
        return self.side in {"under", "no"}

    @property
    def is_player_prop(self) -> bool:
        return not self.is_game_market

    @property
    def label(self) -> str:
        return (
            f"{self.game_id} | {self.selection} {self.market} "
            f"{self.side} {self.line:g} ({self.book} {self.american_odds:+.0f})"
        )


@dataclass(frozen=True)
class MatchupContext:
    """Structured game/matchup context used to score and calibrate pod correlation.

    Draws from recent performance, offensive/defensive team stats, game script
    tendencies (pace, favorite/trailing volume, scheme matchups), and existing
    Ghost6 matchup intelligence notes.
    """

    game_id: str
    opp_zone_rate: float | None = None
    opp_pass_epa_allowed: float | None = None
    expected_total: float | None = None
    pace_tier: str = "neutral"  # "fast", "neutral", "slow"
    spread_favorite_team: str | None = None
    favorite_spread: float | None = None
    trailing_pass_boost: float = 0.0
    ghost6_intel_notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "game_id", normalize_game_id(self.game_id))


@dataclass(frozen=True)
class PodValidationResult:
    """Result of checking whether two legs form a valid correlated 2-leg pod."""

    valid: bool
    archetype: str
    reasons: tuple[str, ...] = ()
    estimated_rho: float = 0.0
    cautions: tuple[str, ...] = ()


@dataclass(frozen=True)
class PodPricingResult:
    """Layer 1 output for a validated intra-game 2-leg pod."""

    game_id: str
    legs: tuple[PodLeg, PodLeg]
    archetype: str
    correlation_rationale: str
    n_trials: int
    p_joint: float
    p_joint_wilson95: tuple[float, float]
    p_independent: float
    correlation_boost: float
    lift_joint_over_independent: float | None
    rho_used: float | None
    sgp_decimal_odds: float
    sgp_american_odds: float
    sgp_implied_prob: float
    independent_decimal_odds: float
    correlation_tax_ratio: float
    ev_per_dollar_joint: float
    ev_per_dollar_independent: float
    edge_joint_vs_sgp_implied: float
    marginals: tuple[float, float]
    probability_basis: str
    independent_basis_label: str = "independent_marginal_product_comparison_only"
    cautions: tuple[str, ...] = ()
    estimate_label: str = BASIS_UNCALIBRATED_PRIOR
    sgp_book: str = ""
    research_only: bool = RESEARCH_ONLY
    projection_ready: bool = PROJECTION_READY
    disclaimer: str = DISCLAIMER

    def to_summary_dict(self) -> dict:
        return {
            "game_id": self.game_id,
            "legs": [leg.label for leg in self.legs],
            "archetype": self.archetype,
            "correlation_rationale": self.correlation_rationale,
            "probability_basis": self.probability_basis,
            "estimate_label": self.estimate_label,
            "sgp_book": self.sgp_book,
            "independent_basis_label": self.independent_basis_label,
            "p_joint": round(self.p_joint, 6),
            "p_joint_wilson95": [round(self.p_joint_wilson95[0], 6), round(self.p_joint_wilson95[1], 6)],
            "p_independent_comparison_only": round(self.p_independent, 6),
            "correlation_boost": round(self.correlation_boost, 6),
            "lift_joint_over_independent": (
                round(self.lift_joint_over_independent, 4)
                if self.lift_joint_over_independent is not None
                else None
            ),
            "sgp_american_odds": round(self.sgp_american_odds, 1),
            "sgp_decimal_odds": round(self.sgp_decimal_odds, 4),
            "sgp_implied_prob": round(self.sgp_implied_prob, 6),
            "correlation_tax_ratio": round(self.correlation_tax_ratio, 4),
            "ev_per_dollar_joint": round(self.ev_per_dollar_joint, 6),
            "ev_per_dollar_independent_comparison_only": round(self.ev_per_dollar_independent, 6),
            "edge_joint_vs_sgp_implied": round(self.edge_joint_vs_sgp_implied, 6),
            "cautions": list(self.cautions),
            "research_only": self.research_only,
            "projection_ready": self.projection_ready,
            "disclaimer": self.disclaimer,
        }


def _same_team(a: PodLeg, b: PodLeg) -> bool:
    return bool(a.team and b.team and a.team.upper() == b.team.upper())


def _opposing_teams(a: PodLeg, b: PodLeg) -> bool:
    return bool(a.team and b.team and a.team.upper() != b.team.upper())


def _is_rb_role(leg: PodLeg) -> bool:
    return leg.role.startswith("RB") or leg.market in {"rush_yards", "rush_attempts"}


def _is_qb_role(leg: PodLeg) -> bool:
    return leg.role.startswith("QB") or leg.market in {"pass_completions", "pass_attempts", "pass_yards", "pass_tds"}


def _is_slot_wr(leg: PodLeg) -> bool:
    return leg.role in {"SLOT_WR", "SLOT", "WR_SLOT"}


def _is_primary_receiver(leg: PodLeg) -> bool:
    return leg.role in {"WR1", "WR2", "SLOT_WR", "SLOT", "WR_SLOT", "TE1", "R1"} or leg.market in {"receptions", "rec_yards"}


def check_leg_pair_conflicts(leg_a: PodLeg, leg_b: PodLeg) -> list[str]:
    """Return all conflict/unalignment reason codes between two same-game legs."""
    reasons: list[str] = []

    # Standing passing-yards ban: hard rejection, never bypassed by a manual rho.
    for leg in (leg_a, leg_b):
        if is_banned_market(leg):
            reasons.append("banned_passing_yards_leg")
            break

    if leg_a.game_id != leg_b.game_id:
        reasons.append("different_game_ids_not_intra_game_pod")
        return reasons

    # Identical or duplicate leg
    if (
        leg_a.market == leg_b.market
        and leg_a.selection.strip().lower() == leg_b.selection.strip().lower()
        and leg_a.side == leg_b.side
        and math.isclose(leg_a.line, leg_b.line)
    ):
        reasons.append("duplicate_leg")

    # Mutually exclusive same market & selection on opposite sides
    if (
        leg_a.market == leg_b.market
        and leg_a.selection.strip().lower() == leg_b.selection.strip().lower()
        and leg_a.side != leg_b.side
    ):
        reasons.append("mutually_exclusive_opposite_sides")

    # Opposing game spread / moneyline legs in same game
    if (
        leg_a.market in {"spread", "moneyline"}
        and leg_b.market in {"spread", "moneyline"}
        and _opposing_teams(leg_a, leg_b)
    ):
        reasons.append("conflicting_opposing_game_sides")

    # Standing rule + C5: NEVER pair game-total UNDER with same-game player OVER
    for first, second in ((leg_a, leg_b), (leg_b, leg_a)):
        if first.market == "total" and first.is_under_like and second.is_player_prop and second.is_over_like:
            reasons.append("conflict_total_under_vs_player_over")
            break

    # Team-total UNDER + same-team player OVER
    for first, second in ((leg_a, leg_b), (leg_b, leg_a)):
        if (
            first.market == "team_total"
            and first.is_under_like
            and second.is_player_prop
            and second.is_over_like
            and _same_team(first, second)
        ):
            reasons.append("conflict_team_total_under_vs_player_over")
            break

    # C4: Opposing RBs both Over on rushing yards/attempts
    if (
        leg_a.market in {"rush_yards", "rush_attempts"}
        and leg_b.market in {"rush_yards", "rush_attempts"}
        and leg_a.is_over_like
        and leg_b.is_over_like
        and _opposing_teams(leg_a, leg_b)
    ):
        reasons.append("conflict_opposing_rb_rush_overs")

    # C1 / C2: RB1 rush over + own team pass volume / QB pass volume over
    for first, second in ((leg_a, leg_b), (leg_b, leg_a)):
        if (
            first.market in {"rush_yards", "rush_attempts"}
            and first.is_over_like
            and second.market in PASSING_VOLUME_MARKETS
            and second.is_over_like
            and _same_team(first, second)
        ):
            reasons.append("conflict_rb_rush_over_vs_own_pass_volume")
            break

    # Same-player redundant stack (e.g. WR1 rec_yards + WR1 receptions priced twice)
    if (
        leg_a.is_player_prop
        and leg_b.is_player_prop
        and leg_a.selection.strip().lower() == leg_b.selection.strip().lower()
        and leg_a.market in SAME_PLAYER_REDUNDANT_MARKETS
        and leg_b.market in SAME_PLAYER_REDUNDANT_MARKETS
    ):
        reasons.append("conflict_same_player_redundant_stack")

    return reasons


def classify_pod_archetype(
    leg_a: PodLeg,
    leg_b: PodLeg,
    context: MatchupContext | None = None,
) -> tuple[str, float, list[str]]:
    """Identify high-signal positive-correlation archetype and estimate copula rho.

    Returns (archetype_name, estimated_rho, cautions).
    """
    cautions: list[str] = []

    for first, second in ((leg_a, leg_b), (leg_b, leg_a)):
        # 1. NFL Zone-Beater Duo: QB Pass Completions Over + Slot WR Receptions Over
        if (
            _same_team(first, second)
            and first.market == "pass_completions"
            and first.is_over_like
            and second.market == "receptions"
            and second.is_over_like
            and _is_slot_wr(second)
        ):
            rho = 0.42
            if context is not None:
                if context.opp_zone_rate is not None and context.opp_zone_rate >= 0.65:
                    rho += min(0.10, (context.opp_zone_rate - 0.65) * 0.5 + 0.04)
                if context.pace_tier == "fast":
                    rho += 0.03
                if context.trailing_pass_boost > 0:
                    rho += min(0.04, context.trailing_pass_boost * 0.05)
            return ("zone_beater_duo", round(min(rho, 0.65), 4), cautions)

        # 2. QB Pass TDs Over + WR1/Slot/TE Anytime TD (CORRELATED_LEG_RULES lift 1.501)
        if (
            _same_team(first, second)
            and first.market == "pass_tds"
            and first.is_over_like
            and second.market == "anytime_td"
            and second.is_over_like
            and _is_primary_receiver(second)
        ):
            rho = 0.44
            if context is not None and context.expected_total is not None and context.expected_total >= 47.0:
                rho += 0.04
            return ("qb_td_wr_td", round(min(rho, 0.65), 4), cautions)

        # 3. QB + Primary Receiver stack (completions/yards/TDs + receptions/rec_yards)
        if (
            _same_team(first, second)
            and _is_qb_role(first)
            and first.market in PASSING_VOLUME_MARKETS
            and first.is_over_like
            and _is_primary_receiver(second)
            and second.market in RECEIVING_MARKETS
            and second.is_over_like
        ):
            rho = 0.36
            if context is not None:
                if context.opp_pass_epa_allowed is not None and context.opp_pass_epa_allowed > 0.05:
                    rho += 0.04
                if context.pace_tier == "fast":
                    rho += 0.03
            return ("qb_wr1_stack", round(min(rho, 0.60), 4), cautions)

        # 4. Favorite Spread/ML + RB1 Rush Yards Over (CORRELATED_LEG_RULES lift 1.117)
        if (
            _same_team(first, second)
            and first.market in {"spread", "moneyline"}
            and second.market in {"rush_yards", "rush_attempts"}
            and second.is_over_like
            and _is_rb_role(second)
        ):
            if not _is_favored_side(first, context):
                cautions.append(
                    f"favorite_rb_not_confirmed: {first.selection} is not confirmed as the favored side; not labeled favorite_rb_script"
                )
                continue
            rho = 0.24
            if context is not None and context.spread_favorite_team:
                if context.spread_favorite_team.upper() == second.team.upper():
                    rho += 0.05
                    if context.favorite_spread is not None and context.favorite_spread <= -3.0:
                        rho += 0.03
            return ("favorite_rb_script", round(min(rho, 0.45), 4), cautions)

        # 5. Shootout Game Total Over + QB/WR passing/receiving Over (lift ~1.235)
        if (
            first.market == "total"
            and first.is_over_like
            and second.is_player_prop
            and second.is_over_like
            and (second.market in PASSING_VOLUME_MARKETS or second.market in RECEIVING_MARKETS)
        ):
            rho = 0.28
            if context is not None and context.expected_total is not None and context.expected_total >= 48.0:
                rho += 0.04
            return ("shootout_pass_stack", round(min(rho, 0.48), 4), cautions)

    return ("unclassified_pair", 0.0, cautions)


def _is_favored_side(leg: PodLeg, context: MatchupContext | None) -> bool:
    """True only when the spread/ML leg's team is actually favored.

    Spread: the team's own spread line must be negative (< 0).
    Moneyline: negative American odds mean favored; otherwise fall back to context.spread_favorite_team.
    """
    if leg.market == "spread":
        return leg.line < 0
    if leg.market == "moneyline":
        if leg.american_odds < 0:
            return True
        if context is not None and context.spread_favorite_team:
            return context.spread_favorite_team.strip().upper() == leg.team.strip().upper() and leg.american_odds <= 100
        return False
    return False


def validate_pod_pair(
    leg_a: PodLeg,
    leg_b: PodLeg,
    context: MatchupContext | None = None,
    override_rho: float | None = None,
    min_positive_rho: float = 0.05,
) -> PodValidationResult:
    """Validate whether two legs form an eligible positive-correlation 2-leg pod."""
    reasons = check_leg_pair_conflicts(leg_a, leg_b)
    archetype, est_rho, cautions = classify_pod_archetype(leg_a, leg_b, context=context)

    rho = est_rho if override_rho is None else float(override_rho)
    if not (-0.99 < rho < 0.99):
        reasons.append("rho_out_of_bounds")
    elif rho < 0.0:
        reasons.append("negative_correlation_rejected")
    elif rho < min_positive_rho:
        reasons.append("insufficient_positive_correlation")

    return PodValidationResult(
        valid=len(reasons) == 0,
        archetype=archetype if override_rho is None or archetype != "unclassified_pair" else "custom_positive_pair",
        reasons=tuple(reasons),
        estimated_rho=rho,
        cautions=tuple(cautions),
    )


def sim_leg_hits(sim: dict, leg: PodLeg) -> np.ndarray:
    """Boolean per-trial hit mask for one PodLeg.

    Spread and moneyline legs are graded from the leg's own team perspective:
      * home spread L: hit iff (home_pts - away_pts) + L > 0
      * away spread L: hit iff (away_pts - home_pts) + L > 0
      * home ML: hit iff home_pts > away_pts ; away ML: hit iff away_pts > home_pts
    Pushes (spread lands exactly) and ties (moneyline) are NOT hits.
    Spread/ML legs must declare side "home" or "away".
    Other game legs (total, team points, margin) and player legs use slips/joint.py semantics.
    """
    if leg.is_game_market and leg.market in {"spread", "moneyline"}:
        if leg.side not in {"home", "away"}:
            raise ValueError(f"{leg.market} leg must use side 'home' or 'away', got {leg.side!r}")
        h = np.asarray(sim["arrays"]["fg_home"], dtype=float)
        a = np.asarray(sim["arrays"]["fg_away"], dtype=float)
        team_margin = (h - a) if leg.side == "home" else (a - h)
        if leg.market == "moneyline":
            return team_margin > 0
        return team_margin + float(leg.line) > 0

    if leg.is_game_market:
        key = leg.sim_key or leg.market
        if key not in GAME_KEYS:
            raise ValueError(f"unsupported game sim key {key!r}; expected one of {GAME_KEYS}")
        return OPS[_infer_op(leg)](game_values(sim["arrays"], key), leg.line)

    kind = leg.sim_kind or leg.market
    key = leg.sim_key or f"{leg.team}|{leg.selection}"
    if kind in PLAYER_KINDS:
        return leg_hits(sim, [Leg(kind, key, _infer_op(leg), leg.line)])[:, 0]
    full = f"{kind}|{key}"
    samples = sim["player_samples"]
    if not any(full in t for t in samples):
        raise KeyError(f"{full} never appears in simulation player_samples; refusing to treat as 0")
    vals = np.array([float(t.get(full, 0.0)) for t in samples], dtype=float)
    return OPS[_infer_op(leg)](vals, leg.line)


def _sim_leg_values(sim: dict, leg: PodLeg) -> np.ndarray:
    """Extract per-trial values for a PodLeg from a simulation output dictionary.

    Reuses slips/joint.py for standard game/player keys and supports extended
    player_samples stat keys (e.g. pass_completions|TEAM|player, receptions|TEAM|player).
    """
    if leg.is_game_market:
        key = leg.sim_key or leg.market
        if key not in GAME_KEYS:
            raise ValueError(f"unsupported game sim key {key!r}; expected one of {GAME_KEYS}")
        return game_values(sim["arrays"], key)

    kind = leg.sim_kind or leg.market
    key = leg.sim_key or f"{leg.team}|{leg.selection}"
    if kind in PLAYER_KINDS:
        return leg_hits(sim, [Leg(kind, key, ">=", -1e18)])[:, 0]  # unreachable helper guard

    full = f"{kind}|{key}"
    samples = sim["player_samples"]
    if not any(full in trial for trial in samples):
        raise KeyError(f"{full} never appears in simulation player_samples; refusing to treat as 0")
    return np.array([float(trial.get(full, 0.0)) for trial in samples], dtype=float)


def _infer_op(leg: PodLeg) -> str:
    if leg.op is not None:
        return leg.op
    if leg.is_over_like:
        return ">"
    if leg.is_under_like:
        return "<"
    return ">="


def _build_pricing_result(
    *,
    leg_a: PodLeg,
    leg_b: PodLeg,
    validation: PodValidationResult,
    hits: np.ndarray,
    sgp_american_odds: float,
    rho_used: float | None,
    probability_basis: str,
    context: MatchupContext | None,
    sgp_book: str,
) -> PodPricingResult:
    stats = joint_from_hits(hits)
    p_joint = float(stats["p_joint"])
    p_ind = float(stats["p_independent"])
    marginals = (float(stats["marginals"][0]), float(stats["marginals"][1]))

    sgp_dec = american_to_decimal(sgp_american_odds)
    sgp_imp = implied_prob(sgp_american_odds)
    ind_dec = leg_a.decimal_odds * leg_b.decimal_odds
    tax_ratio = sgp_dec / ind_dec

    cautions = list(validation.cautions)
    estimate_label = BASIS_SIM_TRIALS if probability_basis == "joint_sim_trials" else BASIS_UNCALIBRATED_PRIOR
    if estimate_label == BASIS_UNCALIBRATED_PRIOR:
        cautions.append(UNCALIBRATED_PRIOR_NOTE)
        if validation.archetype == "zone_beater_duo":
            cautions.append(
                "zone_beater_duo is not in CORRELATED_LEG_RULES.md; its rho prior is uncalibrated until measured walk-forward"
            )
    if tax_ratio < 0.70:
        cautions.append(
            f"steep_correlation_tax: SGP decimal {sgp_dec:.3f} is {tax_ratio:.1%} of independent {ind_dec:.3f} (<70%)"
        )

    ev_joint = ev_per_dollar(p_joint, sgp_american_odds)
    ev_ind = ev_per_dollar(p_ind, sgp_american_odds)

    rationale_parts = [f"archetype={validation.archetype}"]
    if rho_used is not None:
        rationale_parts.append(f"rho={rho_used:.3f}")
    if context is not None:
        if context.opp_zone_rate is not None:
            rationale_parts.append(f"opp_zone_rate={context.opp_zone_rate:.0%}")
        if context.pace_tier != "neutral":
            rationale_parts.append(f"pace={context.pace_tier}")
        if context.ghost6_intel_notes:
            rationale_parts.append(f"intel={context.ghost6_intel_notes[0]}")

    return PodPricingResult(
        game_id=leg_a.game_id,
        legs=(leg_a, leg_b),
        archetype=validation.archetype,
        correlation_rationale="; ".join(rationale_parts),
        n_trials=int(stats["n_trials"]),
        p_joint=p_joint,
        p_joint_wilson95=tuple(stats["p_joint_wilson95"]),
        p_independent=p_ind,
        correlation_boost=p_joint - p_ind,
        lift_joint_over_independent=stats["lift_joint_over_independent"],
        rho_used=rho_used,
        sgp_decimal_odds=sgp_dec,
        sgp_american_odds=float(sgp_american_odds),
        sgp_implied_prob=sgp_imp,
        independent_decimal_odds=ind_dec,
        correlation_tax_ratio=tax_ratio,
        ev_per_dollar_joint=ev_joint,
        ev_per_dollar_independent=ev_ind,
        edge_joint_vs_sgp_implied=p_joint - sgp_imp,
        marginals=marginals,
        probability_basis=probability_basis,
        cautions=tuple(cautions),
        estimate_label=estimate_label,
        sgp_book=sgp_book,
    )


def price_pod_from_sim(
    sim: dict,
    leg_a: PodLeg,
    leg_b: PodLeg,
    sgp_american_odds: float,
    *,
    sgp_book: str,
    context: MatchupContext | None = None,
    override_rho: float | None = None,
    min_positive_rho: float = 0.05,
) -> PodPricingResult:
    """Layer 1 direct sim-trial pricing: reuse paired simulation trials (EMPIRICAL_SIM_TRIALS).

    sgp_book is required and must be an approved book (FanDuel, DraftKings, Pinnacle, BetMGM).
    """
    book = normalize_approved_book(sgp_book)
    validation = validate_pod_pair(
        leg_a, leg_b, context=context, override_rho=override_rho, min_positive_rho=min_positive_rho
    )
    if not validation.valid:
        raise ValueError(f"invalid pod pair: {', '.join(validation.reasons)}")

    hits = np.column_stack([sim_leg_hits(sim, leg_a), sim_leg_hits(sim, leg_b)])

    return _build_pricing_result(
        leg_a=leg_a,
        leg_b=leg_b,
        validation=validation,
        hits=hits,
        sgp_american_odds=sgp_american_odds,
        rho_used=None,
        probability_basis="joint_sim_trials",
        context=context,
        sgp_book=book,
    )


def price_pod_bivariate(
    leg_a: PodLeg,
    leg_b: PodLeg,
    sgp_american_odds: float,
    *,
    sgp_book: str,
    rho: float | None = None,
    context: MatchupContext | None = None,
    n_trials: int = 50_000,
    seed: int = 20261221,
    min_positive_rho: float = 0.05,
) -> PodPricingResult:
    """Layer 1 bivariate Gaussian-copula Monte Carlo pod simulator.

    Simulates n_trials correlated latent standard normal pairs (Z_A, Z_B) with
    correlation rho, thresholds each at Phi^{-1}(p_i) so marginals match each
    leg's model probability, and computes P(A ∩ B), correlation boost, lift,
    correlation tax ratio, and EV vs the sportsbook SGP price.
    """
    if n_trials <= 0:
        raise ValueError(f"n_trials must be positive, got {n_trials}")
    book = normalize_approved_book(sgp_book)

    validation = validate_pod_pair(
        leg_a, leg_b, context=context, override_rho=rho, min_positive_rho=min_positive_rho
    )
    if not validation.valid:
        raise ValueError(f"invalid pod pair: {', '.join(validation.reasons)}")

    p_a = leg_a.marginal_prob if leg_a.marginal_prob is not None else leg_a.implied_probability
    p_b = leg_b.marginal_prob if leg_b.marginal_prob is not None else leg_b.implied_probability
    if not (0.0 < p_a < 1.0 and 0.0 < p_b < 1.0):
        raise ValueError(f"marginal probabilities must lie in (0, 1): {(p_a, p_b)}")

    rho_val = validation.estimated_rho
    rng = np.random.default_rng(seed)
    z1 = rng.standard_normal(n_trials)
    z2 = rng.standard_normal(n_trials)
    x_a = z1
    x_b = rho_val * z1 + math.sqrt(max(0.0, 1.0 - rho_val * rho_val)) * z2

    thresh_a = _STD_NORMAL.inv_cdf(p_a)
    thresh_b = _STD_NORMAL.inv_cdf(p_b)
    hits = np.column_stack((x_a <= thresh_a, x_b <= thresh_b))

    return _build_pricing_result(
        leg_a=leg_a,
        leg_b=leg_b,
        validation=validation,
        hits=hits,
        sgp_american_odds=sgp_american_odds,
        rho_used=rho_val,
        probability_basis="joint_bivariate_copula",
        context=context,
        sgp_book=book,
    )


def _parse_sgp_quote(value) -> tuple[float | None, str | None, str | None]:
    """Return (american_odds, book, error_reason). Quotes must carry an approved book."""
    if value is None:
        return None, None, "missing_sgp_quote"
    if isinstance(value, SGPQuote):
        return float(value.american_odds), value.book, None
    if isinstance(value, Mapping):
        odds = value.get("american_odds", value.get("odds"))
        book = value.get("book", value.get("sgp_book"))
    elif isinstance(value, tuple) and len(value) == 2:
        odds, book = value
    else:
        return None, None, "missing_sgp_book"
    if odds is None:
        return None, None, "missing_sgp_quote"
    if book is None:
        return None, None, "missing_sgp_book"
    try:
        book = normalize_approved_book(book)
    except ValueError:
        return None, None, f"unapproved_sgp_book:{book}"
    return float(odds), book, None


def build_candidate_pods(
    legs: Sequence[PodLeg],
    sgp_odds_lookup,
    *,
    sim_by_game: Mapping[str, dict] | None = None,
    context_by_game: Mapping[str, MatchupContext] | None = None,
    n_trials: int = 50_000,
    seed: int = 20261221,
    min_positive_rho: float = 0.05,
    min_ev: float | None = None,
) -> tuple[list[PodPricingResult], list[dict]]:
    """Scan intra-game leg pairs, filter conflicts, price valid 2-leg pods, and return (valid, rejected)."""
    by_game: dict[str, list[PodLeg]] = {}
    for leg in legs:
        by_game.setdefault(leg.game_id, []).append(leg)

    valid_pods: list[PodPricingResult] = []
    rejected: list[dict] = []
    sim_norm = {normalize_game_id(k): v for k, v in (sim_by_game or {}).items()}
    ctx_norm = {normalize_game_id(k): v for k, v in (context_by_game or {}).items()}

    for game_idx, (game_id, game_legs) in enumerate(sorted(by_game.items())):
        ctx = ctx_norm.get(game_id) if context_by_game else None
        sim = sim_norm.get(game_id) if sim_by_game else None

        for pair_idx, (leg_a, leg_b) in enumerate(combinations(game_legs, 2)):
            validation = validate_pod_pair(leg_a, leg_b, context=ctx, min_positive_rho=min_positive_rho)
            if not validation.valid:
                rejected.append(
                    {
                        "game_id": game_id,
                        "legs": [leg_a.label, leg_b.label],
                        "reasons": list(validation.reasons),
                    }
                )
                continue

            if callable(sgp_odds_lookup):
                raw_quote = sgp_odds_lookup(leg_a, leg_b)
            else:
                raw_quote = sgp_odds_lookup.get((leg_a.label, leg_b.label))
                if raw_quote is None:
                    raw_quote = sgp_odds_lookup.get((leg_b.label, leg_a.label))
            sgp_odds, sgp_book, quote_error = _parse_sgp_quote(raw_quote)
            if quote_error is not None:
                rejected.append(
                    {
                        "game_id": game_id,
                        "legs": [leg_a.label, leg_b.label],
                        "reasons": [quote_error],
                    }
                )
                continue

            if sim is not None:
                priced = price_pod_from_sim(
                    sim,
                    leg_a,
                    leg_b,
                    sgp_odds,
                    sgp_book=sgp_book,
                    context=ctx,
                    min_positive_rho=min_positive_rho,
                )
            else:
                priced = price_pod_bivariate(
                    leg_a,
                    leg_b,
                    sgp_odds,
                    sgp_book=sgp_book,
                    context=ctx,
                    n_trials=n_trials,
                    seed=seed + game_idx * 1009 + pair_idx,
                    min_positive_rho=min_positive_rho,
                )

            if min_ev is not None and priced.ev_per_dollar_joint < min_ev:
                rejected.append(
                    {
                        "game_id": game_id,
                        "legs": [leg_a.label, leg_b.label],
                        "reasons": [f"below_min_ev ({priced.ev_per_dollar_joint:.4f} < {min_ev:.4f})"],
                    }
                )
                continue

            valid_pods.append(priced)

    valid_pods.sort(key=lambda p: p.ev_per_dollar_joint, reverse=True)
    return valid_pods, rejected
