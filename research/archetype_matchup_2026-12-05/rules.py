"""The matchup call for a receiver's FanDuel receiving-yards line, from archetype + defense.

Rules are ordered; the first that fires wins. Each carries the backtest evidence it rests on (2026 wk8-12 FanDuel
main lines; dev wk8-10 / held-out wk11-12 over-hit rates). Rules 1-2 were checked across both halves, the receptions market
and the alt ladders. Rules 3-4 are smaller-sample within-archetype patterns: treat them as leans, not locks.
"""
from __future__ import annotations

import math

HI_PASS_YDS = 250        # opponent passing yards allowed per game (top fifth of defenses)
LANE_SOFT, LANE_TOUGH = 0.52, -0.28   # top / bottom third of lane softness z (main_rows wk8-12)


def nan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def matchup_call(arch: str, line: float, season_avg: float, d_pass_yds_pg: float, lane_z: float,
                 cov_fit: float = float("nan")) -> tuple[str, str, str]:
    """cov_fit is accepted for the sheet but no rule uses it: a SHORT x good-coverage-fit rule added nothing beyond R3 (13 rows, 38%).
    Return (call, rule_id, plain-words reason). call in UNDER_LEAN / SKIP_OVER / OVER_OK / OVER_LEAN / AGREE / NO_PROFILE."""
    if arch not in ("ALPHA", "DEEP", "MID", "SHORT"):
        return "NO_PROFILE", "none", "Not enough targets yet this season for a profile."
    if not nan(d_pass_yds_pg) and d_pass_yds_pg >= HI_PASS_YDS:
        return ("UNDER_LEAN", "R1_hi_yds_def",
                f"Defense gives up {d_pass_yds_pg:.0f} pass yds a game, and FanDuel already raises lines against defenses like this "
                "by more than they deserve. Overs vs these defenses hit 33% (30% / 36% in the two halves), alt rungs lost at every step, "
                "unders hit 64% on two-sided lines.")
    below_avg = not nan(season_avg) and season_avg > 0 and line <= 0.9 * season_avg
    if arch == "ALPHA":
        return ("OVER_OK", "R2_alpha",
                "Volume alpha. Never take his under: alpha unders lost 26% (CI clear of zero). Overs hit 56%.")
    if arch == "SHORT" and below_avg:
        return ("OVER_LEAN", "R3_short_below_avg",
                f"Short/YAC possession guy with the line ({line:g}) 10%+ under his average ({season_avg:.0f}). For this type a low line "
                "is usually too low: overs hit 60% (66% / 55% in the two halves).")
    if arch == "MID" and not nan(lane_z) and lane_z >= LANE_SOFT:
        return ("OVER_LEAN", "R4_mid_soft_lane",
                "Intermediate No. 2 against a defense that's soft in his lane (yds per target allowed). Overs hit 61% (59% / 62%).")
    if arch == "MID" and not nan(lane_z) and lane_z <= LANE_TOUGH:
        return ("SKIP_OVER", "R4_mid_tough_lane",
                "Intermediate No. 2 against a defense that's tough in his lane. Overs hit 41% (44% / 39%) and every alt rung lost.")
    if arch == "DEEP":
        why = (f"The line is under his average ({season_avg:.0f}), but deep receivers' averages ride on a few long catches. " if below_avg else "")
        return ("AGREE", "R5_deep",
                why + "Deep / boom-bust receivers' overs hit only 46% at the main line, and a line under their season average did "
                "not help (overs 50%). Take FanDuel's number or pass; only chase his upside when the engine says STEP UP.")
    return "AGREE", "R6_default", "No archetype x defense pattern applies. Go with the engine read."
