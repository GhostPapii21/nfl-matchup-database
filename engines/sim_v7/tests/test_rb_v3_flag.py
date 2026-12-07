"""engine.RB_V3 (research flag, default off): off = unchanged MC; on = conserved carries, finite yards, RB-only change."""
import numpy as np
import pytest

from engines.sim_v7 import data as D
from engines.sim_v7 import engine as E

CUT = "2026-11-24"


@pytest.fixture(scope="module")
def setup():
    ctxs = {t: D.team_context(t, CUT) for t in ("NO", "CIN")}
    plans = {t: E.mc_team_plan(ctxs[t], ctxs["CIN" if t == "NO" else "NO"], None) for t in ctxs}
    return ctxs, plans


def _run(ctxs, plans, flag, seed=5, n=800):
    old = E.RB_V3
    E.RB_V3 = flag
    try:
        return E.mc_batch(ctxs, plans, n, np.random.default_rng(seed))
    finally:
        E.RB_V3 = old


def test_flag_default_off():
    assert E.RB_V3 is False


def test_off_is_deterministic(setup):
    a, b = _run(*setup, False), _run(*setup, False)
    assert all(np.array_equal(a[k], b[k]) for k in a)


def test_on_changes_only_rb_rushing_and_conserves(setup):
    ctxs, plans = setup
    off, on = _run(ctxs, plans, False), _run(ctxs, plans, True)
    assert set(off) == set(on)
    for t, ctx in ctxs.items():
        rbs = [g for g, p in zip(ctx.players.gsis, ctx.players.pos) if p in ("RB", "FB") and f"{g}|car" in on]
        assert rbs
        for g in rbs:
            assert np.isfinite(on[f"{g}|rushyds"]).all()
            assert (on[f"{g}|car"] >= 0).all()
            # zero carries -> zero yards
            assert (on[f"{g}|rushyds"][on[f"{g}|car"] == 0] == 0).all()
    # the first simulated team's targets are drawn before any RB draw and must be unchanged
    # (later teams share the RNG stream, so only the first team is comparable draw-for-draw)
    first = list(ctxs)[0]
    ids = set(ctxs[first].players.gsis)
    tk = [k for k in off if k.split("|")[0] in ids and k.endswith("|tgt")]
    assert tk and all(np.array_equal(off[k], on[k]) for k in tk)


def test_bucket_pools_present():
    lg = D.league_params(CUT)
    assert len(lg["rb_bucket_pools"]) == 9 and abs(sum(lg["rb_bucket_probs"]) - 1) < 1e-9
    assert lg["rb_bucket_pools"][8].min() >= 40 and lg["rb_bucket_pools"][0].max() < 0
