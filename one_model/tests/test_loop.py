"""The learning loop reads projections and never writes them, says nothing it cannot know yet, and never repeats itself."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from one_model import learn as L
from one_model import live as V
from postgame_review import learning_gates as LG
from postgame_review import original_forecasts as OF

G = "2026_16_AAA_BBB"
FLAT = {m: np.arange(0, 3601, 60) / 3600 for m in (*V.MARKETS, "rush_rec_yds")}


def proj(market, p, low, high, pid="p1", **kw):
    return {"player_id": pid, "player": "Sam Catch", "team": "AAA", "pos": "WR", "market": market, "usual": p, "projection": p, "low": low, "high": high, "role": [], **kw}


DOC = {"game_id": G, "made_at": "2026-12-25T15:00:00+00:00", "kickoff_utc": "2026-12-25T18:00:00Z", "champion": "t",
       "players": [proj("targets", 8, 4, 12), proj("rec_yds", 60, 25, 105, line=62.5, side="OVER", read="PASS")]}


def play(minute, yards=0, caught=True, who="p1", name="S.Catch"):
    left = 3600 - minute * 60
    return dict(game_id=G, posteam="AAA", defteam="BBB", qtr=min(4, int(minute // 15) + 1), game_seconds_remaining=left, pass_attempt=1, rush_attempt=0, sack=0, complete_pass=int(caught), yards_gained=yards if caught else 0,
                two_point_attempt=0, play_type="pass", pass_length="short", pass_location="left", receiver_player_id=who, receiver_player_name=name, rusher_player_id=None, rusher_player_name=None,
                passer_player_id="q", passer_player_name="Q.Back", posteam_score_post=7, defteam_score_post=3)


def plays(*p):
    return pd.DataFrame(list(p))


def row(c, market):
    return next(r for r in c["rows"] if r["market"] == market)


def test_a_check_never_reads_a_later_play():
    early = [play(m, 7) for m in (2, 6, 10, 14)]
    a = V.check(G, plays(*early), 900, DOC, FLAT)
    b = V.check(G, plays(*early, play(40, 80), play(50, 90)), 900, DOC, FLAT)
    assert a == b and row(a, "targets")["so_far"] == 4


def test_labels_follow_the_pace_not_the_raw_total():
    on = V.check(G, plays(*[play(m, 7.5) for m in (2, 9, 16, 23)]), 1800, DOC, FLAT)          # half the game, half the number
    assert row(on, "targets")["label"] == row(on, "rec_yds")["label"] == "SPOT ON"
    none = V.check(G, plays(play(2, 5, who="x", name="O.Ther")), 2700, DOC, FLAT)
    assert row(none, "targets")["label"] == "OVERVALUED" and "Check that he is playing" in none["drafts"][0]["text"]
    hot = V.check(G, plays(*[play(m, 30) for m in (2, 9, 16, 23)]), 1800, DOC, FLAT)
    assert row(hot, "rec_yds")["label"] == "UNDERVALUED" and row(hot, "rec_yds")["cause"] == "yards per chance"
    assert row(V.check(G, plays(play(1, 5)), 120, DOC, FLAT), "targets")["label"] == "TOO EARLY"


def test_pace_uses_only_earlier_weeks(tmp_path):
    for wk, minute in ((15, 10), (16, 50)):
        f = tmp_path / f"data/historical/pbp_log/2026/wk{wk}/2026_{wk}_X_Y.nflverse.parquet"
        f.parent.mkdir(parents=True)
        plays(play(minute, 5)).to_parquet(f)
    assert V.pace(2026, 16, tmp_path)["targets"][11] == 1.0


def test_due_checks_each_quarter_once_and_the_final_once():
    names = lambda past, clock, over: [k for k, _, _ in V.due(past, clock, over)]
    assert names([], 1000, False) == ["Q1"]
    past = [{"checkpoint": "Q1", "clock": 900}]
    assert names(past, 1000, False) == [] and names(past, 1300, False) == ["NOW"]
    assert names(past, 3600, True) == ["HALF", "Q3", "FINAL"]
    assert names([{"checkpoint": k, "clock": 0} for k in ("Q1", "HALF", "Q3", "FINAL")], 3600, True) == []


@pytest.fixture
def game(tmp_path):
    f = tmp_path / V.FROZEN / f"{G}.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps(DOC))
    p = tmp_path / f"data/historical/pbp_log/2026/wk16/{G}.espn.parquet"
    p.parent.mkdir(parents=True)
    plays(*[play(m, 12) for m in range(2, 58, 4)]).to_parquet(p)
    (tmp_path / "research/learning_state/game_states.json").write_text(json.dumps({"games": {G: {"final_detected_at": "2026-12-25T21:00:00Z"}}}))
    return tmp_path


def test_learning_is_idempotent_weight_zero_and_leaves_the_projection_alone(game):
    from ghost6.memory import MemoryStore
    f = game / V.FROZEN / f"{G}.json"
    before, s = f.read_bytes(), MemoryStore(game / "mem", writer="t")
    a = L.run(G, write=True, root=game, store=s)
    assert a["graded"]["n"] == 2 and a["graded"]["basis"].startswith("play-by-play") and a["memory"]["read_back"]
    x = next(x for x in a["lessons"] if x["player"] == "Sam Catch")
    assert x["kind"] == "undervalued" and x["cause"] == "chances" and x["wrong_if"] and x["status"] == "research_only" and x["numerical_weight"] == 0
    live = (game / V.STORE / G / "live.jsonl").read_text()
    assert [json.loads(t)["replayed"] for t in live.splitlines()] == [True] * 4
    assert L.run(G, write=True, root=game, store=s)["unchanged"]
    assert L.run(G, write=True, root=game, store=s, redo=True)["memory"]["written"] == 0
    assert (game / V.STORE / G / "live.jsonl").read_text() == live and f.read_bytes() == before
    r = s.latest("external_lesson", f"one_model:{x['id']}")
    assert r["body"]["numeric_weight"] == 0 and r["body"]["teams"] == ["AAA"]
    s.close()


def test_a_projection_made_after_kickoff_is_refused(game):
    (game / V.FROZEN / f"{G}.json").write_text(json.dumps({**DOC, "made_at": "2026-12-25T18:30:00+00:00"}))
    with pytest.raises(ValueError, match="after kickoff"):
        L.run(G, root=game)


def test_the_gate_wants_the_model_projection_graded(game):
    inv = {"games": {G: {"originals": [{"class": "ORIGINAL_MODEL_PROJECTION", "path": "p", "proof": "GIT_COMMIT_TIME", "player_projections": 2}], "retrospective": []}}}
    ask = lambda: LG.evaluate(G, {}, LG.ledger_index({"lessons": []}), inv, {}, "PASS", game)
    assert ask()["gates"]["ORIGINAL_FORECASTS_GRADED"]["status"] == "PENDING" and not LG.forecasts_settled(ask())
    f = game / V.STORE / G
    f.mkdir(parents=True)
    (f / "lessons.json").write_text(json.dumps({"projection_made_at": "x", "graded": {"n": 2, "in_range": 1, "basis": "official game book"}, "lessons": [{}], "memory": {"read_back": True}}))
    g = ask()["gates"]
    assert g["ORIGINAL_FORECASTS_GRADED"]["status"] == g["LESSONS_GENERATED"]["status"] == g["LESSONS_PERSISTED"]["status"] == "COMPLETE"
    assert g["LESSONS_VALIDATED"]["status"] == "PENDING"            # one game never validates a lesson


def test_original_projection_is_the_last_one_committed_before_kickoff(tmp_path):
    import os
    import subprocess
    run = lambda *a, when="2026-12-25T15:01:00+00:00": subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@local", *a], cwd=tmp_path, check=True, capture_output=True, env={**os.environ, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})
    run("init", "-q")
    f = tmp_path / OF.PROJECTIONS / f"{G}.json"
    f.parent.mkdir(parents=True)
    for made, when in (("2026-12-25T15:00:00+00:00", "2026-12-25T15:01:00+00:00"), ("2026-12-25T17:00:00+00:00", "2026-12-25T18:05:00+00:00")):
        f.write_text(json.dumps({**DOC, "made_at": made}))
        run("add", "-A")
        run("commit", "-qm", "c", when=when)
    p = OF.locate_projection(G, OF.parse_ts("2026-12-25T18:00:00+00:00"), tmp_path)
    assert p["generated_at"].startswith("2026-12-25T15:00") and p["published_before_kickoff"] and p["player_projections"] == 2
