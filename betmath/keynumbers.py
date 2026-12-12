"""NFL margin and total distributions that keep the key numbers, built from historical closing lines + results.

Default ("ratio"): a discretized normal around the line, multiplied by key-number multipliers learned from every
game (how much more often each exact margin happens than a normal predicts: about 2.8x for 3, 1.8x for 7, 0.4x for 9), then
re-centred. Alternative ("kernel"): the empirical share of games with a closing spread near s. Every game enters
twice, once from each side (s, m) and (-s, -m), so the side distribution is symmetric. Totals work the same way.
Walk-forward 2016-2025 (research/keynumber_walkforward_2026-12-05): ratio beats both the normal and the kernel on
exact-margin and win/push/lose log loss; on totals it ties the normal on over/push/under. Known bias: both methods
UNDER-estimate 6-point teaser legs (ratio: dogs +1.5..+2.5 by ~6 points, favourites -7.5..-8.5 by ~4), so score teasers
on empirical counts, not this pmf, until a better shape is validated.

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


def margin_pmf(spread: float, games: list[dict] | None = None, bandwidth: float = 1.5, method: str = "ratio",
               **load_kw) -> dict:
    """P(margin = m) for the side expected to win by `spread` (positive = favored by that many points).
    Returns {"pmf": {m: p}, "n_eff", "bandwidth"}; margin is that side's points minus the opponent's.
    method "ratio" (default, best walk-forward log loss 2016-2025): normal around the spread times pooled
    key-number multipliers. method "kernel": empirical share of games with a nearby spread."""
    games = load_games(**load_kw) if games is None else games
    if method == "ratio":
        return margin_pmf_ratio(spread, games)
    if method != "kernel":
        raise ValueError("method must be 'ratio' or 'kernel'")
    pairs = [(g["spread"], g["margin"]) for g in games] + [(-g["spread"], -g["margin"]) for g in games]
    return _kernel_pmf(pairs, float(spread), bandwidth, SIDE_SD, -70, 70)


def total_pmf(total_line: float, games: list[dict] | None = None, bandwidth: float = 1.5, method: str = "ratio",
              **load_kw) -> dict:
    """P(total points = t) given the closing total (method as in margin_pmf)."""
    games = load_games(**load_kw) if games is None else games
    if method == "ratio":
        return total_pmf_ratio(total_line, games)
    if method != "kernel":
        raise ValueError("method must be 'ratio' or 'kernel'")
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


def calibrate_to_market(pmf: Mapping[int, float], line: float, p_market_win_decisive: float, max_shift: float = 3.0,
                        kind: str = "side") -> dict:
    """Shift a pmf by a fractional number of points (mass split between neighbours) so the decisive win probability
    at `line` matches the de-vigged market. kind "side": margin pmf, win = side covering `line` (betting notation);
    kind "total": total-points pmf, win = over `line`. Used to price alt lines off the sharp main line."""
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
        s = side_probs(shifted(d), line) if kind == "side" else total_probs(shifted(d), line, "over")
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


# ---------------------------------------------------------------------------------------------- ratio method
def key_multipliers(pairs: list[tuple[float, int]], sd: float, lo: int, hi: int, smooth: float = 0.0) -> dict[int, float]:
    """How much more (or less) often each exact outcome happens than a smooth normal around the line predicts,
    pooled over every game: r(x) = count(x) / sum_g N(x; line_g, sd). r(3) >> 1 for margins, r(9) < 1."""
    expected = {k: 0.0 for k in range(lo, hi + 1)}
    cdf = lambda x, c: 0.5 * (1 + math.erf((x - c) / (sd * math.sqrt(2))))
    by_line: dict[float, int] = {}
    for x, _ in pairs:
        by_line[x] = by_line.get(x, 0) + 1
    for c, n in by_line.items():
        for k in range(lo, hi + 1):
            expected[k] += n * (cdf(k + 0.5, c) - cdf(k - 0.5, c))
    counts: dict[int, float] = {}
    for _, y in pairs:
        if lo <= y <= hi:
            counts[y] = counts.get(y, 0.0) + 1
    return {k: (counts.get(k, 0.0) + smooth) / (expected[k] + smooth) if expected[k] + smooth > 0 else 1.0
            for k in range(lo, hi + 1)}


def _ratio_pmf(target: float, mult: Mapping[int, float], sd: float, lo: int, hi: int) -> dict:
    def build(center):
        base = _normal_pmf(center, sd, lo, hi)
        raw = {k: base[k] * mult.get(k, 1.0) for k in base}
        s = sum(raw.values())
        return {k: v / s for k, v in raw.items()}

    # re-centre so the multipliers reshape mass without moving the mean away from the line
    center = float(target)
    for _ in range(30):
        pmf = build(center)
        gap = target - sum(k * v for k, v in pmf.items())
        if abs(gap) < 1e-4:
            break
        center += gap
    return {"pmf": pmf, "n_eff": float("nan"), "bandwidth": float("nan")}


def margin_pmf_ratio(spread: float, games: list[dict], smooth: float = 5.0) -> dict:
    pairs = [(g["spread"], g["margin"]) for g in games] + [(-g["spread"], -g["margin"]) for g in games]
    return _ratio_pmf(float(spread), key_multipliers(pairs, SIDE_SD, -70, 70, smooth), SIDE_SD, -70, 70)


def total_pmf_ratio(total_line: float, games: list[dict], smooth: float = 5.0) -> dict:
    pairs = [(g["total_line"], g["points"]) for g in games]
    return _ratio_pmf(float(total_line), key_multipliers(pairs, TOTAL_SD, 0, 120, smooth), TOTAL_SD, 0, 120)
