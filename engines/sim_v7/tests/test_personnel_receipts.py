"""R2: indoor kickoffs, and structured actives and quarterback receipts."""
import copy
import json
from pathlib import Path

import pandas as pd
import pytest

from engines import input_manifest as IM
from engines.sim_v7 import cli, personnel_receipts as PR
from engines.sim_v7.qb_resolver import QBResolutionError
from engines.sim_v7.roster_input import load_snapshot

ROOT = Path(cli.D.REPO)
AS_OF = "2026-12-22T20:20:00+00:00"
CONTRACT = json.loads((Path(__file__).with_name("fixtures") / "week16_board_contract.json").read_text())
INDOOR = ["2026_16_ARI_NO", "2026_16_NYG_DET", "2026_16_TEN_LV", "2026_16_WAS_MIN"]
KICK = "2026-12-27T18:00:00+00:00"


@pytest.mark.parametrize("game", INDOOR)
def test_indoor_board_without_a_weather_clock_now_loads_its_roster(game):
    b = CONTRACT[game]
    assert "kickoff_utc" not in b["weather"]
    doc = IM.build_for_game(b, as_of=AS_OF, repo=ROOT)
    rows, receipt = load_snapshot(doc["inputs"]["roster"]["path"], repo=str(ROOT), board=b, as_of=AS_OF,
                                  teams={b["game"]["home"], b["game"]["away"]}, team_aliases=cli.D.NV)
    assert len(rows) > 60
    assert receipt["kickoff_source"] == "game.date + game.kickoff_et (America/New_York)"
    assert receipt["kickoff_utc"].endswith("+00:00")


def test_eastern_wall_clock_is_converted_with_the_right_offset():
    assert IM.board_kickoff({"game": {"date": "2026-12-27", "kickoff_et": "13:00"}})[0].isoformat() == KICK
    # Daylight time in October, standard time in December.
    assert IM.board_kickoff({"game": {"date": "2026-10-11", "kickoff_et": "13:00"}})[0].isoformat() == "2026-10-11T17:00:00+00:00"


@pytest.mark.parametrize("b,code", [
    ({"game": {}, "weather": {"kickoff_utc": "2026-12-27T18:00:00"}}, "timezone-aware"),
    ({"game": {}, "weather": {}}, "KICKOFF_MISSING"),
    ({"game": {"date": "2026-12-27", "kickoff_et": "1pm"}, "weather": {}}, "KICKOFF_INVALID"),
    ({"game": {"date": "2026-12-27", "kickoff_et": "13:00"}, "weather": {"kickoff_utc": "2026-12-27T21:05:00Z"}}, "KICKOFF_CONFLICT"),
])
def test_naive_missing_malformed_or_conflicting_kickoff_refuses(b, code):
    with pytest.raises(ValueError, match=code):
        IM.board_kickoff(b)


ROWS = pd.DataFrame([
    ("NO", "00-0000001", "Spencer Passer", "QB", "ACT"), ("NO", "00-0000002", "Chris Catcher", "WR", "ACT"),
    ("ARI", "00-0000003", "Kedon Thrower", "QB", "ACT"), ("ARI", "00-0000004", "Trey Tight", "TE", "ACT"),
    ("ARI", "00-0000005", "Rey Serve", "RB", "RES"),
], columns="team gsis_id full_name position status".split())
QBS = {t: {"status": "LISTED_QB_ELIGIBLE", "player_id": p, "player_name": n} for t, p, n in
       (("NO", "00-0000001", "Spencer Passer"), ("ARI", "00-0000003", "Kedon Thrower"))}


def inactives(tmp_path, **edit):
    team = lambda t, name, pos: {"team": t, "status": "OK", "source": "club official site", "url": f"https://club/{t}",
                                 "published_utc": "2026-12-27T16:31:00+00:00", "html_sha256": "a" * 64,
                                 "players": [{"pos": pos, "name": name, "note": None}]}
    doc = {"schema": "official-inactives/1", "game_id": "2026_16_ARI_NO", "kickoff_utc": KICK,
           "retrieved_utc": "2026-12-27T16:35:00+00:00", "status": "OK",
           "teams": {"NO": team("NO", "Chris Catcher", "WR"), "ARI": team("ARI", "Trey Tight", "TE")}}
    for k, v in edit.items():
        doc["teams"]["NO"].update(v) if k == "NO" else doc.update({k: v})
    d = tmp_path / "2026_16_ARI_NO"
    d.mkdir()
    (d / "inactives_20261227T163500Z.json").write_text(json.dumps(doc))
    return tmp_path


def receipts(folder, as_of="2026-12-27T17:00:00+00:00", qbs=QBS):
    return PR.build("2026_16_ARI_NO", ("ARI", "NO"), ROWS, qbs, as_of=as_of, kickoff=KICK, inactives_dir=folder)


def test_official_list_gives_a_complete_census(tmp_path):
    a = receipts(inactives(tmp_path))["teams"]["NO"]["actives"]
    assert a["status"] == "CONFIRMED"
    assert a["inactive_player_ids"] == ["00-0000002"] and a["active_player_ids"] == ["00-0000001"]
    assert a["source_url"] == "https://club/NO" and a["published_utc"] and a["file_sha256"]


def test_before_the_list_is_due_the_receipt_says_pending_and_after_it_says_missing(tmp_path):
    assert receipts(tmp_path, as_of="2026-12-27T12:00:00+00:00")["teams"]["NO"]["actives"]["status"] == "PENDING_NOT_YET_DUE"
    assert receipts(tmp_path)["teams"]["NO"]["actives"]["status"] == "MISSING"


@pytest.mark.parametrize("edit,status", [
    ({"NO": {"players": [{"name": "Chris Catcher", "evidence": "Catcher is available"}]}}, "UNVERIFIED_PARSE"),
    ({"NO": {"players": [{"pos": "WR", "name": "Nobody Here"}]}}, "UNMATCHED_NAMES"),
    ({"NO": {"players": []}}, "MISSING"),
    ({"NO": {"published_utc": "2026-12-27T16:31:00"}}, "INVALID_TIMESTAMP"),
    ({"NO": {"published_utc": "2026-12-26T16:31:00+00:00"}}, "STALE_LIST"),
    ({"kickoff_utc": "2026-12-28T18:00:00+00:00"}, "KICKOFF_CONFLICT"),
])
def test_weak_or_stale_lists_are_never_confirmed(tmp_path, edit, status):
    a = receipts(inactives(tmp_path, **edit))["teams"]["NO"]["actives"]
    assert a["status"] == status and "active_player_ids" not in a


def test_list_retrieved_after_the_forecast_is_not_used(tmp_path):
    folder = inactives(tmp_path)
    assert receipts(folder, as_of="2026-12-27T16:34:00+00:00")["teams"]["NO"]["actives"]["status"] == "MISSING"


def test_listed_quarterback_is_not_called_confirmed(tmp_path):
    q = receipts(tmp_path)["teams"]["NO"]["quarterback"]
    assert q["status"] == "LISTED_NOT_ANNOUNCED" and q["player_id"] == "00-0000001"


def test_official_starter_announcement_is_confirmed(tmp_path):
    qbs = copy.deepcopy(QBS)
    qbs["NO"] = {"status": "EXPECTED_STARTER", "starter_player_id": "00-0000001", "starter_name": "Spencer Passer",
                 "evidence": [{"player_id": "00-0000001", "source_kind": "official_coach_statement", "status": "starter",
                               "source_url": "https://club/qb", "published_at": "2026-12-26T18:00:00+00:00"}]}
    q = receipts(tmp_path, qbs=qbs)["teams"]["NO"]["quarterback"]
    assert q["status"] == "CONFIRMED_OFFICIAL" and q["source_url"] == "https://club/qb"


def test_late_scratch_of_the_selected_quarterback_refuses(tmp_path):
    folder = inactives(tmp_path, NO={"players": [{"pos": "QB", "name": "Spencer Passer"}]})
    doc = receipts(folder)
    assert doc["teams"]["NO"]["quarterback"]["status"] == "REFUSED_OFFICIALLY_INACTIVE"
    with pytest.raises(QBResolutionError, match="QB_OFFICIALLY_INACTIVE"):
        PR.require_usable(doc)


def test_houston_philadelphia_still_refuses_and_leaves_a_receipt(tmp_path, monkeypatch):
    game = "2026_16_HOU_PHI"
    b = CONTRACT[game]
    monkeypatch.setattr(cli, "_read_board", lambda gid: (copy.deepcopy(b), "0" * 64))
    doc = IM.build_for_game(b, as_of=AS_OF, repo=ROOT)
    with pytest.raises(QBResolutionError) as err:
        cli.game_config(game, as_of=AS_OF, manifest=doc)
    path = cli.write_refusal(game, err.value, str(tmp_path), AS_OF)
    saved = json.loads(Path(path).read_text())
    assert saved["status"] == "REFUSED" and saved["code"] == err.value.code and saved["code"].startswith("QB_")
    assert saved["game_id"] == game
