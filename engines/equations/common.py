"""Shared data access and scoring for Equations V/W/X. Read-only on every repo data file."""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PBP_FILES = {   # same files sim_v7 reads (engines/sim_v7/data.py PBP_FILES); never written
    2024: "data/historical/nflverse/play_by_play_2024.parquet",
    2025: "fixtures/week8/phase_walk/src/pbp25.parquet",
    2026: "data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet",
}
GAMES_FILE = "data/historical/nflverse/games.csv"
PLAYERS_FILE = "fixtures/players.parquet"
PBP_COLS = ["season", "week", "game_id", "game_date", "season_type", "posteam", "defteam", "home_team", "away_team",
            "play_type", "pass_attempt", "rush_attempt", "sack", "qb_scramble", "qb_kneel", "qb_spike",
            "receiver_player_id", "rusher_player_id", "air_yards", "yards_gained", "complete_pass",
            "score_differential", "game_seconds_remaining", "qtr", "down", "yardline_100", "two_point_attempt",
            "fixed_drive"]
GRID = np.linspace(0, 1, 101)          # quantile grid used by every stored engine row (sim_v7 calibration.GRID)
TAU = np.linspace(0.01, 0.99, 99)      # CRPS quantile levels
_C: dict = {}


def load_pbp() -> pd.DataFrame:
    if "pbp" not in _C:
        out = []
        for s, rel in PBP_FILES.items():
            d = pd.read_parquet(os.path.join(REPO, rel), columns=PBP_COLS)
            d = d[(d.season_type == "REG") & (d.two_point_attempt.fillna(0) == 0)]
            out.append(d)
        _C["pbp"] = pd.concat(out, ignore_index=True)
    return _C["pbp"]


def load_games() -> pd.DataFrame:
    if "games" not in _C:
        _C["games"] = pd.read_csv(os.path.join(REPO, GAMES_FILE))
    return _C["games"]


def positions() -> dict:
    if "pos" not in _C:
        p = pd.read_parquet(os.path.join(REPO, PLAYERS_FILE), columns=["gsis_id", "position", "pfr_id"])
        _C["pos"] = dict(zip(p.gsis_id, p.position))
        _C["pfr"] = dict(zip(p.pfr_id.dropna(), p.gsis_id[p.pfr_id.notna()]))
    return _C["pos"]


def pfr_to_gsis() -> dict:
    positions()
    return _C["pfr"]


def window(df: pd.DataFrame, season: int, week: int, prior_w: float = 0.5) -> pd.DataFrame:
    """Point-in-time rows: same season weeks < week (weight 1) and the prior season (weight prior_w)."""
    m_cur = (df.season == season) & (df.week < week)
    m_pri = df.season == season - 1
    d = df[m_cur | m_pri].copy()
    d["wt"] = np.where(d.season == season, 1.0, prior_w)
    return d


# ---------------------------------------------------------------- distributions
def q_from_json(s) -> np.ndarray:
    return np.asarray(json.loads(s) if isinstance(s, str) else s, dtype=float)


def sample_q(q: np.ndarray, n: int, rng) -> np.ndarray:
    """Inverse-transform draws from a 101-point quantile grid."""
    return np.interp(rng.random(n), GRID, q)


def quantiles(x: np.ndarray, axis=-1) -> np.ndarray:
    return np.quantile(x, GRID, axis=axis).T if np.ndim(x) > 1 else np.quantile(x, GRID)


def p_over_q(q: np.ndarray, t: float) -> float:
    """P(X > t) from a 101-point quantile grid: F(t) by linear interpolation over the grid (np.interp takes the last
    duplicate for tied quantiles, so a point mass at a value is counted as <= that value)."""
    q = np.maximum.accumulate(np.asarray(q, float))
    return float(1 - np.interp(t, q, GRID, left=0.0, right=1.0))


def crps_q(q: np.ndarray, y: float) -> float:
    """CRPS from quantiles: 2 * mean pinball loss over 99 levels."""
    qt = np.interp(TAU, GRID, q)
    d = y - qt
    return float(2 * np.mean(np.maximum(TAU * d, (TAU - 1) * d)))


def clip(p, eps=1e-4):
    return np.clip(np.asarray(p, float), eps, 1 - eps)


def brier(p, y):
    return (np.asarray(p, float) - y) ** 2


def logloss(p, y):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def paired_boot(gid, a, b, B: int = 2000, seed: int = 7) -> dict:
    """Mean of (a - b) per item with a 90% paired game-level bootstrap interval (resample games)."""
    d = pd.DataFrame({"g": np.asarray(gid), "d": np.asarray(a, float) - np.asarray(b, float)}).groupby("g").d.agg(["sum", "size"])
    S, C = d["sum"].values, d["size"].values
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(S), (B, len(S)))
    st = S[idx].sum(1) / C[idx].sum(1)
    return {"mean": round(float(S.sum() / C.sum()), 5), "lo90": round(float(np.percentile(st, 5)), 5),
            "hi90": round(float(np.percentile(st, 95)), 5), "n_items": int(C.sum()), "n_games": int(len(S))}


def reliability(p, y, bins=(0, .05, .1, .2, .3, .4, .5, .6, .7, .8, 1.0001)) -> list:
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append({"bin": f"{lo:.2f}-{min(hi, 1):.2f}", "n": int(m.sum()), "said": round(float(p[m].mean()), 4),
                        "hit": round(float(y[m].mean()), 4)})
    return out


def logit_recal(p, y) -> dict:
    """Calibration intercept/slope of y on logit(p) (slope 1, intercept 0 = calibrated). Newton IRLS."""
    x = np.log(clip(p) / (1 - clip(p)))
    X = np.column_stack([np.ones_like(x), x])
    b = np.zeros(2)
    for _ in range(50):
        mu = 1 / (1 + np.exp(-X @ b))
        W = mu * (1 - mu) + 1e-9
        step = np.linalg.solve(X.T @ (X * W[:, None]) + 1e-8 * np.eye(2), X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return {"intercept": round(float(b[0]), 4), "slope": round(float(b[1]), 4)}


def tail_coverage(qs: np.ndarray, y: np.ndarray) -> dict:
    """Upper-tail reliability: share of actuals above each model's P80/P90/P95 (targets 0.20/0.10/0.05)."""
    out = {}
    for lv in (80, 90, 95):
        out[f"above_p{lv}"] = round(float(np.mean(y > qs[:, lv])), 4)
    return out
