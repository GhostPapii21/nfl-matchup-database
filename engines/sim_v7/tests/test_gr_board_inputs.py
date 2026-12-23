"""R11: Game Randomness answers to coverage, board opportunity and market totals."""
import copy

import numpy as np
import pytest

from engines.input_manifest import WEEK12_REPLAY
from engines.sim_v7 import cli
from engines.sim_v7 import engine as E
from engines.sim_v7 import gr_board_inputs as GBI

GAME = "2026_12_NO_CIN"
TEAM = "CIN"
N = 6000


@pytest.fixture(scope="module")
def cfg():
    return cli.game_config(GAME, replay=WEEK12_REPLAY)[0]


def strip(cfg, *, market=False, coverage=False, opportunity=False):
    c = copy.deepcopy(cfg)
    if market:
        c["implied"] = None
    for p in c["defensive_profiles"].values():
        if coverage:
            p["coverage_allocation"] = {"status": "MISSING"}
        if opportunity:
            p["opportunity"] = {"status": "MISSING", "receivers": {}, "rushers": {}}
    return c


def draws(cfg, seed=7):
    """Unconditional GR draws at one seed, so a difference comes from the input and not from noise."""
    run = E.run_cells(cfg, methods=("gr",), scenarios=("competitive",), n=1, batch=10, seed=seed,
                      include_residual=False, log=lambda *_: None)
    ctxs, plans = run["ctxs"], run["plans"]
    defenses = {t: p.get("defensive") or {} for t, p in plans.items()}
    X = E.gr_batch(ctxs, N, np.random.default_rng(seed), defenses=defenses,
                   drive_tilts=run["gr_drive_tilts"])
    return X, ctxs, run


def share(X, ctx, pid, stat="tgt", total="att"):
    qb = ctx.players.gsis.iloc[0]
    return float(X[f"{pid}|{stat}"].sum() / X[f"{qb}|{total}"].sum())


def test_market_total_moves_gr_points_and_yards_together(cfg):
    lo, hi = strip(cfg, coverage=True, opportunity=True), strip(cfg, coverage=True, opportunity=True)
    lo["implied"] = {t: 17.0 for t in cfg["implied"]}
    hi["implied"] = {t: 30.0 for t in cfg["implied"]}
    a, ctxs, _ = draws(lo)
    b, _, _ = draws(hi)
    qb = ctxs[TEAM].players.gsis.iloc[0]
    assert b[f"{TEAM}|pts"].mean() - a[f"{TEAM}|pts"].mean() > 6
    assert b[f"{qb}|passyds"].mean() > a[f"{qb}|passyds"].mean() + 5
    assert b[f"{qb}|passtd"].mean() > a[f"{qb}|passtd"].mean()


def test_gr_points_land_near_the_market(cfg):
    X, _, _ = draws(cfg)
    for t, implied in cfg["implied"].items():
        assert abs(X[f"{t}|pts"].mean() - implied) < 2.5


def _receiver(ctx, cfg):
    ids = [g for g in ctx.players.gsis[1:] if g in cfg["defensive_profiles"][TEAM]["opportunity"]["receivers"]]
    return max(ids, key=lambda g: ctx.pgame[ctx.pgame.gsis == g].tgt.sum())


@pytest.mark.parametrize("layer", ["coverage", "opportunity"])
def test_receiver_share_follows_the_layer_in_the_right_direction(cfg, layer):
    base = strip(cfg, coverage=True, opportunity=True)
    _, ctxs, _ = draws(base)
    pid = _receiver(ctxs[TEAM], cfg)
    hist = share(*draws(base)[:1], ctxs[TEAM], pid)
    got = []
    for up in (False, True):
        c = copy.deepcopy(base)
        p = c["defensive_profiles"][TEAM]
        if layer == "coverage":
            p["coverage_allocation"] = {"status": "EXPERIMENTAL_UNVALIDATED", "receivers": {
                pid: {"target_share_multiplier": 1.3 if up else 0.7}}}
        else:
            p["opportunity"] = {"receivers": {pid: {"share": min(hist * (1.5 if up else 0.5), 0.6)}}, "rushers": {}}
        X, ctxs, _ = draws(c)
        got.append(share(X, ctxs[TEAM], pid))
    assert got[0] < hist - 0.01 < hist + 0.01 < got[1]


def test_rusher_share_follows_board_opportunity(cfg):
    base = strip(cfg, coverage=True, opportunity=True)
    X, ctxs, _ = draws(base)
    ctx = ctxs[TEAM]
    pid = max(ctx.players.gsis[1:], key=lambda g: ctx.pgame[ctx.pgame.gsis == g].car.sum())
    before = X[f"{pid}|car"].mean()
    base["defensive_profiles"][TEAM]["opportunity"] = {"receivers": {}, "rushers": {pid: {"share": 0.2}}}
    after = draws(base)[0][f"{pid}|car"].mean()
    assert after < before - 0.5


def test_real_layers_each_change_gr(cfg):
    full, ctxs, _ = draws(cfg)
    ids = [f"{g}|recyds" for c in ctxs.values() for g in c.players.gsis[1:]]
    for layer in ("market", "opportunity"):
        X = draws(strip(cfg, **{layer: True}))[0]
        assert np.mean([abs(X[k].mean() - full[k].mean()) for k in ids]) > 0.01, layer
    X = draws(strip(cfg, coverage=True))[0]   # coverage is display only: removing it changes nothing
    assert all(np.array_equal(X[k], full[k]) for k in ids)


def test_opportunity_counts_even_when_the_board_has_no_quarterback_profile(cfg):
    """Week 16 CAR at PIT: the board had no profile for the listed starter, and GR lost every Pittsburgh role."""
    c = copy.deepcopy(cfg)
    c["defensive_profiles"][TEAM]["qb_id"] = None
    _, _, run = draws(c)
    assert run["gr_board_inputs"][TEAM]["used"] == {"market": True, "coverage": True, "opportunity": True}


def test_without_any_layer_gr_is_the_original_replay(cfg):
    c = strip(cfg, market=True, coverage=True, opportunity=True)
    run_x, ctxs, run = draws(c)
    assert all(np.array_equal(t, np.ones_like(t)) for t in run["gr_drive_tilts"].values())
    defenses = {t: p.get("defensive") or {} for t, p in run["plans"].items()}
    plain = E.gr_batch(ctxs, N, np.random.default_rng(7), defenses=defenses)
    assert all(np.array_equal(run_x[k], plain[k]) for k in plain)


def test_flag_off_restores_the_previous_gr(cfg, monkeypatch):
    monkeypatch.setattr(E, "GR_BOARD_INPUTS", False)
    _, _, run = draws(cfg)
    assert run["gr_drive_tilts"] == {} and run["gr_board_inputs"] == {}


def test_draws_stay_replayed_football(cfg):
    """Reweighting picks among real drives: counts stay whole and catches never exceed targets."""
    X, ctxs, run = draws(cfg)
    for t, ctx in ctxs.items():
        opp = ctxs[[x for x in ctxs if x != t][0]]
        pressure = E.DrivePool(ctx, opp_ctx=opp, defensive=run["plans"][t]["defensive"]).def_factor_yards
        for g in ctx.players.gsis[1:]:
            for s in ("tgt", "rec", "car", "rectd", "rushtd"):   # GR's older pressure factor scales whole counts
                whole = X[f"{g}|{s}"] / pressure
                assert np.allclose(whole, np.round(whole), atol=1e-3)
            assert (X[f"{g}|rec"] <= X[f"{g}|tgt"]).all()
    from engines.sim_v7.calibration_gate import draw_integrity
    assert draw_integrity(X, ctxs)["status"] == "PASS"


def test_receipt_reports_use_and_keeps_enough_history(cfg):
    _, _, run = draws(cfg)
    for r in run["gr_board_inputs"].values():
        assert r["used"] == {"market": True, "coverage": True, "opportunity": True}
        assert r["effective_drive_fraction"] >= GBI.MIN_EFFECTIVE_FRACTION
        assert r["market"]["implied_points"] > 0
        assert r["validated"] is False


@pytest.mark.parametrize("bad", [float("nan"), -3.0, 0.0])
def test_bad_market_or_multiplier_refuses(cfg, bad):
    c = strip(cfg, coverage=True, opportunity=True)
    c["implied"] = {t: bad for t in cfg["implied"]}
    with pytest.raises(ValueError, match="implied points"):
        draws(c)


def test_monte_carlo_is_unchanged_by_the_gr_flag(cfg, monkeypatch):
    kw = dict(methods=("mc",), scenarios=("competitive",), n=500, batch=2000, seed=3, include_residual=False,
              log=lambda *_: None)
    a = E.run_cells(cfg, **kw)["results"]["mc"]["cells"]["competitive"]["X"]
    monkeypatch.setattr(E, "GR_BOARD_INPUTS", False)
    b = E.run_cells(cfg, **kw)["results"]["mc"]["cells"]["competitive"]["X"]
    assert all(np.array_equal(a[k], b[k]) for k in a)
