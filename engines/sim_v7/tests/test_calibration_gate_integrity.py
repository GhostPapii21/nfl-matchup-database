"""Version-gated calibration and count-conserving Bias simulations."""
from types import SimpleNamespace
import numpy as np
from engines.sim_v7 import calibration_gate as G
from engines.sim_v7 import engine as E


def test_legacy_artifact_never_eligible():
    x={"engine":"sim_v7.0.0",
       "holdout_scorecard":{"phase":"test"},
       "as_of":"2026-11-28T15:00:00+00:00",
       "markets":{"pass_yds":{"ginv":np.linspace(0,1,101).tolist()}}}
    g=G.calibration_eligibility(x,E.ENGINE_VERSION,
                                kickoff_utc="2026-11-29T18:00:00+00:00")
    assert not g["eligible"]
    assert "ENGINE_VERSION_MISMATCH" in g["reasons"]
    assert "PROXY_OR_UNVERIFIED_MARKET_LINES" in g["reasons"]
    assert "NO_EXACT_ENGINE_CHRONOLOGICAL_HOLDOUT" in g["reasons"]


def test_joint_resampling_preserves_exact_row_accounting():
    n=3000
    rng=np.random.default_rng(99)
    tg=rng.integers(0,16,n)
    rec=rng.binomial(tg,.63)
    att=rng.integers(8,55,n)
    cmp=rng.binomial(att,.64)
    yy=rec*12
    x={"wr|tgt":tg,"wr|rec":rec,"wr|recyds":yy,
       "qb|att":att,"qb|cmp":cmp,"qb|passyds":yy,
       "CIN|pts":rng.integers(0,43,n),"NO|pts":rng.integers(0,43,n)}
    # Nonidentity anchored PIT curve changes a marginal without independent
    # remapping of targets, catches and QB yards.
    g=(np.linspace(0,1,101)**1.5).tolist()
    calib={"engine":"sim_v7.0.0","markets":{"pass_yds":{"ginv":g}}}
    ctxs={"CIN":SimpleNamespace(players=__import__("pandas").DataFrame([
        {"gsis":"qb","role":"QB"},{"gsis":"wr","role":"WR"}]))}
    y,audit=E.joint_bias_reweight(x,ctxs,calib,np.random.default_rng(17))
    assert audit["mode"]=="LEGACY_EXPERIMENTAL_JOINT_SENSITIVITY"
    assert audit["validated"] is False
    assert len(audit["anchors"])==1
    assert np.all(y["wr|rec"]<=y["wr|tgt"])
    assert np.all(y["qb|cmp"]<=y["qb|att"])
    assert np.array_equal(y["qb|passyds"],y["wr|recyds"])
    assert G.draw_integrity(y,ctxs)["status"]=="PASS"
    assert not np.array_equal(y["qb|passyds"],x["qb|passyds"])


def test_corrupt_draws_fail_closed():
    x={"p|tgt":np.array([2,1]),"p|rec":np.array([1,3]),
       "q|att":np.array([20,10]),"q|cmp":np.array([12,11])}
    ctxs={"A":SimpleNamespace(players=__import__("pandas").DataFrame([
        {"gsis":"p","role":"WR"},{"gsis":"q","role":"QB"}]))}
    v=G.draw_integrity(x,ctxs)
    assert v["status"]=="REFUSED"
    assert sum(x["violations"] for x in v["failures"])==2


def test_exact_matching_artifact_needs_verified_real_lines():
    a={"engine":E.ENGINE_VERSION,
       "feature_signature":list(G.FEATURES),
       "market_line_basis":"VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS",
       "holdout_scorecard":{"phase":"test","exact_engine_full_pipeline":True,
           "markets":{"rec_yds":{"mc_raw":{"n":150,"crps":15.0,"brier_proxy_line":.22},
                                 "bias_calibrated":{"n":150,"crps":14.5,"brier_proxy_line":.21}}}},
       "as_of":"2026-11-28T15:00:00Z"}
    assert G.calibration_eligibility(a,E.ENGINE_VERSION,
                 kickoff_utc="2026-11-29T18:00:00Z")["eligible"]
    a["market_line_basis"]="HISTORICAL_PROXY"
    assert not G.calibration_eligibility(a,E.ENGINE_VERSION)["eligible"]
