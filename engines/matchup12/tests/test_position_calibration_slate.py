"""Unit tests for research-only per-position PAVA slate calibration."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from engines.matchup12 import position_calibration_slate as PCS


def _history(weeks=(3, 4, 5, 6, 7, 8), n_per=40, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for w in weeks:
        for pos, base in (("WR", 0.08), ("RB", 0.12), ("TE", 0.03)):
            for i in range(n_per):
                p = float(np.clip(rng.beta(2, 12) + (0.05 if pos == "RB" else 0.0), 1e-3, 0.9))
                y = int(rng.random() < (p * 0.9 + base * 0.1))
                rows.append({
                    "week": w,
                    "game_id": f"g{w}_{i % 5}",
                    "team": "T",
                    "player_id": f"{pos}{w}_{i}",
                    "pos": pos,
                    "challenger_breakout_prob": p,
                    "breakout": y,
                    "name": f"{pos}{i}",
                })
    return pd.DataFrame(rows)


def test_governance_locked():
    for kw in ({"research_only": False}, {"production_weight": 0.1}, {"projection_ready": True}):
        with pytest.raises(ValueError):
            PCS.CalibrationGovernance(**kw)


def test_pava_is_monotone_nondecreasing():
    y = np.array([0.4, 0.1, 0.3, 0.2, 0.8], dtype=float)
    fitted = PCS._pava_monotone_increasing(y)
    assert np.all(np.diff(fitted) >= -1e-15)
    assert fitted.min() >= 0.0 and fitted.max() <= 1.0


def test_walkforward_week_lt_w_isolation():
    hist = _history()
    # Inject a decoy week-9 signal that would dominate if leaked into the fit
    leak = hist[hist.week == 8].copy()
    leak["week"] = 9
    leak["challenger_breakout_prob"] = 0.99
    leak["breakout"] = 1
    hist2 = pd.concat([hist, leak], ignore_index=True)

    cals = PCS.fit_position_calibrators(hist2, week=9)
    assert 9 not in cals.fit_weeks
    assert max(cals.fit_weeks) < 9
    # Fit counts must exclude week 9
    assert cals.fit_counts["WR"] == len(hist[hist.pos.eq("WR")])
    assert "WR_TE" in cals.models and "RB" in cals.models


def test_prospective_labels_forced_nan_and_excluded_from_fit():
    hist = _history(weeks=(10, 11, 12, 13, 14, 15, 16))
    hist.loc[hist.week.isin([15, 16]), "breakout"] = 1  # would leak without mask
    cals = PCS.fit_position_calibrators(hist, week=17)
    assert set(cals.fit_weeks).isdisjoint(PCS.PROSPECTIVE_WEEKS)
    masked = PCS.mask_prospective_labels(hist)
    assert masked.loc[masked.week.isin(PCS.PROSPECTIVE_WEEKS), "breakout"].isna().all()


def test_rank_preservation_within_pool():
    hist = _history()
    week = hist[hist.week == 8].copy()
    # Distinct probs so order is unambiguous within each raw position
    week = week.sort_values("pos").reset_index(drop=True)
    for pos, g in week.groupby("pos"):
        idx = g.index.to_numpy()
        week.loc[idx, "challenger_breakout_prob"] = np.linspace(0.05, 0.55, len(idx))

    cals = PCS.fit_position_calibrators(hist[hist.week < 8], week=8)
    cal = PCS.apply_position_calibration(week, cals)
    assert PCS.within_pool_ranks_preserved(cal)
    # Explicit: order by raw == order by (calibrated, raw) within WR_TE pool
    wrte = cal[cal.pos.isin(["WR", "TE"])]
    by_raw = list(
        wrte.sort_values("challenger_breakout_prob", ascending=False, kind="mergesort").player_id
    )
    by_cal = list(
        wrte.sort_values(
            ["challenger_breakout_prob_calibrated", "challenger_breakout_prob"],
            ascending=[False, False],
            kind="mergesort",
        ).player_id
    )
    assert by_raw == by_cal


def test_weekly_position_caps():
    rows = []
    # 20 RBs with highest scores, then WR/TE lower — without caps top-10 would be all RB
    for i in range(20):
        rows.append({
            "week": 9, "game_id": "g", "team": "T", "player_id": f"RB{i}", "pos": "RB",
            "challenger_breakout_prob": 0.9 - i * 0.01,
            "challenger_breakout_prob_calibrated": 0.9 - i * 0.01, "breakout": 0, "name": f"RB{i}",
        })
    for i in range(10):
        rows.append({
            "week": 9, "game_id": "g", "team": "T", "player_id": f"WR{i}", "pos": "WR",
            "challenger_breakout_prob": 0.5 - i * 0.01,
            "challenger_breakout_prob_calibrated": 0.5 - i * 0.01, "breakout": 0, "name": f"WR{i}",
        })
    for i in range(5):
        rows.append({
            "week": 9, "game_id": "g", "team": "T", "player_id": f"TE{i}", "pos": "TE",
            "challenger_breakout_prob": 0.4 - i * 0.01,
            "challenger_breakout_prob_calibrated": 0.4 - i * 0.01, "breakout": 0, "name": f"TE{i}",
        })
    df = pd.DataFrame(rows)

    uncapped = PCS.select_topk_with_caps(df, score_col="challenger_breakout_prob_calibrated", caps=PCS.CAPS_NONE)
    assert len(uncapped) == 10
    assert (uncapped.pos == "RB").all() or (uncapped["position"] == "RB").all()

    capped = PCS.select_topk_with_caps(df, score_col="challenger_breakout_prob_calibrated", caps=PCS.CAPS_STRUCTURAL)
    assert len(capped) == 10
    pos_col = "pos" if "pos" in capped.columns else "position"
    mix = capped[pos_col].value_counts().to_dict()
    assert mix.get("RB", 0) <= 6
    assert mix.get("WR", 0) <= 6
    assert mix.get("TE", 0) <= 3
    assert mix.get("RB", 0) == 6
    assert mix.get("WR", 0) == 4  # fill remaining after RB cap


def test_slate_builder_walk_forward_api():
    hist = _history(weeks=(3, 4, 5, 6, 7, 8, 9))
    frame = hist.rename(columns={
        "challenger_breakout_prob": "raw_breakout_prob",
        "breakout": "actual_breakout",
        "pos": "position",
    })
    builder = PCS.PositionCalibratedSlateBuilder(top_k=10, max_per_position=PCS.CAPS_STRUCTURAL)
    calibrated = builder.calibrate_walk_forward(frame)
    # week 9: weakly monotone + raw tie-break preserves within-pool order
    w9 = calibrated[calibrated.week == 9].copy()
    w9["pos"] = w9["position"]
    assert PCS.within_pool_ranks_preserved(
        w9,
        raw_col="raw_breakout_prob",
        cal_col="cal_breakout_prob",
        pos_col="pos",
    )
    # prospective mask: force labels then ensure they don't enter later fits
    frame2 = frame.copy()
    frame2.loc[frame2.week == 8, "actual_breakout"] = 1
    frame2["week"] = frame2["week"].where(frame2.week != 8, 15)
    out = builder.calibrate_walk_forward(frame2)
    assert out.loc[out.week == 15, "actual_breakout"].isna().all()

    slate = builder.select_balanced_weekly_slate(calibrated[calibrated.week == 9])
    assert len(slate) == 10
    assert slate.position.value_counts().get("RB", 0) <= 6


def test_build_research_slate_end_to_end():
    hist = _history()
    week9 = _history(weeks=(9,), n_per=30, seed=1)
    full = pd.concat([hist, week9], ignore_index=True)
    cal, cals, top = PCS.build_research_slate(
        full, week9, week=9, caps=PCS.CAPS_STRUCTURAL, k=10
    )
    assert PCS.CAL_SCORE in cal.columns
    assert len(top) == 10
    pos_col = "pos" if "pos" in top.columns else "position"
    assert top[pos_col].value_counts().get("RB", 0) <= 6
    assert cal.research_only.all() and (cal.production_weight == 0).all() and (~cal.projection_ready).all()
