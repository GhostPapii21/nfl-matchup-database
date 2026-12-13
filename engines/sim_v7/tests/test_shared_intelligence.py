"""Shared positional intelligence changes the yard factor only when enabled, and it does not stack."""
import pytest

from engines.sim_v7.shared_intelligence import require_enabled_recall, yard_multiplier


def _recall():
    return {
        "enabled": True,
        "forecast_at": "2026-12-10T00:00:00Z",
        "kickoff": "2026-12-11T01:15:00Z",
        "lesson_recall": {
            "silent_bypass": False,
            "recall_id": "recall-1",
            "memory_hash": "abc",
            "recalled_at": "2026-12-10T00:00:00Z",
        },
        "players": {
            "WR1": {
                "forecast_use": "research_adjustment",
                "baseline": 70,
                "research_yards": 84,
            },
            "RB1": {"forecast_use": "recall_only"},
        },
    }


def test_disabled_intelligence_leaves_the_existing_opponent_factor_alone():
    factor, used = yard_multiplier(1.12, {"enabled": False, "players": _recall()["players"]}, "WR1", "rec_yards", set())
    assert factor == 1.12
    assert used == set()
    assert require_enabled_recall({"enabled": False}) is None


def test_an_enabled_run_without_lesson_recall_is_rejected():
    with pytest.raises(ValueError, match="mandatory pregame lesson recall"):
        require_enabled_recall({"enabled": True, "lesson_recall": None, "forecast_at": "2026-12-10T00:00:00Z", "kickoff": "2026-12-11T01:15:00Z"})


def test_an_accepted_feature_replaces_the_opponent_factor_and_cannot_be_applied_twice():
    shared = _recall()
    assert require_enabled_recall(shared)["recall_id"] == "recall-1"
    factor, used = yard_multiplier(1.12, shared, "WR1", "rec_yards", set())
    assert factor == pytest.approx(1.08)
    assert factor != pytest.approx(1.12 * 1.08)
    again, used_again = yard_multiplier(1.12, shared, "WR1", "rec_yards", used)
    assert again == 1.12
    assert used_again == {("WR1", "rec_yards")}


def test_recall_only_memory_does_not_move_the_factor():
    factor, used = yard_multiplier(1.05, _recall(), "RB1", "rush_yards", set())
    assert factor == 1.05
    assert used == set()


def test_each_player_gets_his_own_feature_on_the_same_team():
    shared = _recall()
    shared["players"]["WR2"] = {"forecast_use": "research_adjustment", "baseline": 50, "research_yards": 46}
    f1, used = yard_multiplier(1.0, shared, "WR1", "rec_yards", set())
    f2, used = yard_multiplier(1.0, shared, "WR2", "rec_yards", used)
    assert f1 == pytest.approx(1.08)
    assert f2 == pytest.approx(0.92)
    assert used == {("WR1", "rec_yards"), ("WR2", "rec_yards")}


class _Players:
    def __init__(self, rows):
        self.gsis = [r[0] for r in rows]
        self.name = [r[1] for r in rows]
        self.pos = [r[2] for r in rows]


class _Ctx:
    def __init__(self, rows):
        self.players = _Players(rows)


def _snapshot(as_of_week, chosen=True):
    return {
        "as_of_week": as_of_week,
        "chosen_features": [{"position": "WR", "window": 5, "chosen": True}] if chosen else [],
        "league": {"wr_yards": 100.0},
        "defenses": {"CLE": {"5": {"games": 5, "wr_yards": 120.0}}},
        "players": {"ATL:D.London": {"position": "WR", "past_games": [],
                                     "profile": {"rec_yards_per_game": 70.0}}},
    }


def test_build_for_game_recalls_every_skill_player_and_logs_unmatched():
    from engines.sim_v7.shared_intelligence import build_for_game
    ctxs = {"ATL": _Ctx([("g1", "Drake London", "WR"), ("g2", "Nobody Here", "TE"), ("q", "Kirk Cousins", "QB")]),
            "CLE": _Ctx([])}
    shared, summary = build_for_game(ctxs, "2026_14_ATL_CLE", lesson_recall={"recall_id": "r"},
                                     forecast_at="t", kickoff="k", snapshot=_snapshot(14, chosen=False))
    assert summary["enabled"] and summary["recalled"] == 1
    assert summary["unmatched"] == ["ATL:Nobody Here"]
    assert shared["ATL"]["players"]["g1"]["forecast_use"] == "recall_only"
    assert summary["adjusted"] == []


def test_build_for_game_refuses_a_snapshot_built_after_the_game_week():
    from engines.sim_v7.shared_intelligence import build_for_game
    ctxs = {"ATL": _Ctx([("g1", "Drake London", "WR")]), "CLE": _Ctx([])}
    shared, summary = build_for_game(ctxs, "2026_12_ATL_CLE", lesson_recall={}, forecast_at="t", kickoff="k",
                                     snapshot=_snapshot(14))
    assert shared == {} and not summary["enabled"] and "refused" in summary


def test_build_for_game_adjusts_only_with_a_gated_feature():
    from engines.sim_v7.shared_intelligence import build_for_game
    ctxs = {"ATL": _Ctx([("g1", "Drake London", "WR")]), "CLE": _Ctx([])}
    shared, summary = build_for_game(ctxs, "2026_14_ATL_CLE", lesson_recall={}, forecast_at="t", kickoff="k",
                                     snapshot=_snapshot(14))
    player = shared["ATL"]["players"]["g1"]
    assert player["forecast_use"] == "research_adjustment"
    assert summary["adjusted"] == ["ATL:Drake London"]
