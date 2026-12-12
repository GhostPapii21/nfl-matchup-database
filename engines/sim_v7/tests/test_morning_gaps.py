"""The three morning gaps: recall on every forecast entry, memory reload, kickoff order."""
from datetime import datetime, timedelta, timezone

import pytest

from engines.asof import WEEK_DATE_IS_LEAKAGE_FREE, earlier_games, kickoff_utc
from engines.learning_memory import load, memory_hash, save
from engines.sim_v7.cli import simulate_game
from engines.sim_v7.lesson_gate import LEDGER, receipt_for_board


def test_same_day_kickoffs_are_ordered_and_a_missing_time_is_not_leakage_free():
    games = [
        ("early", "2026-12-13", "13:00"),
        ("late", "2026-12-13", "16:25"),
        ("thursday", "2026-12-10", "20:15"),
        ("untimed", "2026-12-12", ""),
    ]
    ids, free = earlier_games(games, "2026-12-13", "16:25")
    assert free is True
    assert ids == ["early", "thursday"]
    ids, free = earlier_games(games, "2026-12-13", "13:00")
    assert "late" not in ids and "early" not in ids
    assert "thursday" in ids
    ids, free = earlier_games(games, "2026-12-13", "")
    assert free is False
    assert ids == ["thursday", "untimed"]
    assert "early" not in ids
    assert WEEK_DATE_IS_LEAKAGE_FREE is False
    assert kickoff_utc("2026-12-10", "20:15").tzinfo is not None


def test_week_minimum_date_is_not_a_leakage_free_cutoff():
    pytest.importorskip("scipy")
    import pandas as pd
    from engines.spatial.qdre import week_cutoffs
    frame = pd.DataFrame({
        "season": [2026, 2026],
        "week": [14, 14],
        "game_date": ["2026-12-10", "2026-12-13"],
    })
    cuts = week_cutoffs(frame, [(2026, 14)])
    assert cuts == [(2026, 14, "2026-12-10")]
    assert "T" not in str(cuts[0][2])
    assert WEEK_DATE_IS_LEAKAGE_FREE is False


def test_memory_survives_a_new_load(tmp_path):
    path = tmp_path / "ledger.json"
    kickoff = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    forecast_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    board = {"weather": {"kickoff_utc": kickoff}}
    with pytest.raises(ValueError, match="authoritative lesson ledger is missing"):
        receipt_for_board("2026_14_MIN_NE", board, forecast_at, ledger_path=str(path))
    save(path, load(path))
    receipt, _when, _kick = receipt_for_board("2026_14_MIN_NE", board, forecast_at, ledger_path=str(path))
    # Persist that ledger the way a deployment would, then read it back from disk.
    loaded = load(path)
    from engines.learning_memory import recall
    recall(loaded, engine="defense", subject_role="defense", subject_id="2026_14_MIN_NE",
           situation=None, forecast_at=forecast_at, kickoff=kickoff, features=None)
    save(path, loaded)
    again = load(path)
    assert again["projection_ready"] is False
    assert memory_hash(again) == memory_hash(loaded)
    assert again["recalls"][0]["recall_id"] == loaded["recalls"][0]["recall_id"]
    assert str(LEDGER).endswith("research/learning_memory/ledger.json")
    assert receipt["silent_bypass"] is False


def test_spatial_and_dooe_refuse_a_forecast_without_recall(tmp_path):
    pytest.importorskip("scipy")
    from engines.dooe.slate import main as dooe_main
    from engines.spatial.slate import main as spatial_main
    with pytest.raises(SystemExit):
        spatial_main(["--frozen", str(tmp_path), "--out", str(tmp_path), "--n", "10"])
    with pytest.raises(SystemExit):
        dooe_main(["--out", str(tmp_path), "--n", "10"])


def test_monte_carlo_and_gr_share_the_gated_sim_entry():
    with pytest.raises(ValueError, match="mandatory pregame lesson recall missing"):
        simulate_game("2026_14_MIN_NE", n=5, methods=("mc", "gr"), require_lesson_recall=True, log=lambda *_: None)
