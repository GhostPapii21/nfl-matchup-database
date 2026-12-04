"""Experimental pre-allocation attempt split from strictly dated NFL play-by-play."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from .data import load_pbp

EVENTS = ("throwaways", "spikes", "batted_passes", "other_non_targets")
FIT_VERSION = "pregame-pbp-hit-mix/1"


def historical_events(plays):
    """Exclusive, conservative labels on pass attempts, not dropbacks."""
    desc = plays["desc"].fillna("").str.lower()
    incomplete = plays["complete_pass"].ne(1)
    spike = incomplete & plays["qb_spike"].eq(1)
    batted = incomplete & ~spike & desc.str.contains(
        r"\b(?:pass|ball) (?:was |is )?(?:batted|tipped|deflected)(?: down)? at (?:the )?line\b"
        r"|\b(?:pass|ball) (?:was |is )?batted down\b", regex=True)
    throwaway = incomplete & ~(spike | batted) & plays["receiver_player_id"].isna() & desc.str.contains(
        r"\bthrow(?:s|n)? away\b|\bthrows? (?:the )?ball away\b", regex=True)
    grounded = incomplete & ~(spike | batted | throwaway) & plays["receiver_player_id"].isna() & desc.str.contains(
        r"\bintentional grounding\b", regex=True)
    return pd.DataFrame(dict(zip(EVENTS, (throwaway, spike, batted, grounded))))


def _mixture(clean, hit, q):
    return clean * (1. - q) + hit * q


def fit_from_plays(pbp, offense, defense, cutoff, *, n_team_games=8):
    # Strict date cut preserves the existing V7 calendar-day convention.
    p = pbp.loc[(pbp.game_date.astype(str) < cutoff) & pbp.pass_attempt.eq(1) &
                pbp.sack.ne(1) & pbp.two_point_attempt.ne(1) & pbp.qb_hit.notna()].copy()
    if p.empty:
        return None
    p["hit"] = p.qb_hit.eq(1)
    flags = historical_events(p)
    p[list(EVENTS)] = flags

    def tail_games(df):
        games = df.groupby("game_id")["game_date"].first().sort_values(kind="stable")
        return df[df.game_id.isin(games.index[-n_team_games:])]

    own = tail_games(p[p.posteam == offense])
    opp = tail_games(p[p.defteam == defense])
    if own.empty or opp.empty:
        return None
    fitted = []
    # Empirical-Bayes shrinkage of offense subtype rates to league rates at the
    # same hit state. A zero in the labels is not proof of complete charting.
    for hit in (False, True):
        league = p[p.hit == hit]
        team = own[own.hit == hit]
        if league.empty:
            return None
        rates = league[list(EVENTS)].mean().to_numpy(float)
        fitted.append((team[list(EVENTS)].sum().to_numpy(float) + 200. * rates) / (len(team) + 200.))
    league_hit = float(p.hit.mean())
    opp_hit = (float(opp.hit.sum()) + 150. * league_hit) / (len(opp) + 150.)
    probs = _mixture(*fitted, opp_hit)
    return dict(version=FIT_VERSION, cutoff=cutoff, offense=offense, defense=defense,
                probability_by_event=dict(zip(EVENTS, map(float, probs))),
                league_qb_hit_rate=league_hit, opponent_qb_hit_rate=opp_hit,
                own_attempts=len(own), opponent_attempts=len(opp),
                league_attempts=len(p), team_base_non_target_rate=float(_mixture(*fitted, league_hit).sum()),
                adjusted_non_target_rate=float(probs.sum()),
                pressure_basis="opponent QB-hit rate on documented pass attempts; not charted pressure",
                labels="explicit PBP description/spike evidence; unknown description is not a measured subtype")


@lru_cache(maxsize=64)
def fit(offense, defense, cutoff):
    return fit_from_plays(load_pbp(), offense, defense, cutoff)


def draw(attempts, profile, rng):
    p = np.array([profile["probability_by_event"][key] for key in EVENTS], dtype=float)
    if not np.isfinite(p).all() or (p < 0).any() or p.sum() > 1.:
        raise ValueError("invalid non-target profile")
    allocated = rng.multinomial(attempts, np.r_[p, 1. - p.sum()])
    return allocated[:, -1], allocated[:, :-1]
