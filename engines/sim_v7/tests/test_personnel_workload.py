"""Opt-in personnel workload hook (research scenarios): off by default, conserves team opportunity, same evidence in every engine."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from engines.sim_v7 import opportunity as OP
from engines.sim_v7.cli import apply_personnel
from engines.spatial.workload import apply_workload as sp_apply

MEANS = [(0.40, 0.01), (0.30, 0.01), (0.20, 0.01)]
IDS = ["a", "b", "c"]


def test_no_workload_is_identity():
    assert OP.apply_workload(MEANS, IDS, None, "carry") == MEANS
    assert OP.apply_workload(MEANS, IDS, {}, "carry") == MEANS
    cfg = {"exclude": ["x"], "returning": ["a"]}
    assert apply_personnel(cfg, None) is cfg


def test_ratio_scales_player_and_conserves_total():
    out = OP.apply_workload(MEANS, IDS, {"a": {"carry": 0.5}}, "carry")
    assert abs(out[0][0] - 0.20) < 1e-12
    assert abs(sum(m for m, _ in out) - sum(m for m, _ in MEANS)) < 1e-12
    assert abs(out[1][0] / out[2][0] - 1.5) < 1e-9          # proportional redistribution
    assert out[0][1] <= 0.01 * 0.25 + 1e-12                   # variance shrinks with r^2


def test_absolute_share_and_kind_isolation():
    out = OP.apply_workload(MEANS, IDS, {"a": {"carry_share": 0.6}}, "carry")
    assert abs(out[0][0] - 0.6) < 1e-12 and abs(sum(m for m, _ in out) - 0.9) < 1e-12
    assert OP.apply_workload(MEANS, IDS, {"a": {"carry_share": 0.6}}, "target") == [tuple(map(float, x)) for x in MEANS]


def test_apply_personnel_excludes_and_drops_workload_for_inactive():
    cfg = apply_personnel({"exclude": [], "returning": ["w", "k"]},
                          {"label": "S", "exclude_add": ["k"], "workload": {"k": {"carry": 1.0}, "w": {"carry_share": 0.5}}})
    assert cfg["exclude"] == ["k"] and cfg["returning"] == ["w"]
    assert cfg["workload"] == {"w": {"carry_share": 0.5}}
    assert cfg["personnel_scenario"]["label"] == "S"


def _spec():
    return SimpleNamespace(rushers=["a", "b", "OTHER"], rshare=np.array([0.5, 0.3, 0.2]),
                           players=["a", "b", "c", "OTHER"], share=np.array([0.1, 0.3, 0.4, 0.2]),
                           cond=np.array([[0.1, 0.3, 0.4, 0.2], [0.2, 0.2, 0.4, 0.2]]))


def test_spatial_workload_identity_and_conservation():
    s = _spec()
    assert sp_apply(s, None) is s
    s = sp_apply(_spec(), {"a": {"carry_share": 0.7, "target": 2.0}})
    assert abs(s.rshare[0] - 0.7) < 1e-12 and abs(s.rshare.sum() - 1.0) < 1e-12 and s.rshare[-1] == 0.2   # OTHER untouched
    assert abs(s.share.sum() - 1.0) < 1e-12 and abs(s.share[0] - 0.2) < 1e-12 and s.share[-1] == 0.2
    assert np.allclose(s.cond.sum(1), 1.0) and np.allclose(s.cond[:, -1], 0.2)


def test_conditional_starter_override_only_touches_named_team():
    cfg = apply_personnel({"exclude": [], "returning": [], "starter_qbs": {"SF": "Brock Purdy", "NYG": "J.J. McCarthy"}},
                          {"label": "mac", "starter_qbs": {"SF": "Mac Jones"}})
    assert cfg["starter_qbs"] == {"SF": "Mac Jones", "NYG": "J.J. McCarthy"}
    assert cfg["personnel_scenario"]["starter_qbs"] == {"SF": "Mac Jones"}


def test_starter_override_replaces_board_stable_id():
    base = {"exclude": [], "returning": [], "starter_qbs": {"SF": "Brock Purdy"}, "starter_qb_ids": {"SF": "00-0037834", "NYG": "x"}}
    cfg = apply_personnel(base, {"starter_qbs": {"SF": "Mac Jones"}, "starter_qb_ids": {"SF": "00-0036972"}})
    assert cfg["starter_qb_ids"] == {"SF": "00-0036972", "NYG": "x"}
    cfg = apply_personnel(base, {"starter_qbs": {"SF": "Mac Jones"}})
    assert "SF" not in cfg["starter_qb_ids"] and cfg["starter_qb_ids"]["NYG"] == "x"
