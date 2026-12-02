"""Regression tests for Equations V/W/X, the weekly method archive and the frozen candidate files."""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import types

import numpy as np
import pandas as pd
import pytest

from engines import equations as EQ
from engines.equations import common as CM, eq_v as V, eq_w as W, eq_x as X, archive as A

REPO = CM.REPO
RES = os.path.join(REPO, "research", "eq_vwx_2026-12-02")


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def test_all_equations_off_by_default(monkeypatch):
    for k in ("V", "W", "X"):
        monkeypatch.delenv(f"NFL_EQ_{k}", raising=False)
        assert EQ.DEFAULTS[k] is False
        assert EQ.enabled(k) is False
    monkeypatch.setenv("NFL_EQ_W", "1")
    assert EQ.enabled("W") is True


def test_no_projection_ready_true_anywhere_in_package():
    for f in os.listdir(os.path.dirname(EQ.__file__)):
        if f.endswith(".py"):
            src = open(os.path.join(os.path.dirname(EQ.__file__), f)).read().replace(" ", "")
            assert "projection_ready=True" not in src and '"projection_ready":True' not in src


def test_quantile_helpers_match_samples():
    x = np.random.default_rng(3).gamma(3, 15, 200_000)
    q = np.quantile(x, CM.GRID)
    for t in (20.5, 45.5, 90.5):
        assert abs(CM.p_over_q(q, t) - (x > t).mean()) < 0.01
    # CRPS of a point mass at y is 0; a wider forecast scores worse
    assert CM.crps_q(np.full(101, 10.0), 10.0) == pytest.approx(0.0, abs=1e-9)
    assert CM.crps_q(np.linspace(0, 20, 101), 10.0) > 0


def test_paired_boot_mean_and_interval():
    gid = np.repeat(np.arange(50), 4)
    a, b = np.ones(200), np.zeros(200)
    r = CM.paired_boot(gid, a, b)
    assert r["mean"] == 1.0 and r["lo90"] == 1.0 and r["hi90"] == 1.0 and r["n_games"] == 50


def _ws_stub():
    ws = types.SimpleNamespace()
    rng = np.random.default_rng(0)
    pool = np.r_[rng.integers(0, 20, 900), rng.integers(20, 60, 100)].astype(float)
    ws.pool = {"WR": pool}
    ws.ord_pool = {"WR": pool[pool < 20]}
    ws.exp_pool = {"WR": pool[pool >= 20]}
    ws.own = {}
    return ws


def test_mixture_draws_explosives_only_through_the_indicator():
    ws, rng = _ws_stub(), np.random.default_rng(1)
    R = np.full(5000, 1)
    d = {"pos": "WR", "ord_ratio": 1.0}
    assert (W.yards_mixture(rng, R, ws, "x", d, 0.0) < W.EXPL).all()
    assert (W.yards_mixture(rng, R, ws, "x", d, 1.0) >= W.EXPL).all()
    assert (W.yards_mixture(rng, np.zeros(10, int), ws, "x", d, 0.5) == 0).all()


def test_mixture_does_not_double_count_explosives():
    """With the league explosive rate and no player scaling the mixture reproduces the whole-play pool mean."""
    ws, rng = _ws_stub(), np.random.default_rng(2)
    pi = (ws.pool["WR"] >= W.EXPL).mean()
    R = np.full(40_000, 1)
    m_mix = W.yards_mixture(rng, R, ws, "x", {"pos": "WR", "ord_ratio": 1.0}, pi).mean()
    m_wp = W.yards_wholeplay(rng, R, ws, "x", {"pos": "WR"}).mean()
    assert abs(m_mix - ws.pool["WR"].mean()) < 0.4 and abs(m_wp - ws.pool["WR"].mean()) < 0.4


def test_script_simulation_takes_no_realized_margin_and_ties_carries_to_lead():
    sig = inspect.signature(X.simulate_script)
    assert not any("final" in p or "result" in p or "actual" in p for p in sig.parameters)
    ws = types.SimpleNamespace(plays={"AAA": 64.0}, lg_plays=64.0,
                               run={"b0": 0.0, "a": {}, "u": {}, "b1": 0.4, "b2": 0.6, "b3": 0.0})
    ws.p_run = types.MethodType(X.WeekState.p_run, ws)
    sc = X.simulate_script(np.random.default_rng(4), 20_000, ws, "AAA", 7.0, 44.0, 13.2, 0.0)
    hi, lo = sc["runs"][sc["lead_share"] >= 0.75].mean(), sc["runs"][sc["lead_share"] <= 0.25].mean()
    assert hi > lo + 2


def test_window_is_point_in_time():
    df = pd.DataFrame({"season": [2025, 2026, 2026, 2026], "week": [17, 3, 4, 5], "v": [1, 2, 3, 4]})
    w = CM.window(df, 2026, 4)
    assert set(zip(w.season, w.week)) == {(2025, 17), (2026, 3)}
    assert w.loc[w.season == 2025, "wt"].iloc[0] == 0.5


def test_v_ratio_falls_back_to_pooled_and_availability_to_status():
    m = {"k": 50.0, "pooled": {"snap": [0.5, 1.0]}, "cells": {"snap": {}}}
    r = V.predict_ratio(m, "snap", "no-such-cell", 1000, np.random.default_rng(5))
    assert set(np.unique(r)) <= {0.5, 1.0}
    am = {"k": 50.0, "status": {"Questionable": 0.7}, "cells": {}}
    assert V.p_active(am, "Questionable", "LP", "1") == 0.7


def test_archive_week_on_synthetic_feed(tmp_path):
    feed = tmp_path / "feed"
    (feed / "sim_v7").mkdir(parents=True)
    rec = {"game_id": "2026_13_KC_LA", "method": "mc", "scenario": "unconditional", "trial_count": 1000, "seed": 1,
           "distribution": str({"p5": 1.0, "p10": 2.0, "median": 5.0, "p90": 9.0, "p95": 10.0, "mean": 5.1, "sd": 2.0}),
           "audit_threshold_probabilities": "[]", "line_probabilities": "[]", "player_id": "00-1", "team": "LA", "market": "rec_yds"}
    json.dump({"meta": {}, "records": [], "unconditional_records": [rec]}, open(feed / "sim_v7" / "2026_13_KC_LA.sim_v7.json", "w"))
    man = A.week(2026, 13, [str(feed)], str(tmp_path / "out"))
    df = pd.read_parquet(tmp_path / "out" / "method_quantiles.parquet")
    assert len(df) == 1 and df.p05.iloc[0] == 1.0 and df.p50.iloc[0] == 5.0
    assert "2026_13_KC_LA" not in man["gaps_no_engine_output"]["mc"]
    assert "2026_13_KC_LA" in man["gaps_no_engine_output"]["sp"]


def test_frozen_wx_model_code_unchanged():
    fz = json.load(open(os.path.join(RES, "CANDIDATES_FROZEN_WX.json")))
    for rel, h in fz["code_sha256"].items():
        if rel.startswith("engines/equations/") or rel.endswith("fit_choices.json"):
            assert _sha(os.path.join(REPO, rel)) == h, rel


def test_frozen_v_model_unchanged():
    fz = json.load(open(os.path.join(RES, "CANDIDATES_FROZEN_V.json")))
    for rel, h in fz["code_sha256"].items():
        if not rel.endswith("run_v.py"):
            assert _sha(os.path.join(REPO, rel)) == h, rel


def test_qdre_dooe_blend_freeze_hashes_hold():
    man = json.load(open(os.path.join(REPO, "research/prospective_blend/2026_wk13/manifest.json")))
    for rel, h in man["code_sha256"].items():
        assert _sha(os.path.join(REPO, rel)) == h, rel
    for fn, h in man["frozen_sha256"].items():
        assert _sha(os.path.join(REPO, "research/prospective_blend/2026_wk13", fn)) == h
    assert man["weights"] == {"dooe": 0.5, "qdre": 0.5}
    assert man["frozen_utc"] < "2026-12-04T01:15:00Z"   # first Week 13 kickoff (KC@LA, ESPN)
