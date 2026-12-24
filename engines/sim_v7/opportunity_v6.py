"""Conserved Opportunity V6: every target, carry and passing yard comes from one team total.

  dropbacks = attempts + sacks + scrambles
  attempts  = targets + untargeted throws;  targets = named receivers + other
  non-quarterback rushes = named rushers + other;  the quarterback's own runs are drawn separately
  quarterback passing yards = the sum of all receiving yards in the same draw

Team volume is a walk-forward fit on the team's last eight games, what the opponent has allowed, and the expected
margin. Shares are recency-weighted over games the player actually played. A player who is out is not in the context,
so his share goes to the others in proportion; a missing back's carries stay in the running back room.

Half-lives, other buckets and concentrations were set on 2025 only.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from . import opportunity as OP
from . import share_gauge as SG

HALF_LIFE = {"target": 4.0, "carry": 2.5}     # games
OTHER = {"target": 0.074, "carry": 0.043}     # 2025 share that went to players the engine does not model
CONCENTRATION = {"target": 60.0, "carry": 10.0}
RB_ROOM_SHRINK = 0.30                         # toward the league share of non-QB rushes taken by backs
OTHER_RUSHER_CAP = 0.5                        # non-backs keep at most this much of what the backs leave
VOLUME = {"db": (15, 65), "skr": (6, 48)}     # stat: engineering limits
STAT = {"target": "tgt", "carry": "car"}
BACKS = ("RB", "FB")
# The share gauge replaces the recency-weighted share and the board's share, which is a window average of the same games.
# Switches and the board weight exist for the walk-forward ablation.
TARGET_GAUGE = os.environ.get("SIMV7_TARGET_GAUGE", "1") == "1"
CARRY_GAUGE = os.environ.get("SIMV7_CARRY_GAUGE", "1") == "1"
GAUGE_BOARD_WEIGHT = float(os.environ.get("SIMV7_GAUGE_BOARD_WEIGHT", "0") or 0)


def fit_volume(team_games: pd.DataFrame) -> dict:
    """Least squares per volume stat. team_games holds one row per team-game, all finished before the cutoff."""
    t = team_games.sort_values(["date", "game_id"]).reset_index(drop=True)
    out = {"own": {}, "allowed": {}, "coef": {}, "mean": {}, "rows": {}}
    for stat in VOLUME:
        own = t.groupby("team")[stat].transform(lambda x: x.shift().rolling(8, min_periods=3).mean())
        allowed = t.groupby("opp")[stat].transform(lambda x: x.shift().rolling(8, min_periods=3).mean())
        use = own.notna() & allowed.notna() & t.spread.notna()
        out["mean"][stat] = float(t[stat].mean())
        out["own"][stat] = {k: float(x.tail(8).mean()) for k, x in t.groupby("team")[stat]}
        out["allowed"][stat] = {k: float(x.tail(8).mean()) for k, x in t.groupby("opp")[stat]}
        out["rows"][stat] = int(use.sum())
        if use.sum() < 200:       # too thin to fit: the league mean is the honest forecast
            out["coef"][stat] = [out["mean"][stat], 0.0, 0.0, 0.0]
            continue
        A = np.column_stack([np.ones(use.sum()), own[use], allowed[use], t.spread[use]])
        out["coef"][stat] = [float(v) for v in np.linalg.lstsq(A, t[stat][use], rcond=None)[0]]
    return out


def expected_volume(model: dict, team: str, opponent: str, expected_margin: float) -> dict:
    out = {}
    for stat, (low, high) in VOLUME.items():
        mean = model["mean"][stat]
        c = model["coef"][stat]
        value = (c[0] + c[1] * model["own"][stat].get(team, mean) + c[2] * model["allowed"][stat].get(opponent, mean)
                 + c[3] * float(expected_margin))
        out[stat] = float(np.clip(value, low, high))
    return out


def raw_shares(ctx, ids: list, kind: str) -> np.ndarray:
    """Recency-weighted share over the window games each player appeared in (snap or touch)."""
    games = list(ctx.game_ids)
    team = ctx.games.set_index("game_id")["tgt_n" if kind == "target" else "skr"].reindex(games).clip(lower=1).to_numpy(float)
    weight = 0.5 ** ((len(games) - 1 - np.arange(len(games))) / HALF_LIFE[kind])
    played = getattr(ctx, "played", None) or {}
    out = []
    for pid in ids:
        x = ctx.pgame[ctx.pgame.gsis == pid].set_index("game_id").reindex(games)
        count = x[STAT[kind]].fillna(0).to_numpy(float)
        seen = (x.tgt.fillna(0) + x.car.fillna(0)).to_numpy(float) > 0
        w = weight * (seen | np.array([(g, pid) in played for g in games]))
        out.append(float((w * count / team).sum() / w.sum()) if w.sum() > 0 else 0.0)
    return np.asarray(out)


def conserve(raw, other: float) -> np.ndarray:
    """Scale shares so named players plus `other` equal one. Missing teammates' share moves in proportion."""
    raw = np.asarray(raw, dtype=float)
    if raw.size and (not np.isfinite(raw).all() or (raw < 0).any()):
        raise ValueError("shares must be finite and non-negative")
    total = raw.sum()
    return raw * (1.0 - other) / total if total > 0 else raw


def carry_shares(raw, is_back, room: float) -> np.ndarray:
    """Backs share the running back room's carries in proportion; an absent back's work stays in that room."""
    raw, is_back = np.asarray(raw, dtype=float), np.asarray(is_back, dtype=bool)
    backs, rest = raw[is_back].sum(), raw[~is_back].sum()
    named = 1.0 - OTHER["carry"]
    if backs <= 0 or rest <= 0:
        return conserve(raw, OTHER["carry"])
    room = named * float(np.clip(room, 0.0, 0.99))
    others = min(rest, OTHER_RUSHER_CAP * (1.0 - room))
    out = np.where(is_back, raw / backs * room, raw / rest * others)
    return conserve(out, 1.0 - min(room + others, named))


def means(ctx, ids: list, kind: str, priors: dict, workload: dict | None) -> np.ndarray:
    """Expected share per player; sums to at most one, and the remainder is the other bucket."""
    if not ids:
        return np.zeros(0)
    gauge = SG.shares(ctx, ids, kind) if (TARGET_GAUGE if kind == "target" else CARRY_GAUGE) else None
    if gauge is not None:
        out = gauge
        if GAUGE_BOARD_WEIGHT and priors:
            total = out.sum()
            out = conserve([m for m, _ in OP.allocate_means([(m, 0.0) for m in out], ids, priors, reserve=0.0, cap=1.0,
                                                            weight=GAUGE_BOARD_WEIGHT)], 1.0 - total)
        if workload:
            out = np.array([m for m, _ in OP.apply_workload([(m, 0.0) for m in out], ids, workload, kind)])
            out = np.maximum(out, 0.0)           # a large boost can ask teammates for more than they have
        return out * min(1.0, 1.0 / max(out.sum(), 1e-12))
    raw = raw_shares(ctx, ids, kind)
    if kind == "carry":
        pos = ctx.players.set_index("gsis").pos
        g = ctx.games
        room = (1 - RB_ROOM_SHRINK) * g.rb_car.sum() / max(g.skr.sum(), 1) + RB_ROOM_SHRINK * ctx.league["rb_room"]
        base = carry_shares(raw, [pos.get(i, "") in BACKS for i in ids], room)
    else:
        base = conserve(raw, OTHER[kind])
    out = np.array([m for m, _ in OP.allocate_means([(m, 0.0) for m in base], ids, priors, reserve=0.0, cap=1.0)])
    if priors and out.sum() > 0:           # board shares are not normalised, so conserve again after blending
        out = conserve(out, 1.0 - min(base.sum(), 1.0))
    if workload:
        out = np.array([m for m, _ in OP.apply_workload([(m, 0.0) for m in out], ids, workload, kind)])
    return out * min(1.0, 1.0 / max(out.sum(), 1e-12))


def _shapes(m: np.ndarray, kappa: np.ndarray) -> np.ndarray:
    """Gamma shapes whose normalised draws give each share about m(1-m)/kappa of variance. Equal kappa: Dirichlet."""
    want = m * (1 - m) / kappa
    v = m / kappa
    for _ in range(50):
        v = np.maximum((want - m ** 2 * (v.sum() - v)) / (1 - m) ** 2, 0.2 * m / kappa)
    return m ** 2 / v


def draw_shares(rng, mean, kind: str, n: int, kappa=None) -> np.ndarray:
    """Joint shares, last column is other. Every row sums to one and a zero mean stays zero.

    kappa: one concentration per player, lower means a wider range. None is the constant Dirichlet.
    """
    mean = np.asarray(mean, dtype=float)
    full = np.append(mean, max(1.0 - mean.sum(), 0.0))
    if kappa is not None and mean.sum() > 0 and full.max() < 0.999:
        kappa = np.asarray(kappa, dtype=float)
        full_k = np.append(kappa, float((kappa * mean).sum() / mean.sum()))
        out = np.zeros((n, len(full)))
        live = full > 1e-6
        m = full[live] / full[live].sum()
        shape = _shapes(m, full_k[live])
        out[:, live] = rng.standard_gamma(shape, (n, live.sum())) + 1e-300
        scale = m / shape
        for _ in range(8):                      # uneven shapes shift the normalised mean slightly; bring it back
            p = out[:, live] * scale
            p /= p.sum(1, keepdims=True)
            scale = scale * m / p.mean(0)
        out[:, live] = p
        return out
    alpha = full * CONCENTRATION[kind]
    out = np.zeros((n, len(alpha)))
    live = alpha > 1e-9
    out[:, live] = rng.dirichlet(alpha[live], n)
    return out
