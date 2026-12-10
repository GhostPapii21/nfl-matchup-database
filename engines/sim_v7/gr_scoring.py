"""Exact empirical scoreboard replay. Research-only, not calibrated."""
from __future__ import annotations

import numpy as np

MODE = "research_exact_drive_scores_v1"


def score_ledger(game, game_id):
    """Return fixed-drive owner and reconciled regulation scoreboard increments.

    Track home/away (not possession-relative score) so defensive touchdowns,
    tries taken under a flipped posteam and kickoff plays cannot double count.
    """
    g = game.reset_index(drop=True)
    board = g[["total_home_score", "total_away_score"]].ffill().fillna(0).to_numpy(float)
    if not len(board):
        raise ValueError(f"{game_id}: missing score ledger")
    final = g[["home_score", "away_score"]].iloc[0].to_numpy(float)
    if not np.array_equal(board[-1], final):
        raise ValueError(f"{game_id}: scoring ledger does not reconcile final")
    delta = np.diff(board, axis=0, prepend=np.zeros((1, 2)))
    if (not np.all(np.isfinite(delta)) or np.any(delta < 0)
            or np.any((delta != 0).sum(axis=1) > 1)
            or not np.isin(delta, [0, 1, 2, 3, 6]).all()
            or g.loc[delta.any(axis=1), "fixed_drive"].isna().any()):
        raise ValueError(f"{game_id}: unsupported historical scoring events")
    home, away = g.home_team.iloc[0], g.away_team.iloc[0]
    grouped = {}
    assigned = np.zeros(2, np.int64)
    for did, plays in g.dropna(subset=["fixed_drive"]).groupby("fixed_drive", sort=False):
        owner = plays.loc[plays.play_type.isin(["pass", "run", "punt", "field_goal"]), "posteam"].dropna()
        if owner.empty:
            owner = plays.posteam.dropna()
        events = delta[plays.index]
        if owner.empty or owner.iloc[0] not in (home, away):
            if events.any():
                raise ValueError(f"{game_id}/{did}: no authoritative drive owner")
            continue
        owner = owner.iloc[0]
        value = np.zeros(2, np.int64)
        touchdown_side = None
        prior_td_try = False
        for (_, play), event in zip(plays.iterrows(), events):
            if not event.any():
                continue
            side = int(np.argmax(event))
            points = int(event[side])
            kind = play.play_type
            try_play = kind == "extra_point" or play.two_point_attempt == 1
            if try_play:
                if touchdown_side is None or prior_td_try or points not in (1, 2):
                    raise ValueError(f"{game_id}/{did}: unsupported try without same-drive touchdown")
                prior_td_try = True
            elif points == 6:
                touchdown_side, prior_td_try = side, False
            elif points == 1 or (points == 3 and kind != "field_goal"):
                raise ValueError(f"{game_id}/{did}: unsupported one-point or field-goal event")
            if play.qtr <= 4:
                value[side] += points
        assigned += value
        if plays.qtr.min() <= 4:
            a, b = value if owner == home else value[::-1]
            grouped[did] = (owner, int(a), int(b))
    regulation = delta[(g.qtr <= 4).to_numpy()].sum(axis=0)
    if not np.array_equal(assigned, regulation):
        raise ValueError(f"{game_id}: regulation points do not reconcile")
    return grouped
