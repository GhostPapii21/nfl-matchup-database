"""The learned forecast sees nothing from the game it predicts, and the daily loop cannot promote an idea that did not earn it."""
import copy
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engines.intelligence import brain as B, history as H, learner as M, line_results as L

GAME_WEEK = (2026, 14)
FEATURES = sorted({c for g in M.GROUPS.values() for c in g})


@pytest.fixture(scope="module")
def real():
    results = pd.read_csv(H.ROOT / L.STORE / "results.csv.gz")
    h, s = H.load(), M.snaps()
    return h, s, results, M.frame(h, s, results)


def test_changing_a_result_does_not_change_that_games_inputs(real):
    h, s, lines, x = real
    g = h.teams[(h.teams.season == GAME_WEEK[0]) & (h.teams.week == GAME_WEEK[1])].game_id.unique()
    f = copy.copy(h)
    f.players, f.plays, f.teams = h.players.copy(), h.plays.copy(), h.teams.copy()
    k = f.players.game_id.isin(g)
    f.players.loc[k, [c for c in M.STAT if c[:4] != "pass"]] *= 3
    f.plays.loc[f.plays.game_id.isin(g), "air_yards"] = 40
    f.teams.loc[f.teams.game_id.isin(g), ["att", "car", "proe", "plays", "tgt"]] *= 2
    z = s.copy()
    z.loc[z.game_id.isin(g), "offense_pct"] = .01
    a = x[x.game_id.isin(g)].set_index(M.KEY).sort_index()
    b = M.frame(f, z, lines)
    b = b[b.game_id.isin(g)].set_index(M.KEY).sort_index()
    assert len(a) > 500 and not np.allclose(a.actual, b.actual)
    pd.testing.assert_frame_equal(a[FEATURES], b[FEATURES])


def test_a_coming_game_gets_the_same_inputs_the_test_used(real):
    h, s, lines, x = real
    w = (h.teams.season == GAME_WEEK[0]) & (h.teams.week == GAME_WEEK[1])
    g = set(h.teams[w].game_id)
    past = copy.copy(h)
    past.players, past.plays, past.teams = (d[(d.season * 100 + d.week) < 202614] for d in (h.players, h.plays, h.teams))
    a = x[x.game_id.isin(g)]
    qb = a.dropna(subset=["qb"]).drop_duplicates(["game_id", "team"])
    who = pd.concat([s, h.players])[["game_id", "team", "player_id"]].drop_duplicates()
    coming = {"teams": h.teams[w][["game_id", "season", "week", "team", "opp", "home", "spread", "total", "indoor"]].assign(tgt=0, car=0), "players": who[who.game_id.isin(g)], "qbs": {(r.game_id, r.team): r.qb for r in qb.itertuples()}}
    b = M.frame(past, s[(s.season * 100 + s.week) < 202614], lines, coming)
    a, b = a.set_index(M.KEY).sort_index(), b[b.game_id.isin(g)].set_index(M.KEY).sort_index()
    assert a.index.equals(b.index)
    pd.testing.assert_frame_equal(a[FEATURES], b[FEATURES], check_dtype=False)


def test_forecasts_learn_from_earlier_weeks_only(real):
    x = real[3]
    z = x[(x.market == "carries") & (x.k <= 202614)]
    fast = M.DEFAULT | {"trees": 10}
    late = z.k == 202614
    a = M.forecast(fast, z[~late], z[late])
    b = M.forecast(fast, z[~late], z[late].assign(actual=999.0))
    assert np.array_equal(a[M.QC], b[M.QC])
    assert (np.diff(a[M.QC], axis=1) >= 0).all() and (a.q01 >= 0).all()
    seen = []
    M_forecast, M.forecast = M.forecast, lambda c, tr, te: seen.append((tr.k.max(), te.k.min())) or a
    try:
        M.walk(z, fast, [[202612, 202613], [202614]])
    finally:
        M.forecast = M_forecast
    assert seen and all(p < q for p, q in seen)


def scores(shift, n=60, seed=1, hold=.8):
    r = np.random.default_rng(seed)
    return pd.DataFrame([{"game_id": f"{s}_{g}", "player_id": p, "market": "targets", "season": s, "error": 1 + r.normal(0, .2) - shift, "in80": r.random() < hold} for s in (2025, 2026) for g in range(n) for p in range(20)])


@pytest.mark.parametrize("shift,hold,verdict", [(0, .8, "REJECTED"), (-.05, .8, "REJECTED"), (.05, .8, "ACCEPTED"), (.05, .95, "REJECTED")])
def test_only_a_clear_gain_with_an_honest_range_is_promoted(shift, hold, verdict):
    assert B.judge(scores(0), scores(shift, seed=2, hold=hold))["verdict"] == verdict


def test_a_gain_in_one_season_is_not_enough():
    new = scores(.05, seed=2)
    new.loc[new.season == 2026, "error"] += .05
    r = B.judge(scores(0), new)
    assert r["verdict"] == "REJECTED" and r["why"] == ["no clear gain in 2026"]


def test_an_idea_is_tested_once_and_a_missing_input_is_named(monkeypatch):
    calls = []
    monkeypatch.setattr(B, "measure", lambda x, cfg, *a, **k: calls.append(cfg) or scores(0, seed=3))
    x = pd.DataFrame(columns=FEATURES)
    state = {"champion": {"name": "first", "settings": M.DEFAULT}, "tests": []}
    ideas = [{"name": "a", "question": "?", "change": {"add": ["routes"]}}, {"name": "b", "question": "?", "change": {"drop": ["qb"]}}]
    for _ in range(3):
        B.test_next(x, state, scores(0), ideas=ideas)
    assert [(t["name"], t["verdict"]) for t in state["tests"]] == [("a", "BLOCKED"), ("b", "REJECTED")] and len(calls) == 1
    assert "routes" in state["tests"][0]["why"][0] and state["champion"]["name"] == "first"


def test_chances_start_from_the_book_and_move_only_with_evidence():
    r = np.random.default_rng(4)
    fair, raw = r.uniform(.4, .6, 4000), r.uniform(.3, .7, 4000)
    know = lambda p: pd.DataFrame({"fair_over": fair, "p_raw": raw, "result": np.where(r.random(4000) < p, "OVER", "UNDER")})
    assert abs(M.fit_chance(know(fair))[2]) < .15 < .7 < M.fit_chance(know(raw))[2]
    assert M.p_over([10, 20, 30, 40], 25) == .5 and M.p_over([10, 20, 20, 40], 20) == .5


def test_a_projection_is_frozen_at_kickoff_and_graded_later(tmp_path):
    g, ko = "2026_16_AA_BB", {"2026_16_AA_BB": "2026-12-27T18:00:00Z"}
    row = lambda i, v, side: {"game_id": g, "player_id": i, "player": i, "market": "rec_yds", "projection": v, "usual": 40.0, "low": 20.0, "high": 90.0, "line": 45.5, "side": side, "chance": .56, "price_needs": .52, "edge": .07, "read": "VALUE"}
    coming = {"teams": pd.DataFrame({"game_id": [g]})}
    at = lambda h: datetime(2026, 12, 27, h, tzinfo=timezone.utc)
    assert B.freeze([row("p1", 50.0, "OVER"), row("p2", 30.0, "UNDER"), row("p3", 30.0, "UNDER")], coming, {}, "first", ko, tmp_path, at(12)) == [g]
    assert B.freeze([row("p1", 99.0, "OVER")], coming, {}, "first", ko, tmp_path, at(18)) == []
    saved = json.loads((tmp_path / B.STORE / "frozen" / f"{g}.json").read_text())
    assert saved["players"][0]["projection"] == 50.0 and saved["projection_ready"] is False
    players = pd.DataFrame([dict(game_id=g, player_id="p1", rec_yds=60.0)])
    snap = pd.DataFrame([dict(game_id=g, player_id="p2")])
    r = B.grade(SimpleNamespace(players=players, teams=pd.DataFrame({"game_id": [g]})), snap, tmp_path)[0]
    assert (r["forecasts"], r["value_picks"], r["hit"]) == (2, 2, 1.0)                  # p3 did not play; p2 played and caught nothing
    assert B.grade(SimpleNamespace(players=players, teams=pd.DataFrame({"game_id": ["x"]})), snap, tmp_path)[0]["games"] == 0


def test_a_regular_without_any_line_is_noticed_only_when_teammates_have_lines():
    hist = SimpleNamespace(players=pd.DataFrame([dict(season=2026, team="AA", week=w, player_id=p, carries=c, targets=0) for w in (13, 14, 15) for p, c in (("star", 15), ("backup", 3))]))
    lines = lambda n: pd.DataFrame([dict(game_id="g", team="AA", player_id=f"t{i}") for i in range(n)])
    who = {"star", "backup"}
    assert B.no_line(hist, lines(4), "g", "AA", who, 2026) == {"star"}
    assert B.no_line(hist, lines(3), "g", "AA", who, 2026) == set()
    assert B.no_line(hist, pd.concat([lines(4), lines(1).assign(player_id="star")]), "g", "AA", who, 2026) == set()


def test_every_idea_in_the_list_can_be_run():
    ideas = json.loads(B.IDEAS.read_text())
    assert len({i["name"] for i in ideas}) == len(ideas)
    for i in ideas:
        c = B.apply(M.DEFAULT, i["change"])
        assert c != M.DEFAULT and set(c) == set(M.DEFAULT) and set(c["groups"]) <= set(M.GROUPS)


def test_the_quarterback_is_the_starter_not_whoever_threw_most(real):
    h, _, _, x = real
    w = h.plays[(h.plays.pass_attempt == 1) & (h.plays.passer_player_id.map(h.pos) == "QB")]
    first = w.groupby(["game_id", "posteam"]).passer_player_id.first()
    q = x.dropna(subset=["qb"]).drop_duplicates(["game_id", "team"])
    assert np.mean([first[g, t] == i for g, t, i in zip(q.game_id, q.team, q.qb)]) > .995
    most = w.groupby(["game_id", "posteam"]).passer_player_id.agg(lambda v: v.value_counts().index[0])
    assert any(most[k] != first[k] for k in first.index)


def test_a_big_gap_is_checked_again_before_it_counts():
    man = lambda st="ACTIVE", pos="WR": {"player": "Man", "pos": pos, "status": st, "why": "report"}
    team = lambda st="ACTIVE", qb="q", agree=True, mate="ACTIVE": {"players": {"p": man(st), "q": man(pos="QB"), "m": man(mate)}, "qb": qb, "agree": agree}
    coming = {"qbs": {("g", "AA"): "q"}}

    def one(now, gap=.03, role=(), read="VALUE", problem=None):
        r = {"game_id": "g", "team": "AA", "player_id": "p", "read": read, "gap": gap, "role": list(role)}
        return B.alarm([r], coming, {"AA": team()}, lambda teams: ({"AA": now} if now else {}, problem))[0]

    clean = one(team())
    assert clean["read"] == "VALUE" and clean["alarm"] == []
    assert one(team(), role=["new job"])["read"] == "VALUE"                               # shown, not a reason to hold
    assert one(team(), read="EARLY")["read"] == "EARLY"
    for r in (one(team("QUESTIONABLE")), one(team(qb="x")), one(team(agree=False)), one(team(mate="OUT")), one(None), one(team(), problem="pages down")):
        assert r["read"] == "CHECK" and r["alarm"]
    for r in (one(team("OUT"), gap=.019), one(team("OUT"), read="WAIT"), one(team("OUT"), read="PASS")):      # below the bar, or already not a pick
        assert "alarm" not in r and r["read"] != "CHECK"

    def broken(teams):
        raise TimeoutError
    r = {"game_id": "g", "team": "AA", "player_id": "p", "read": "VALUE", "gap": .03, "role": []}
    assert B.alarm([r], coming, {}, broken)[0]["read"] == "CHECK"


def test_the_lean_moves_the_range_only_where_there_is_a_line():
    q = np.tile(np.linspace(1, 99, 99), (3, 1))
    te = pd.DataFrame({"market": ["rush_yds", "rush_yds", "rec_yds"], "L_rush_yds": [70.0, np.nan, 70.0], "L_rec_yds": [np.nan, np.nan, 70.0]})
    out = M.lean(q, te, {"lean": {"rush_yds": .25}})
    assert out[0, 49] == pytest.approx(55) and out[0, 98] / out[0, 49] == pytest.approx(99 / 50)
    assert (out[1:] == q[1:]).all() and M.lean(q, te, {}) is q


def test_the_newest_fanduel_line_beats_an_older_board(tmp_path):
    import json
    f = tmp_path / "pregame/direct_lines/2026_16_CIN_IND.json"
    f.parent.mkdir(parents=True)
    r = lambda side, line, american, market="spread": {"book": "fanduel", "market": market, "side": side, "line": line, "american": american}
    rows = [r("Cincinnati Bengals", -9.5, -108), r("Indianapolis Colts", 9.5, -112), r("Cincinnati Bengals", -8.5, -110), r("Indianapolis Colts", 8.5, -110), r("Over", 54.5, -105, "total"), r("Under", 54.5, -115, "total")]
    f.write_text(json.dumps({"retrieved_utc": "2026-12-26T16:39:00+00:00", "rows": rows}))
    board = {"generated_utc": "2026-12-26T15:00:00+00:00", "market": {"home_spread": 7.5, "total": 52.5}}
    assert B.game_line("2026_16_CIN_IND", board, tmp_path) == (-9.5, 54.5)                                     # the main number, not an alternate
    assert B.game_line("2026_16_CIN_IND", board | {"generated_utc": "2026-12-26T17:00:00+00:00"}, tmp_path) == (-7.5, 52.5)
    f.write_text(json.dumps({"retrieved_utc": "2026-12-26T16:39:00+00:00", "rows": []}))
    assert B.game_line("2026_16_CIN_IND", board, tmp_path) == (-7.5, 52.5)


def test_a_range_set_apart_uses_only_its_own_kind_of_player():
    import numpy as np
    same = np.r_[np.ones(150, bool), np.zeros(850, bool)]
    i = M.near(np.arange(1000) - 500.0, 100, same)
    assert len(i) == 100 and same[i].all()
    assert len(M.near(np.zeros(1000), 400, same)) == 150                       # a small group is used whole
    few = np.r_[np.ones(50, bool), np.zeros(950, bool)]
    assert len(M.near(np.arange(1000) * 1.0, 400, few)) == 400                 # too few to stand alone: everyone counts
