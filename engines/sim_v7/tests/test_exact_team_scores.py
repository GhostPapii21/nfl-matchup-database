"""Reject fractional team draws before exact game, half, and quarter settlement."""
import numpy as np
import pytest

from engines.sim_v7 import cli

CFG = {"home": "A", "away": "B"}
LINES = {
    "spread": {"sides": ["B", "A"], "lines": [{"book": "fixture", "line": 5}]},
    "total": {"lines": [{"book": "fixture", "line": 11}]},
}


def draws(home, away=3):
    return {f"{t}|{p}": np.asarray([score if p in {"pts", "q1"} else 0.0])
            for t, score in (("A", home), ("B", away))
            for p in ("pts", "q1", "q2", "q3", "q4")}


def test_exact_margin_and_total_push():
    rows = {r["market"]: r for r in cli._game_records(draws(8), CFG, "A", "B", LINES)}
    assert rows["home_margin"]["line_probabilities"][0]["p_push"] == 1
    assert rows["total_points"]["line_probabilities"][0]["p_push"] == 1


@pytest.mark.parametrize("scale", [0.988, 0.97, np.nan, np.inf, -1])
def test_bad_score_refuses_all_team_settlement(scale):
    # Both lesson and opponent-pressure scales can move realized drive points off lattice.
    rows = cli._game_records(draws(8 * scale), CFG, "A", "B", LINES)
    assert len(rows) == 20
    assert all(row["execution_status"] == "REFUSED_INVALID_TEAM_SCORE_DRAWS"
               and row["distribution"] is None and not row["line_probabilities"] for row in rows)


def test_matching_integer_margin_is_not_enough_to_validate_inputs():
    x = draws(8.5, 3.5)
    assert cli._exact_team_score_status(x, CFG) == "REFUSED_INVALID_TEAM_SCORE_DRAWS"
    x = draws(8)
    x["A|q1"] = np.asarray([7.0])
    assert cli._exact_team_score_status(x, CFG) == "REFUSED_UNRECONCILED_TEAM_SCORE_DRAWS"


@pytest.mark.parametrize("case", ["quarter_length", "between_teams", "missing", "nonvector"])
def test_shape_errors_refuse_before_team_arithmetic(case):
    x = draws(8)
    if case == "quarter_length":
        x["A|q1"] = np.asarray([8.0, 8.0])
    elif case == "between_teams":
        x.update({k: np.repeat(v, 2) for k, v in x.items() if k.startswith("B|")})
    elif case == "missing":
        del x["B|q4"]
    else:
        x["A|q1"] = np.asarray([[8.0]])
    rows = cli._game_records(x, CFG, "A", "B", LINES)
    assert all(row["execution_status"] == "REFUSED_UNRECONCILED_TEAM_SCORE_DRAWS" for row in rows)


def test_zero_weight_scenario_never_materializes_team_series():
    result = {"scenario_frequency": {"live": 1, "excluded": 0},
              "cells": {"live": {"X": {"points": np.asarray([11])}},
                        "excluded": {"X": {"unexpected": True}}}}
    rows = cli._unconditional_from_cells(result, lambda x: {"total_points": x["points"]})
    assert len(rows) == 1
    assert rows[0]["draws"].tolist() == [11]
