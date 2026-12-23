"""Tests for frozen roster advertisements versus exact bytes consumed."""
import hashlib
import json
import io
from pathlib import Path

import pandas as pd
import pytest

from engines.sim_v7 import cli
from engines.sim_v7.roster_input import load_snapshot


MATCH = "2026_15_NE_KC"
DOUBS = "00-0037816"
SNAPSHOT = "data/historical/nflverse/roster_weekly_2026_pulled_20261221T1109Z.parquet"
AS_OF = "2026-12-21T15:08:30Z"


def test_frozen_board_contract_proves_old_roster_mismatch_and_new_doubs(monkeypatch):
    # Minimal stable contract from NE–KC board d4df00e3; the dated roster
    # parquets are real. The rolling dashboard file is not a test fixture.
    pin = Path(cli.D.REPO) / SNAPSHOT
    board_path = Path(cli.D.REPO) / "dashboard" / "data" / f"{MATCH}.json"
    prov = json.loads(pin.with_suffix(".provenance.json").read_text())
    packet = {
        "game": {"game_id": MATCH, "home": "KC", "away": "NE", "week": 15, "season": 2026,
                 "listed_qbs": {"NE": "Tommy DeVito", "KC": "Patrick Mahomes"}},
        "sources": {"rosters": {"url": prov["source_url"], "sha256": prov["sha256"],
                                "retrieved_utc": "2026-12-21T15:08:04+00:00"}},
        "weather": {"kickoff_utc": "2026-12-22T01:15:00Z"}, "market": {},
        "sides": {"NE_vs_KC": {"offense": "NE", "offense_injuries": [
            {"player": "Drake Maye", "game_status": "Out"}
        ], "official_inactives": ["Mack Hollins"]}},
    }
    real_open = open
    def open_board(path, mode="r", **kwargs):
        if Path(path) == board_path and mode == "r":
            return io.StringIO(json.dumps(packet))
        return real_open(path, mode, **kwargs)
    monkeypatch.setattr(cli, "open", open_board, raising=False)
    monkeypatch.setattr(cli.DEF, "profiles", lambda *a, **k: {})
    monkeypatch.setattr(cli, "SOURCE_CUTOFF", "2026-12-21")
    legacy, board = cli.game_config(MATCH, as_of=AS_OF)
    assert legacy["roster_input"]["path"] == cli.ROSTER_2026
    assert legacy["roster_input"]["sha256"] != board["sources"]["rosters"]["sha256"]
    assert legacy["roster_input"]["board_sha256_matches"] is False
    assert DOUBS in legacy["exclude"]
    newer, _ = cli.game_config(MATCH, as_of=AS_OF, roster_snapshot=SNAPSHOT)
    assert newer["roster_input"]["sha256"] == board["sources"]["rosters"]["sha256"]
    assert newer["roster_input"]["week_by_team"] == {"NE": 15, "KC": 15}
    assert newer["qb_resolution"]["NE"]["roster_source"] == newer["roster_input"]
    assert DOUBS not in newer["exclude"]
    assert newer["starter_qb_ids"] == legacy["starter_qb_ids"]
    assert "00-0039851" in newer["exclude"]  # Maye still cannot be selected.
    assert "00-0033555" in newer["exclude"]  # Explicit same-game official inactive.


@pytest.fixture
def snapshot_fixture(tmp_path):
    root = tmp_path
    f = root / "data/historical/nflverse/pin.parquet"
    f.parent.mkdir(parents=True)
    rows = pd.DataFrame(
        [(2026, 14, "NE", "00-0011111", "One Patriot", "QB", "ACT"),
         (2026, 15, "NE", "00-0011111", "One Patriot", "QB", "ACT"),
         (2026, 14, "KC", "00-0022222", "One Chief", "QB", "ACT"),
         (2026, 16, "KC", "00-0033333", "Future Chief", "WR", "ACT")],
        columns="season week team gsis_id full_name position status".split(),
    )
    rows.to_parquet(f)
    rel = f.relative_to(root).as_posix()
    sig = hashlib.sha256(f.read_bytes()).hexdigest()
    src = "https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.parquet"
    obs = "2026-12-21T12:00:00Z"
    prov = {"file": rel, "source_url": src, "sha256": sig, "pulled_utc": obs, "season": 2026}
    sidecar = f.with_suffix(".provenance.json")
    sidecar.write_text(json.dumps(prov))
    board = {"game": {"game_id": MATCH, "season": 2026, "week": 15},
             "sources": {"rosters": {"sha256": sig, "url": src, "retrieved_utc": obs}},
             "weather": {"kickoff_utc": "2026-12-22T01:15:00Z"}}
    return f, rel, prov, board


def test_snapshot_filters_future_rows_with_actual_provenance(snapshot_fixture, tmp_path):
    f, rel, prov, board = snapshot_fixture
    rows, receipt = load_snapshot(rel, repo=str(tmp_path), board=board, as_of=AS_OF,
                                  teams={"KC", "NE"}, team_aliases={})
    assert set(rows.gsis_id) == {"00-0011111", "00-0022222"}
    assert receipt["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    assert receipt["week_by_team"] == {"NE": 15, "KC": 14}
    assert receipt["membership_only"] is True


@pytest.mark.parametrize("mutator,error", [
    ("altered_bytes", "SHA256"),
    ("board_claim", "SHA256"),
    ("future", "cutoff"),
    ("at_kickoff", "cutoff"),
    ("partial", "both teams"),
    ("ambiguous", "ambiguous"),
    ("bad_season", "season"),
])
def test_fail_closed_for_unusable_roster(snapshot_fixture, tmp_path, mutator, error):
    f, rel, prov, board = snapshot_fixture
    forecast = AS_OF
    teams = {"KC", "NE"}
    if mutator == "altered_bytes":
        f.write_bytes(f.read_bytes() + b"tampered")
    if mutator == "board_claim":
        board["sources"]["rosters"]["sha256"] = "0" * 64
    if mutator == "future":
        prov["pulled_utc"] = "2026-12-21T23:00:00Z"
    if mutator == "at_kickoff":
        forecast = board["weather"]["kickoff_utc"]
    if mutator == "partial":
        teams = {"KC", "NYG"}
    if mutator == "bad_season":
        prov["season"] = 2025
    if mutator == "ambiguous":
        rows = pd.read_parquet(f)
        pd.concat([rows, rows.iloc[[1]]]).to_parquet(f)
        prov["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        board["sources"]["rosters"]["sha256"] = prov["sha256"]
    f.with_suffix(".provenance.json").write_text(json.dumps(prov))
    with pytest.raises(ValueError, match=error):
        load_snapshot(rel, repo=str(tmp_path), board=board, as_of=forecast,
                      teams=teams, team_aliases={})


def test_indoor_board_without_a_weather_clock_uses_its_own_kickoff():
    """Four domed Week 16 games were refused because only the weather block held the kickoff."""
    from engines.sim_v7.roster_input import board_kickoff
    game = {"date": "2026-12-27", "kickoff_et": "13:00"}
    assert board_kickoff({"game": game, "weather": {"status": "INDOOR"}}).isoformat() == "2026-12-27T18:00:00+00:00"
    assert board_kickoff({"game": game, "weather": {"kickoff_utc": "2026-12-27T21:25:00Z"}}).hour == 21
    with pytest.raises(ValueError, match="timezone-aware"):
        board_kickoff({"game": {}, "weather": {}})
