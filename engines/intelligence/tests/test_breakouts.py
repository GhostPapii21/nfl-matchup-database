from types import SimpleNamespace

import pandas as pd
import pytest

from engines.intelligence import breakouts as K

HEAD = "game_id,player_id,player,market,bar,chance,called_utc,kickoff_utc,box_score,why\n"


def _hist(rows=()):
    return SimpleNamespace(players=pd.DataFrame(rows, columns=["game_id", "player_id", "rec_yds"]), teams=pd.DataFrame({"game_id": [r[0] for r in rows]}))


def _write(root, *rows):
    f = root / K.CALLS
    f.parent.mkdir(parents=True)
    f.write_text(HEAD + "\n".join(rows) + "\n")


def test_misses_count_and_an_unplayed_game_waits(tmp_path):
    _write(tmp_path, "g1,a,A,rec_yds,60,0.2,2026-12-25T17:00:00Z,2026-12-25T18:00:00Z,105,x", "g1,b,B,rec_yds,100,0.1,2026-12-25T17:00:00Z,2026-12-25T18:00:00Z,57,x",
           "g2,c,C,rec_yds,60,0.2,2026-12-25T17:00:00Z,2026-12-26T18:00Z,,x")
    r = K.track(_hist(), tmp_path)
    assert (r["graded"], r["hit"], r["expected"], r["by"]) == (2, 1, .3, {"hand": [1, 2]})


def test_play_data_replaces_the_box_score(tmp_path):
    _write(tmp_path, "g1,a,A,rec_yds,60,0.2,2026-12-25T17:00:00Z,2026-12-25T18:00:00Z,105,x")
    assert K.track(_hist([("g1", "a", 50.0)]), tmp_path)["hit"] == 0


def test_a_call_after_kickoff_is_refused(tmp_path):
    _write(tmp_path, "g1,a,A,rec_yds,60,0.2,2026-12-25T18:01:00Z,2026-12-25T18:00:00Z,105,x")
    with pytest.raises(ValueError):
        K.track(_hist(), tmp_path)
