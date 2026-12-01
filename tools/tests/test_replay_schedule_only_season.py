"""Old-season replay never accepts outcome or book data as pregame inputs."""
import pytest
import pandas as pd
from tools.replay_schedule_only_season import reconstruct_board,grade_fixed,actual_stat

def test_schedule_only_board_contains_no_postgame_facts():
    d=reconstruct_board("2025_09_TB_CAR",2025,9,"CAR","TB","2025-10-26")
    assert d["game"]["date"]=="2025-10-26"
    assert d["schema"]=="v733-retrospective-schedule-only/1"
    assert d["market"]["total"] is None
    assert d["books"]["markets"]=={}
    assert d["weather"]=={}
    assert d["reconstruction_notes"]["not_archived_pregame_snapshot"] is True
    assert "result" not in d and "score" not in d["game"]
    with pytest.raises(ValueError):
        reconstruct_board("2025_09_TB_CAR",2024,9,"CAR","TB","2025-10-26")

def test_actual_outcome_scored_after_model_fixed_threshold():
    actual=pd.DataFrame([{"gsis":"player1","recyds":54,"rectd":0,"rushtd":0,
                         "rushyds":0,"tgt":6,"rec":4}]).set_index("gsis")
    sim={"unconditional_records":[{
        "player_id":"player1","player_name":"Player A",
        "game_id":"2025_09_TB_CAR","method":"mc","market":"rec_yds",
        "source_cutoff":"2025-10-26","input_hash":"hashed",
        "audit_threshold_probabilities":[{"event":"stat_gte_threshold",
             "threshold":50,"probability":0.7}]}]}
    grade=grade_fixed(sim,actual)
    assert len(grade)==1
    assert grade[0]["event_occurred"]==1
    assert grade[0]["brier"]==pytest.approx(.09)
    assert grade[0]["p_at_least"]==.7
