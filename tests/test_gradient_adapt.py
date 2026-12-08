import pytest

from engines.gradient_adapt import accept_engine, descend, fit, parameter_gradient, registered_pairs


def _rows(n, y, x=1.0):
    return [{"x": x, "y": y, "baseline": 0.5} for _ in range(n)]


def test_every_intelligence_engine_is_accepted():
    pairs = registered_pairs()
    engines = {engine for engine, _role in pairs}
    roles = {role for _engine, role in pairs}
    assert engines == {
        "passing_yards", "touchdowns", "receiving_yards", "receptions",
        "rushing_yards", "combined_yards", "defense",
    }
    assert {"quarterback", "rusher", "receiver", "tight_end", "defense", "weather"} <= roles
    for engine, role in pairs:
        assert accept_engine(engine, role)["accepted"] is True
        assert accept_engine(engine, role)["projection_ready"] is False
    with pytest.raises(ValueError):
        accept_engine("not_an_engine", "rusher")


def test_gradient_descends_when_holdout_agrees_and_stops_when_it_does_not():
    train = _rows(8, 1)
    hold = _rows(4, 1)
    grad = parameter_gradient(0.0, train, "log_loss")
    assert grad < 0
    fitted = fit("rushing_yards", "rusher", train, hold)
    assert fitted["updated"] is True
    assert fitted["weight"] > 0
    assert fitted["projection_ready"] is False
    assert fitted["production_weight_changed"] is False
    rejected = descend(0.0, train, _rows(4, 0), loss="log_loss", learning_rate=0.05)
    assert rejected["accepted"] is False
    assert rejected["reason"] == "holdout_loss_rose"
    assert rejected["weight"] == 0.0


def test_incomplete_record_does_not_step():
    result = descend(0.0, _rows(3, 1), _rows(4, 1), loss="log_loss", learning_rate=0.05)
    assert result["accepted"] is False
    assert "examples" in result["missing"]
    assert result["projection_ready"] is False
