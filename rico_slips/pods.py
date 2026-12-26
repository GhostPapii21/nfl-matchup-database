"""Two-legs-per-game pod slips (2+2+2 = 6 legs, 2+2+1 = 5 legs) priced on shared simulated realizations.

Layer 1, pod pricer: for each game, every pair of eligible legs (two different players) gets a JOINT chance from the
same simulated games. Each leg keeps its validated read as its own chance (rico_slips.common.p_read); the simulation
only supplies the dependence between the two legs (an empirical rank copula: leg i "hits" in trial t when its
simulated value ranks in the top p_i of trials). Nothing assumes the two legs are independent.

Layer 2, slip assembler: pods from DIFFERENT games are multiplied (games are treated as independent of each other),
one pod per game, each player at most once, highest joint chance at the price target.

Trials come from the DOOE engine: a slate run with --keep writes <game>.V4_full.npz (keys "<TEAM>|p_rec_yds",
"<TEAM>|players", ...), and research/slip_pods_2026-12-21/build_trials.py writes <game>.npz ("<TEAM>|rec_yds").
Both formats load here. A leg whose player is not in the trials falls back to independence for that leg, and the
pod says so.

The pod option stays OFF by default (generate.py --structure current) until it beats the current generator in the
backtest (research/slip_pods_2026-12-21/README.md).
"""
from __future__ import annotations

import itertools
import math
from pathlib import Path

import numpy as np
import pandas as pd

from rico_slips.boxscore import norm_name
from rico_slips.common import dec, to_american

STRUCTURES = {"pods_222": (2, 2, 2), "pods_221": (2, 2, 1)}
MIN_PRICE = -700


def _cols(z, team: str, key_new: str, key_old: str, who: str):
    arr = z[f"{team}|{key_new}"] if f"{team}|{key_new}" in z else z.get(f"{team}|{key_old}")
    ids = list(z[f"{team}|{who}"]) if f"{team}|{who}" in z else []
    return arr, ids


def load_trials(path: str | Path, names: dict[str, str] | None = None) -> dict[tuple[str, str], np.ndarray]:
    """{(player key, stat): trials} for rec_yds / rush_yds / receptions. Keys are gsis ids, plus normalised names
    when `names` (gsis id -> name) is given, so live legs (names only) can find their column."""
    z = dict(np.load(path, allow_pickle=True))
    teams = sorted({k.split("|")[0] for k in z if "|" in k})
    out: dict[tuple[str, str], np.ndarray] = {}
    for tm in teams:
        for stat, new, old, who in (("rec_yds", "rec_yds", "p_rec_yds", "players"), ("receptions", "rec", "p_rec", "players"),
                                    ("rush_yds", "rush_yds", "p_rush_yds", "rushers")):
            arr, ids = _cols(z, tm, new, old, who)
            if arr is None:
                continue
            # slate --keep files store QB scramble yards separately, so a QB rush leg there uses designed runs only
            arr = np.asarray(arr, dtype=float)
            for i, pid in enumerate(ids[: arr.shape[1]]):
                pid = str(pid)
                out[(pid, stat)] = arr[:, i]
                if names and pid in names:
                    out[(norm_name(names[pid]), stat)] = arr[:, i]
    return out


def hit_matrix(trials: dict, legs: pd.DataFrame, key_col: str = "key", seed: int = 7) -> tuple[np.ndarray | None, list[bool]]:
    """Boolean (n_trials, n_legs): leg j hits in trial t when the trial ranks in the top p_j of that player's
    simulated values (random tie-break). Columns for legs without trials are None (found[j] False)."""
    rng = np.random.default_rng(seed)
    cols, found, n = [], [], None
    for r in legs.itertuples():
        x = trials.get((getattr(r, key_col), r.stat))
        found.append(x is not None)
        if x is None:
            cols.append(None)
            continue
        n = len(x)
        # rank with tie-break: u in (0,1), higher value -> higher u
        order = np.lexsort((rng.random(len(x)), x))
        u = np.empty(len(x))
        u[order] = (np.arange(len(x)) + 0.5) / len(x)
        cols.append(u > 1.0 - r.p)
    if n is None:
        return None, found
    m = np.column_stack([c if c is not None else np.ones(n, bool) for c in cols])
    return m, found


def joint_p(trials: dict, legs: pd.DataFrame, key_col: str = "key") -> tuple[float, float, bool]:
    """(joint chance from shared trials, joint chance if independent, all legs found in trials)."""
    indep = float(np.prod(legs.p.values))
    m, found = hit_matrix(trials, legs, key_col)
    if m is None:
        return indep, indep, False
    shared = float(m.all(axis=1).mean())
    missing = [p for p, f in zip(legs.p.values, found) if not f]
    shared *= float(np.prod(missing)) if missing else 1.0
    return shared, indep, all(found)


def eligible(c: pd.DataFrame, min_p: float, used: set[str] | None = None) -> pd.DataFrame:
    """Same leg rules as the current generator's Rico-style blocks (rico_slips.generate.best_block)."""
    used = used or set()
    return c[(c.action != "FADE") & (c.action != "NO_READ") & (c.p >= min_p) & (c.american >= MIN_PRICE)
             & ~c.player.isin(used)]


def best_pod(c: pd.DataFrame, trials: dict, size: int, target_dec: float, min_p: float, used: set[str] | None = None,
             key_col: str = "key", use_shared: bool = True, top_k: int = 12) -> dict | None:
    """Highest joint chance pod of `size` legs (different players) with price product >= target_dec."""
    e = eligible(c, min_p, used)
    if e.empty:
        return None
    e = e.assign(d=e.american.map(dec))
    if size == 1:
        e1 = e[e.d >= target_dec]
        if e1.empty:
            return None
        r = e1.sort_values("p", ascending=False).iloc[[0]]
        return dict(legs=r, p=float(r.p.iloc[0]), p_indep=float(r.p.iloc[0]), price_dec=float(r.d.iloc[0]), in_sims=True)
    # per player keep the top_k rungs by p; one hit matrix for all of them, then every pair from it
    e = e.sort_values("p", ascending=False).groupby("player").head(top_k)
    m, found = hit_matrix(trials, e, key_col) if use_shared else (None, [False] * len(e))
    pl, d, p = e.player.values, e.d.values, e.p.values
    best = None
    for i, j in itertools.combinations(range(len(e)), 2):
        if pl[i] == pl[j] or d[i] * d[j] < target_dec:
            continue
        pi = p[i] * p[j]
        if m is not None:
            ps = float((m[:, i] & m[:, j]).mean())
            ps *= (1.0 if found[i] else p[i]) * (1.0 if found[j] else p[j])
        else:
            ps = pi
        score = ps if use_shared else pi
        if best is None or score > best["score"]:
            best = dict(legs=e.iloc[[i, j]], p=ps, p_indep=pi, price_dec=d[i] * d[j],
                        in_sims=bool(found[i] and found[j]), score=score)
    return best


def assemble(pods: dict[str, dict], structure: str) -> list[dict]:
    """Disjoint slips: highest-chance pods first, one pod per game. pods = {game: {"2": pod, "1": pod}}."""
    sizes = STRUCTURES[structure]
    slips, free = [], dict(pods)
    while True:
        cand = {g: v for g, v in free.items() if v.get("2")}
        need2 = sizes.count(2)
        if len(cand) < need2:
            break
        top2 = sorted(cand, key=lambda g: -cand[g]["2"]["p"])[:need2]
        parts = [free[g]["2"] for g in top2]
        games = list(top2)
        if 1 in sizes:
            rest = {g: v for g, v in free.items() if g not in top2 and v.get("1")}
            if not rest:
                break
            g1 = max(rest, key=lambda g: rest[g]["1"]["p"])
            parts.append(rest[g1]["1"])
            games.append(g1)
        slips.append(slip_from(parts, games))
        for g in games:
            free.pop(g)
    return slips


def slip_from(parts: list[dict], games: list[str]) -> dict:
    p = float(np.prod([x["p"] for x in parts]))
    pi = float(np.prod([x["p_indep"] for x in parts]))
    d = float(np.prod([x["price_dec"] for x in parts]))
    return dict(games=games, legs=pd.concat([x["legs"] for x in parts]), p=p, p_indep=pi, price_dec=d,
                price_american=to_american(d), ev_at_product_price=round(p * d - 1, 3))


def per_leg_target(slip_target_american: float, n_legs: int) -> float:
    return math.exp(math.log(dec(slip_target_american)) / n_legs)


def render(slip: dict, name: str) -> str:
    lines = [f"### {name}", f"{len(slip['legs'])} legs over {len(slip['games'])} games. Product of FanDuel leg prices "
             f"**{slip['price_american']:+d}** (FanDuel's SGP+ price will be shorter). Our chance **{slip['p']:.1%}** "
             f"from shared simulated games (independence would say {slip['p_indep']:.1%}).", "",
             "| game | player | leg | FanDuel | our chance |", "|---|---|---|---|---|"]
    for r in slip["legs"].itertuples():
        stat = {"rec_yds": "rec yds", "rush_yds": "rush yds", "receptions": "receptions"}.get(r.stat, r.stat)
        lines.append(f"| {r.game[8:]} | {r.player} | {r.label} {stat} | {int(r.american):+d} | {r.p:.0%} |")
    return "\n".join(lines)
