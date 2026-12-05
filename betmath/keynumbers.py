"""NFL margin and total distributions that keep the key numbers, built from historical closing lines + results.

Instead of a smooth normal around the spread, P(margin = m | closing spread s) is the empirical share of games
with a closing spread near s (triangular kernel), lightly shrunk toward a discretized normal so rare margins are
never exactly zero. Every game enters twice, once from each side (s, m) and (-s, -m), so the side distribution is
symmetric by construction and the sample doubles. Totals work the same way on total points vs closing total.

Walk-forward: pass `before` (an ISO date) and only games played strictly before it are used.
Source: data/historical/nflverse/games.csv (nflverse schedule; spread_line > 0 means the home team was favored,
result = home score - away score). nflverse lines are a single pre-game snapshot, not a sharp-book close.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, Mapping

GAMES_CSV = Path(__file__).resolve().parents[1] / "data" / "historical" / "nflverse" / "games.csv"
DEFAULT_MIN_SEASON = 2015  # extra point moved to the 15 in 2015, which changed how often games land on 7 / 6 / 8
SIDE_SD, TOTAL_SD = 13.5, 13.0
PSEUDO_COUNT = 40.0
MIN_EFFECTIVE_N = 400.0


def load_games(path: Path | str = GAMES_CSV, min_season: int = DEFAULT_MIN_SEASON, before: str | None = None,
               game_types: Iterable[str] | None = None) -> list[dict]:
    """Completed games with a closing spread and total: [{date, spread, total_line, margin, points}]."""
    import pandas as pd
    g = pd.read_csv(path, usecols=["season", "game_type", "gameday", "spread_line", "total_line", "result", "total"])
    g = g[(g.season >= min_season)].dropna(subset=["spread_line", "total_line", "result", "total"])
    if game_types is not None:
        g = g[g.game_type.isin(list(game_types))]
    if before is not None:
        g = g[g.gameday < str(before)[:10]]
    return [{"date": r.gameday, "spread": float(r.spread_line), "total_line": float(r.total_line),
             "margin": int(r.result), "points": int(r.total)} for r in g.itertuples()]


def _normal_pmf(center: float, sd: float, lo: int, hi: int) -> dict[int, float]:
    cdf = lambda x: 0.5 * (1 + math.erf((x - center) / (sd * math.sqrt(2))))
    out = {k: cdf(k + 0.5) - cdf(k - 0.5) for k in range(lo, hi + 1)}
    s = sum(out.values())
    return {k: v / s for k, v in out.items()}


def _kernel_pmf(pairs: list[tuple[float, int]], target: float, bandwidth: float, sd: float, lo: int, hi: int) -> dict:
    h = bandwidth
    while True:
        w = [(max(0.0, 1 - abs(x - target) / h), y) for x, y in pairs]
        w = [(wi, y) for wi, y in w if wi > 0]
        n_eff = sum(wi for wi, _ in w)
        if n_eff >= MIN_EFFECTIVE_N or h > 30:
            break
        h += 1.0
    counts: dict[int, float] = {}
    for wi, y in w:
        counts[y] = counts.get(y, 0.0) + wi
    prior = _normal_pmf(target, sd, lo, hi)
    tot = n_eff + PSEUDO_COUNT
    pmf = {k: (counts.get(k, 0.0) + PSEUDO_COUNT * prior[k]) / tot for k in range(lo, hi + 1)}
    for k, v in counts.items():  # margins beyond the grid keep their mass
        if k < lo or k > hi:
            pmf[k] = v / tot
    s = sum(pmf.values())
    return {"pmf": {k: v / s for k, v in pmf.items()}, "n_eff": n_eff, "bandwidth": h}


def margin_pmf(spread: float, games: list[dict] | None = None, bandwidth: float = 1.5, **load_kw) -> dict:
    """P(margin = m) for the side expected to win by `spread` (positive = favored by that many points).
    Returns {"pmf": {m: p}, "n_eff", "bandwidth"}; margin is that side's points minus the opponent's."""
    games = load_games(**load_kw) if games is None else games
    pairs = [(g["spread"], g["margin"]) for g in games] + [(-g["spread"], -g["margin"]) for g in games]
    return _kernel_pmf(pairs, float(spread), bandwidth, SIDE_SD, -70, 70)


def total_pmf(total_line: float, games: list[dict] | None = None, bandwidth: float = 1.5, **load_kw) -> dict:
    """P(total points = t) given the closing total."""
    games = load_games(**load_kw) if games is None else games
    pairs = [(g["total_line"], g["points"]) for g in games]
    return _kernel_pmf(pairs, float(total_line), bandwidth, TOTAL_SD, 0, 120)


def side_probs(pmf: Mapping[int, float], line: float) -> dict:
    """Win / push / lose for a side laying or taking `line` in betting notation (-3 = lay 3, +3 = take 3).
    The side covers when margin + line > 0."""
    win = sum(p for m, p in pmf.items() if m + line > 1e-9)
    push = sum(p for m, p in pmf.items() if abs(m + line) <= 1e-9)
    return {"win": win, "push": push, "lose": max(0.0, 1 - win - push)}


def total_probs(pmf: Mapping[int, float], line: float, side: str = "over") -> dict:
    over = sum(p for t, p in pmf.items() if t > line + 1e-9)
    push = sum(p for t, p in pmf.items() if abs(t - line) <= 1e-9)
    under = max(0.0, 1 - over - push)
    if side.lower() == "over":
        return {"win": over, "push": push, "lose": under}
    if side.lower() == "under":
        return {"win": under, "push": push, "lose": over}
    raise ValueError("side must be 'over' or 'under'")


def key_number_mass(pmf: Mapping[int, float], keys=(3, 7, 10, 14, 6, 4)) -> dict[int, float]:
    """Probability the absolute margin lands exactly on each key number."""
    return {k: pmf.get(k, 0.0) + pmf.get(-k, 0.0) for k in keys}


def half_point_value(pmf: Mapping[int, float], line: float) -> dict:
    """What a half point is worth at `line`: change in no-push win probability from moving the line +0.5."""
    a, b = side_probs(pmf, line), side_probs(pmf, line + 0.5)
    dec = lambda d: d["win"] / (d["win"] + d["lose"]) if d["win"] + d["lose"] else float("nan")
    return {"from": line, "to": line + 0.5, "win_from": a["win"], "win_to": b["win"],
            "push_from": a["push"], "push_to": b["push"], "decisive_from": dec(a), "decisive_to": dec(b),
            "gain_points": dec(b) - dec(a)}


def calibrate_to_market(pmf: Mapping[int, float], line: float, p_market_win_decisive: float, max_shift: float = 3.0) -> dict:
    """Shift a margin pmf by a fractional number of points (mass split between neighbours) so the decisive
    win probability at `line` matches the de-vigged market. Used to price alt lines off the sharp main line."""
    def shifted(d):
        lo_d = math.floor(d)
        frac = d - lo_d
        out: dict[int, float] = {}
        for m, p in pmf.items():
            out[m + lo_d] = out.get(m + lo_d, 0.0) + p * (1 - frac)
            if frac:
                out[m + lo_d + 1] = out.get(m + lo_d + 1, 0.0) + p * frac
        return out

    def gap(d):
        s = side_probs(shifted(d), line)
        return s["win"] / (s["win"] + s["lose"]) - p_market_win_decisive

    lo, hi = -max_shift, max_shift
    if gap(lo) > 0 or gap(hi) < 0:
        raise ValueError("market probability not reachable within max_shift points")
    for _ in range(80):
        mid = (lo + hi) / 2
        if gap(mid) > 0:
            hi = mid
        else:
            lo = mid
    d = (lo + hi) / 2
    return {"shift": d, "pmf": shifted(d)}


def reprice(pmf: Mapping[int, float], line: float) -> dict:
    """Fair win/push/lose and the fair American price (push refunded) for any side line from a margin pmf."""
    from .odds import prob_to_american
    s = side_probs(pmf, line)
    dec_p = s["win"] / (s["win"] + s["lose"])
    return {**s, "p_decisive": dec_p, "fair_american": prob_to_american(dec_p)}


def teaser_leg(pmf: Mapping[int, float], line: float, points: float = 6.0) -> dict:
    """Probability one teaser leg wins after moving `line` by `points` in the bettor's favour (push counted)."""
    return {"line": line, "teased": line + points, **side_probs(pmf, line + points)}


def teaser_ev(leg_probs: Iterable[Mapping[str, float]], american: float, push_rule: str = "reduce",
              reduced_prices: Mapping[int, float] | None = None) -> float:
    """EV per $1 of an n-leg teaser at `american`, legs independent (enumerated exactly).

    push_rule "lose": a pushed leg loses the ticket (conservative; some books).
    push_rule "reduce": a pushed leg drops out and the ticket is paid at reduced_prices[live_legs]
    (e.g. {1: -110} pays a 2-teamer with one push as a single at -110); a live-leg count missing from
    reduced_prices, or all legs pushing, refunds the stake. Check the book's house rules before using."""
    import itertools

    from .odds import american_to_decimal
    legs = list(leg_probs)
    n = len(legs)
    if push_rule not in ("reduce", "lose"):
        raise ValueError("push_rule must be 'reduce' or 'lose'")
    reduced_prices = dict(reduced_prices or {})
    ev = 0.0
    for states in itertools.product(("win", "push", "lose"), repeat=n):
        pr = math.prod(l[st] for l, st in zip(legs, states))
        if pr == 0:
            continue
        if "lose" in states or (push_rule == "lose" and "push" in states):
            ev -= pr
            continue
        live = states.count("win")
        if live == n:
            ev += pr * (american_to_decimal(american) - 1)
        elif live in reduced_prices:
            ev += pr * (american_to_decimal(reduced_prices[live]) - 1)
        # otherwise refund: contributes 0
    return ev
