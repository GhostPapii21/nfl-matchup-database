"""Per-position PAVA (isotonic) calibration for research-only slate construction.

Board-construction layer only. Does not modify Model A / Model C equations, the
frozen 31/60 champion, or permanent ledgers.

Governance (hard-locked):
  research_only = True
  production_weight = 0.0
  projection_ready = False

Walk-forward rule:
  Fit each position's isotonic map on rows with week < w and a non-null breakout
  label. Prospective Weeks 15-18 labels are forced to NaN so they can never enter
  a fit, even if a caller passes labeled rows.

Caps are structural selection constraints (not tuned on W9-14 hits):
  uncapped: {"RB": 10, "WR": 10, "TE": 10}
  capped:   {"RB": 6, "WR": 6, "TE": 3}
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

from .opportunity_explosive import RESEARCH

PROSPECTIVE_WEEKS = frozenset({15, 16, 17, 18})
POSITIONS = ("RB", "WR", "TE")
RAW_SCORE = "challenger_breakout_prob"
CAL_SCORE = "challenger_breakout_prob_calibrated"

CAPS_NONE = {"RB": 10, "WR": 10, "TE": 10}
CAPS_STRUCTURAL = {"RB": 6, "WR": 6, "TE": 3}


@dataclass(frozen=True)
class CalibrationGovernance:
    research_only: bool = True
    production_weight: float = 0.0
    projection_ready: bool = False

    def __post_init__(self) -> None:
        if not self.research_only:
            raise ValueError("position calibration must keep research_only=True")
        if self.production_weight != 0.0:
            raise ValueError("position calibration must keep production_weight=0.0")
        if self.projection_ready:
            raise ValueError("position calibration must keep projection_ready=False")


@dataclass
class PositionCalibratorSet:
    """Per-position isotonic maps. Missing positions pass through raw probs."""

    models: dict[str, IsotonicRegression] = field(default_factory=dict)
    governance: CalibrationGovernance = field(default_factory=CalibrationGovernance)
    fit_weeks: tuple[int, ...] = ()
    fit_counts: dict[str, int] = field(default_factory=dict)

    def transform(self, pos: str, p_raw: np.ndarray) -> np.ndarray:
        p = np.clip(np.asarray(p_raw, dtype=float), 1e-6, 1 - 1e-6)
        model = self.models.get(pos)
        if model is None:
            return p
        return np.clip(model.predict(p), 0.0, 1.0)


def mask_prospective_labels(df: pd.DataFrame, label_col: str = "breakout") -> pd.DataFrame:
    """Force Weeks 15-18 labels to NaN so they never enter a calibrator fit."""
    out = df.copy()
    if "week" not in out.columns or label_col not in out.columns:
        return out
    prosp = out["week"].isin(PROSPECTIVE_WEEKS)
    out.loc[prosp, label_col] = np.nan
    return out


def fit_position_calibrators(
    history: pd.DataFrame,
    *,
    week: int,
    score_col: str = RAW_SCORE,
    label_col: str = "breakout",
    pos_col: str = "pos",
    min_rows: int = 20,
    min_positives: int = 3,
) -> PositionCalibratorSet:
    """Fit one increasing isotonic (PAVA) map per position on week < `week` only."""
    hist = mask_prospective_labels(history, label_col)
    prior = hist[hist["week"] < week].copy()
    prior[score_col] = pd.to_numeric(prior[score_col], errors="coerce")
    prior[label_col] = pd.to_numeric(prior[label_col], errors="coerce")
    prior = prior[prior[score_col].notna() & prior[label_col].notna()]

    models: dict[str, IsotonicRegression] = {}
    counts: dict[str, int] = {}
    for pos in POSITIONS:
        g = prior[prior[pos_col] == pos]
        counts[pos] = int(len(g))
        if len(g) < min_rows or int(g[label_col].sum()) < min_positives:
            continue
        ir = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
        ir.fit(g[score_col].to_numpy(float), g[label_col].to_numpy(float))
        models[pos] = ir

    return PositionCalibratorSet(
        models=models,
        fit_weeks=tuple(sorted(int(x) for x in prior["week"].unique())),
        fit_counts=counts,
    )


def _enforce_weakly_increasing(raw: np.ndarray, cal: np.ndarray) -> np.ndarray:
    """Along ascending raw order, force calibrated values to be non-decreasing."""
    raw = np.asarray(raw, dtype=float)
    cal = np.asarray(cal, dtype=float)
    n = len(raw)
    if n == 0:
        return cal
    order = np.argsort(raw, kind="mergesort")
    sorted_cal = cal[order].copy()
    for i in range(1, n):
        if sorted_cal[i] < sorted_cal[i - 1]:
            sorted_cal[i] = sorted_cal[i - 1]
    out = np.empty(n, dtype=float)
    out[order] = sorted_cal
    return out


def apply_position_calibration(
    frame: pd.DataFrame,
    calibrators: PositionCalibratorSet,
    *,
    score_col: str = RAW_SCORE,
    out_col: str = CAL_SCORE,
    pos_col: str = "pos",
) -> pd.DataFrame:
    """Add calibrated probabilities. Within each position, rank order is preserved.

    PAVA may flatten regions (ties). Selection uses raw as a secondary key so
    within-pool ordering matches the uncalibrated board.
    """
    out = frame.copy()
    raw = pd.to_numeric(out[score_col], errors="coerce").to_numpy(dtype=float)
    cal = np.array(raw, copy=True)
    for pos in POSITIONS:
        mask = (out[pos_col] == pos).to_numpy()
        if not mask.any():
            continue
        mapped = calibrators.transform(pos, raw[mask])
        cal[mask] = _enforce_weakly_increasing(raw[mask], mapped)
    out[out_col] = cal
    out["research_only"] = True
    out["production_weight"] = 0.0
    out["projection_ready"] = False
    return out


def within_pool_ranks_preserved(
    frame: pd.DataFrame,
    *,
    raw_col: str = RAW_SCORE,
    cal_col: str = CAL_SCORE,
    pos_col: str = "pos",
) -> bool:
    """True iff calibration is weakly monotone in raw within each position.

    Flat PAVA regions are allowed; board selection must use raw as tie-break so
    the within-pool order matches the uncalibrated ranking.
    """
    for pos, g in frame.groupby(pos_col):
        if pos not in POSITIONS or len(g) < 2:
            continue
        raw = pd.to_numeric(g[raw_col], errors="coerce").to_numpy(float)
        cal = pd.to_numeric(g[cal_col], errors="coerce").to_numpy(float)
        order = np.argsort(raw, kind="mergesort")
        if np.any(np.diff(cal[order]) < -1e-15):
            return False
        # With (cal, raw) descending sort, order must match raw descending
        by_raw = np.argsort(-raw, kind="mergesort")
        # lexsort: last key is primary; we want primary=-cal, secondary=-raw
        by_cal_raw = np.lexsort((-raw, -cal))
        if not np.array_equal(by_raw, by_cal_raw):
            return False
    return True


def select_topk_with_caps(
    frame: pd.DataFrame,
    *,
    score_col: str,
    k: int = 10,
    caps: Mapping[str, int] | None = None,
    pos_col: str = "pos",
    tiebreak_col: str | None = RAW_SCORE,
) -> pd.DataFrame:
    """Greedy top-k by score with optional per-position maximums."""
    caps = dict(caps or CAPS_NONE)
    sort_cols = [score_col]
    ascending = [False]
    if tiebreak_col and tiebreak_col in frame.columns and tiebreak_col != score_col:
        sort_cols.append(tiebreak_col)
        ascending.append(False)
    sort_cols.extend(["game_id", "team", "player_id"])
    ascending.extend([True, True, True])
    ranked = frame.sort_values(
        sort_cols,
        ascending=ascending,
        kind="mergesort",
    )
    picked = []
    counts = {p: 0 for p in POSITIONS}
    for _, row in ranked.iterrows():
        pos = row[pos_col]
        lim = caps.get(pos, k)
        if counts.get(pos, 0) >= lim:
            continue
        picked.append(row)
        counts[pos] = counts.get(pos, 0) + 1
        if len(picked) >= k:
            break
    return pd.DataFrame(picked) if picked else ranked.iloc[0:0].copy()


def build_research_slate(
    history: pd.DataFrame,
    week_frame: pd.DataFrame,
    *,
    week: int,
    caps: Mapping[str, int] | None = None,
    k: int = 10,
    score_col: str = RAW_SCORE,
) -> tuple[pd.DataFrame, PositionCalibratorSet, pd.DataFrame]:
    """Fit on week < w, calibrate week_frame, return (full calibrated frame, calibrators, top-k)."""
    cals = fit_position_calibrators(history, week=week, score_col=score_col)
    calibrated = apply_position_calibration(week_frame, cals, score_col=score_col)
    if not within_pool_ranks_preserved(calibrated, raw_col=score_col):
        raise AssertionError("calibration changed within-position rank order")
    top = select_topk_with_caps(calibrated, score_col=CAL_SCORE, k=k, caps=caps)
    return calibrated, cals, top


def position_mix(frame: pd.DataFrame, pos_col: str = "pos") -> dict[str, int]:
    if frame.empty or pos_col not in frame.columns:
        return {}
    return {str(p): int(n) for p, n in frame[pos_col].value_counts().items()}


__all__ = [
    "PROSPECTIVE_WEEKS",
    "CAPS_NONE",
    "CAPS_STRUCTURAL",
    "RAW_SCORE",
    "CAL_SCORE",
    "CalibrationGovernance",
    "PositionCalibratorSet",
    "mask_prospective_labels",
    "fit_position_calibrators",
    "apply_position_calibration",
    "within_pool_ranks_preserved",
    "select_topk_with_caps",
    "build_research_slate",
    "position_mix",
    "RESEARCH",
]
