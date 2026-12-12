"""Regression tests for sourced kickoff, optional aggregate NGS, and V7-only acceptance."""
import json
from pathlib import Path

from sunday.kickoff import nfl_official_kickoff, resolve
from sunday.ngs_verify import verify
from sunday.stack import ORDER, acceptance_result


def test_official_schedule_capture_is_authoritative(tmp_path):
    dest = tmp_path / "data/schedule/nfl_official_schedule.json"
    dest.parent.mkdir(parents=True)
    dest.write_text(json.dumps({
        "source": "https://www.nfl.com/schedules/2026/by-week/week-12",
        "retrieved_utc": "2026-11-28T06:15:09Z",
        "as_of": "2026-11-28T06:15:09Z",
        "games": {"2026_12_NO_CIN": "2026-11-29T18:00:00Z"}
    }))
    row = nfl_official_kickoff(tmp_path, "2026_12_NO_CIN")
    assert row["status"] == "OK"
    assert row["kickoff_utc"].isoformat() == "2026-11-29T18:00:00+00:00"
    out = resolve(tmp_path, "2026_12_NO_CIN")
    assert out["verification"] == "VERIFIED"
    assert out["capture_before_this_kickoff"] is True


def test_ngs_aggregate_does_not_require_charts(tmp_path):
    import pandas as pd
    from sunday.ngs_verify import FILES
    for path in FILES.values():
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([{"season": 2026, "week": 9}]).to_csv(target, index=False, compression="gzip")
    out = verify(tmp_path)
    assert out["aggregate_usable"] is True
    assert out["chart_images_required_for_aggregates"] is False
    assert "route" in out["unavailable_play_level_fields"]
    assert out["certification"] is False


def test_legacy_refusal_not_disguised_or_required_for_v7():
    rows = [{"id": x, "kind": "analytical", "status": "EXECUTED",
             "analytical_execution": True} for x in ORDER]
    rows[0]["kind"] = "identity"
    rows[4].update(status="REFUSED", analytical_execution=False, required_for_v7=False)
    rows[6].update(status="REFUSED", analytical_execution=False, required_for_v7=False)
    assert acceptance_result(rows) == "PASS"
    rows[5]["status"] = "FAILED"
    assert acceptance_result(rows) == "PARTIAL"
    rows[5]["status"] = "EXECUTED"
    rows[0]["status"] = "BLOCKED"
    assert acceptance_result(rows) == "BLOCKED"


def test_missing_chart_child_optional_only_after_aggregate_pass():
    # A missing NGS chart-only child may be nonmandatory; NGS verification itself is mandatory.
    rows = [{"id": x, "kind": "analytical", "status": "EXECUTED",
             "analytical_execution": True} for x in ORDER]
    rows[0]["kind"] = "identity"
    for name in ("sim_v6", "replacement_triad"):
        row = next(r for r in rows if r["id"] == name)
        row.update(status="REFUSED", analytical_execution=False, required_for_v7=False)
    rows.append({"id": "orchestrator.ngs_matchup", "kind": "check", "status": "MISSING",
                 "required_for_v7": False, "analytical_execution": False})
    assert acceptance_result(rows) == "PASS"
    rows[-1]["required_for_v7"] = True
    assert acceptance_result(rows) == "PARTIAL"
    rows[-1]["required_for_v7"] = False
    next(r for r in rows if r["id"] == "ngs_verify")["status"] = "REFUSED"
    assert acceptance_result(rows) == "PARTIAL"


def test_scoped_week14_resolves_all_official_games():
    from pathlib import Path
    import json

    repo = Path(__file__).resolve().parents[2]
    path = repo / "data/schedule/nfl_official_schedule_2026_14.json"
    games = json.loads(path.read_text())["games"]
    assert len(games) == 15
    for game_id, clock in games.items():
        got = resolve(repo, game_id)
        assert got["verification"] == "VERIFIED"
        assert got["capture_before_this_kickoff"] is True
        assert got["canonical_kickoff_utc"] == clock
        assert got["originals"]["nfl_official_schedule"]["path"] == str(path.relative_to(repo))


def test_scoped_capture_fails_closed_and_leaves_explicit_and_legacy_paths(tmp_path):
    import json

    folder = tmp_path / "data/schedule"
    folder.mkdir(parents=True)
    legacy = folder / "nfl_official_schedule.json"
    scoped = folder / "nfl_official_schedule_2026_14.json"
    game = "2026_14_MIN_NE"
    clock = "2026-12-11T01:15:00+00:00"
    valid = {
        "source": "https://www.nfl.com/schedules/2026/by-week/week-14",
        "season": 2026, "week": 14, "as_of": "2026-12-09T00:00:00Z",
        "retrieved_utc": "2026-12-09T00:00:00Z", "source_bytes": 123,
        "source_sha256": "a" * 64, "games": {game: clock},
    }
    legacy.write_text(json.dumps({
        **valid,
        "source": "https://www.nfl.com/schedules/2026/by-week/week-12",
        "games": {game: clock, "2026_12_GB_LA": "2026-11-26T01:00:00+00:00"},
    }))
    scoped.write_text(json.dumps(valid))
    assert resolve(tmp_path, game)["canonical_kickoff_utc"] == clock
    invalid = [
        {"source": "http://www.nfl.com/schedules/2026/by-week/week-14"},
        {"source": "https://example.test/nfl.com/schedules/2026/by-week/week-14"},
        {"source": "https://www.nfl.com/schedules/2026/by-week/week-13"},
        {"source": "https://www.nfl.com/schedules/2026/by-week/week-14#fragment"},
        {"season": 2025}, {"week": 13}, {"as_of": "2026-12-09T00:00:00"},
        {"as_of": "2026-12-10T00:00:00Z"}, {"retrieved_utc": "2099-01-01T00:00:00Z"},
        {"source_sha256": "n/a"}, {"source_bytes": 0},
        {"games": {"2026_13_MIN_NE": clock}}, {"games": {game: "bad-clock"}},
    ]
    for override in invalid:
        scoped.write_text(json.dumps({**valid, **override}))
        assert resolve(tmp_path, game)["authoritative_status"] == "UNAVAILABLE", override
    scoped.write_text("[]")
    assert resolve(tmp_path, game)["authoritative_status"] == "UNAVAILABLE"
    assert resolve(tmp_path, game, nfl_schedule_path=legacy)["canonical_kickoff_utc"] == clock
    assert resolve(tmp_path, "2026_12_GB_LA")["verification"] == "VERIFIED"
    assert resolve(tmp_path, game + "/etc")["verification"] == "UNVERIFIED"
