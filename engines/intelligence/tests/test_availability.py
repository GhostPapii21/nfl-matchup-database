"""Who can play: the strongest source wins, a stale depth chart never does, and a broken page is named instead of trusted."""
import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from engines.intelligence import availability as V, brain as B

NOW = datetime(2026, 12, 24, 16, 0, tzinfo=timezone.utc)
MEN = {"1": ("g1", "Old Starter", "RB"), "2": ("g2", "Next Man", "RB"), "3": ("g3", "Hurt Passer", "QB"), "4": ("g4", "Backup Passer", "QB"), "5": ("g5", "Call Up", "RB"), "6": ("g6", "Wide Out", "WR"),
       **{str(i): (f"g{i}", f"Extra {chr(58 + i)}", "WR") for i in range(7, 15)}}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "engines").mkdir()
    pd.DataFrame([dict(espn_id=e, gsis_id=g, full_name=n, position=p, week=16) for e, (g, n, p) in MEN.items()]).to_parquet(tmp_path / "r.parquet")
    (tmp_path / "engines/current_inputs.json").write_text(json.dumps({"inputs": {"roster_2026": {"path": "r.parquet"}}}))
    return tmp_path


def snap(sections=None, **raw):
    sec = {"1": "injuredReserveOrOut", "3": "injuredReserveOrOut", "5": "practiceSquad"} if sections is None else sections
    roster = [{"player": n, "espn_id": e, "pos": p, "section": sec.get(e, "offense")} for e, (_, n, p) in MEN.items()]
    return {"at": NOW.isoformat(), "week": 16, "problems": {}, "raw": {"roster:PHI": roster, "depth:PHI": {"rb": ["1", "2", "5"], "qb": ["3", "4"]}} | raw}


def test_injured_reserve_beats_a_stale_depth_chart(root):
    t = V.resolve(snap(), root)["PHI"]
    assert t["players"]["g1"]["status"] == "OUT" and t["players"]["g5"]["status"] == "SQUAD"
    assert t["order"]["rb"] == ["g2"] and t["qb"] == "g4"


@pytest.mark.parametrize("says,want", [
    ([], "ACTIVE"), ([("nfl_com", "OUT", "Doubtful")], "OUT"), ([("inactives", "OUT", "x")], "OUT"), ([("cbs", "OUT", "Out")], "CHECK"),
    ([("cbs", "OUT", "Out"), ("sleeper", "OUT", "Out")], "OUT"), ([("beat_report", "OUT", "x")], "CHECK"), ([("beat_report", "OUT", "x"), ("sleeper", "OUT", "Out")], "OUT"),
    ([("espn_injuries", "QUESTIONABLE", "Questionable")], "QUESTIONABLE"), ([("espn_roster", "SQUAD", "practice squad")], "SQUAD"), ([("espn_roster", "SQUAD", "x"), ("inactives", "OUT", "x")], "OUT")])
def test_who_is_believed(says, want):
    assert V.decide(says)[0] == want


@pytest.mark.parametrize("text,want", [("IR. Injured Reserve", "OUT"), ("Out for Week 16 vs. Houston", "OUT"), ("Doubtful", "OUT"), ("PUP", "OUT"), ("Questionable for Week 16", "QUESTIONABLE"), ("Limited Practice on Wednesday", None), ("Active", None), ("", None), ("route running", None)])
def test_words_to_levels(text, want):
    assert V.level(text) == want


def test_a_report_page_for_another_week_is_refused():
    row = "<tr><td><a>A Back</a></td><td>RB</td><td>Knee</td><td>Limited Participation in Practice</td><td>Questionable</td></tr>"
    page = lambda w: f"<title>Injury Report - Week {w} of the 2026 Season</title><p>Week 16</p><table>{row}</table>".encode()
    assert V.nfl_report(page(16), 16) == [{"player": "A Back", "pos": "RB", "practice": "Limited", "status": "Questionable", "detail": "Knee"}]
    with pytest.raises(ValueError):
        V.nfl_report(page(15), 16)


def test_one_broken_source_is_named_and_the_rest_still_count():
    def get(url, timeout=0):
        raise OSError("down")
    s = V.fetch(["PHI"], 16, {}, get=get, now=NOW)
    assert set(s["problems"]) == {"espn_injuries", "nfl_com", "cbs", "sleeper", "roster:PHI", "depth:PHI"} and s["raw"] == {}


def test_game_day_inactives_need_a_posted_list():
    e = lambda n, size=55: {"entries": [{"playerId": i, "valid": i >= n} for i in range(size)]}
    assert V.dressed(e(0)) is None and len(V.dressed(e(7))) == 7 and V.dressed(e(40)) is None
    assert V.dressed(e(14)) is None and V.dressed(e(17, 59)) is None                      # Eagles and Texans, 2026-12-25 00:08Z: half filled in
    assert len(V.dressed(e(17, 63))) == 17                                               # a finished list can leave out this many


def test_a_dated_report_settles_a_call_up(root):
    f = root / V.STORE / "reports.json"
    f.parent.mkdir(parents=True)
    for status, want in (("Called up", "ACTIVE"), ("Not called up", "OUT")):
        f.write_text(json.dumps([dict(team="PHI", player="Call Up", status=status, source_url="https://x.example/a", reported_at="2026-12-24T10:00:00Z", says="")]))
        assert V.resolve(snap(), root)["PHI"]["players"]["g5"]["status"] == want


def test_an_inactive_player_is_out_whatever_the_reports_said(root):
    assert V.resolve(snap(inactives={"PHI": {"2"}}), root)["PHI"]["players"]["g2"]["status"] == "OUT"


def test_beat_reports_need_a_link_and_go_stale(root):
    f = root / V.STORE / "reports.json"
    f.parent.mkdir(parents=True)
    r = lambda p, at, url="https://x.example/a": dict(team="PHI", player=p, status="Out", source_url=url, reported_at=at, says="")
    f.write_text(json.dumps([r("Next Man", "2026-12-24T10:00:00Z"), r("Wide Out", "2026-12-20T10:00:00Z"), r("Call Up", "2026-12-24T10:00:00Z", "")]))
    p = V.resolve(snap(), root)["PHI"]["players"]
    assert (p["g2"]["status"], p["g6"]["status"]) == ("CHECK", "ACTIVE")


def test_changes_are_logged_once(root):
    s = snap()
    t = V.resolve(s, root)
    assert {r["player_id"] for r in V.record(s, t, root)} == {"g1", "g3", "g5"} and V.record(s, t, root) == []


def test_two_depth_charts_that_disagree_are_flagged(root):
    sl = [{"player": n, "pos": p, "team": "PHI", "espn_id": e, "status": "", "order": {"3": 1, "4": 1}.get(e), "slot": p} for e, (_, n, p) in MEN.items()]
    s = snap({}, sleeper=[r | {"order": 1 if r["espn_id"] == "4" else 2} if r["pos"] == "QB" else r for r in sl])
    t = V.resolve(s, root)["PHI"]
    assert t["qb"] == "g3" and t["agree"] is False


def test_all_teams_have_an_id():
    assert len(V.TEAM_ID) == 32 == len(set(V.TEAM_ID.values()))
    assert B.GOAL == .02


def test_a_named_starter_beats_the_practice_squad_but_not_injured_reserve(root):
    f = root / V.STORE / "reports.json"
    f.parent.mkdir(parents=True)
    name = lambda p: f.write_text(json.dumps([dict(team="PHI", player=p, status="Starter", source_url="https://team.example/a", reported_at="2026-12-21T10:00:00Z")]))
    name("Backup Passer")
    t = V.resolve(snap({"4": "practiceSquad"}), root)["PHI"]
    assert t["qb"] == "g4" and t["agree"] and t["named"] and t["players"]["g4"]["status"] == "ACTIVE"
    name("Hurt Passer")
    t = V.resolve(snap(), root)["PHI"]
    assert t["qb"] == "g4" and not t["named"]


@pytest.mark.parametrize("got,ok", [(["espn_injuries", "cbs"], True), (["espn_injuries", "nfl_com"], True), (["cbs", "sleeper"], False), (["espn_injuries"], False), ([], False)])
def test_missing_injury_pages_are_not_read_as_health(got, ok):
    assert (V.blind({"raw": {k: [1] for k in got}}) is None) == ok


def test_a_pick_waits_for_a_price_newer_than_the_news_and_counts_only_near_kickoff():
    c = {"wait": {("g", "BB")}, "since": {("g", "AA"): datetime(2026, 12, 27, 15, tzinfo=timezone.utc)}, "kicks": {"g": "2026-12-27T18:00:00Z"}}
    r = lambda edge, team, at: B.read(edge, ("g", team), f"2026-12-27T{at}:00:00+00:00", c)
    assert [r(.01, "AA", 17), r(.05, "AA", 14), r(.05, "AA", 17), r(.05, "BB", 17), r(.05, "CC", 10)] == ["PASS", "WAIT", "VALUE", "WAIT", "EARLY"]
