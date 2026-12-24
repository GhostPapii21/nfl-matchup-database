"""College DropOut's share and efficiency gauges for sim_v7 (research; projection_ready stays false).

  targets   blend = c0 + EB + Kalman + snaps x rate + EWMA + snap jump + vacated share, then conserved to the team total
  carries   Kalman share, conserved so the backs carry everything the named players leave (Week 5 on)
  ranges    beta-binomial concentration per player, lower when his share has been volatile
  rushing   a back's yards per carry = his own shrunk rate + a heavily shrunk defense residual

Every number below was fitted on the 2024 and 2025 seasons only. A forecast reads finished games from earlier weeks.
Who is out comes from the caller's exclusion list: without an inactives list the carry gauge has no proven gain.
Left out on purpose because they tested as noise: raw defense tables, joint penalised defense fits, boosted trees and
game conditions. The defense residual touches backs' yards per carry and nothing else.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from . import data as D

STAT = {"target": ("tgt", "t_tgt"), "carry": ("car", "t_des")}
POSITIONS = ("WR", "TE", "RB", "QB")
CARRY_FIRST_WEEK = 5
RECENT_TEAM_GAMES = 3
CONSTANTS = {
    "fit_seasons": (2024, 2025),
    "target": {
        "K1": 80.0, "w_prev": 0.25, "K2": 320.0, "ewma_half_life": 4.0, "snap_half_life": 1.5,
        "kalman": {"WR": dict(q=0.0002913390, s2=0.0005957133, qs=0.0030651504, P0=0.0086722599, rev=0.2288765216),
                   "RB": dict(q=0.0000118058, s2=0.0020026953, qs=0.0007698698, P0=0.0054053353, rev=0.5668827179)},
        "stack": dict(c0=-0.0056, EB=0.3416, KF=0.2597, USE=0.1285, EWMA=0.2384, jump=0.0490, vac=0.0871, RB=0.0036,
                      TE=0.0072, vac_KF=0.0046, vac_KF_RB=-0.0002),
        "lambda": {"WR": 0.9, "TE": 0.2, "RB": 0.6, "QB": 0.3},
        "role": {"WR": (0.00773359, 0.1179343, 0.15167885), "TE": (0.00048188, 0.07244457, 0.17231848),
                 "RB": (0.00077093, 0.13588676, 0.03795315), "QB": (0.00030149, 0.00190973, -0.00183793)},
        "new": {"WR": 0.06310836, "TE": 0.04437563, "RB": 0.02920824, "QB": 0.00013717},
        "kappa": dict(b0=5.5090, logit=0.6550, RB=-0.0166, TE=0.0718, g=(-0.1422, -0.2696, -0.1405, -0.1651, -0.1542),
                      mu=(0.1928, -6.64598, 0.09892, 0.05261, 0.09456), sd=(0.29353, 0.53083, 0.09485, 0.08849, 0.05964),
                      D5=1.27324327)},
    "carry": {
        "K1": 40.0, "w_prev": 0.10, "K2": 320.0, "ewma_half_life": 1.5, "snap_half_life": 1.5,
        "kalman": {"WR": dict(q=0.0029245438, s2=0.0040185850, qs=0.0120183393, P0=0.0047895576, rev=0.5493812611)},
        "lambda": {"WR": 0.0, "TE": 0.0, "RB": 1.0, "QB": 0.0},
        "role": {"WR": (0.0018268, 0.01485816, -0.01015531), "TE": (0.00104025, 0.00004188, 0.00211628),
                 "RB": (0.00383372, 0.60038064, 0.38597832), "QB": (0.00669948, 0.02382069, 0.01881907)},
        "new": {"WR": 0.0051651, "TE": 0.00109059, "RB": 0.14635609, "QB": 0.01283884},
        "kappa": dict(b0=2.2250, logit=0.0271, RB=0.0, TE=0.0, g=(-0.2193, -0.2248, -0.1026, -0.0628, -0.1701),
                      mu=(0.96251, -4.70135, 0.10323, 0.11257, 0.10507), sd=(0.33413, 0.31295, 0.09306, 0.19972, 0.06798),
                      D5=2.77881737)},
}
RUSH = {"K_own": 200.0, "w_own": 0.5, "K": 800.0, "K2": 2700.0, "w_defense": 0.6}


# ------------------------------------------------------------------------------------------------ calendar and log
def week_of(date: str) -> tuple:
    """(season, week). Weeks turn over on Tuesday; Week 1 starts the day after Labor Day."""
    day = dt.date.fromisoformat(str(date)[:10])
    season = day.year if day.month >= 3 else day.year - 1
    first = dt.date(season, 9, 1)
    start = first + dt.timedelta(days=(7 - first.weekday()) % 7 + 1)
    return season, (day - start).days // 7 + 1


def _index(season, week):
    return (season - 2024) * 22 + week


def game_log() -> dict:
    """One row per player-game with a snap or a touch, and one row per back, week and defense. Cached with the pbp."""
    if "gauge_log" in D._CACHE:
        return D._CACHE["gauge_log"]
    P = D.load_pbp()
    p = P[(P.two_point_attempt != 1) & P.posteam.notna()]
    keys = ["game_id", "posteam"]
    target = p[(p.pass_attempt == 1) & (p.sack != 1) & p.receiver_player_id.notna()]
    run = p[(p.rush_attempt == 1) & (p.qb_kneel != 1) & (p.qb_scramble != 1) & p.rusher_player_id.notna()]
    totals = pd.concat([target.groupby(keys).size().rename("t_tgt"), run.groupby(keys).size().rename("t_des")], axis=1)
    touches = pd.concat([target.groupby(keys + ["receiver_player_id"]).size().rename("tgt").rename_axis(keys + ["pid"]),
                         run.groupby(keys + ["rusher_player_id"]).size().rename("car").rename_axis(keys + ["pid"])], axis=1)
    snaps = D.load_snap_share().rename(columns={"gsis": "pid", "team": "posteam"}).set_index(keys + ["pid"]).snap
    log = touches.join(snaps, how="outer").fillna(0.0).reset_index()
    games = P.drop_duplicates("game_id")[["game_id", "season", "week", "game_date"]]
    log = log.merge(games, on="game_id").merge(totals.reset_index(), on=keys)
    pos = D.load_players().set_index("gsis_id").position_group
    log["pos"] = log.pid.map(pos)
    # A defender or lineman stays only if he has touched the ball; for_team uses him only when the engine models him.
    offense = log.pos.isin(POSITIONS) | log.pid.isin(set(touches.reset_index().pid))
    log = log[offense & (log.t_tgt > 0) & (log.t_des > 0)].rename(columns={"posteam": "team"})
    log["g"] = _index(log.season, log.week)
    log = log.sort_values(["pid", "g"]).reset_index(drop=True)
    backs = run[run.rusher_player_id.map(pos) == "RB"].assign(y=lambda d: d.rushing_yards.fillna(0.0))
    cells = backs.groupby(["game_id", "season", "week", "game_date", "rusher_player_id", "defteam"]).y.agg(["size", "sum"])
    cells = cells.reset_index().rename(columns={"rusher_player_id": "pid", "size": "n", "sum": "s"})
    cells["g"] = _index(cells.season, cells.week)
    cells = cells.sort_values(["g", "pid"]).reset_index(drop=True)
    cells["expected"] = _expected_at_the_time(cells)
    D._CACHE["gauge_log"] = {"players": log, "by_player": log.groupby("pid").indices, "runs": cells}
    return D._CACHE["gauge_log"]


def _known(frame: pd.DataFrame, cutoff: str, before_game_ids) -> pd.Series:
    """Finished games from earlier weeks only."""
    done = frame.game_id.isin(before_game_ids) if before_game_ids is not None else frame.game_date < str(cutoff)
    return done & (frame.g < _index(*week_of(cutoff)))


# ------------------------------------------------------------------------------------------------ share filter
def role_prior(kind: str, pos: str, snaps: float) -> float:
    a, b, c = CONSTANTS[kind]["role"][pos]
    return float(np.clip(a + b * snaps + c * snaps ** 2, 0.001, 0.9))


def _kalman(kind: str, pos: str) -> dict:
    p = CONSTANTS[kind]["kalman"]
    return p.get(pos, p["WR"])


def kalman_predict(m: float, v: float, role: float, weeks: int, new_season: bool, p: dict) -> tuple:
    if new_season:
        m, v, weeks = (1 - p["rev"]) * m + p["rev"] * role, v + p["qs"], 1
    return m, v + p["q"] * max(1, min(weeks, 6))


def kalman_update(m: float, v: float, share: float, plays: float, p: dict) -> tuple:
    held = min(max(m, 0.02), 0.95)
    k = v / (v + held * (1 - held) / plays + p["s2"])
    return m + k * (share - m), (1 - k) * v


def _ewma(values: np.ndarray, half_life: float) -> float:
    w = 0.5 ** ((len(values) - 1 - np.arange(len(values))) / half_life)
    return float((w * values).sum() / w.sum())


def player_state(r: dict, kind: str, pos: str, season: int, g: int) -> dict:
    """Everything the gauge knows about one player before week index g. r holds his earlier games, oldest first."""
    c, p = CONSTANTS[kind], _kalman(kind, pos)
    x, N, seasons, weeks, snap = (np.asarray(r[k], dtype=float) for k in ("x", "N", "season", "week_index", "snap"))
    n = len(x)
    if not n:
        role = float(np.clip(c["new"][pos], 0.001, 0.9))
        return dict(n=0, EB=role, KF=role, KFv=p["P0"] + p["q"], EWMA=role, USE=role, jump=0.0, D5=None)
    share = x / N
    m = v = None
    for i in range(n + 1):                     # the last pass only predicts this week
        role = role_prior(kind, pos, float(snap[max(0, i - 5):i].mean())) if i else float(np.clip(c["new"][pos], 0.001, 0.9))
        when, year = (weeks[i], seasons[i]) if i < n else (g, season)
        if m is None:
            m, v = role, p["P0"] + p["q"]
        else:
            m, v = kalman_predict(m, v, role, int(when - weeks[i - 1]), year != seasons[i - 1], p)
        if i < n:
            m, v = kalman_update(m, v, share[i], N[i], p)
    now, last = seasons == season, seasons == season - 1
    X5, N5 = x[-5:].sum(), N[-5:].sum()
    long = (c["K1"] * role + c["w_prev"] * x[last].sum() + x[now].sum()) / (c["K1"] + c["w_prev"] * N[last].sum() + N[now].sum())
    q5 = min(max(X5 / N5, 0.005), 0.95)
    k5 = min(n, 5)
    d5 = float(((x[-5:] - N[-5:] * q5) ** 2 / (N[-5:] * q5 * (1 - q5))).sum() / (k5 - 1)) if k5 > 1 else None
    season_snaps = float(snap[now].mean() if now.any() else snap.mean())
    use = float(np.clip(_ewma(snap, c["snap_half_life"]) * np.clip(long / max(season_snaps, 0.05), 0, 1.5), 0, 0.9))
    return dict(n=n, EB=float((c["K2"] * long + X5) / (c["K2"] + N5)), KF=float(np.clip(m, 0, 0.95)), KFv=float(v),
                EWMA=_ewma(share, c["ewma_half_life"]), USE=use, jump=float(snap[-1] - snap[-5:].mean()), D5=d5)


def stacked(state: dict, pos: str, vacated: float) -> float:
    """The target blend. A player with no history, or a quarterback, keeps the filter's number."""
    if not state["n"] or pos == "QB":
        return state["KF"]
    c, k = CONSTANTS["target"]["stack"], state["KF"]
    value = (c["c0"] + c["EB"] * state["EB"] + c["KF"] * k + c["USE"] * state["USE"] + c["EWMA"] * state["EWMA"]
             + c["jump"] * state["jump"] + c["vac"] * vacated + c["RB"] * (pos == "RB") + c["TE"] * (pos == "TE")
             + c["vac_KF"] * vacated * k + c["vac_KF_RB"] * vacated * k * (pos == "RB"))
    return float(np.clip(value, 0, 0.9))


def _conserve(raw, positions, kind: str) -> np.ndarray:
    raw = np.asarray(raw, dtype=float)
    if raw.size and (not np.isfinite(raw).all() or (raw < 0).any()):
        raise ValueError("shares must be finite and non-negative")
    total = raw.sum()
    if total <= 0:
        return raw
    if total > 1:
        return raw / total
    fill = np.array([CONSTANTS[kind]["lambda"][p] for p in positions])
    return raw + fill * (1 - total) * raw / total


def conserve_target(raw, positions) -> np.ndarray:
    """Named players never pass one; what is left is the other bucket."""
    return _conserve(raw, positions, "target")


def conserve_carry(raw, positions) -> np.ndarray:
    return _conserve(raw, positions, "carry")


def concentration(kind: str, share: float, pos: str, state: dict, vacated: float) -> float:
    """Beta-binomial concentration. Volatile, new or newly promoted players get a lower one, so a wider range."""
    k = CONSTANTS[kind]["kappa"]
    m = float(np.clip(share, 0.004, 0.95))
    d5 = min(max(1.0 if state["D5"] is None else state["D5"], 0.0), 15.0)
    z = np.array([np.log((5 * k["D5"] + 4 * d5) / 9), np.log(state["KFv"]), abs(state["jump"]), vacated,
                  1.0 / min(max(state["n"], 1), 20)])
    z = (z - np.array(k["mu"])) / np.array(k["sd"])
    log_k = k["b0"] + k["logit"] * np.log(m / (1 - m)) + k["RB"] * (pos == "RB") + k["TE"] * (pos == "TE") + float(np.dot(k["g"], z))
    return float(np.exp(np.clip(log_k, 0.5, 7.0)))


# ------------------------------------------------------------------------------------------------ one team
def for_team(team: str, cutoff: str, ids: tuple, exclude: set, before_game_ids=None) -> dict:
    """Conserved shares and concentrations for one team before one game.

    The pool is everyone whose latest game was for this team, who played in its last three games and who is not
    excluded, plus the players the engine models. A pool player the engine does not model stays in the other bucket.
    """
    log = game_log()
    L = log["players"]
    season, week = week_of(cutoff)
    g = _index(season, week)
    known = _known(L, cutoff, before_game_ids).to_numpy()
    mine = L[known & (L.team == team).to_numpy()]
    recent = set(mine[mine.g.isin(sorted(mine.g.unique())[-RECENT_TEAM_GAMES:])].pid)
    positions = D.load_players().set_index("gsis_id").position_group
    ids = [str(i) for i in ids]
    out = {"ids": ids, "status": "RESEARCH_ONLY_UNVALIDATED"}
    history, pool, absent = {}, list(ids), []
    for pid in sorted(recent | set(ids)):
        rows = log["by_player"].get(pid)
        history[pid] = L.iloc[rows[known[rows]]] if rows is not None else L.iloc[:0]
        if pid in ids:
            continue
        if history[pid].team.iloc[-1] != team or positions.get(pid) not in POSITIONS:
            continue                             # he has played for another team since, or is not an offensive player
        (absent if pid in exclude else pool).append(pid)
    pos = {p: positions.get(p) if positions.get(p) in POSITIONS else "WR" for p in history}
    for kind, (stat, total) in STAT.items():
        if kind == "carry" and week < CARRY_FIRST_WEEK:
            out[kind] = {"status": "BEFORE_WEEK_5"}
            continue
        state = {}
        for pid, h in history.items():
            r = dict(x=h[stat], N=h[total], season=h.season, week_index=h.g, snap=h.snap)
            state[pid] = player_state(r, kind, pos[pid], season, g)
        vacated = {q: sum(state[p]["KF"] for p in absent if pos[p] == q) if q != "QB" else 0.0 for q in POSITIONS}
        where = [pos[p] for p in pool]
        if kind == "target":
            share = conserve_target([stacked(state[p], q, vacated[q]) for p, q in zip(pool, where)], where)
        else:
            share = conserve_carry([state[p]["KF"] for p in pool], where)
        if not share.sum() > 0:
            out[kind] = {"status": "NO_HISTORY"}
            continue
        kappa = [concentration(kind, s, q, state[p], vacated[q]) for p, q, s in zip(pool, where, share)]
        if kind == "carry":                      # the engine draws the quarterback's own runs separately
            share = share / max(1.0 - share[[q == "QB" for q in where]].sum(), 1e-9)
        out[kind] = {"status": "OK", "share": {p: float(s) for p, s in zip(pool, share)},
                     "kappa": {p: float(k) for p, k in zip(pool, kappa)}, "absent": sorted(absent),
                     "vacated": {q: float(v) for q, v in vacated.items()}}
    return out


def shares(ctx, ids: list, kind: str):
    """Conserved shares for the engine's players, or None when the gauge does not apply."""
    block = (getattr(ctx, "gauge", None) or {}).get(kind) or {}
    if block.get("status") != "OK":
        return None
    out = np.array([block["share"].get(str(i), 0.0) for i in ids], dtype=float)
    return out if out.sum() > 0 else None


def kappas(ctx, ids: list, kind: str):
    block = (getattr(ctx, "gauge", None) or {}).get(kind) or {}
    if block.get("status") != "OK":
        return None
    typical = float(np.median(list(block["kappa"].values())))
    return np.array([block["kappa"].get(str(i), typical) for i in ids], dtype=float)


# ------------------------------------------------------------------------------------------------ rushing efficiency
def _expected_at_the_time(cells: pd.DataFrame) -> np.ndarray:
    """Each back's own shrunk yards per carry before that week. The first four weeks of data use their mean."""
    g, n, s = cells.g.to_numpy(), cells.n.to_numpy(float), cells.s.to_numpy(float)
    who, code = np.unique(cells.pid, return_inverse=True)
    out = np.zeros(len(cells))
    early = g <= 4
    out[early] = s[early].sum() / max(n[early].sum(), 1.0)
    for week in np.unique(g[~early]):
        own, _ = _own(g, n, s, code, len(who), week)
        i = g == week
        out[i] = own[code[i]]
    return out


def _own(g, n, s, code, players: int, week: int) -> tuple:
    w = np.where(g < week, RUSH["w_own"] ** np.maximum((week - 1) // 22 - (g - 1) // 22, 0), 0.0)
    mean = (w * s).sum() / max((w * n).sum(), 1.0)
    K = RUSH["K_own"]
    return (K * mean + np.bincount(code, w * s, players)) / (K + np.bincount(code, w * n, players)), float(mean)


def shrink_defense(residual: float, carries: float) -> float:
    """Yards per carry above what those backs usually gain, pulled toward zero twice."""
    level = residual / (RUSH["K2"] + carries)
    return float((RUSH["K"] * level + residual) / (RUSH["K"] + carries))


def rush_ratings(cutoff: str, before_game_ids=None) -> dict:
    key = ("rush_gauge", cutoff, before_game_ids)
    if key in D._CACHE:
        return D._CACHE[key]
    R = game_log()["runs"]
    R = R[_known(R, cutoff, before_game_ids)]
    season, week = week_of(cutoff)
    g, n, s = R.g.to_numpy(), R.n.to_numpy(float), R.s.to_numpy(float)
    who, code = np.unique(R.pid, return_inverse=True)
    now = _index(season, week)
    own, mean = _own(g, n, s, code, len(who), now)
    w = RUSH["w_defense"] ** np.maximum((now - 1) // 22 - (g - 1) // 22, 0)
    t = pd.DataFrame({"team": R.defteam.to_numpy(), "n": w * n, "r": w * (s - n * R.expected.to_numpy())}).groupby("team").sum()
    D._CACHE[key] = {"role_mean": mean, "own": {p: float(v) for p, v in zip(who, own)},
                     "defense": {k: shrink_defense(v.r, v.n) for k, v in t.iterrows()},
                     "raw": {k: float(v.r / v.n) for k, v in t.iterrows()},
                     "last_game_date": str(R.game_date.max()), "status": "RESEARCH_ONLY_UNVALIDATED"}
    return D._CACHE[key]


def own_rush(ratings: dict, pid: str) -> float:
    return ratings["own"].get(str(pid), ratings["role_mean"])


def rush_mean(ratings: dict, pid: str, defense: str) -> float:
    """Expected yards per carry for a back against this defense."""
    return own_rush(ratings, pid) + ratings["defense"].get(defense, 0.0)
