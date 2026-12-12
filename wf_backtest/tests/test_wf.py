import math

import numpy as np
import pandas as pd

from wf_backtest import harness, leakage
from wf_backtest import metrics as M
from wf_backtest.walkforward import walk_forward


def ts(s):
    return pd.Timestamp(s, tz="UTC")


def test_log_loss_and_brier_known_values():
    assert math.isclose(M.log_loss([0.5, 0.5], [1, 0]), math.log(2))
    assert math.isclose(M.brier([0.8, 0.2], [1, 0]), 0.04)


def test_calibration_buckets():
    t = M.calibration_table([0.05, 0.05, 0.95, 0.95], [0, 0, 1, 1])
    assert list(t.n) == [2, 2] and list(t.actual) == [0.0, 1.0]


def test_profit_per_unit():
    assert M.profit_per_unit("win", 150) == 1.5
    assert M.profit_per_unit("push", -110) == 0.0
    assert M.profit_per_unit("lose", -110) == -1.0
    assert M.profit_per_unit(None, -110) is None


def test_roi_ci_cluster_wider_than_independent():
    # 50 games, each with 4 identical (perfectly correlated) bets
    rng = np.random.default_rng(1)
    g = rng.choice([1.0, -1.0], 50)
    x, cl = np.repeat(g, 4), np.repeat(np.arange(50), 4)
    ind, clu = M.roi_ci(x), M.roi_ci(x, cl)
    assert clu["clusters"] == 50 and ind["roi"] == clu["roi"]
    assert (clu["hi"] - clu["lo"]) > 1.5 * (ind["hi"] - ind["lo"])


def test_max_drawdown():
    d = M.max_drawdown([100, 120, 90, 130, 117])
    assert math.isclose(d["max_drawdown"], 0.25) and d["peak_index"] == 1 and d["trough_index"] == 2


def test_kelly_path_same_slot_uses_slot_start_bankroll_and_cap():
    b = pd.DataFrame({"kickoff_utc": [ts("2026-01-01 18:00")] * 2 + [ts("2026-01-01 21:00")],
                      "p_model": [0.9, 0.9, 0.9], "american": [100, 100, 100], "result": ["lose", "lose", "win"]})
    p = M.kelly_path(b, start=100, fraction=0.25, cap=0.02)
    # full Kelly 0.8 -> quarter 0.2 -> capped at 2%; both slot-1 bets stake 2.0 off 100
    assert math.isclose(p.bankroll.iloc[0], 96.0)
    assert math.isclose(p.bankroll.iloc[1], 96.0 + 96.0 * 0.02)


def test_kelly_path_no_stake_without_edge():
    b = pd.DataFrame({"kickoff_utc": [ts("2026-01-01 18:00")], "p_model": [0.4], "american": [100], "result": ["lose"]})
    assert M.kelly_path(b).bankroll.iloc[0] == 100.0


def test_leakage_drops_and_reports():
    d = pd.DataFrame({"kickoff_utc": [ts("2026-01-01 18:00")] * 3,
                      "bet_utc": [ts("2026-01-01 17:00"), ts("2026-01-01 18:00"), ts("2026-01-01 17:00")],
                      "close_utc": [ts("2026-01-01 17:55"), None, ts("2026-01-01 16:00")]})
    clean, rep = leakage.check(d)
    assert rep["bet_after_kickoff"] == 1 and rep["close_not_after_bet"] == 1 and rep["rows_dropped"] == 2
    assert rep["trained_on_future"].startswith("not checked") and len(clean) == 1


def test_walk_forward_trains_only_on_past():
    ko = [ts("2026-01-01") + pd.Timedelta(days=7 * w) for w in range(4) for _ in range(5)]
    d = pd.DataFrame({"kickoff_utc": ko, "fold": [w for w in range(4) for _ in range(5)], "y": [1, 0, 1, 0, 1] * 4})
    seen = []

    def fit(tr):
        seen.append(tr.kickoff_utc.max())
        return tr.y.mean()

    out = walk_forward(d, fit, lambda m, t: np.full(len(t), m), min_train=5)
    assert sorted(out.fold.unique()) == [1, 2, 3]
    assert (out.train_max_kickoff_utc < out.kickoff_utc).all()
    _, rep = leakage.check(out)
    assert rep["trained_on_future"] == 0


def test_evaluate_end_to_end(tmp_path):
    n = 60
    rows = pd.DataFrame({"game_id": np.repeat(np.arange(30), 2), "y": [1, 0] * 30, "p_model": [0.6, 0.4] * 30,
                         "p_market": [0.5] * n})
    bets = pd.DataFrame({"game_id": range(10), "kickoff_utc": [ts("2026-01-01") + pd.Timedelta(hours=i) for i in range(10)],
                         "bet_utc": [ts("2026-01-01") + pd.Timedelta(hours=i - 1) for i in range(10)],
                         "american": [100] * 10, "p_model": [0.6] * 10, "result": ["win", "lose"] * 5,
                         "clv_prob_points": [0.01] * 10, "clv_pct": [0.02] * 10, "beat_close": [True] * 10})
    rep = harness.evaluate("Unit Test", rows, bets, tmp_path)
    assert rep["probability"]["beats_market_log_loss"]
    assert rep["bets"]["graded"] == 10 and rep["bets"]["roi"] == 0.0 and "far too small" in rep["bets"]["sample_note"]
    for ext in ("json", "md", "html"):
        assert (tmp_path / f"unit_test.{ext}").exists()
    assert "<svg" in (tmp_path / "unit_test.html").read_text()


def test_kelly_path_slot_cap_scales_exposure():
    b = pd.DataFrame({"kickoff_utc": [ts("2026-01-01 18:00")] * 10, "p_model": [0.9] * 10, "american": [100] * 10,
                      "result": ["lose"] * 10})
    assert math.isclose(M.kelly_path(b, slot_cap=None).bankroll.iloc[0], 80.0)
    p = M.kelly_path(b, slot_cap=0.10)
    assert math.isclose(p.bankroll.iloc[0], 90.0) and math.isclose(p.exposure.iloc[0], 0.10)
