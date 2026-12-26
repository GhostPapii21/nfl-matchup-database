import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from one_model import contract as C, slip_study as T, slips as S

GAME, NOW = "2026_17_CIN_IND", datetime(2027, 1, 3, 16, tzinfo=timezone.utc)
Q = [float(v) for v in np.linspace(20, 110, 19)]


@pytest.fixture(autouse=True)
def closed_gate(monkeypatch):
    monkeypatch.setattr(S.eligibility, "latest_authorized", lambda g, *a: ([], "NO_FULL_INTELLIGENCE_RUN"))


def leg(key, ours=.75, american=-250, market="rec_yds", line=39.5, **k):
    needs = S.P.be(american)
    return {"key": key, "player": key[4:], "team": key[:3], "market": market, "side": "over", "line": line, "american": american, "needs": needs, "ours": ours, "edge": ours - needs, "main": 60.5, "status": None, "score": 0., **k}


def world(tmp_path, at="2027-01-03T15:30:00Z", players=("Ja'Marr Chase", "Tee Higgins", "Josh Downs", "Alec Pierce"), out=()):
    team = dict(zip(players, ("CIN", "CIN", "IND", "IND")))
    rows = []
    for p in players:
        rows += [{"book": "fanduel", "market": "receiving_yards", "player": p, "side": s, "line": 65.5, "american": -112} for s in ("Over", "Under")]
        rows += [{"book": "fanduel", "market": "alt_receiving_yards", "player": p, "side": "Over", "line": x, "american": a} for x, a in ((39.5, -260), (49.5, -180), (79.5, 170))]
    (tmp_path / "pregame/direct_lines").mkdir(parents=True)
    (tmp_path / f"pregame/direct_lines/{GAME}.json").write_text(json.dumps({"retrieved_utc": at, "rows": rows}))
    (tmp_path / "research/learning_state/availability").mkdir(parents=True)
    d = {t: {"players": {p: {"player": p, "status": "OUT" if p in out else "ACTIVE"} for p in players if team[p] == t}} for t in ("CIN", "IND")}
    (tmp_path / "research/learning_state/availability/latest.json").write_text(json.dumps({"at": "2027-01-03T15:00Z", "teams": d}))
    frozen = [{"player": p, "team": team[p], "market": "rec_yds", "projection": 65., "q": Q} for p in players]
    c = C.Ctx(GAME, datetime(2027, 1, 3, 18, tzinfo=timezone.utc), NOW, tmp_path)
    c.prior = {"projection": {"data": {"rows": frozen}}, "edges": {"data": {"ranking": [{"key": C.who("CIN", "Tee Higgins"), "score": .8, "for": ["Air Leak: deep left"], "against": ["shadowed"]}]}}}
    return c


def test_price_alone_is_returned_when_the_projection_has_no_weight():
    assert S.chance([0, 1, 0], .7, .2) == pytest.approx(.7)
    assert S.chance([0, 1, .3], .7, .9) > .7 > S.chance([0, 1, .3], .7, .2)


def test_ticket_is_two_and_one_with_nobody_twice():
    d = pd.DataFrame([leg("CIN|a"), leg("CIN|a", line=49.5), leg("CIN|b"), leg("CIN|c"), leg("IND|d"), leg("IND|e"), leg("IND|f")])
    made = S.tickets(d.assign(ours=.75))
    t = made[0]["legs"]
    assert len({x["key"] for x in t}) == 3 and sorted(pd.Series([x["team"] for x in t]).value_counts()) == [1, 2]
    names = [x["key"] for m in made for x in m["legs"]]
    assert len(names) == len(set(names))


def test_a_dear_leg_never_fills_a_ticket():
    d = pd.DataFrame([leg("CIN|a"), leg("CIN|b"), leg("IND|d", ours=.60)])
    assert S.tickets(d) == []
    assert S.tickets(pd.DataFrame([leg("CIN|a"), leg("CIN|b"), leg("CIN|c")])) == []


def test_evidence_breaks_a_tie_but_not_a_real_gap():
    base = [leg("CIN|a"), leg("CIN|b"), leg("IND|d"), leg("IND|e", ours=.745, score=1.)]
    assert "IND|e" in {x["key"] for x in S.best_ticket(pd.DataFrame(base), "safer")[0]}
    base[-1] = leg("IND|e", ours=.70, score=1.)
    assert "IND|e" not in {x["key"] for x in S.best_ticket(pd.DataFrame(base), "safer")[0]}


def test_build_follows_the_contract_and_carries_reasons(tmp_path):
    c = world(tmp_path)
    r = S.build(c)
    assert C.check(r, "slips", c) == [] and r["status"] == "OK"
    assert len(r["data"]["legs"]) == 16 and all(x["american"] in (-112, -260, -180, 170) for x in r["data"]["legs"])
    assert r["data"]["gate"]["authorized"] == [] and all(s["label"] == "RESEARCH ONLY" and 2 <= len(s["legs"]) <= 4 for s in r["data"]["slips"])
    assert r["data"]["slips"] and any("Air Leak: deep left" in x["why"] for x in r["data"]["legs"])


def test_player_ruled_out_is_never_on_a_ticket(tmp_path):
    r = S.build(world(tmp_path, out=("Tee Higgins",)))
    assert all(x["player"] != "Tee Higgins" for s in r["data"]["slips"] for x in s["legs"])


def test_prices_saved_after_the_run_are_not_read(tmp_path):
    r = S.build(world(tmp_path, at="2027-01-03T16:30:00Z"))
    assert r["status"] == "MISSING" and r["data"]["slips"] == [] and "no FanDuel prices" in r["missing"][0]


def test_old_prices_and_missing_projection_are_said_out_loud(tmp_path):
    c = world(tmp_path, at="2027-01-03T09:00:00Z")
    r = S.build(c)
    assert r["status"] == "PARTIAL" and any("last two hours" in m for m in r["missing"])
    c.prior = {}
    assert S.build(c)["status"] == "MISSING"


def test_weights_for_a_week_use_earlier_weeks_only():
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"week": np.repeat([8, 9, 10], 500), "needs": rng.uniform(.2, .8, 1500), "raw": rng.uniform(.1, .9, 1500)})
    d["win"] = (rng.random(1500) < d.needs) * 1.
    _, a = T.walk_weeks(d)
    d.loc[d.week == 10, "win"] = 1.
    _, b = T.walk_weeks(d)
    assert [x["used_for"] for x in a] == [202609, 202610] and a == b


def test_saved_check_matches_what_the_live_part_reads():
    f = json.loads(S.FIT.read_text())
    assert len(f["weights"]) == 3 and f["weights"][1] > 0 and f["verdict"]
    assert all(x["used_for"] <= f["fitted_through"] for x in f["by_week"])


def test_a_catch_reason_never_dresses_up_a_rushing_leg():
    import pandas as pd
    q = [float(v) for v in range(10, 105, 5)]
    rows = [{"team": "MIN", "player": "Aaron Jones", "market": m, "q": q, "projection": 55.0} for m in ("rec_yds", "rush_yds")]
    book = pd.DataFrame([dict(book="fanduel", stat=m, market="alt", player="Aaron Jones", side="Over", line=24.5, american=-250.0, alt=True) for m in ("rec_yds", "rush_yds")])
    edges = {"data": {"ranking": [{"key": C.who("MIN", "Aaron Jones"), "market": "rec_yds", "score": 1, "for": ["about catches"], "against": []}]}, "players": {}}
    c = C.Ctx("2026_16_WAS_MIN", C.utc("2026-12-27T01:00:00Z"), C.utc("2026-12-26T23:00:00Z"))
    why = {x["market"]: x["why"] for x in S.price(c, rows, book, [0., 1., 0.], {}, edges)}
    assert "about catches" in why["rec_yds"] and "about catches" not in why["rush_yds"]
