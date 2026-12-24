"""No experimental Bias samples may masquerade as a protected forecast."""
import pytest

from engines.sim_v7 import calibration_gate as gate, cli


def test_legacy_artifact_never_reaches_simulation_from_protected_cli(tmp_path, monkeypatch):
    import json
    from datetime import datetime
    from engines.learning_memory import empty_ledger
    from engines.sim_v7 import lesson_gate

    game_id = "2026_14_MIN_NE"
    when = "2026-12-10T12:39:46+00:00"
    kick = "2026-12-11T01:15:00+00:00"
    led = tmp_path / "ledger.json"
    led.write_text(json.dumps(empty_ledger()))
    monkeypatch.setattr(lesson_gate, "LEDGER", led)
    monkeypatch.setattr(cli.D, "REPO", str(tmp_path))
    monkeypatch.setattr("sunday.kickoff.nfl_official_kickoff", lambda *_: {
        "status": "OK", "pregame_capture": True, "kickoff_utc": datetime.fromisoformat(kick),
        "as_of": when, "retrieved_utc": when,
    })
    board = {"game": {"game_id": game_id}, "generated_utc": when,
             "weather": {"kickoff_utc": kick}}
    path = tmp_path / "dashboard" / "data" / f"{game_id}.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(board))
    def fixture_config(*_args, _validate_board, **_kwargs):
        _validate_board(board)
        return {}, board

    monkeypatch.setattr(cli, "game_config", fixture_config)
    used = []

    def capture(_cfg, _methods, _scenarios, *, calib, calibration_eligible, **kw):
        used.append((calib, calibration_eligible))
        raise RuntimeError("simulation intercepted after protected gating")

    monkeypatch.setattr(cli.E, "run_cells", capture)
    # game_config is stubbed here, so the manifest only has to be present and dated.
    (tmp_path / f"{game_id}.input_manifest.json").write_text(json.dumps({"as_of": when}))
    assert cli.main(["run", "--game", game_id, "--n", "20", "--as-of", when, "--input-manifest", str(tmp_path),
                     "--out", str(tmp_path)]) == 1
    # The legacy sim_v7.0.0 map still never reaches the protected simulation. Since the Phase A fix the
    # protected route runs Bias through an explicit identity (no-op) map instead of dropping the cells,
    # and it is still never treated as calibrated.
    assert len(used) == 1
    calib_used, eligible_used = used[0]
    assert eligible_used is False
    assert calib_used is not None and calib_used.get("identity") is True
    assert calib_used["engine"] != "sim_v7.0.0"
    assert calib_used["markets"]["pass_yds"]["ginv"] == [i / 100 for i in range(101)]


def artifact():
    return {"as_of": "2026-12-10T12:00:00Z",
            "markets": {"pass_yds": {"ginv": [i / 100 for i in range(101)]}}}


def eligible_base(key="pass_yds"):
    return {"eligible": True, "market_eligibility": {key: {"eligible": True}}, "reasons": []}


@pytest.mark.parametrize(("change", "reason"), [
    ("future", "CALIBRATION_NOT_AVAILABLE_AS_OF_FORECAST"),
    ("missing_time", "CALIBRATION_FORECAST_TIME_UNPROVEN"),
    ("other_market", "PASSING_YARDS_ANCHOR_HOLDOUT_NOT_ELIGIBLE"),
    ("bad_curve", "PASSING_YARDS_ANCHOR_MAP_INVALID"),
])
def test_eligibility_requires_pre_forecast_anchor_evidence(change, reason):
    a, b = artifact(), eligible_base()
    if change == "future":
        a["as_of"] = "2026-12-10T12:31:00Z"
    if change == "missing_time":
        a.pop("as_of")
    if change == "other_market":
        b = eligible_base("rec_yds")
    if change == "bad_curve":
        a["markets"]["pass_yds"]["ginv"][51] = .1
    result = gate.operational_bias_eligibility(a, b, forecast_at="2026-12-10T12:30:00Z")
    assert result["eligible"] is False
    assert reason in result["reasons"]


def test_valid_current_anchor_is_admitted_by_additional_gate():
    assert gate.operational_bias_eligibility(artifact(), eligible_base(),
                  forecast_at="2026-12-10T12:30:00Z")["eligible"] is True
