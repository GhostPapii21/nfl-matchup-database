"""Paired-trial combined rushing + receiving yard distributions.

Quantile grids do not preserve cross-market dependence. This module accepts
only player/game/trial keyed component draws and forms combined yards before
quantiles or grading are computed.
"""
from __future__ import annotations

import re
from datetime import datetime

import numpy as np
import pandas as pd

GAME_ID = re.compile(r"^20\d{2}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}$")
GSIS_ID = re.compile(r"^\d{2}-\d{7}$")
REQUIRED = ("game_id", "player_id", "trial_id", "execution_id", "method", "scenario",
            "rushing_yards", "receiving_yards", "forecast_at", "kickoff", "source_cutoff",
            "seed", "input_hash", "code_sha", "expected_trials")
EXECUTION_KEYS = ("game_id", "execution_id", "method", "scenario")
GROUP_KEYS = (*EXECUTION_KEYS, "player_id")
PROVENANCE = ("forecast_at", "kickoff", "source_cutoff", "seed", "input_hash", "code_sha", "expected_trials")


def _aware_timestamp(value):
    text = str(value).replace("Z", "+00:00")
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("invalid paired archive timestamp") from None
    if stamp.utcoffset() is None:
        raise ValueError("paired archive timestamps require an explicit timezone")
    return stamp


def canonical_game_id(value) -> str:
    """Normalize NFL game-id casing/whitespace without guessing team IDs."""
    value = str(value).strip().upper()
    if not GAME_ID.fullmatch(value):
        raise ValueError(f"invalid NFL game identifier: {value!r}")
    return value


def canonical_player_id(value) -> str:
    """Accept stable GSIS IDs only; names and fuzzy crosswalks are not valid keys."""
    value = str(value).strip()
    if not GSIS_ID.fullmatch(value):
        raise ValueError(f"invalid GSIS player identifier: {value!r}")
    return value


def paired_combined_draws(rushing_yards, receiving_yards, *, expected_trials=None) -> np.ndarray:
    """Add paired component draws index by index, preserving dependence."""
    rush = np.asarray(rushing_yards, dtype=np.float64)
    rec = np.asarray(receiving_yards, dtype=np.float64)
    if rush.ndim != 1 or rec.ndim != 1 or rush.shape != rec.shape or not rush.size:
        raise ValueError("rushing and receiving draws must be non-empty paired 1-D arrays")
    if expected_trials is not None and len(rush) != int(expected_trials):
        raise ValueError("paired draw count does not match expected trial count")
    if not (np.isfinite(rush).all() and np.isfinite(rec).all()):
        raise ValueError("nonfinite component draw")
    # Negative component yards are valid (e.g., a sack/scramble or a loss on a
    # receiving lateral). Do not floor or clip either component.
    with np.errstate(over="ignore"):
        combined = rush + rec
    if not np.isfinite(combined).all():
        raise ValueError("nonfinite combined draw")
    return combined


def validate_archive(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate a long-form paired draw archive and add exact combined values.

    Required fields include stable game/player/trial/execution IDs, both
    components, method/scenario, pregame timestamps, seed, and code/input hashes.
    A missing component row is not interpreted as zero; every row must carry
    both component values for the same trial.
    """
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("paired draw archive must be a DataFrame")
    missing = [c for c in REQUIRED if c not in frame.columns]
    if missing:
        raise ValueError(f"paired draw archive missing required fields: {missing}")
    out = frame.copy()
    if out[list(REQUIRED)].isna().any().any():
        raise ValueError("paired draw archive contains missing key/component values")
    out["game_id"] = out.game_id.map(canonical_game_id)
    out["player_id"] = out.player_id.map(canonical_player_id)
    out["trial_id"] = out.trial_id.astype(str).str.strip()
    if (out.trial_id == "").any():
        raise ValueError("empty trial identifier")
    for c in ("rushing_yards", "receiving_yards"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
        if out[c].isna().any() or not np.isfinite(out[c].to_numpy(dtype=float)).all():
            raise ValueError(f"invalid numeric component: {c}")
    for c in ("execution_id", "method", "scenario", "input_hash", "code_sha"):
        out[c] = out[c].astype(str).str.strip()
        if (out[c] == "").any():
            raise ValueError(f"empty {c}")
    for col in ("forecast_at", "kickoff", "source_cutoff"):
        out[col] = pd.to_datetime(out[col].map(_aware_timestamp), utc=True, errors="coerce")
        if out[col].isna().any():
            raise ValueError(f"invalid timestamp: {col}")
    if (out.forecast_at >= out.kickoff).any() or (out.source_cutoff > out.forecast_at).any():
        raise ValueError("paired forecast has a late lock or a future source cutoff")
    if not out.input_hash.str.fullmatch(r"[0-9a-fA-F]{64}").all():
        raise ValueError("input_hash must be a SHA-256 hex digest")
    if not out.code_sha.str.fullmatch(r"[0-9a-fA-F]{40,64}").all():
        raise ValueError("code_sha must be a Git SHA or SHA-256 hex digest")
    out["seed"] = pd.to_numeric(out.seed, errors="coerce")
    if not np.isfinite(out.seed).all() or (out.seed < 0).any() or (out.seed != np.floor(out.seed)).any():
        raise ValueError("seed must be an integer")
    out["expected_trials"] = pd.to_numeric(out.expected_trials, errors="coerce")
    if not np.isfinite(out.expected_trials).all() or (out.expected_trials < 1).any() or (out.expected_trials != np.floor(out.expected_trials)).any():
        raise ValueError("expected_trials must be a positive integer")
    key = [*GROUP_KEYS, "trial_id"]
    if out.duplicated(key).any():
        raise ValueError("duplicate player/game/method/scenario/trial record")
    trial_numbers = pd.to_numeric(out.trial_id, errors="coerce")
    if not np.isfinite(trial_numbers).all() or (trial_numbers < 0).any() or (trial_numbers != np.floor(trial_numbers)).any():
        raise ValueError("trial_id must be a nonnegative integer draw index")
    if (trial_numbers >= 2 ** 63).any():
        raise ValueError("trial_id exceeds the index range")
    out["trial_id"] = trial_numbers.astype("int64")
    provenance_counts = out.groupby(list(EXECUTION_KEYS), sort=False)[list(PROVENANCE)].nunique()
    for field in PROVENANCE:
        if (provenance_counts[field] != 1).any():
            raise ValueError(f"paired-run provenance varies within execution: {field}")
    for _, group in out.groupby(list(GROUP_KEYS), sort=False):
        observed = np.sort(group.trial_id.to_numpy(dtype=np.int64))
        declared = group.expected_trials.unique()
        if len(declared) != 1 or int(declared[0]) != len(observed):
            raise ValueError("paired archive does not match declared expected trial count")
        if not np.array_equal(observed, np.arange(len(observed), dtype=np.int64)):
            raise ValueError("paired archive has missing or noncontiguous trial rows")
    out["combined_yards"] = paired_combined_draws(out.rushing_yards, out.receiving_yards)
    return out.sort_values(key, kind="stable").reset_index(drop=True)


def forecast_rows(frame: pd.DataFrame, *, method="mc", scenario="unconditional", n_quantiles=605) -> pd.DataFrame:
    """Return paired empirical distributions for an explicitly selected arm."""
    if n_quantiles < 2:
        raise ValueError("n_quantiles must be at least two")
    valid = validate_archive(frame)
    selected = valid[(valid.method == method) & (valid.scenario == scenario)]
    rows = []
    probs = np.linspace(0.0, 1.0, n_quantiles)
    by = ["game_id", "player_id", "execution_id"]
    for (game_id, player_id, execution_id), group in selected.groupby(by, sort=True):
        values = group.sort_values("trial_id", kind="stable").combined_yards.to_numpy(dtype=float)
        rows.append({"game_id": game_id, "player_id": player_id, "method": method,
                     "scenario": scenario, "execution_id": execution_id, "trial_count": len(values),
                     **{field: group[field].iloc[0] for field in PROVENANCE},
                     "draws": values.copy(), "q": np.quantile(values, probs)})
    return pd.DataFrame(rows)


def join_actuals(forecasts: pd.DataFrame, actuals: pd.DataFrame) -> pd.DataFrame:
    """Join paired forecasts to verified actuals, rejecting duplicate identities."""
    required = {"game_id", "player_id", "combined_yds"}
    if not required.issubset(actuals.columns):
        raise ValueError(f"actuals missing required fields: {sorted(required - set(actuals.columns))}")
    a = actuals[list(required)].copy()
    a["game_id"] = a.game_id.map(canonical_game_id)
    a["player_id"] = a.player_id.map(canonical_player_id)
    a["combined_yds"] = pd.to_numeric(a.combined_yds, errors="coerce")
    if a.combined_yds.isna().any() or not np.isfinite(a.combined_yds.to_numpy(dtype=float)).all():
        raise ValueError("actual combined yards are missing or nonfinite")
    if a.duplicated(["game_id", "player_id"]).any():
        raise ValueError("duplicate actual player/game identity")
    joined = forecasts.merge(a, on=["game_id", "player_id"], how="left", validate="one_to_one")
    if joined.combined_yds.isna().any():
        raise ValueError("verified actual missing for one or more paired forecasts")
    return joined


def diagnose_components(*, projected_rush, actual_rush, projected_receiving, actual_receiving) -> dict:
    """Decompose a combined-yard error into component errors without causal claims."""
    vals = [projected_rush, actual_rush, projected_receiving, actual_receiving]
    vals = [float(v) for v in vals]
    if not np.isfinite(vals).all():
        raise ValueError("component diagnosis requires finite values")
    rush_error = vals[1] - vals[0]
    receiving_error = vals[3] - vals[2]
    return {"rush_yards_error": rush_error, "receiving_yards_error": receiving_error,
            "combined_yards_error": rush_error + receiving_error,
            "interpretation": "component error decomposition; not a causal attribution"}
