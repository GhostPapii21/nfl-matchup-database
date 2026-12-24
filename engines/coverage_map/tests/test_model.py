import pandas as pd

from engines.coverage_map import build as B
from engines.coverage_map import model as M


def _pbp():
    rows = []
    for d in ("AAA", "BBB"):
        for w in (1, 2):
            for air, side, yds in ((-3, "left", 4), (0, "middle", 6), (14, "left", 15), (15, "left", 20), (24, "right", 0),
                                   (25, "right", 60 if d == "BBB" else 0)):
                rows.append(dict(season_type="REG", week=w, game_id=f"{w}{d}", posteam="OFF", defteam=d, pass_attempt=1, sack=0,
                                 air_yards=air, pass_location=side, receiver_player_id="w1", receiving_yards=yds,
                                 complete_pass=int(yds > 0), touchdown=0, rush_attempt=0, rusher_player_id=None,
                                 rushing_yards=None, two_point_attempt=0))
    return pd.DataFrame(rows)


def _parts():
    p = _pbp()
    q, g = M.targets(p, {"w1": "WR"}), M.games_played(p)
    return q, M.defense_zones(q, g), M.defense_positions(q, g)


def test_an_empty_lineup_scores_to_no_picks():
    q, dz, dp = _parts()
    r = M.receivers(q, pd.DataFrame({"receiver_player_id": ["w1", "w1"], "week": [1, 2], "offense_pct": [0.9, 0.9]}))
    r["pos"] = r.pos.astype("str")
    assert M.picks(M.score(r.iloc[:0], dz, dp, "BBB")) == (None, None)


def test_depth_band_edges():
    q, _, _ = _parts()
    got = dict(zip(q.air_yards, q.depth))
    assert got == {-3: "behind", 0: "short", 14: "short", 15: "intermediate", 24: "intermediate", 25: "deep"}


def test_rank_one_is_fewest_and_heat_points_the_right_way():
    _, dz, _ = _parts()
    z = dz[(dz.p == "ALL") & (dz.zone == "deep_right")].set_index("defteam")
    assert z.loc["AAA", "rank"] == 1 and z.loc["BBB", "rank"] == 2
    assert z.loc["AAA", "heat"] < 1 < z.loc["BBB", "heat"] and z.loc["BBB", "yds_pg"] == 60
    d = dz[dz.p.isin(["ALL", "WR"])]
    assert d.ratio.notna().all() and d.heat.notna().all()


def test_game_without_a_target_counts_and_low_snap_player_is_not_picked():
    q, dz, dp = _parts()
    snaps = pd.DataFrame({"receiver_player_id": ["w1"] * 3, "week": [1, 2, 3], "offense_pct": [0.9, 0.1, 0.1]})
    r = M.receivers(q, snaps)
    assert r.loc["w1", "g"] == 3 and r.loc["w1", "tgt3"] == 8
    assert M.picks(M.score(r, dz, dp, "BBB")) == (None, None)
    r["snap2"] = 0.9
    assert M.picks(M.score(r, dz, dp, "BBB"))[0] == "w1"
    assert M.picks(M.score(r, dz, dp, "AAA")) == (None, None)


def test_labels_disambiguate_shared_last_names():
    p = [{"name": n} for n in ("DaQuan Jones", "Dre'Mont Jones", "Marcus Jones", "Carlton Davis III")]
    B.label(p)
    assert [x["short"] for x in p] == ["DaQuan Jones", "Dre'Mont Jones", "M. Jones", "Davis"]
