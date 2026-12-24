"""Official-final recovery and suffix-tolerant ESPN identity. Synthetic games only."""
import copy
import hashlib
import json

import pytest

from grading import core as C
from grading import recover_finals as RF
from grading.espn import ESPNActuals
from grading.tests.test_research_runs import summary

GAME = "2026_10_WAS_NYG"
KO = "2026-11-13T01:15:00+00:00"


def want(**kw):
    lock = {"game_id": GAME, "kickoff_utc": KO}
    final = {"status": "STATUS_FINAL", "espn_event": "401", "home_score": 21, "away_score": 24, "kickoff_espn_utc": None}
    return RF._expected(lock, {"game_id": GAME, "final": final | kw})


def record(retrieved="2026-12-23T21:00:00+00:00", **kw):
    return {"game_id": GAME, "event": "401", "retrieved_utc": retrieved, **summary(**kw)}


def test_week10_score_without_espn_kickoff_uses_the_lock():
    assert want()["kickoff"] == C.parse_utc(KO)
    with pytest.raises(RF.Refused):
        want(status="STATUS_IN_PROGRESS")


def test_final_postgame_box_is_accepted():
    assert RF.check(record(), want()).score("NYG") == 21


@pytest.mark.parametrize("rec, expected", [
    (record(retrieved="2026-11-13T01:15:00+00:00"), want()),            # not after kickoff
    (record(status="STATUS_SCHEDULED", completed=False), want()),       # the pregame captures this replaces
    (record(), want(home_score=20)),                                    # disagrees with SCORE.json
    (record(), want(kickoff_espn_utc="2026-11-13T01:20:00+00:00")),     # another kickoff
    (record(), want(espn_event="402")),                                 # another event
    ({**record(), "boxscore": {"players": []}}, want()),                # final score but no player rows
])
def test_unusable_captures_are_refused(rec, expected):
    with pytest.raises(RF.Refused):
        RF.check(rec, expected)


def test_recover_appends_once_and_leaves_existing_entries_alone(tmp_path):
    folder = tmp_path / RF.FINAL_DIR
    folder.mkdir(parents=True)
    old = {"game_id": "2026_11_OLD_ONE", "file": "x"}
    (folder / RF.MANIFEST).write_text(json.dumps({"schema": RF.SCHEMA, "events": [old]}))
    raw = json.dumps(summary()).encode()
    done, refused = RF.recover(tmp_path, [want()], fetch=lambda url: raw)
    assert (done, refused) == ([GAME], {})
    events = json.loads((folder / RF.MANIFEST).read_text())["events"]
    assert events[0] == old and len(events) == 2
    saved = (folder / events[1]["file"]).read_bytes()
    assert events[1]["sha256_saved_header_boxscore"] == hashlib.sha256(saved).hexdigest()
    assert events[1]["sha256_full_response"] == hashlib.sha256(raw).hexdigest()
    done, refused = RF.recover(tmp_path, [want()], fetch=lambda url: pytest.fail("fetched twice"))
    assert done == [] and "already" in refused[GAME]
    assert (folder / events[1]["file"]).read_bytes() == saved


def test_recover_writes_nothing_for_a_refused_game(tmp_path):
    folder = tmp_path / RF.FINAL_DIR
    folder.mkdir(parents=True)
    (folder / RF.MANIFEST).write_text(json.dumps({"schema": RF.SCHEMA, "events": []}))
    before = (folder / RF.MANIFEST).read_bytes()
    raw = json.dumps(summary(status="STATUS_SCHEDULED", completed=False)).encode()
    done, refused = RF.recover(tmp_path, [want()], fetch=lambda url: raw)
    assert done == [] and "not final" in refused[GAME]
    assert (folder / RF.MANIFEST).read_bytes() == before and len(list(folder.iterdir())) == 1


def renamed(**names):
    rec = copy.deepcopy(record())
    for team in rec["boxscore"]["players"]:
        for group in team["statistics"]:
            for row in group["athletes"]:
                row["athlete"]["displayName"] = names.get(row["athlete"]["displayName"].split()[-1],
                                                          row["athlete"]["displayName"])
    return ESPNActuals(GAME, rec, "x")


def test_name_suffix_resolves_only_with_team_and_one_candidate():
    a = renamed(Skattebo="Cam Skattebo III")
    assert a.resolve_full("Cam Skattebo", "NYG")["full_name"] == "Cam Skattebo III"
    assert a.resolve_full("Cam Skattebo Jr.", "NYG")["full_name"] == "Cam Skattebo III"
    assert a.resolve_full("Cam Skattebo", "WAS")["gsis_id"] == C.UNKNOWN
    assert a.resolve_full("Cam Skattebo")["gsis_id"] == C.UNKNOWN
    twins = renamed(Skattebo="Cam Skattebo III", Nabers="Cam Skattebo Jr.")
    assert twins.resolve_full("Cam Skattebo", "NYG")["gsis_id"] == C.UNKNOWN
    assert twins.resolve_full("Cam Skattebo Jr.", "NYG")["full_name"] == "Cam Skattebo Jr."
