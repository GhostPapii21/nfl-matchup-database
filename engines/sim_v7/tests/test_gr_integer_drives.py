import numpy as np

from engines.sim_v7.engine import _drive_weights, publish_drive_stat


def test_a_points_factor_changes_the_draw_and_not_the_points():
    points = np.array([0, 0, 3, 7, 7, 8], dtype=float)
    weights = np.ones(len(points))
    low = _drive_weights(weights, points, 0.85)
    high = _drive_weights(weights, points, 1.12)
    same = _drive_weights(weights, points, 1.0)
    assert np.allclose(same, weights)
    assert low[0] / low[-1] > high[0] / high[-1]
    rng = np.random.default_rng(7)
    for factor in (0.85, 1.0, 1.12):
        w = _drive_weights(weights, points, factor)
        picked = rng.choice(points, size=4000, p=w / w.sum())
        assert set(np.unique(picked)).issubset(set(points))
        assert np.all(picked == np.round(picked))


def test_a_bad_factor_is_refused():
    points = np.array([0.0, 7.0])
    try:
        _drive_weights(np.ones(2), points, 0.0)
    except ValueError:
        return
    raise AssertionError("a zero factor was accepted")


def test_a_yard_game_is_never_published_below_zero():
    yards = publish_drive_stat("rushyds", np.array([-4.0, 12.0, -0.2]))
    assert yards.tolist() == [0.0, 12.0, 0.0]
    scores = publish_drive_stat("pts", np.array([0.0, 7.0, 3.0]))
    assert scores.tolist() == [0.0, 7.0, 3.0]
