"""Positional recall uses only earlier games, and a feature that misses worse stays recall-only."""
from engines.positional_memory import (
    defensive_environment,
    environment,
    gate_feature,
    parse_pass,
    parse_rush,
    recall_player,
    red_zone,
)


def test_the_book_line_names_the_lane_the_depth_and_the_red_zone():
    rush = parse_rush("(14:43) B.Robinson left tackle to ATL 28 for 11 yards (E.Wilson).")
    assert rush == {"player": "B.Robinson", "lane": "left_tackle", "side": "inside", "yards": 11}
    assert parse_rush("(12:15) B.Robinson right end to ATL 47 for 4 yards (I.Pace).")["side"] == "outside"
    thrown = parse_pass("(9:18) (Shotgun) B.Nix pass incomplete short left to J.Waddle [K.Benton].")
    assert thrown["player"] == "J.Waddle" and thrown["yards"] == 0 and thrown["complete"] is False
    deep = parse_pass("(3:46) (Shotgun) M.Rudolph pass short right to G.Bernard pushed ob at DEN 27 for 58 yards.")
    assert deep["yards"] == 58 and deep["direction"] == "right"
    assert red_zone("MIN 18", "ATL") is True
    assert red_zone("ATL 18", "ATL") is False
    assert red_zone("MIN 40", "ATL") is False


def test_a_feature_must_beat_the_later_weeks_by_half_a_yard_or_it_stays_memory():
    assert gate_feature(30, 29, 40) is True
    assert gate_feature(30, 29.6, 40) is False
    assert gate_feature(30, 29, 39) is False
    assert gate_feature(None, 10, 50) is False


def test_recall_uses_the_defense_already_on_file_and_does_not_invent_a_second_one():
    snapshot = {
        "players": {
            "DET:J.Gibbs": {
                "position": "RB",
                "profile": {"rush_yards_per_game": 80},
                "past_games": [{"week": 12, "opponent": "MIN"}],
            }
        },
        "defenses": {"TEN": {"season": {"rb_rush_yards": 140.0, "games": 12}}},
    }
    recalled = recall_player(snapshot, "DET", "J.Gibbs", "TEN")
    assert recalled["opponent_environment"] == {"rb_rush_yards": 140.0, "games": 12}
    assert recalled["forecast_use"] == "recall_only"
    assert recalled["projection_ready"] is False
    assert defensive_environment(snapshot, "TEN")["environment"]["rb_rush_yards"] == 140.0
    history = [
        {"week": 1, "wr_yards": 100, "te_yards": 10, "rb_rush_yards": 50, "rb_rec_yards": 5, "explosive_rush_10": 1, "explosive_rec_10": 2, "sacks": 1, "outside_rushes": 4, "charted_rushes": 10},
        {"week": 2, "wr_yards": 300, "te_yards": 10, "rb_rush_yards": 50, "rb_rec_yards": 5, "explosive_rush_10": 1, "explosive_rec_10": 2, "sacks": 1, "outside_rushes": 4, "charted_rushes": 10},
    ]
    before_week_two = environment(history, 2, "season")
    assert before_week_two["wr_yards"] == 100
    assert environment(history, 2, 5)["games"] == 1


def test_charted_profiles_use_only_weeks_before_the_lock(tmp_path):
    from engines.positional_memory import charted_profiles
    header = "game_id,season,week,team,opp,pfr_player_name,carries,ybc,yaco,rush_brk,rec_brk,drops,side\n"
    (tmp_path / "2026_wk12_pfr.csv").write_text(header + "g,2026,12,LA,SF,Kyren Williams,10,30,20,2,0,0,offense\n")
    (tmp_path / "2026_wk13_pfr.csv").write_text(header + "g,2026,13,LA,SF,Kyren Williams,10,90,90,9,0,0,offense\n")
    cards = charted_profiles(13, pfr_dir=tmp_path, ngs_dir=tmp_path)
    card = cards[("LAR", "K.Williams")]
    assert card["pfr_weeks"] == [12]
    assert card["yards_before_contact_per_carry"] == 3.0
    assert card["broken_tackles_rush"] == 2
