import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
import score_book_test as S  # noqa: E402


def test_decimal_odds():
    assert abs(S.dec(-110) - 1.9090909) < 1e-6
    assert S.dec(150) == 2.5


def test_lines_snapshotted_before_kickoff():
    L = pd.read_csv(os.path.join(HERE, "main_lines_pregame_3mk.csv"))
    assert (pd.to_datetime(L.snapshot_commit_utc, utc=True) < pd.to_datetime(L.kickoff_utc, utc=True)).all()


def test_rec_rush_rows_match_prior_rebuild():
    L = pd.read_csv(os.path.join(HERE, "main_lines_pregame_3mk.csv"))
    O = pd.read_csv(os.path.join(HERE, "..", "book_edge_backtest_2026-12-01", "main_lines_pregame.csv"))
    k = ["game_id", "player_norm", "market", "line", "fair_over"]
    a = L[L.market != "receptions"][k].sort_values(k).reset_index(drop=True)
    assert a.equals(O[k].sort_values(k).reset_index(drop=True))
