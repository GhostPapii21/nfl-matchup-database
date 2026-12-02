"""Regression tests for the round-2 equation candidates (eq_x2, eq_w2, eq_v2), their flags and the round-2 freeze."""
from __future__ import annotations

import hashlib
import json
import os

import numpy as np
import pandas as pd
import pytest

from engines.equations import common as CM, flags_r2 as F, eq_x2 as X2, eq_w2 as W2, eq_v2 as V2

R2 = os.path.join(CM.REPO, "research", "eq_vwx_r2_2026-12-02")
R1 = os.path.join(CM.REPO, "research", "eq_vwx_2026-12-02")


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def test_round2_flags_off_by_default(monkeypatch):
    for k in ("X2", "W2", "V2"):
        monkeypatch.delenv(f"NFL_EQ_{k}", raising=False)
        assert F.DEFAULTS_R2[k] is False and F.enabled(k) is False
    monkeypatch.setenv("NFL_EQ_X2", "1")
    assert F.enabled("X2") is True and F.enabled("W2") is False


def test_no_projection_ready_true_in_round2_modules():
    for f in ("eq_x2.py", "eq_w2.py", "eq_v2.py", "flags_r2.py"):
        src = open(os.path.join(os.path.dirname(F.__file__), f)).read().replace(" ", "")
        assert "projection_ready=True" not in src and '"projection_ready":True' not in src


def test_round1_frozen_model_files_untouched():
    """The files round-1 prospective_wx.py enforces (engines/equations/* and the fit json) still match the round-1
    freeze. run_wx.py already differed from its freeze hash on PR #190 itself (scoring-helper fix, allowed by
    prospective_wx.py); round 2 does not edit it (checked by git in the README)."""
    for fz in ("CANDIDATES_FROZEN_WX.json", "CANDIDATES_FROZEN_V.json"):
        for rel, h in json.load(open(os.path.join(R1, fz)))["code_sha256"].items():
            if rel.startswith("engines/equations/") or rel.endswith(".json"):
                assert _sha(os.path.join(CM.REPO, rel)) == h, rel


def test_round2_freeze_hashes_and_outcome():
    fz = json.load(open(os.path.join(R2, "CANDIDATES_FROZEN_R2.json")))
    for rel, h in fz["code_sha256"].items():
        assert _sha(os.path.join(CM.REPO, rel)) == h, rel
    assert fz["projection_ready"] is False and fz["production_weights_changed"] is False
    passed = [s for s, e in fz["stage_outcomes"].items() if e["PASS"]]
    assert sorted(fz["candidates_frozen_primary"] + fz["candidates_frozen_secondary"]) == sorted(passed)


def test_fit_used_only_2025_wk10_18():
    fit = json.load(open(os.path.join(R2, "fit_r2.json")))
    assert fit["fit_rows"]["weeks"] == list(range(10, 19))
    assert abs(fit["sigma_pre2024"] - 13.2499) < 1e-3     # strictly pre-2024 margin SD


def test_tau2_slopes_recovered_on_synthetic_plays():
    rng = np.random.default_rng(1)
    n = 60000
    m, tau = rng.uniform(-3, 3, n), rng.uniform(0, 1, n)
    team = rng.choice(["A", "B", "C"], n)
    z = -0.2 - 0.1 * m + 0.7 * m * tau ** 2 - 0.15 * tau
    RP = pd.DataFrame({"m": m, "tau": tau, "posteam": team, "run": (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int), "wt": 1.0})
    s = X2.fit_run_slopes(RP, "tau2", ridge_a=1e6)
    assert abs(s["b1"] + 0.1) < 0.04 and abs(s["b2"] - 0.7) < 0.08 and abs(s["b3"] + 0.15) < 0.08


class _WS:
    def __init__(self, role):
        import types
        self.base = types.SimpleNamespace(share={"p": 0.5})
        self.role = {("T", "p"): role}
        self.pexp = {"p": 0.0, "q": 0.5}
        self.lg_pexp = 0.06
        self.short_pool = np.arange(-2, 13, dtype=float)
        self.expl_pool = np.array([15.0, 25.0, 60.0])

    def role_of(self, team, pid):
        return self.role.get((team, pid), "backup")


def _sc(n, m_late):
    runs = np.full((8, n), 4)
    m = np.zeros((8, n))
    m[6:] = m_late
    return {"runs": runs, "m": m, "tau": np.array([(k + 0.5) / 8 for k in range(8)])}


def test_blowout_benching_cuts_lead_carries_only_late_and_only_for_lead():
    rng = np.random.default_rng(2)
    g = {"lead": 0.0, "passing_down": 0.0, "backup": 0.0}
    lead_blow = X2.carries_role(rng, _sc(20000, 3.0), _WS("lead"), "T", "p", 10, g, 1.5).mean()
    lead_close = X2.carries_role(rng, _sc(20000, 0.0), _WS("lead"), "T", "p", 10, g, 1.5).mean()
    back_blow = X2.carries_role(rng, _sc(20000, 3.0), _WS("backup"), "T", "p", 10, g, 1.5).mean()
    assert lead_blow < lead_close - 1.0 and abs(back_blow - lead_close) < 0.2


def test_mixture_respects_pools_and_volume_coupling():
    rng = np.random.default_rng(3)
    ws = _WS("lead")
    C = np.full(5000, 1)
    y = X2.rush_yards_mix(rng, C, ws, "p")              # p_exp = 0 -> short pool only
    assert y.max() <= 12 and y.min() >= -2
    C = rng.integers(5, 30, 20000)
    y = X2.rush_yards_mix(rng, C, ws, "q", 0.0, 0.5)
    hi, lo = C > np.median(C), C < np.median(C)
    assert (y[hi] / C[hi]).mean() > (y[lo] / C[lo]).mean()   # beta_vol > 0: more explosives on high-carry trials


def test_w2_catch_and_yard_laws():
    rng = np.random.default_rng(4)
    T = np.full(50000, 8)
    R = W2.catches_nu(rng, T, 0.65, np.zeros(50000))
    assert abs(R.mean() - 8 * 0.65) < 0.05

    class S:
        cv_pos, adot_pos = {"WR": 1.0}, {"WR": 10.0}
        base = None
    import types
    ws = S()
    ws.base = types.SimpleNamespace(own={}, pool={"WR": np.random.default_rng(0).gamma(1.0, 12.0, 20000)})
    d = {"pos": "WR", "adot": 10.0}
    R = np.full(40000, 5)
    for fam in ("gamma", "lognormal"):
        y = W2.yards_nu(rng, R, ws, "x", d, np.zeros(40000), 0.0, 0.0, fam)
        m, _ = W2.per_catch_mean_var(ws, "x", d)
        assert abs(y.mean() / (5 * m) - 1) < 0.03
        assert abs(y.std() / (np.sqrt(5) * m) - 1.0) < 0.08    # CV 1.0 per catch


def test_volume2_recovers_synthetic_coefficients():
    rng = np.random.default_rng(5)
    n = 20000
    df = pd.DataFrame({"rate": rng.uniform(25, 40, n), "total": rng.uniform(36, 54, n), "spread": rng.uniform(-10, 10, n),
                       "opp_rel": rng.uniform(0.8, 1.2, n)})
    mu = df.rate * np.exp(-0.03 + 0.07 * (df.total - 44) / 10 - 0.05 * df.spread / 7 + 0.6 * np.log(df.opp_rel))
    df["t"] = rng.poisson(mu)
    v = W2.fit_volume2(df)
    assert abs(v["b_spread"] + 0.05) < 0.01 and abs(v["b_opp"] - 0.6) < 0.06


def test_v2_injury_groups_and_ridge():
    assert V2.inj_group("Hamstring") == "soft_tissue" and V2.inj_group("Knee") == "structural_joint"
    assert V2.inj_group("Concussion") == "concussion_illness" and V2.inj_group(None) == "other_or_unlisted"
    assert V2.inj_group("Not injury related - personal matter") == "other_or_unlisted"
    rng = np.random.default_rng(6)
    n = 400
    e = pd.DataFrame({"missed": rng.integers(1, 6, n), "game_back": rng.integers(1, 3, n),
                      "inj_type": rng.choice(V2.INJ_LEVELS, n), "prac": rng.choice(V2.PRAC_LEVELS, n),
                      "game_id": [f"g{i}" for i in range(n)], "base_snap": 0.7})
    e["delta"] = -0.3 * np.log1p(e.missed) + 0.4 * (e.game_back == 2) + rng.normal(0, 0.3, n)
    big = V2.fit_ridge(e, 1e9)
    assert np.allclose(big["coef"][3:], 0, atol=1e-6)
    assert abs(big["coef"][1] + 0.3) < 0.1 and abs(big["coef"][2] - 0.4) < 0.1
    S = V2.predict(big, e.head(3), "snap", 20000, rng)
    med = np.median(S, axis=1)
    exp = V2.expit(V2.logit(0.7) + V2.design(e.head(3))[0] @ np.array(big["coef"]))
    assert np.allclose(med, exp, atol=0.01)


def test_leakage_audit_result_committed_and_clean():
    a = json.load(open(os.path.join(R2, "leakage_audit.json")))
    assert a["all_identical"] is True and len(a["weeks"]) == 9
    assert all(v["cutoff_le_first_gameday"] for v in a["simv7_cutoffs"].values())


def test_weekstate2_point_in_time_live():
    """One live week of the audit: corrupting 2024 week >= 12 plays leaves the week-12 round-2 X state unchanged."""
    pbp = CM.load_pbp()
    a = X2.WeekState2(pbp, 2024, 12, {"form": "tau2", "b0": -0.25, "b1": -0.12, "b2": 0.72, "b3": -0.17})
    p = pbp.copy()
    m = (p.season == 2024) & (p.week >= 12)
    p.loc[m, "yards_gained"] = p.loc[m, "yards_gained"].fillna(0) + 50
    b = X2.WeekState2(p, 2024, 12, {"form": "tau2", "b0": -0.25, "b1": -0.12, "b2": 0.72, "b3": -0.17})
    assert a.pexp == b.pexp and a.a == b.a and a.role == b.role
    assert np.array_equal(np.sort(a.short_pool), np.sort(b.short_pool))


def test_tier_rule_proportions_and_low_n_flags():
    import sys
    sys.path.insert(0, R2)
    import run_tiers as RT
    st = pd.DataFrame({"a": np.arange(100.0), "b": np.arange(100.0), "c": np.arange(100.0)}, index=[f"p{i}" for i in range(100)])
    t = RT._tiers(st, pd.Series(True, index=st.index), ["a", "b", "c"])
    v = pd.Series(t).value_counts()
    assert v["A"] == 10 and v["B"] == 25 and v["C"] == 65
    res = json.load(open(os.path.join(R2, "results_tiers_indep.json")))
    for blk in ("RB_rush_yds", "receivers_rec_yds"):
        for s in res[blk]["subsets"].values():
            assert s["LOW_N"] == (s["n_rows"] < 60 or s["n_games"] < 30)
