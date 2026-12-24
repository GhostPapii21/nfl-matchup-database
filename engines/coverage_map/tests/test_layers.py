import numpy as np
import pandas as pd

from engines.coverage_map import build as B
from engines.coverage_map import defenders as DE
from engines.coverage_map import layers as Y
from engines.coverage_map import mismatch as MM
from engines.coverage_map import model as M
from engines.coverage_map import roles as R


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


def test_live_list_beats_last_weeks_report_but_not_a_healthy_scratch():
    ro = pd.DataFrame({"team": ["AAA"] * 4, "full_name": ["Al Out", "Bo Back", "Cy Scratch", "Di Old"], "gsis_id": ["a", "b", "c", "d"]})
    row = lambda n, s, d, c="": {"player": n, "status": s, "date": d, "comment": c}
    espn = {"teams": {"AAA": [row("Al Out Jr.", "Out", "2026-12-21T20:14Z"), row("Bo Back", "Active", "2026-12-21T17:00Z"),
                              row("Cy Scratch", "Out", "2026-12-20T17:00Z", "Scratch (coach's decision) is inactive"), row("Di Old", "Active", "2026-12-19T17:00Z")]}}
    assert B.live_status(espn, ro, {"AAA": "2026-12-20"}) == ({"a"}, {"b"})
    assert B.live_status({}, ro, {}) == (set(), set())


def test_a_quarterback_change_is_said_out_loud():
    espn = {"teams": {"AAA": [{"player": "New Guy", "date": "2026-12-21T20:17Z", "comment": "Guy is slated to start."}]}}
    assert B.qb_notes("AAA", "New Guy", "New Guy", float("nan"), espn) == []
    n = B.qb_notes("AAA", "New Guy", "Old Guy", "New Guy", espn)[0]
    assert "Old Guy threw the most" in n and "Guy is slated to start." in n and "schedule" not in n


def _snaps(rows):
    return pd.DataFrame([dict(game_type="REG", week=w, team="AAA", pfr_player_id=i, offense_pct=o, defense_pct=d) for i, w, o, d in rows])


def test_snaps_move_a_backup_up_only_over_a_healthy_starter():
    ids = {i: i for i in "abcd"}
    u = R.usage(_snaps([("a", 1, .3, 0), ("a", 2, .3, 0), ("b", 1, .7, 0), ("b", 2, .8, 0)]), ids, "offense")
    assert R.swaps(["a", "b"], 1, u["last"].loc["AAA"], u.last2.loc["AAA"], u.both.loc["AAA"]) == [("b", "a")]
    u = R.usage(_snaps([("a", 2, .3, 0), ("b", 1, .7, 0), ("b", 2, .8, 0)]), ids, "offense")        # a just came back
    assert R.swaps(["a", "b"], 1, u["last"].loc["AAA"], u.last2.loc["AAA"], u.both.loc["AAA"]) == []


def test_a_two_way_player_is_judged_on_the_right_side():
    s = _snaps([("a", w, .1, .97) for w in (1, 2, 3)])
    assert R.usage(s, {"a": "a"}, "offense")["last"].iloc[0] == .1 and R.usage(s, {"a": "a"}, "defense")["last"].iloc[0] == .97


def test_role_words():
    s = _snaps([("a", 1, .3, 0), ("a", 2, .3, 0), ("a", 3, .9, 0), ("b", 1, .5, 0)])
    P = {k: {"pid": k, "name": k} for k in ("a", "b", "c")}
    R.tag("AAA", P, R.usage(s, {i: i for i in "abc"}, "offense"), {"b": {"status": "Questionable", "date": "2026-12-22T01:00Z", "comment": "questionable"}})
    assert P["a"]["role"] == ["up", 90, 30]
    assert P["b"]["note"] == "did not play a snap in the last game; questionable (ESPN 2026-12-22)"
    assert P["c"]["role"][0] == "new"


def test_last_seven_games_and_position_ranks():
    P = pd.DataFrame([dict(game_type="REG", week=w, pfr_player_id=f"p{i}", def_targets=4, def_completions_allowed=3, def_yards_allowed=10 * (i + 1) if w > 1 else 500,
                           def_receiving_td_allowed=0, def_ints=0, def_missed_tackles=1) for i in range(4) for w in range(1, 9)])
    r = DE.recent(P, {f"p{i}": f"g{i}" for i in range(4)})
    assert (r["g0"]["g"], r["g0"]["from"], r["g0"]["ypg"], r["g0"]["ypt"], r["g0"]["mt"]) == (7, 2, 10.0, 2.5, 7)     # week 1's 500 yards fell out
    D = {t: {"players": {"LCB": {"pid": f"g{i}", "pos": "CB"}, "NT": {"pid": "x", "pos": "DT"}}} for i, t in enumerate("ABCD")}
    DE.attach(D, r)
    assert [D[t]["players"]["LCB"]["l7"]["rank"] for t in "ABCD"] == [1, 2, 3, 4]
    assert [D[t]["players"]["LCB"]["l7"]["weak"] for t in "ABCD"] == [False, False, False, True]
    assert D["D"]["cover7"]["CB"]["rank"] == 4 and "l7" not in D["A"]["players"]["NT"]


def test_passer_rating():
    assert DE.rating(10, 10, 130, 2, 0) == 158.3 and DE.rating(10, 0, 0, 0, 0) == 39.6 and DE.rating(0, 0, 0, 0, 0) is None


def test_mismatch_names_the_weak_man_and_ignores_unjudged_ones():
    l7 = lambda y, **k: {"ypg": y, **k}
    D = {"D": {"players": {"LCB": {"l7": l7(60, avg=30)}, "RCB": {"l7": l7(20, avg=30)}, "FS": {"l7": l7(90)}}}}
    O = {"O": {"players": {"X": {"pos": "WR", "tgt5": 6}, "Z": {"pos": "WR", "tgt5": 6}}}}
    s = {"D": {"O": {"X": (["LCB", "RCB", "FS"], np.array([.6, .2, .2])), "Z": (["LCB", "RCB", "FS"], np.array([.1, .7, .2]))}}}
    m = MM.find(D, O, s)["D"]["O"]
    assert m["top"] == ["X"] and m["all"]["X"][1:] == ["LCB", 60]
    assert m["all"]["X"][0] == round(.6 * 2 + .2 * 20 / 30 + .2, 2)


def test_game_log_shows_who_produced_and_is_newest_first():
    p = _pbp(seasons=((2026, 5),))
    P = pd.DataFrame([dict(game_type="REG", week=w, opponent="AAA", pfr_player_id="c", def_targets=3, def_completions_allowed=2, def_yards_allowed=20.0,
                           def_receiving_td_allowed=0, def_ints=0, def_missed_tackles=0) for w in range(1, 6)])
    D = {"BBB": {"players": {"LCB": {"pid": "g", "pos": "CB"}}}}
    DE.logs(D, P, {"c": "g"}, p, {"w1": "Wide Out"}, {"w1": "WR"})
    log = D["BBB"]["players"]["LCB"]["log"]
    assert [x[0] for x in log] == [5, 4, 3, 2, 1] and log[0][1:] == ["AAA", 3, 2, 20, 0, [["Wide Out", "WR1", 96, 12]]]
