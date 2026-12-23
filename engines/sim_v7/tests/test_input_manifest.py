"""R1: one current-week input manifest. Nothing falls back to an older roster, play-by-play file or cutoff."""
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from engines import input_manifest as IM
from engines.sim_v7 import cli
from engines.sim_v7 import data as D

ROOT = Path(D.REPO)
GAME = "2026_16_BUF_DEN"
AS_OF = "2026-12-22T20:20:00+00:00"
FIXTURES = Path(__file__).with_name("fixtures") / "week16_board_contract.json"


def board(game=GAME):
    """Identity, clock and source fields copied from the Dec 22 Week 16 boards (the live files are rebuilt)."""
    return json.loads(FIXTURES.read_text())[game]


def build(**kw):
    return IM.build_for_game(board(kw.pop("game", GAME)), as_of=kw.pop("as_of", AS_OF), repo=ROOT, **kw)


def test_pinned_play_by_play_is_week_15_and_matches_its_sidecar():
    rel = D.PBP_FILES[2026]
    assert rel == "data/historical/nflverse/pbp_2026_w1_15_pulled_20261222T1406ET.parquet"
    entry = IM.registry()["inputs"]["pbp_2026"]
    assert entry["path"] == rel and entry["latest_week"] == 15
    assert D.sha256_file(str(ROOT / rel)) == entry["sha256"]
    weeks = pd.read_parquet(ROOT / rel, columns=["week"]).week
    assert set(weeks.unique()) == set(range(1, 16))


def test_every_registered_input_exists_with_its_recorded_bytes():
    for name, entry in IM.registry()["inputs"].items():
        assert D.sha256_file(str(ROOT / entry["path"])) == entry["sha256"], name


def test_engines_share_the_registered_play_by_play():
    # engines/equations is a frozen research model with its own hash lock, so it keeps its Week 12 file.
    from engines.spatial import data as spatial
    from rico_slips import td_model
    assert spatial.PBP_FILES[2026] == D.PBP_FILES[2026]
    assert Path(td_model.PBP_2026) == ROOT / D.PBP_FILES[2026]


def test_manifest_names_every_input_week_and_hash():
    doc = build()
    assert doc["game_id"] == GAME and doc["cutoff"] == "2026-12-25" and doc["mode"] == "CURRENT_WEEK"
    pbp, roster = doc["inputs"]["pbp_2026"], doc["inputs"]["roster"]
    assert pbp["latest_week"] == 15 and pbp["required_week"] == 15
    assert pbp["max_game_date_used"] < doc["cutoff"] and pbp["missing_games"] == []
    assert roster["sha256"] == board()["sources"]["rosters"]["sha256"]
    assert roster["latest_week"] == 16
    # Old charting is allowed only with its age written down.
    assert doc["inputs"]["ngs_receiving"]["freshness"] == "STALE"
    assert doc["inputs"]["ngs_receiving"]["latest_week"] == 9
    assert IM.validate(doc, repo=ROOT, game_id=GAME, as_of=AS_OF, board=board()) == doc


@pytest.mark.parametrize("change,code", [
    (lambda d: d.update(cutoff="2026-11-24"), "MANIFEST_DIGEST_MISMATCH"),
    (lambda d: d["inputs"]["pbp_2026"].update(path="data/historical/nflverse/x.parquet"), "MANIFEST_DIGEST_MISMATCH"),
    (lambda d: d.update(schema="other"), "MANIFEST_SCHEMA_INVALID"),
])
def test_altered_manifest_refuses(change, code):
    doc = build()
    change(doc)
    with pytest.raises(IM.InputManifestError, match=code):
        IM.validate(doc, repo=ROOT, game_id=GAME, as_of=AS_OF, board=board())


def test_manifest_is_bound_to_game_time_and_board():
    doc = build()
    with pytest.raises(IM.InputManifestError, match="MANIFEST_GAME_MISMATCH"):
        IM.validate(doc, repo=ROOT, game_id="2026_16_CAR_PIT", as_of=AS_OF)
    with pytest.raises(IM.InputManifestError, match="MANIFEST_AS_OF_MISMATCH"):
        IM.validate(doc, repo=ROOT, game_id=GAME, as_of="2026-12-22T21:00:00+00:00")
    other = board()
    other["sources"]["rosters"]["sha256"] = "0" * 64
    with pytest.raises(IM.InputManifestError, match="MANIFEST_BOARD_MISMATCH"):
        IM.validate(doc, repo=ROOT, game_id=GAME, as_of=AS_OF, board=other)


def test_week_13_play_by_play_refuses_for_week_16():
    old = "data/historical/nflverse/pbp_2026_w1_13_pulled_20261208T1827ET.parquet"
    with pytest.raises(IM.InputManifestError, match="PBP_WEEK_STALE"):
        build(pbp_2026=old)


def test_input_pulled_after_the_forecast_refuses():
    # The Week 15 file was pulled at 19:06 UTC on Dec 22.
    with pytest.raises(IM.InputManifestError, match="INPUT_AFTER_AS_OF"):
        build(as_of="2026-12-22T19:00:00+00:00")


@pytest.mark.parametrize("as_of,code", [("2026-12-22T20:20:00", "AS_OF_INVALID"), (None, "AS_OF_INVALID"),
                                         ("2026-12-25T21:30:00+00:00", "AS_OF_NOT_PREGAME")])
def test_naive_missing_or_late_forecast_time_refuses(as_of, code):
    with pytest.raises(IM.InputManifestError, match=code):
        build(as_of=as_of)


def test_cutoff_after_game_day_refuses():
    with pytest.raises(IM.InputManifestError, match="CUTOFF_AFTER_GAME"):
        build(cutoff="2026-12-26")


def test_unarchived_board_roster_refuses_instead_of_using_an_older_one():
    b = board()
    b["sources"]["rosters"]["sha256"] = "f" * 64
    with pytest.raises(IM.InputManifestError, match="ROSTER_NOT_ARCHIVED"):
        IM.build_for_game(b, as_of=AS_OF, repo=ROOT)


def test_changed_input_bytes_refuse(tmp_path):
    rel = IM.registry()["inputs"]["pbp_2026"]["path"]
    dst = tmp_path / rel
    dst.parent.mkdir(parents=True)
    shutil.copy(ROOT / rel, dst)
    shutil.copy((ROOT / rel).with_suffix(".provenance.json"), dst.with_suffix(".provenance.json"))
    with dst.open("ab") as f:
        f.write(b"tampered")
    with pytest.raises(IM.InputManifestError, match="INPUT_HASH_MISMATCH"):
        IM.pbp_entry(rel, repo=tmp_path, season=2026, week=16, cutoff="2026-12-25", as_of=AS_OF, schedule=None)


def test_game_config_refuses_without_a_manifest():
    with pytest.raises(IM.InputManifestError, match="INPUT_MANIFEST_REQUIRED"):
        cli.game_config("2026_12_NO_CIN")


def test_no_default_cutoff_or_roster_is_left_in_the_engine():
    assert not hasattr(cli, "SOURCE_CUTOFF") and not hasattr(cli, "ROSTER_2026")
    from engines.sim_v7 import coverage_alloc
    assert not hasattr(coverage_alloc, "SOURCE_CUTOFF_DEFAULT")


def test_cli_run_refuses_without_a_manifest(tmp_path, capsys):
    assert cli.main(["run", "--game", GAME, "--n", "10", "--out", str(tmp_path)]) == 2
    assert "INPUT_MANIFEST_REQUIRED" in capsys.readouterr().err
    assert not list(tmp_path.glob("*.sim_v7.json"))


def test_archived_replay_inputs_cannot_reach_a_production_run():
    with pytest.raises(IM.InputManifestError, match="REPLAY_NOT_ALLOWED_IN_PRODUCTION"):
        cli.simulate_game("2026_12_NO_CIN", n=10, replay=IM.WEEK12_REPLAY, require_lesson_recall=True,
                          log=lambda *_: None)


def test_archived_replay_is_labelled(historical_dashboard_board):
    b = historical_dashboard_board("2026_12_NO_CIN")
    cfg, _ = cli.game_config("2026_12_NO_CIN", as_of=b["board_built_utc"], replay=IM.WEEK12_REPLAY)
    assert cfg["cutoff"] == "2026-11-24"
    assert cfg["input_manifest"]["mode"] == "ARCHIVED_REPLAY"
    assert cfg["roster_input"]["mode"] == "ARCHIVED_REPLAY_ROSTER"


def test_active_manifest_changes_the_play_by_play_in_use():
    before = D.PBP_FILES[2026]
    try:
        D.load_pbp()
        D.use_pbp_2026("data/historical/nflverse/pbp_2026_w1_14_pulled_20261216T0051ET.parquet")
        p = D.load_pbp()
        assert p[p.season == 2026].week.max() == 14
    finally:
        D.use_pbp_2026(before)
    p = D.load_pbp()
    assert p[p.season == 2026].week.max() == 15


def test_tool_writes_a_manifest_the_engine_accepts(tmp_path, monkeypatch):
    from tools import build_input_manifest as tool
    with pytest.raises(IM.InputManifestError, match="BOARD_MISSING"):
        tool.write_game("2026_16_XXX_YYY", AS_OF, tmp_path / "out")
    monkeypatch.setattr(tool, "read_board", lambda *_: board())   # the live board is rebuilt every day
    path = tool.write_game(GAME, AS_OF, tmp_path / "out")
    assert IM.validate(IM.load(path.parent, GAME), repo=ROOT, game_id=GAME, as_of=AS_OF, board=board())


def test_pin_only_moves_forward_and_only_to_verified_bytes(tmp_path, monkeypatch):
    from tools import build_input_manifest as tool
    copy = tmp_path / "current_inputs.json"
    copy.write_text(IM.REGISTRY.read_text())
    monkeypatch.setattr(IM, "REGISTRY", copy)
    with pytest.raises(IM.InputManifestError, match="PIN_GOES_BACKWARDS"):
        tool.pin("pbp_2026", "data/historical/nflverse/pbp_2026_w1_13_pulled_20261208T1827ET.parquet")
    with pytest.raises(IM.InputManifestError, match="INPUT_NOT_REGISTERED"):
        tool.pin("pbp_1999", D.PBP_FILES[2026])
    assert tool.pin("pbp_2026", D.PBP_FILES[2026])["latest_week"] == 15


def test_week_17_refuses_until_week_16_is_archived_and_pinned():
    b = board()
    b["game"].update(week=17, game_id="2026_17_BUF_DEN", date="2027-01-03", kickoff_et="13:00")
    b["weather"] = {}
    with pytest.raises(IM.InputManifestError, match="PBP_WEEK_STALE"):
        IM.build_for_game(b, as_of="2027-01-02T12:00:00+00:00", repo=ROOT)
