"""Postgame grading reads the frozen run and changes nothing."""
import json

import pandas as pd
import pytest

from engines.intelligence import contract as C, learn, pipeline
from engines.intelligence.contract import After as A
from engines.intelligence.tests.conftest import GAME


class Played:
    """A made-up result, built around the forecasts so each error type can be produced on purpose."""

    def __init__(self, run, margin=7.0, change=None):
        rows = pipeline.stage_data(run, A.ANALYST)["projections"]
        p = {}
        for r in rows:
            p.setdefault(r["player_id"], {"player_id": r["player_id"], "game_id": GAME, "team": r["team"]})[r["market"]] = round(r["median"])
        for k, v in (change or {}).items():
            p[k].update(v)
        keep = ("targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_yds", "rush_rec_yds")
        self.players = pd.DataFrame([{k: 0 for k in keep} | x for x in p.values()])
        tot = self.players.groupby("team")[["targets", "carries", "pass_att", "pass_yds"]].sum()
        opp = {"HOU": "PHI", "PHI": "HOU"}
        self.teams = pd.DataFrame([{"game_id": GAME, "season": 2026, "week": 16, "team": t, "opp": opp[t], "margin": margin if t == "HOU" else -margin, "att": tot.pass_att[t], "tgt": tot.targets[t], "car": tot.carries[t], "pass_yds": tot.pass_yds[t]} for t in opp])
        self.plays = pd.DataFrame(columns=["game_id", "receiver_player_id", "rusher_player_id", "receiving_yards", "rushing_yards"])


def lead(run, market, team="HOU"):
    return max((r for r in pipeline.stage_data(run, A.ANALYST)["projections"] if r["market"] == market and r["team"] == team), key=lambda r: r["mean"])


def everyone(run):
    return {(16, r["player_id"]): .8 for r in pipeline.stage_data(run, A.ANALYST)["projections"]}


def test_grading_never_touches_the_original(copy):
    was = {p: p.read_bytes() for p in copy.rglob("*") if p.is_file()}
    r = learn.grade(copy, Played(copy), everyone(copy), published="MATCH")
    assert {p: p.read_bytes() for p in copy.rglob("*") if p.is_file()} == was
    assert r["status"] == "OBSERVATION_ONLY" and r["may_change_models_or_lessons"] is False and set(r["errors_by_type"]) == set(learn.ERRORS)
    assert set(r["phases"]) == {s.value for s in C.DECISION_CHAIN}


def test_an_unplayed_game_is_not_graded(full_run):
    h = Played(full_run)
    h.teams = h.teams.iloc[:0]
    assert learn.grade(full_run, h, {}, published="MATCH") is None


def test_misses_are_sorted_by_cause(full_run):
    wr, rb = lead(full_run, "targets"), lead(full_run, "carries")
    def kinds(margin, change):
        r = learn.grade(full_run, Played(full_run, margin, change), everyone(full_run), published="MATCH")
        return {(x["player_id"], x["market"]): x.get("error_type") for x in r["players"]}
    assert kinds(7, {wr["player_id"]: {"targets": wr["p90"] + 4}})[wr["player_id"], "targets"] == "opportunity"
    assert kinds(35, {rb["player_id"]: {"carries": rb["p90"] + 6}})[rb["player_id"], "carries"] == "game_script"
    assert kinds(7, {wr["player_id"]: {"rec_yds": 190}})[wr["player_id"], "rec_yds"] == "efficiency"


def test_a_player_who_did_not_play_is_a_personnel_miss_and_not_an_accuracy_error(full_run):
    wr = lead(full_run, "targets")
    h = Played(full_run)
    h.players = h.players[h.players.player_id != wr["player_id"]]
    snaps = {k: v for k, v in everyone(full_run).items() if k[1] != wr["player_id"]}
    x = next(x for x in learn.grade(full_run, h, snaps, published="MATCH")["players"] if (x["player_id"], x["market"]) == (wr["player_id"], "targets"))
    assert x["error_type"] == "personnel" and x["error"] is None


def test_only_a_published_pregame_run_counts(full_run):
    r = learn.grade(full_run, Played(full_run), everyone(full_run), published="NOT_ON_DURABLE_BRANCH")
    assert not r["counts_toward_learning"]


@pytest.mark.parametrize("status,codes,won,challenges,want", [
    ("ELIGIBLE", [], False, [], "ACCEPTED_AND_LOST_WITHOUT_WARNING"), ("ELIGIBLE", [], False, ["needs more volume than usual"], "FALSE_ACCEPTANCE"), ("ELIGIBLE", [], True, ["x"], "ACCEPTED_AND_WON"),
    ("REJECTED", ["FRAGILE_GAME_SCRIPT"], True, [], "NOT_ACCEPTED_FOR_A_STATED_REASON"), ("BLOCKED", ["UNVALIDATED_PROBABILITY"], True, [], "BLOCKED_ONLY_FOR_MISSING_PROOF"), ("REJECTED", [], True, [], "FALSE_REJECTION"), ("REJECTED", [], False, [], "NOT_ACCEPTED_AND_LOST")])
def test_decisions_are_judged_on_pregame_evidence(status, codes, won, challenges, want):
    assert learn.judge({"status": status, "reason_codes": codes, "evidence": {"history": {"challenges": challenges}}}, won) == want


def test_records_are_write_once_and_only_originals_are_totalled(full_run, tmp_path):
    r = learn.grade(full_run, Played(full_run), everyone(full_run), published="MATCH")
    learn.save(r, tmp_path)
    learn.save(r, tmp_path)
    with pytest.raises(C.IntelligenceGateError):
        learn.save(r | {"brier": 0}, tmp_path)
    assert learn.summary(2026, tmp_path)["games"] == int(r["counts_toward_learning"])
    assert "learning_state/decision_learning" in learn.STORE        # inside a folder the production job already saves


def test_wind_is_read_from_the_text_when_the_column_is_empty():
    from engines.intelligence.history import wind_mph
    assert wind_mph("Cloudy Temp: 41° F, Humidity: 80%, Wind: NW 18 mph") == 18
    assert wind_mph("Temp: 60° F, Wind: From W 10-15 mph, gusts 25 mph") == 10
    assert wind_mph("Sunny, Wind: mph") != wind_mph("Sunny, Wind: mph") and wind_mph(None) != wind_mph(None)
