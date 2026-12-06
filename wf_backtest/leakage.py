"""Leakage checks run on every backtest before any metric is computed (deliverable 5).

A row leaks when information it uses could not have been known at bet time:
  bet_utc >= kickoff_utc                         bet placed after kickoff (or at it)
  model_asof_utc > bet_utc                       model/prediction made after the bet
  feature_asof_utc > bet_utc                     a feature (stats, injuries, lines) stamped after the bet
  train_max_kickoff_utc >= kickoff_utc           the model was trained on this game or a later one
  close_utc <= bet_utc with clv present          a "close" that is not later than the bet is not a close
Rows that fail are dropped from scoring and counted in the report.
"""
from __future__ import annotations

import pandas as pd

CHECKS = {
    "bet_after_kickoff": lambda d: d.bet_utc >= d.kickoff_utc,
    "model_after_bet": lambda d: d.model_asof_utc > d.bet_utc,
    "feature_after_bet": lambda d: d.feature_asof_utc > d.bet_utc,
    "trained_on_future": lambda d: d.train_max_kickoff_utc >= d.kickoff_utc,
    "close_not_after_bet": lambda d: d.close_utc.notna() & (d.close_utc <= d.bet_utc),
}
NEEDS = {"bet_after_kickoff": ["bet_utc", "kickoff_utc"], "model_after_bet": ["model_asof_utc", "bet_utc"],
         "feature_after_bet": ["feature_asof_utc", "bet_utc"], "trained_on_future": ["train_max_kickoff_utc", "kickoff_utc"],
         "close_not_after_bet": ["close_utc", "bet_utc"]}


def check(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return (clean rows, report). Missing columns mean that check could not run (reported, not assumed passed)."""
    bad = pd.Series(False, index=df.index)
    report = {}
    for name, fn in CHECKS.items():
        if not all(c in df.columns for c in NEEDS[name]):
            report[name] = "not checked (columns missing)"
            continue
        hit = fn(df).fillna(False)
        report[name] = int(hit.sum())
        bad |= hit
    report["rows_in"] = len(df)
    report["rows_dropped"] = int(bad.sum())
    return df[~bad].copy(), report
