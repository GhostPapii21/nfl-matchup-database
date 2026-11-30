"""DOOE tests: estimator recovery on synthetic data, latent-effect structure, clock regimes, personnel inputs, and
(data-backed, skipped without the play-by-play files) leakage guards and simulation invariants.

    python3 -m pytest -q engines/dooe/tests            # fast set
    DOOE_SLOW=1 python3 -m pytest -q engines/dooe/tests  # + one fitted simulation (~90 s)
"""
import os

import numpy as np
import pandas as pd
import pytest

from engines.dooe import data as D
from engines.dooe.engine import Variant, latent_draws
from engines.dooe.glm import fit_mlogit, make_group, ridge_effects
from engines.dooe.models import vacated, feat_select

HAVE_PBP = all(os.path.exists(os.path.join(D.REPO, f)) for f in D.PBP.values())
SLOW = os.environ.get("DOOE_SLOW") == "1"


# ------------------------------------------------------------------ estimators
def test_mlogit_recovers_dense_coefficients():
    rng = np.random.default_rng(0)
    n, K = 40000, 3
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    W = np.array([[0, 0], [0.5, 1.0], [-0.3, -0.7]])
    e = X @ W.T
    p = np.exp(e) / np.exp(e).sum(1, keepdims=True)
    y = (rng.random(n)[:, None] > p.cumsum(1)).sum(1)
    m = fit_mlogit(X, y, K)
    assert np.allclose(m.W[1:], W[1:], atol=0.06)


def test_mlogit_group_effects_shrink_small_groups():
    rng = np.random.default_rng(1)
    n = 20000
    lab = np.where(rng.random(n) < 0.995, "big", "tiny")
    eta = np.where(lab == "big", 0.8, 0.8)          # no true difference between groups
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(int)
    X = np.ones((n, 1))
    g = make_group("g", lab, (1,), lam=5.0)
    m = fit_mlogit(X, y, 2, groups=[g])
    assert abs(m.effect("g", "tiny")) < 0.25      # ~100 obs: pulled towards zero, not free


def test_ridge_effects_recovers_and_shrinks():
    rng = np.random.default_rng(2)
    n = 6000
    a = rng.integers(0, 30, n)
    true = rng.normal(0, 1, 30)
    y = 3 + true[a] + rng.normal(0, 1, n)
    g = make_group("a", a.astype(str), (0,), lam=1.0)
    mu, eff = ridge_effects(y, [g], lam=5.0)
    lv, u = eff["a"]
    est = np.array([u[lv.index(str(i))] for i in range(30)])
    assert np.corrcoef(est, true)[0, 1] > 0.97
    assert np.abs(est).sum() < np.abs(true).sum() * 1.02


# ------------------------------------------------------------------ latent effects (Eq G)
LAT = {"names": ["pace", "pass", "rush_eff", "accuracy", "disruption"],
       "Sigma": (np.diag([0.04, 0.16, 0.01, 0.30, 0.6]) ** 2 + 0.0003 * (np.ones((5, 5)) - np.eye(5))).tolist()}


def test_latent_draws_accuracy_sd_is_the_spatial_sigma_and_modes():
    rng = np.random.default_rng(3)
    z = latent_draws(rng, 200000, LAT, Variant(latent="corr"), acc_sd=0.175)
    assert z.shape == (200000, 2, 5)
    assert abs(z[:, :, 3].std() - 0.175) < 0.003         # one accuracy shock, the spatial sigma (no double count)
    assert np.abs(z.mean((0, 1))).max() < 0.01
    zi = latent_draws(rng, 50000, LAT, Variant(latent="indep"), acc_sd=0.175)
    c = np.corrcoef(zi[:, 0, :].T)
    assert np.abs(c - np.eye(5)).max() < 0.03
    assert not latent_draws(rng, 10, LAT, Variant(latent="none"), acc_sd=0.175).any()


# ------------------------------------------------------------------ clock regimes (Eq A) and features
def test_regime_classification():
    qtr = np.array([1, 2, 2, 4, 4, 4])
    gsr = np.array([3000, 1900, 1900, 200, 200, 1000])
    hsr = np.array([1200, 100, 100, 200, 200, 1000])
    mar = np.array([0, 7, -3, 7, -3, 7])
    assert D.regime(qtr, gsr, hsr, mar).tolist() == [0, 3, 1, 2, 1, 0]


def test_feature_matrix_shape_and_vacancy_columns():
    X = feat_select([1, 3], [10, 2], [75, 4], [0, -7], [3000, 100], [1200, 100], [1, 4], [0.3, 0.3], [0.1, 0.1])
    assert X.shape == (2, 34) and np.isfinite(X).all()
    assert X[:, -2].tolist() == [0.3, 0.3] and X[:, -1].tolist() == [0.1, 0.1]


def test_vacated_share():
    ewm = {"a": 0.6, "b": 0.3, "c": 0.06, "d": 0.04}
    assert vacated(ewm, {"a", "b", "c", "d"}) == 0.0
    assert abs(vacated(ewm, {"b", "c", "d"}) - 0.6) < 1e-12
    assert vacated(ewm, {"a", "b", "c"}) == 0.0          # below the 5% floor: not a meaningful vacancy


# ------------------------------------------------------------------ data-backed leakage guards
@pytest.mark.skipif(not HAVE_PBP, reason="play-by-play files not present")
def test_team_games_respects_cutoff_and_counting_identities():
    tg = D.team_games("2025-11-06", "2025-09-01")
    assert (tg.game_date < "2025-11-06").all()
    # every non-spike official attempt is a dropback except rare designed trick passes (qb_dropback == 0)
    gap = (tg.pass_att - tg.spikes) - (tg.dropbacks - tg.sacks - tg.scrambles)
    assert gap.isin([0, 1]).all() and (gap == 0).mean() > 0.98
    assert (tg.plays == tg.dropbacks + tg.designed + tg.kneels + tg.spikes).all()
    assert (tg.third_conv <= tg.third_att).all()


@pytest.mark.skipif(not HAVE_PBP, reason="play-by-play files not present")
def test_coach_of_reads_only_earlier_games():
    from engines.dooe.build import coach_of
    p = D.raw()
    g = p[p.game_id == "2025_12_BUF_HOU"]
    assert len(g)
    c = coach_of("2025_12_BUF_HOU", "BUF")
    prev = p[((p.home_team == "BUF") | (p.away_team == "BUF")) & (p.game_date < g.game_date.iloc[0])]
    last = prev[prev.game_date == prev.game_date.max()].iloc[0]
    assert c == (last.home_coach if last.home_team == "BUF" else last.away_coach)


@pytest.mark.skipif(not (HAVE_PBP and SLOW), reason="slow: set DOOE_SLOW=1")
def test_fitted_simulation_invariants():
    from engines.dooe import models as M
    from engines.dooe import engine as E
    from engines.dooe.build import teams_wf
    from engines.spatial.build import Context
    cut = "2025-11-20"
    P = M.fit(cut)
    lat = M.latent_cov(cut, P)
    assert P.meta["n_scrimmage"] == len(D.scrimmage(cut, P.meta["since"]))   # nothing on/after cutoff
    # tempo is centred: the weighted mean log multiplier is ~0 (regression test for the Jensen bug)
    assert abs(np.mean(list(P.tempo.values()))) < 0.03
    ctx = Context(cut)
    from types import SimpleNamespace
    from engines.spatial import data as SD
    row = D.raw().query("game_id == '2025_12_BUF_HOU'").iloc[0]
    gm = SimpleNamespace(game_id=row.game_id, home=row.home_team, away=row.away_team, season=int(row.season))
    pre, _ = M.share_history(cut, games=[gm.game_id])
    tins = teams_wf(ctx, gm, pre, SD.snaps(), SD.targets(), SD.rushes(), SD.positions())
    r = E.simulate(P, lat, tins[gm.home], tins[gm.away], 4000, 11)
    for t in (gm.home, gm.away):
        o = r[t]
        assert (o["p_targets"].sum(1) == o["targets"]).all()
        assert (o["dropbacks"] == o["targets"] + o["untargeted"] + o["sacks"] + o["scrambles"]).all()
        assert (o["plays"] == o["dropbacks"] + o["designed"] + o["kneels"] + o["spikes"]).all()
        assert (o["third_conv"] <= o["third_att"]).all() and (o["top_sec"] <= 3600 + 600).all()
        assert 8 <= o["possessions"].mean() <= 14 and 50 <= o["plays"].mean() <= 75
