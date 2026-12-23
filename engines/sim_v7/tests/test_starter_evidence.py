"""Filed starter statements: used only when known, sourced and still eligible; otherwise the run refuses."""
import json
from pathlib import Path

import pytest

from engines.input_manifest import WEEK12_REPLAY
from engines.sim_v7 import cli
from engines.sim_v7 import starter_evidence as SE
from engines.sim_v7.qb_resolver import QBResolutionError

REPO = Path(cli.D.REPO)
GAME, AS_OF = "2026_12_SEA_SF", "2026-12-01T16:00:00+00:00"   # after the replay roster was pulled
DARNOLD, LOCK = "00-0034869", "00-0035704"


def row(pid=LOCK, status="confirmed_starter", kind="official_coach_statement", at="2026-11-30T18:00:00+00:00", team="SEA"):
    return {"player_id": pid, "team_id": team, "position": "QB", "source_kind": kind, "status": status,
            "source_url": "https://example.test/x", "published_at": at, "retrieved_at": at, "effective_at": at}


def config(monkeypatch, rows, as_of=AS_OF):
    monkeypatch.setattr(SE, "load", lambda repo, game: ({"SEA": rows}, {"path": "p", "sha256": "0"}))
    return cli.game_config(GAME, as_of=as_of, replay=WEEK12_REPLAY)[0]


def names(rows, as_of=AS_OF):
    return SE.names_other_starter(rows, team="SEA", as_of=as_of, listed_player_id=DARNOLD)


def test_only_an_official_statement_known_by_the_forecast_time_overrides_the_listed_starter():
    assert names([row()])
    assert not names([row(pid=DARNOLD)])
    assert not names([row(kind="credible_beat_report")])
    assert not names([row(status="out", kind="official_injury_report")])
    assert not names([row(at="2026-12-01T16:00:01+00:00")])
    assert not names([row(at="2026-11-01T00:00:00+00:00")])     # older than the resolver's freshness limit


def test_no_file_leaves_the_listed_starter(monkeypatch):
    assert SE.load(REPO, GAME) == ({}, None)
    cfg = config(monkeypatch, [])
    assert cfg["qb_resolution"]["SEA"]["status"] == "LISTED_QB_ELIGIBLE"


def test_filed_statement_replaces_the_listed_starter_and_is_recorded(monkeypatch):
    cfg = config(monkeypatch, [row()])
    assert cfg["starter_qb_ids"]["SEA"] == LOCK and cfg["starter_qbs"]["SEA"] == "Drew Lock"
    assert cfg["qb_resolution"]["SEA"]["evidence_file"] == {"path": "p", "sha256": "0"}
    assert cfg["qb_resolution"]["SF"]["status"] == "LISTED_QB_ELIGIBLE"


def test_later_statement_does_not_reach_an_earlier_forecast(monkeypatch):
    cfg = config(monkeypatch, [row(at="2026-12-01T16:30:00+00:00")])
    assert cfg["starter_qb_ids"]["SEA"] == DARNOLD


def test_announced_starter_who_is_later_ruled_out_is_refused(monkeypatch):
    with pytest.raises(QBResolutionError):
        config(monkeypatch, [row(), row(status="out", kind="official_injury_report", at="2026-12-01T15:00:00+00:00")])


@pytest.mark.parametrize("change", [{"schema": "other"}, {"game_id": "2026_12_NE_LAC"},
                                    {"team_evidence": {"NE": [row(team="NE")]}},
                                    {"team_evidence": {"SEA": [row(team="SF")]}},
                                    {"team_evidence": {"SEA": [{"player_id": "x"}]}}])
def test_malformed_file_is_refused(tmp_path, change):
    doc = {"schema": SE.SCHEMA, "game_id": GAME, "team_evidence": {"SEA": [row()]}} | change
    (tmp_path / SE.DIR).mkdir(parents=True)
    (tmp_path / SE.DIR / f"{GAME}.json").write_text(json.dumps(doc))
    with pytest.raises(QBResolutionError):
        SE.load(tmp_path, GAME)


def test_committed_files_load_and_name_one_official_starter_per_team():
    for path in sorted((REPO / SE.DIR).glob("*.json")):
        teams, source = SE.load(REPO, path.stem)
        assert source["path"].endswith(path.name)
        for rows in teams.values():
            starters = {r["player_id"] for r in rows if r["status"] in SE.NAMES_STARTER}
            assert len(starters) == 1
            assert not starters & {r["player_id"] for r in rows if r["status"] == "out"}
