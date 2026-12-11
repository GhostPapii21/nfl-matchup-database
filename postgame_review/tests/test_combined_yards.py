"""Combined-yard forecasts must be formed from matched player-level trials."""
import numpy as np
import pandas as pd
import pytest

from postgame_review import combined_yards as CY
from postgame_review import grade as GR


def archive(rush, rec, *, game="2026_14_MIN_NE", player="00-0030001"):
    rows = []
    for i, (r, c) in enumerate(zip(rush, rec)):
        rows.append({
            "game_id": game, "player_id": player, "trial_id": i,
            "execution_id": "exec-1", "method": "mc", "scenario": "unconditional",
            "rushing_yards": r, "receiving_yards": c,
            "expected_trials": len(rush),
            "forecast_at": "2026-12-10T18:00:00Z", "kickoff": "2026-12-11T01:15:00Z",
            "source_cutoff": "2026-12-10T17:59:00Z", "seed": 42,
            "input_hash": "a" * 64, "code_sha": "b" * 40,
        })
    return pd.DataFrame(rows)


def test_paired_draws_preserve_cross_market_correlation():
    # Perfect negative dependence makes the sum fixed. Independent marginal
    # resampling would incorrectly produce a wide 0/20-yard distribution.
    got = CY.paired_combined_draws([0, 10], [10, 0])
    assert got.tolist() == [10.0, 10.0]
    assert np.var(got) == 0


@pytest.mark.parametrize("rush,rec,expected", [
    ([4, 0], [0, 0], [4, 0]),              # rushing-only
    ([0, 0], [8, 0], [8, 0]),              # receiving-only
    ([5, 2], [3, 7], [8, 9]),              # dual-threat
    ([0, 0], [0, 0], [0, 0]),              # zero yards
    ([-4, 2], [0, -3], [-4, -1]),          # retain negative component yards
])
def test_component_classes_and_exact_conservation(rush, rec, expected):
    assert CY.paired_combined_draws(rush, rec).tolist() == expected


def test_paired_archive_rejects_missing_component_or_row():
    x = archive([1, 2], [3, 4])
    with pytest.raises(ValueError, match="missing required fields"):
        CY.validate_archive(x.drop(columns="receiving_yards"))
    with pytest.raises(ValueError, match="expected trial count"):
        CY.validate_archive(x.iloc[[0]])


def test_duplicate_identity_and_trial_records_fail_closed():
    x = archive([1, 2], [3, 4])
    with pytest.raises(ValueError, match="duplicate player/game"):
        CY.validate_archive(pd.concat([x, x.iloc[[0]]], ignore_index=True))
    with pytest.raises(ValueError, match="invalid GSIS"):
        CY.validate_archive(x.assign(player_id="A. Receiver"))
    with pytest.raises(ValueError, match="invalid NFL game"):
        CY.validate_archive(x.assign(game_id="unknown"))


def test_late_or_future_cutoff_and_invalid_provenance_fail():
    x = archive([1], [2])
    with pytest.raises(ValueError, match="late lock"):
        CY.validate_archive(x.assign(forecast_at="2026-12-11T01:15:00Z"))
    with pytest.raises(ValueError, match="future source cutoff"):
        CY.validate_archive(x.assign(source_cutoff="2026-12-10T18:01:00Z"))
    with pytest.raises(ValueError, match="SHA-256"):
        CY.validate_archive(x.assign(input_hash="bad"))


def test_archive_outputs_empirical_paired_distribution_and_actual_join():
    f = CY.forecast_rows(archive([0, 10, 0, 10], [10, 0, 10, 0]))
    assert len(f) == 1
    assert f.iloc[0].trial_count == 4
    assert np.array_equal(f.iloc[0].draws, [10, 10, 10, 10])
    actuals = pd.DataFrame([{"game_id": "2026_14_MIN_NE", "player_id": "00-0030001", "combined_yds": 10}])
    joined = CY.join_actuals(f, actuals)
    assert joined.combined_yds.tolist() == [10]
    with pytest.raises(ValueError, match="duplicate actual"):
        CY.join_actuals(f, pd.concat([actuals, actuals], ignore_index=True))
    with pytest.raises(ValueError, match="actual missing"):
        CY.join_actuals(f, actuals.iloc[0:0])


def test_component_diagnosis_reconciles_combined_error():
    d = CY.diagnose_components(projected_rush=10, actual_rush=7,
                               projected_receiving=20, actual_receiving=24)
    assert d["rush_yards_error"] == -3
    assert d["receiving_yards_error"] == 4
    assert d["combined_yards_error"] == 1


def test_grade_builder_does_not_create_combined_forecast_from_marginals(monkeypatch):
    e = pd.DataFrame([
        {"season": 2026, "week": 14, "game_id": "2026_14_MIN_NE", "team": "MIN", "player_id": "00-0030001",
         "market": "rush_yds", "mc_q": np.array([1., 10.]), "actual": 1.},
        {"season": 2026, "week": 14, "game_id": "2026_14_MIN_NE", "team": "MIN", "player_id": "00-0030001",
         "market": "rec_yds", "mc_q": np.array([0., 20.]), "actual": 0.},
    ])
    empty_box = pd.DataFrame(columns=["game_id", "player_id", "opp", "rec_yds", "rush_yds", "any_td"])
    monkeypatch.setattr(GR, "engine_rows", lambda: e)
    monkeypatch.setattr(GR, "team_markets", lambda _engine_rows: pd.DataFrame())
    monkeypatch.setattr(GR, "_box", lambda _season: empty_box)
    monkeypatch.setattr(GR, "_lines", lambda: pd.DataFrame(columns=["game_id", "player_id", "market", "line", "over_price", "under_price", "nv_over", "line_src"]))
    monkeypatch.setattr(GR.D, "paired_player_draws", lambda: pd.DataFrame())
    no_pair = GR.build()
    assert "combined_yds" not in set(no_pair.market)

    paired = archive([1, 10], [20, 0])
    with_pair = GR.build(paired_draws=paired)
    assert "combined_yds" not in set(with_pair.market)
    box = pd.DataFrame([{"game_id": "2026_14_MIN_NE", "player_id": "00-0030001",
                         "opp": "NE", "rec_yds": 1, "rush_yds": 9, "any_td": 0}])
    monkeypatch.setattr(GR, "_box", lambda _season: box)
    monkeypatch.setattr(GR, "_lines", lambda: pd.DataFrame([{
        "game_id": "2026_14_MIN_NE", "player_id": "00-0030001", "market": "combined_yds",
        "line": 10., "over_price": -110., "under_price": -110., "nv_over": .5, "line_src": "fixture",
    }]))
    with_pair = GR.build(paired_draws=paired)
    combo = with_pair[with_pair.market == "combined_yds"].iloc[0]
    assert combo.paired_trial_count == 2
    assert combo.proj_mean == 15.5
    assert (combo.p_over, combo.p_under, combo.p_push) == (.5, 0., .5)
    assert pd.isna(combo.over_hit)


def test_execution_seed_consistent_across_players():
    first = archive([1, 2], [3, 4])
    second = archive([5, 6], [0, 0], player="00-0030002").assign(seed=43)
    with pytest.raises(ValueError, match="execution: seed"):
        CY.validate_archive(pd.concat([first, second]))


def test_timezone_and_finite_sum_required():
    with pytest.raises(ValueError, match="explicit timezone"):
        CY.validate_archive(archive([1], [2]).assign(forecast_at="2026-12-10T18:00:00"))
    with pytest.raises(ValueError, match="nonfinite combined"):
        CY.paired_combined_draws([1e308], [1e308])


def test_native_archive_round_trip_and_refuses_overwrite(tmp_path):
    from datetime import datetime, timedelta, timezone

    from engines.sim_v7.paired_archive import write

    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(days=1)).date().isoformat()
    args = dict(game_id="2026_14_MIN_NE", source_cutoff=cutoff,
                forecast_at=(now - timedelta(minutes=1)).isoformat(),
                kickoff=(now + timedelta(minutes=1)).isoformat(),
                code_sha="a" * 40, input_hash="b" * 64,
                cells=[("mc", "unconditional", 123,
                        {"00-0030001": ([-2, 10], [12, 0])})])
    path = tmp_path / "paired.parquet"
    receipt = write(path, **args)
    assert receipt["rows"] == 2
    assert CY.forecast_rows(pd.read_parquet(path)).iloc[0].draws.tolist() == [10, 10]
    with pytest.raises(FileExistsError):
        write(path, **args)
