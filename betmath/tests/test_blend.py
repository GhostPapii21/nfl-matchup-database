import math

import pytest

from betmath import blend_log_odds

A = pytest.approx


def test_endpoints_return_inputs():
    assert blend_log_odds(0.62, 0.55, 0.0) == A(0.55)
    assert blend_log_odds(0.62, 0.55, 1.0) == A(0.62)


def test_default_is_market_only():
    assert blend_log_odds(0.9, 0.55) == A(0.55)


def test_half_weight_is_logit_midpoint():
    lo = lambda p: math.log(p / (1 - p))
    want = 1 / (1 + math.exp(-(lo(0.6) + lo(0.5)) / 2))
    assert blend_log_odds(0.6, 0.5, 0.5) == A(want)


def test_symmetric_and_between_inputs():
    assert blend_log_odds(0.7, 0.3, 0.5) == A(0.5)
    b = blend_log_odds(0.8, 0.6, 0.3)
    assert 0.6 < b < 0.8


def test_extremes_stay_finite():
    assert 0 < blend_log_odds(0.0, 1.0, 0.5) < 1
    assert blend_log_odds(1.0, 1.0, 0.5) == A(1.0, abs=1e-5)


@pytest.mark.parametrize("args", [(1.2, 0.5, 0.5), (0.5, -0.1, 0.5), (0.5, 0.5, 1.5), (float("nan"), 0.5, 0.5)])
def test_rejects_bad_input(args):
    with pytest.raises(ValueError):
        blend_log_odds(*args)
