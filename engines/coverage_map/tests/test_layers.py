import numpy as np
import pandas as pd

from engines.coverage_map import layers as Y
from engines.coverage_map import model as M


def _pbp(seasons=((2025, 4), (2026, 5)), dropbacks=12):
    rows = []
    for s, weeks in seasons:
        for w in range(1, weeks + 1):
            for i in range(dropbacks):
                rows.append(dict(season=s, season_type="REG", week=w, game_id=f"{s}_{w:02d}_BBB_AAA", game_date=f"{s}-10-{w:02d}", play_id=i,
                                 posteam="AAA", defteam="BBB", qb_dropback=1, pass_attempt=1, sack=0, two_point_attempt=0, passer_player_id="q1",
                                 receiver_player_id="w1", air_yards=5 if i % 2 else 30, pass_location="left" if i % 2 else "right", receiving_yards=8.0,
                                 complete_pass=1, touchdown=0, interception=0, epa=0.1, blitzers=1 if i % 3 == 0 else 0, pa=False,
                                 pass_defense_1_player_id="c1" if i % 2 else "s1"))
    return pd.DataFrame(rows)


def _layers(p, routes=None):
    return {"pbp": p, "q": M.targets(p, {"w1": "WR"}), "routes": routes, "season": int(p.season.max()), "ngs": None}


def test_last_seven_reaches_into_last_season_and_counts_it():
    q = Y.quarterback(_layers(_pbp()), "q1", "Q")
    assert (q["games"], q["old"]) == (7, 2)
    assert q["ids"][0] == "2026_05_BBB_AAA" and q["ids"][-1] == "2025_03_BBB_AAA"
    assert q["att"] == 84 and q["z"]["short_left"][0] == q["z"]["deep_right"][0] == 42


def test_a_relief_appearance_is_not_a_start_and_no_games_is_said():
    assert Y.quarterback(_layers(_pbp(dropbacks=9)), "q1", "Q") == {"name": "Q", "games": 0, "old": 0, "ids": []}
    assert Y.quarterback(_layers(_pbp()), "nobody", "N")["games"] == 0


def test_routes_come_from_the_newest_charted_season_and_say_which():
    p = _pbp()
    r = p[p.season == 2025][["game_id", "play_id"]].assign(route="GO")
    assert Y.routes(_layers(p, r))["w1"] == {"n": 48, "season": 2025, "team": "AAA", "r": [["go", 48, 48, 384]]}
    assert Y.routes(_layers(p)) == {}


def test_coverage_shares_sum_to_one_and_follow_the_side():
    p = _pbp()
    T = Y.cover_tables(Y.credits(_layers(p), {"c1": "CB", "s1": "S"}))
    men = [("c1", "CB", 5.0), ("c2", "CB", 5.0), ("s1", "S", 3.0), ("l1", "LB", 2.0)]
    s = Y.zone_shares(T, men, "WR")
    assert np.allclose(s.sum(axis=1), 1) and (s >= 0).all()
    left = s[M.ZONES.index("short_left")]
    assert left[0] > left[1]                       # c1 breaks passes up on the left, c2 has none on record


def test_what_is_missing_is_labeled():
    lost = Y.status(None, 2026, 15, "2026-12-22", "HTTPError")
    assert lost[-1][1] == "Missing" and lost[-1][3] == "HTTPError"
    rows = {r[0]: r for r in Y.status(_layers(_pbp()), 2026, 15, "2026-12-22")}
    assert rows["Receiver routes"][1] == "Missing"
    assert rows["Who covers whom"][1] == "Estimated"
