"""Per-position / pool PAVA calibration for research-only slate construction.

Board-construction layer only. Does not modify Model A / Model C equations, the
frozen 31/60 champion, or permanent ledgers.

Governance (hard-locked):
  research_only = True
  production_weight = 0.0
  projection_ready = False

Walk-forward rule:
  Fit calibrators on rows with week < w only. Prospective Weeks 15-18 labels are
  forced to NaN so they can never enter a fit.

Caps are structural selection constraints (not tuned on W9-14 hits):
  uncapped: {"RB": 10, "WR": 10, "TE": 10}
  capped:   {"RB": 6, "WR": 6, "TE": 3}

Default calibration pools follow Model A / Model C:
  WR+TE share a WR_TE pool; RB is calibrated separately.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

from .opportunity_explosive import RESEARCH

PROSPECTIVE_WEEKS = frozenset({15, 16, 17, 18})
POSITIONS = ("RB", "WR", "TE")
RAW_SCORE = "challenger_breakout_prob"
CAL_SCORE = "challenger_breakout_prob_calibrated"

CAPS_NONE = {"RB": 10, "WR": 10, "TE": 10}
CAPS_STRUCTURAL = {"RB": 6, "WR": 6, "TE": 3}
DEFAULT_POOL_MAP = {"WR": "WR_TE", "TE": "WR_TE", "RB": "RB"}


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


def mask_prospective_labels(df: pd.DataFrame, label_col: str = "breakout") -> pd.DataFrame:
    """Force Weeks 15-18 labels to NaN so they never enter a calibrator fit."""
    out = df.copy()
    if "week" not in out.columns or label_col not in out.columns:
        return out
    prosp = out["week"].isin(PROSPECTIVE_WEEKS)
    out.loc[prosp, label_col] = np.nan
    return out


def _pava_monotone_increasing(y: np.ndarray, weights: Optional[np.ndarray] = None) -> np.ndarray:
    """
    Pool Adjacent Violators Algorithm (PAVA) for non-decreasing isotonic regression
    on [0, 1] probabilities. Pure NumPy implementation.
    """
    y_arr = np.asarray(y, dtype=float)
    n = len(y_arr)
    if n == 0:
        return np.array([], dtype=float)
    if n == 1:
        return np.clip(y_arr.copy(), 0.0, 1.0)

    w_arr = np.ones(n, dtype=float) if weights is None else np.asarray(weights, dtype=float)

    # Each block tracks: [weighted_sum, total_weight, start_idx, end_idx_exclusive]
    blocks: List[List[float]] = []
    for i in range(n):
        blocks.append([float(y_arr[i] * w_arr[i]), float(w_arr[i]), float(i), float(i + 1)])
        while len(blocks) >= 2:
            prev_mean = blocks[-2][0] / max(blocks[-2][1], 1e-12)
            curr_mean = blocks[-1][0] / max(blocks[-1][1], 1e-12)
            if prev_mean > curr_mean + 1e-15:
                b_last = blocks.pop()
                b_prev = blocks[-1]
                b_prev[0] += b_last[0]
                b_prev[1] += b_last[1]
                b_prev[3] = b_last[3]
            else:
                break

    fitted = np.empty(n, dtype=float)
    for w_sum, w_tot, s_f, e_f in blocks:
        val = np.clip(w_sum / max(w_tot, 1e-12), 0.0, 1.0)
        fitted[int(s_f) : int(e_f)] = val
    return fitted


@dataclass
class IsotonicPositionCalibrator:
    """Piecewise-constant non-decreasing probability calibrator for a single position pool."""

    x_knots: np.ndarray
    y_knots: np.ndarray
    fallback_prob: float = 0.05

    @classmethod
    def fit(
        cls,
        raw_probs: np.ndarray,
        actuals: np.ndarray,
        min_samples: int = 15,
    ) -> "IsotonicPositionCalibrator":
        p = np.clip(np.asarray(raw_probs, dtype=float), 0.0, 1.0)
        y = np.asarray(actuals, dtype=float)
        mask = ~np.isnan(p) & ~np.isnan(y)
        p = p[mask]
        y = y[mask]

        if len(p) == 0:
            return cls(
                x_knots=np.array([0.0, 1.0], dtype=float),
                y_knots=np.array([0.05, 0.05], dtype=float),
                fallback_prob=0.05,
            )

        fallback = float(np.clip(np.mean(y), 0.005, 0.95))
        if len(p) < min_samples:
            # Shrink weakly toward empirical base rate when sample is tiny
            x_sorted = np.sort(np.unique(np.concatenate(([0.0, 1.0], p))))
            y_flat = np.full_like(x_sorted, fallback, dtype=float)
            return cls(x_knots=x_sorted, y_knots=y_flat, fallback_prob=fallback)

        order = np.argsort(p, kind="mergesort")
        p_sorted = p[order]
        y_sorted = y[order]

        # Average actuals for tied raw probabilities before PAVA
        unique_p, inv_idx = np.unique(p_sorted, return_inverse=True)
        group_sums = np.bincount(inv_idx, weights=y_sorted)
        group_counts = np.bincount(inv_idx)
        group_means = group_sums / np.maximum(group_counts, 1)

        iso_means = _pava_monotone_increasing(group_means, weights=group_counts.astype(float))

        # Ensure domain spans [0.0, 1.0]
        if unique_p[0] > 0.0:
            x_knots = np.concatenate(([0.0], unique_p))
            y_knots = np.concatenate(([iso_means[0]], iso_means))
        else:
            x_knots = unique_p
            y_knots = iso_means

        if x_knots[-1] < 1.0:
            x_knots = np.concatenate((x_knots, [1.0]))
            y_knots = np.concatenate((y_knots, [y_knots[-1]]))

        return cls(x_knots=x_knots, y_knots=y_knots, fallback_prob=fallback)

    def transform(self, raw_probs: np.ndarray) -> np.ndarray:
        p = np.clip(np.asarray(raw_probs, dtype=float), 0.0, 1.0)
        out = np.full_like(p, self.fallback_prob, dtype=float)
        valid = ~np.isnan(p)
        if np.any(valid):
            # Step-function lookup using right-side searchsorted preserves exact monotonicity
            idx = np.searchsorted(self.x_knots, p[valid], side="right") - 1
            idx = np.clip(idx, 0, len(self.y_knots) - 1)
            out[valid] = self.y_knots[idx]
        return np.clip(out, 0.0, 1.0)


class PositionCalibratedSlateBuilder:
    """
    Calibrates position breakout probabilities on strictly historical prior weeks
    and builds a balanced weekly Top-K slate while preserving within-position rank order.
    """

    def __init__(
        self,
        top_k: int = 10,
        min_cal_samples: int = 15,
        max_per_position: Optional[Dict[str, int]] = None,
        pool_map: Optional[Dict[str, str]] = None,
    ) -> None:
        CalibrationGovernance()  # hard-lock research-only governance
        self.top_k = top_k
        self.min_cal_samples = min_cal_samples
        # Default cap prevents one position from dominating all 10 spots (e.g., 58/60 RB)
        self.max_per_position = max_per_position or dict(CAPS_STRUCTURAL)
        # Map raw position to calibration pool ('WR_TE' for Model A, 'RB' for Model C)
        self.pool_map = pool_map or dict(DEFAULT_POOL_MAP)

    def _assign_pool(self, pos_series: pd.Series) -> pd.Series:
        return pos_series.astype(str).str.upper().map(self.pool_map).fillna(pos_series.astype(str).str.upper())

    def calibrate_walk_forward(
        self,
        df: pd.DataFrame,
        prob_col: str = "raw_breakout_prob",
        actual_col: str = "actual_breakout",
        week_col: str = "week",
        position_col: str = "position",
        out_col: str = "cal_breakout_prob",
    ) -> pd.DataFrame:
        """
        For each week W, fits a separate calibrator per position pool using ONLY
        rows with week < W. No future or same-week data is used to fit W's calibrator.
        Prospective Weeks 15-18 labels are masked to NaN before any fit.
        """
        work = mask_prospective_labels(df, label_col=actual_col)
        work["_pool"] = self._assign_pool(work[position_col])
        work[out_col] = np.nan

        weeks = sorted(work[week_col].dropna().unique())
        for w in weeks:
            hist_mask = work[week_col] < w
            curr_mask = work[week_col] == w
            if not np.any(curr_mask):
                continue

            hist_df = work.loc[hist_mask]
            for pool_name, pool_curr_idx in work.loc[curr_mask].groupby("_pool").groups.items():
                pool_hist = hist_df[hist_df["_pool"] == pool_name]
                # Drop NaN labels (includes masked prospective weeks)
                if len(pool_hist) > 0:
                    usable = pool_hist[prob_col].notna() & pool_hist[actual_col].notna()
                    pool_hist = pool_hist.loc[usable]
                cal = IsotonicPositionCalibrator.fit(
                    raw_probs=pool_hist[prob_col].to_numpy() if len(pool_hist) > 0 else np.array([]),
                    actuals=pool_hist[actual_col].to_numpy() if len(pool_hist) > 0 else np.array([]),
                    min_samples=self.min_cal_samples,
                )
                work.loc[pool_curr_idx, out_col] = cal.transform(
                    work.loc[pool_curr_idx, prob_col].to_numpy()
                )

        # Within each week and pool, verify rank invariance between raw and calibrated probs
        work["_within_pool_raw_rank"] = work.groupby([week_col, "_pool"])[prob_col].rank(
            method="first", ascending=False
        )
        work["_within_pool_cal_rank"] = work.groupby([week_col, "_pool"])[out_col].rank(
            method="first", ascending=False
        )
        work["research_only"] = True
        work["production_weight"] = 0.0
        work["projection_ready"] = False
        return work.drop(columns=["_pool"])

    def select_balanced_weekly_slate(
        self,
        df: pd.DataFrame,
        score_col: str = "cal_breakout_prob",
        tie_breaker_col: str = "raw_breakout_prob",
        week_col: str = "week",
        position_col: str = "position",
        eligible_col: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        Selects up to `top_k` players per week in descending `score_col` order,
        respecting `max_per_position` caps without altering ordering within any position.
        """
        work = df.copy()
        if eligible_col and eligible_col in work.columns:
            work = work[work[eligible_col].fillna(False)].copy()

        selected_chunks: List[pd.DataFrame] = []
        for _, week_df in work.groupby(week_col, dropna=False, sort=True):
            sort_cols = [score_col]
            if tie_breaker_col in week_df.columns and tie_breaker_col != score_col:
                sort_cols.append(tie_breaker_col)

            ranked = week_df.sort_values(sort_cols, ascending=[False] * len(sort_cols), kind="mergesort")
            pos_counts: Dict[str, int] = {}
            picked_indices: List[object] = []

            for idx, row in ranked.iterrows():
                if len(picked_indices) >= self.top_k:
                    break
                pos = str(row[position_col]).upper()
                cap = self.max_per_position.get(pos, self.top_k)
                current_cnt = pos_counts.get(pos, 0)
                if current_cnt < cap:
                    picked_indices.append(idx)
                    pos_counts[pos] = current_cnt + 1

            # Fallback pass if strict caps left < top_k slots open
            if len(picked_indices) < self.top_k:
                picked_set = set(picked_indices)
                for idx, _ in ranked.iterrows():
                    if len(picked_indices) >= self.top_k:
                        break
                    if idx not in picked_set:
                        picked_indices.append(idx)
                        picked_set.add(idx)

            chosen = ranked.loc[picked_indices].copy()
            chosen["_slate_rank"] = np.arange(1, len(chosen) + 1)
            selected_chunks.append(chosen)

        if not selected_chunks:
            return pd.DataFrame()
        return pd.concat(selected_chunks, axis=0).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Thin adapters used by hurdle_joint_eval (column names aligned to challengers)
# ---------------------------------------------------------------------------


@dataclass
class PositionCalibratorSet:
    """Per-pool isotonic maps fitted on week < target week."""

    models: dict[str, IsotonicPositionCalibrator]
    governance: CalibrationGovernance
    fit_weeks: tuple[int, ...]
    fit_counts: dict[str, int]
    pool_map: dict[str, str]

    def transform(self, pos: str, p_raw: np.ndarray) -> np.ndarray:
        pool = self.pool_map.get(str(pos).upper(), str(pos).upper())
        model = self.models.get(pool)
        if model is None:
            return np.clip(np.asarray(p_raw, dtype=float), 1e-6, 1 - 1e-6)
        return model.transform(p_raw)


def fit_position_calibrators(
    history: pd.DataFrame,
    *,
    week: int,
    score_col: str = RAW_SCORE,
    label_col: str = "breakout",
    pos_col: str = "pos",
    min_samples: int = 15,
    pool_map: Optional[Dict[str, str]] = None,
) -> PositionCalibratorSet:
    """Fit one increasing PAVA map per calibration pool on week < `week` only."""
    pool_map = dict(pool_map or DEFAULT_POOL_MAP)
    hist = mask_prospective_labels(history, label_col)
    prior = hist[hist["week"] < week].copy()
    prior[score_col] = pd.to_numeric(prior[score_col], errors="coerce")
    prior[label_col] = pd.to_numeric(prior[label_col], errors="coerce")
    prior = prior[prior[score_col].notna() & prior[label_col].notna()]
    prior["_pool"] = prior[pos_col].astype(str).str.upper().map(pool_map).fillna(
        prior[pos_col].astype(str).str.upper()
    )

    models: dict[str, IsotonicPositionCalibrator] = {}
    counts: dict[str, int] = {}
    for pool_name, g in prior.groupby("_pool"):
        counts[str(pool_name)] = int(len(g))
        models[str(pool_name)] = IsotonicPositionCalibrator.fit(
            g[score_col].to_numpy(float),
            g[label_col].to_numpy(float),
            min_samples=min_samples,
        )
    # Also expose per-position counts for diagnostics
    for pos in POSITIONS:
        if pos not in counts:
            counts[pos] = int((prior[pos_col].astype(str).str.upper() == pos).sum())

    return PositionCalibratorSet(
        models=models,
        governance=CalibrationGovernance(),
        fit_weeks=tuple(sorted(int(x) for x in prior["week"].unique())) if len(prior) else (),
        fit_counts=counts,
        pool_map=pool_map,
    )


def apply_position_calibration(
    frame: pd.DataFrame,
    calibrators: PositionCalibratorSet,
    *,
    score_col: str = RAW_SCORE,
    out_col: str = CAL_SCORE,
    pos_col: str = "pos",
) -> pd.DataFrame:
    """Add calibrated probabilities. Within each pool, rank order is preserved."""
    out = frame.copy()
    raw = pd.to_numeric(out[score_col], errors="coerce").to_numpy(dtype=float)
    cal = np.array(raw, copy=True)
    pools = out[pos_col].astype(str).str.upper().map(calibrators.pool_map).fillna(
        out[pos_col].astype(str).str.upper()
    )
    for pool_name in pools.dropna().unique():
        mask = (pools == pool_name).to_numpy()
        if not mask.any():
            continue
        model = calibrators.models.get(str(pool_name))
        if model is None:
            continue
        cal[mask] = model.transform(raw[mask])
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
    pool_map: Optional[Dict[str, str]] = None,
) -> bool:
    """True iff calibration is weakly monotone in raw within each calibration pool.

    Flat PAVA regions are allowed; board selection uses raw as tie-break so the
    within-pool order matches the uncalibrated ranking.
    """
    pool_map = dict(pool_map or DEFAULT_POOL_MAP)
    work = frame.copy()
    work["_pool"] = work[pos_col].astype(str).str.upper().map(pool_map).fillna(
        work[pos_col].astype(str).str.upper()
    )
    for _, g in work.groupby("_pool"):
        if len(g) < 2:
            continue
        raw = pd.to_numeric(g[raw_col], errors="coerce").to_numpy(float)
        cal = pd.to_numeric(g[cal_col], errors="coerce").to_numpy(float)
        order = np.argsort(raw, kind="mergesort")
        if np.any(np.diff(cal[order]) < -1e-15):
            return False
        by_raw = np.argsort(-raw, kind="mergesort")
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
    builder = PositionCalibratedSlateBuilder(top_k=k, max_per_position=dict(caps or CAPS_NONE))
    week_col = "week" if "week" in frame.columns else None
    work = frame.copy()
    if week_col is None:
        work = work.assign(week=0)
        week_col = "week"
    # Alias columns expected by builder when using challenger names
    if score_col != "cal_breakout_prob" and "cal_breakout_prob" not in work.columns:
        work["cal_breakout_prob"] = work[score_col]
    tb = tiebreak_col if tiebreak_col and tiebreak_col in work.columns else score_col
    if tb != "raw_breakout_prob" and "raw_breakout_prob" not in work.columns:
        work["raw_breakout_prob"] = work[tb] if tb in work.columns else work[score_col]
    if pos_col != "position":
        work["position"] = work[pos_col]
    return builder.select_balanced_weekly_slate(
        work,
        score_col=score_col if score_col in work.columns else "cal_breakout_prob",
        tie_breaker_col=tb if tb in work.columns else "raw_breakout_prob",
        week_col=week_col,
        position_col="position",
    )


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
    col = pos_col if pos_col in frame.columns else ("position" if "position" in frame.columns else None)
    if frame.empty or col is None:
        return {}
    return {str(p): int(n) for p, n in frame[col].value_counts().items()}


__all__ = [
    "PROSPECTIVE_WEEKS",
    "CAPS_NONE",
    "CAPS_STRUCTURAL",
    "DEFAULT_POOL_MAP",
    "RAW_SCORE",
    "CAL_SCORE",
    "CalibrationGovernance",
    "IsotonicPositionCalibrator",
    "PositionCalibratedSlateBuilder",
    "PositionCalibratorSet",
    "mask_prospective_labels",
    "fit_position_calibrators",
    "apply_position_calibration",
    "within_pool_ranks_preserved",
    "select_topk_with_caps",
    "build_research_slate",
    "position_mix",
    "RESEARCH",
    "_pava_monotone_increasing",
]
