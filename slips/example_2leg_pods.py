"""Runnable example demonstrating Layer 1 (2-leg pod pricer) and Layer 2 (cross-game assembler).

Run with:
    python3 -m slips.example_2leg_pods

Research only. Not validated. Not betting advice.
"""
from __future__ import annotations

from slips.pod_pricer import (
    DISCLAIMER,
    MatchupContext,
    PodLeg,
    SGPQuote,
    build_candidate_pods,
)
from slips.slip_assembler import assemble_slips


def run_example() -> dict:
    # Illustrative research-only slate across 4 games (approved books only)
    contexts = {
        "2026_W15_NE_KC": MatchupContext(
            game_id="2026_W15_NE_KC",
            opp_zone_rate=0.74,
            expected_total=46.5,
            pace_tier="fast",
            ghost6_intel_notes=("KC zone-heavy shell invites short-area slot receptions",),
        ),
        "2026_W15_BUF_CHI": MatchupContext(
            game_id="2026_W15_BUF_CHI",
            spread_favorite_team="BUF",
            favorite_spread=-6.5,
            expected_total=47.5,
            ghost6_intel_notes=("BUF favored script supports RB1 clock-control volume",),
        ),
        "2026_W15_DET_MIN": MatchupContext(
            game_id="2026_W15_DET_MIN",
            expected_total=49.5,
            pace_tier="fast",
            opp_pass_epa_allowed=0.09,
            ghost6_intel_notes=("Indoor shootout environment elevates QB TD + WR1 TD stack",),
        ),
        "2026_W15_SF_LAC": MatchupContext(
            game_id="2026_W15_SF_LAC",
            expected_total=45.5,
        ),
    }

    legs = [
        # Game 1: NFL Zone-Beater Duo (QB Pass Completions Over + Slot WR Receptions Over)
        PodLeg(
            game_id="2026_W15_NE_KC",
            market="pass_completions",
            selection="P.Mahomes",
            team="KC",
            side="over",
            line=23.5,
            book="FanDuel",
            american_odds=-115,
            role="QB1",
            marginal_prob=0.58,
        ),
        PodLeg(
            game_id="2026_W15_NE_KC",
            market="receptions",
            selection="R.Rice",
            team="KC",
            side="over",
            line=6.5,
            book="FanDuel",
            american_odds=-110,
            role="SLOT_WR",
            marginal_prob=0.57,
        ),
        # Conflicting leg in Game 1: Game Total Under (must be rejected against player overs)
        PodLeg(
            game_id="2026_W15_NE_KC",
            market="total",
            selection="NE@KC Total",
            team="GAME",
            side="under",
            line=46.5,
            book="Pinnacle",
            american_odds=-108,
            role="GAME",
            is_game_market=True,
            marginal_prob=0.50,
        ),
        # Game 2: Favorite Spread + RB1 Rush Yards Over (plus opposing RB1 rush over conflict test)
        PodLeg(
            game_id="2026_W15_BUF_CHI",
            market="spread",
            selection="BUF -6.5",
            team="BUF",
            side="home",
            line=-6.5,
            book="DraftKings",
            american_odds=-110,
            role="GAME",
            is_game_market=True,
            marginal_prob=0.55,
        ),
        PodLeg(
            game_id="2026_W15_BUF_CHI",
            market="rush_yards",
            selection="J.Cook",
            team="BUF",
            side="over",
            line=74.5,
            book="DraftKings",
            american_odds=-112,
            role="RB1",
            marginal_prob=0.57,
        ),
        PodLeg(
            game_id="2026_W15_BUF_CHI",
            market="rush_yards",
            selection="D.Swift",
            team="CHI",
            side="over",
            line=62.5,
            book="DraftKings",
            american_odds=-110,
            role="RB1",
            marginal_prob=0.53,
        ),
        # Game 3: QB Pass TDs Over + WR1 Anytime TD
        PodLeg(
            game_id="2026_W15_DET_MIN",
            market="pass_tds",
            selection="J.Goff",
            team="DET",
            side="over",
            line=1.5,
            book="BetMGM",
            american_odds=-135,
            role="QB1",
            marginal_prob=0.62,
        ),
        PodLeg(
            game_id="2026_W15_DET_MIN",
            market="anytime_td",
            selection="A.St. Brown",
            team="DET",
            side="yes",
            line=0.5,
            book="BetMGM",
            american_odds=-105,
            role="WR1",
            marginal_prob=0.54,
        ),
    ]

    # 5-leg "+1" slot: uses a distinct-game SINGLE PLAYER PROP. Whether the 5-leg +1 may instead be a
    # game line is an open question for Rico (see slips/RULES.md); the assembler flags it either way.
    five_leg_plus_one_prop = PodLeg(
        game_id="2026_W15_SEA_PHI",
        market="receptions",
        selection="J.Smith-Njigba",
        team="SEA",
        side="over",
        line=5.5,
        book="DraftKings",
        american_odds=-125,
        role="WR1",
        marginal_prob=0.60,
    )

    # Standalone extra game-line legs (spread/moneyline/total ONLY for 7-8 leg slips), each from a DISTINCT game
    standalone_extras = [
        PodLeg(
            game_id="2026_W15_SF_LAC",
            market="total",
            selection="SF@LAC Total",
            team="GAME",
            side="over",
            line=45.5,
            book="Pinnacle",
            american_odds=-105,
            role="GAME",
            is_game_market=True,
            marginal_prob=0.54,
        ),
        PodLeg(
            game_id="2026_W15_SEA_PHI",
            market="moneyline",
            selection="SEA ML",
            team="SEA",
            side="home",
            line=0.0,
            book="FanDuel",
            american_odds=-150,
            role="GAME",
            is_game_market=True,
            marginal_prob=0.58,
        ),
    ]

    # Illustrative sportsbook SGP quotes, each tagged with the book that posted it (approved books only)
    sgp_quotes = {
        ("P.Mahomes", "R.Rice"): SGPQuote(215.0, "FanDuel"),
        ("BUF -6.5", "J.Cook"): SGPQuote(245.0, "DraftKings"),
        ("J.Goff", "A.St. Brown"): SGPQuote(180.0, "BetMGM"),
    }

    def lookup_sgp(a: PodLeg, b: PodLeg) -> SGPQuote | None:
        return sgp_quotes.get((a.selection, b.selection)) or sgp_quotes.get((b.selection, a.selection))

    valid_pods, rejected = build_candidate_pods(
        legs,
        lookup_sgp,
        context_by_game=contexts,
        n_trials=50_000,
        seed=20261221,
    )

    slips_by_size = {
        5: assemble_slips(
            valid_pods,
            standalone_legs=[five_leg_plus_one_prop],
            target_legs=5,
            top_n=2,
            five_leg_plus_one="player_prop",
        ),
        6: assemble_slips(valid_pods, target_legs=6, top_n=2),
        7: assemble_slips(valid_pods, standalone_legs=standalone_extras, target_legs=7, top_n=2),
        8: assemble_slips(valid_pods, standalone_legs=standalone_extras, target_legs=8, top_n=2),
    }

    print("=" * 84)
    print(f"2-LEGS-PER-GAME CORRELATED SLIP ENGINE — {DISCLAIMER}")
    print("projection_ready = False | Approved books: FanDuel, DraftKings, Pinnacle, BetMGM")
    print("=" * 84)

    print("\n--- LAYER 1: VALIDATED 2-LEG PODS (Joint vs. Independent Comparison) ---")
    for pod in valid_pods:
        print(
            f"[{pod.game_id}] {pod.archetype} | SGP {pod.sgp_american_odds:+.0f} ({pod.sgp_decimal_odds:.2f}x) | "
            f"Joint P(A∩B)={pod.p_joint:.4f} (95% CI {pod.p_joint_wilson95[0]:.4f}-{pod.p_joint_wilson95[1]:.4f}) | "
            f"Indep P(A)*P(B)={pod.p_independent:.4f} [comparison only] | "
            f"Boost={pod.correlation_boost:+.4f} (lift={pod.lift_joint_over_independent:.3f}x) | "
            f"CorrTax={pod.correlation_tax_ratio:.1%} | SGP book={pod.sgp_book} | "
            f"EV_joint={pod.ev_per_dollar_joint:+.4f} vs EV_indep={pod.ev_per_dollar_independent:+.4f}"
        )
        print(f"   Legs: {pod.legs[0].label}  +  {pod.legs[1].label}")
        print(f"   Basis: {pod.probability_basis} [{pod.estimate_label}] | Rationale: {pod.correlation_rationale}")

    print("\n--- LAYER 1: REJECTED CONFLICT / UNALIGNED PAIRS ---")
    for item in rejected:
        print(f"[{item['game_id']}] REJECTED ({', '.join(item['reasons'])})")
        print(f"   Pair: {item['legs'][0]}  +  {item['legs'][1]}")

    print("\n--- LAYER 2: CROSS-GAME ASSEMBLED SLIPS (5, 6, 7, 8 LEGS) ---")
    for size in (5, 6, 7, 8):
        slips = slips_by_size[size]
        if not slips:
            print(f"{size}-leg: no valid slips")
            continue
        top = slips[0]
        print(
            f"{size}-leg ({top.structure_code}) | Games={', '.join(top.games)} | "
            f"Odds={top.slip_american_odds:+.0f} ({top.slip_decimal_odds:.2f}x) | "
            f"P_slip_joint={top.p_slip_joint:.4f} vs P_slip_indep={top.p_slip_independent:.4f} [comparison only] | "
            f"Boost={top.slip_correlation_boost:+.4f} (lift={top.slip_lift_joint_over_independent:.3f}x) | "
            f"EV_joint={top.ev_per_dollar_joint:+.4f} vs EV_indep={top.ev_per_dollar_independent:+.4f} | "
            f"{top.estimate_label} | {top.cross_game_independence_note}"
        )
        if top.five_leg_plus_one_note:
            print(f"   {top.five_leg_plus_one_note}")
        if top.extra_legs:
            print(f"   Extra leg(s): {' ; '.join(e.label for e in top.extra_legs)}")

    print(f"\nFooter: {DISCLAIMER} (research_only=True, projection_ready=False)")
    return {"valid_pods": valid_pods, "rejected": rejected, "slips_by_size": slips_by_size}


if __name__ == "__main__":
    run_example()
