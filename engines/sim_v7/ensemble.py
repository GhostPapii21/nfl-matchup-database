"""How the simulation methods become one published number.

Monte Carlo and Bias run the same model (their errors correlate .994 to .9996), so they are ONE family and Bias has
weight zero. For receiving and rushing yards the published distribution is half Monte Carlo and half the player's last
ten games, averaged quantile by quantile, so its median is exactly the 50/50 blend of the two medians.

A prop where Monte Carlo and Game Randomness sit on opposite sides of the line is a pass. Agreement is not an edge.
Nothing here is validated for betting.
"""
from __future__ import annotations

import numpy as np

from . import data as D
from . import engine as E

METHOD_WEIGHTS = {"mc": 0.5, "gr": 0.5, "bias": 0.0}
FAMILY = {"mc": "monte_carlo", "bias": "monte_carlo", "gr": "game_randomness"}
BLEND_MARKETS = {"rec_yds": "recyds", "rush_yds": "rushyds"}
L10_WEIGHT = 0.5
L10_GAMES = 10
L10_MIN_GAMES = 3
STATUS = "RESEARCH_ONLY_UNVALIDATED"


def blend_last_ten(draws, last_ten, weight: float = L10_WEIGHT) -> np.ndarray:
    """Quantile average of the draws and the player's recent games. Keeps each draw's place, so rows stay joint."""
    x = np.asarray(draws, dtype=float)
    recent = np.sort(np.asarray(last_ten, dtype=float))
    recent = recent[np.isfinite(recent)]
    if len(recent) < L10_MIN_GAMES or not len(x):
        return x
    order = np.argsort(x, kind="stable")
    level = np.empty(len(x))
    level[order] = (np.arange(len(x)) + 0.5) / len(x)
    return (1.0 - weight) * x + weight * np.quantile(recent, level)


def combine(by_method: dict) -> np.ndarray:
    """Pool methods by weight for markets without a last-ten blend. Bias never adds draws."""
    use = {m: np.asarray(x, dtype=float) for m, x in by_method.items() if METHOD_WEIGHTS.get(m, 0) > 0 and len(x)}
    if not use:
        return np.zeros(0)
    size = min(len(x) for x in use.values())
    total = sum(METHOD_WEIGHTS[m] for m in use)
    parts = []
    for m, x in use.items():
        take = int(round(size * METHOD_WEIGHTS[m] / total))
        parts.append(np.quantile(x, (np.arange(take) + 0.5) / take, method="inverted_cdf"))
    return np.concatenate(parts)


def side(median: float, line: float) -> int:
    return int(np.sign(float(median) - float(line)))


def disagreement_filter(medians: dict, line: float) -> dict:
    """PASS unless every independent family is on the same side of the line. Bias cannot add a vote."""
    votes = {}
    for method in ("mc", "gr"):
        value = medians.get(method)
        if value is not None and np.isfinite(value):
            votes[FAMILY[method]] = side(value, line)
    if len(votes) < 2:
        decision = "PASS_ONE_FAMILY_ONLY"
    elif 0 in votes.values() or len(set(votes.values())) > 1:
        decision = "PASS_MC_GR_DISAGREE"
    else:
        decision = "FAMILIES_AGREE_NOT_AN_EDGE"
    return {"decision": decision, "families_voting": len(votes),
            "sides": {k: {1: "over", -1: "under", 0: "on_line"}[v] for k, v in votes.items()}}


def records(draws: dict, ctxs: dict, lines: dict, cutoff: str, common: dict) -> list:
    """One published row per player market. draws: {method: {(player_id, market): unconditional draws}}."""
    from .prospective import threshold_probs
    out = []
    for team, ctx in ctxs.items():
        for pid, name, role, pos in zip(ctx.players.gsis, ctx.players.name, ctx.players.role, ctx.players.pos):
            for market in sorted({m for d in draws.values() for p, m in d if p == pid}):
                by = {meth: d[(pid, market)] for meth, d in draws.items() if (pid, market) in d}
                stat = BLEND_MARKETS.get(market)
                last = D.recent_games(str(pid), stat, cutoff, L10_GAMES) if stat and role != "QB" else None
                x, recipe = publish(market, role, by, last)
                if not len(x):
                    continue
                medians = {m: float(np.median(v)) for m, v in by.items()}
                rows = [dict(row, **disagreement_filter(medians, row["line"]))
                        for row in E.line_probs(x, lines.get((pid, market), []))]
                out.append(dict(common, player_id=pid, player_name=name, team=team, position=pos, market=market,
                                method="ensemble", scenario="unconditional", recipe=recipe, status=STATUS,
                                weights={m: METHOD_WEIGHTS[m] for m in by}, method_medians=medians,
                                last_ten_games=None if last is None else len(last),
                                distribution=E.summarize(x), line_probabilities=rows,
                                audit_threshold_probabilities=threshold_probs(market, x), projection_ready=False))
    return out


def publish(market: str, role: str, by_method: dict, last_ten=None) -> tuple:
    """(draws, recipe) for one player market."""
    if market in BLEND_MARKETS and role != "QB":
        x = by_method.get("mc")
        if x is None or not len(x):
            return np.zeros(0), "MISSING_MC"
        games = [] if last_ten is None else last_ten
        if len(games) < L10_MIN_GAMES:
            return np.asarray(x, dtype=float), "MC_ONLY_FEWER_THAN_3_GAMES"
        return blend_last_ten(x, games), "MC50_LAST10_50"
    out = combine(by_method)
    used = [m for m in ("mc", "gr") if by_method.get(m) is not None and len(by_method[m])]
    return out, "POOL_" + "_".join(used).upper() if used else "MISSING"
