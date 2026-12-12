from combined_card.build import p_over


def test_p_over_uses_exact_exceedance_for_counts():
    e = {"median": 2.0, "q": {"p25": 1.0, "median": 2.0, "p75": 4.0}, "ex": {"4": 0.31}}
    assert p_over(e, 3.5) == 0.31


def test_p_over_interpolates_quantiles_and_handles_ties():
    e = {"median": 40.0, "q": {"p05": 0.0, "p10": 0.0, "p25": 20.0, "p50": 40.0, "p75": 60.0, "p95": 100.0}}
    assert abs(p_over(e, 40.0) - 0.5) < 1e-9
    assert abs(p_over(e, 50.0) - 0.375) < 1e-9
    assert p_over(e, 500.0) == (1 - 0.95) / 2
    assert p_over({}, 3.5) is None
