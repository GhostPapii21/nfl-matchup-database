import pandas as pd

from engines import film_frames as FF


def test_read_scorebug_parses_quarter_clock_and_down():
    toks = [["0", 0.30, 0.90], ["13:35", 0.36, 0.89], ["1ST", 0.36, 0.92], ["3RD & 8", 0.37, 0.85], ["J. BURROW", 0.9, 0.88]]
    assert FF.read_scorebug(toks) == {"q": 1, "clock": 815, "dd": "3RD & 8"}


def test_read_scorebug_rejects_frames_without_clock():
    assert FF.read_scorebug([["1ST", 0.36, 0.92]]) is None
    assert FF.read_scorebug([["13:35", 0.36, 0.40], ["1ST", 0.36, 0.92]]) is None  # clock outside the scorebug band


def test_match_prefers_play_with_same_down_and_distance():
    plays = pd.DataFrame({"play_id": [1, 2], "qtr": [1, 1], "quarter_seconds_remaining": [830, 812], "down": [3, 4],
                          "ydstogo": [8, 2], "goal_to_go": [0, 0], "play_type": ["pass", "pass"], "desc": ["a", "b"]})
    ocr = {"f_00020.jpg": [["13:20", 0.36, 0.89], ["1ST", 0.36, 0.92], ["3RD & 8", 0.37, 0.85]]}
    rows = FF.match_frames(ocr, plays)
    assert rows[0]["play_id"] == 1


def test_play_runs_keeps_longest_run_per_play():
    rows = [{"f": "a", "t": 1, "play_id": 5}, {"f": "b", "t": 2}, {"f": "c", "t": 3, "play_id": 5}, {"f": "d", "t": 4, "play_id": 5}]
    r = FF.play_runs(rows)
    assert len(r) == 1 and [x["f"] for x in r[0]["fr"]] == ["c", "d"]
