"""Sharp money / public ticket scoring layer for Phase 5 decision verification.

Identifies when the public is heavy on one side but money and/or the line
disagree (classic sharp vs public divergence). Outputs a confirmation score
and explicitly names the sharp side when divergence exists.

Does not alter opportunity budgets or MC trial distributions. Use as a
post-simulation filter / edge-threshold adjustment.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass
class SharpScore:
    game: str
    public_side: str
    ticket_pct_public: float
    money_pct_public: float
    money_gap_on_public: float
    rlm_flag: bool
    key_number_flag: bool
    public_aligned: bool
    sharp_side: str
    confirmation_score: int
    recommendation: str
    notes: str


def _opposite(side: str) -> str:
    if not side:
        return "opposite"
    token = side.split()[0].upper()
    mapping = {
        "DET": "ATL", "ATL": "DET",
        "WAS": "TEN", "TEN": "WAS",
        "DEN": "MIA", "MIA": "DEN",
        "MIN": "CAR", "CAR": "MIN",
    }
    return mapping.get(token, "opposite of " + token)


def score_game(
    game: str,
    public_side: str,
    ticket_pct_public: float,
    money_pct_public: float,
    rlm_flag: bool = False,
    key_number_flag: bool = False,
    notes: str = "",
) -> SharpScore:
    money_gap = money_pct_public - ticket_pct_public
    public_aligned = ticket_pct_public >= 75.0 and abs(money_gap) <= 8.0 and not rlm_flag

    if public_aligned or (money_gap >= 5 and not rlm_flag):
        sharp_side = public_side
    else:
        sharp_side = _opposite(public_side)

    score = 50
    if money_gap <= -15 and rlm_flag:
        score += 25
    elif money_gap <= -10:
        score += 15
    elif money_gap >= 20 and not rlm_flag:
        score += 15
    if key_number_flag and not public_aligned:
        score += 10
    if public_aligned:
        score -= 15
    score = max(0, min(100, int(score)))

    if score >= 70 and not public_aligned:
        rec = "confirm_sharp"
    elif public_aligned or score <= 35:
        rec = "public_aligned_raise_edge"
    else:
        rec = "neutral"

    return SharpScore(
        game=game,
        public_side=public_side,
        ticket_pct_public=ticket_pct_public,
        money_pct_public=money_pct_public,
        money_gap_on_public=round(money_gap, 1),
        rlm_flag=rlm_flag,
        key_number_flag=key_number_flag,
        public_aligned=public_aligned,
        sharp_side=sharp_side,
        confirmation_score=score,
        recommendation=rec,
        notes=notes,
    )


def score_slate(games: list[dict[str, Any]]) -> list[SharpScore]:
    return [score_game(**g) for g in games]


def to_dict(s: SharpScore) -> dict[str, Any]:
    return asdict(s)
