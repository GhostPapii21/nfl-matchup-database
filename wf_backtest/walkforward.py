"""Walk-forward runner: for each fold (week), fit only on rows that kicked off before the fold's first kickoff."""
from __future__ import annotations

from typing import Callable

import pandas as pd


def walk_forward(df: pd.DataFrame, fit: Callable, predict: Callable, fold_col: str = "fold",
                 time_col: str = "kickoff_utc", min_train: int = 200) -> pd.DataFrame:
    """fit(train_df) -> model; predict(model, test_df) -> array of probabilities.
    Returns the test rows with p_model and train_max_kickoff_utc (checked by leakage.check)."""
    out = []
    for fold in sorted(df[fold_col].unique()):
        test = df[df[fold_col] == fold]
        start = test[time_col].min()
        train = df[df[time_col] < start]
        if len(train) < min_train:
            continue
        model = fit(train)
        t = test.copy()
        t["p_model"] = predict(model, t)
        t["train_max_kickoff_utc"] = train[time_col].max()
        t["train_rows"] = len(train)
        out.append(t)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()
