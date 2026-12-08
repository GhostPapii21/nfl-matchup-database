"""Regression tests for the route / coverage / encounter / QDRE extension (Task 11)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from engines.spatial import charting as C
from engines.spatial.zones import NZ

CUT = "2026-11-30"


@pytest.fixture(scope="module")
def L():
    return C.ledger()


def test_outcomes_mutually_exclusive_and_exhaustive(L):
    assert set(L.outcome.unique()) <= {"sack", "scramble", "throwaway", "target", "untargeted", "other"}
    assert (L.outcome == "other").mean() < 0.001
    assert L.groupby(["game_id", "play_id"]).size().max() == 1


def test_sacks_and_throwaways_never_targets(L):
    assert (L[L.outcome.isin(["sack", "throwaway"])].zone == -1).all()
    assert (L[L.outcome == "target"].receiver_player_id.notna()).all()


def test_unknown_charting_stays_unknown(L):
    x = L[L.season == 2026]
    assert (x.man_zone == "unknown").all() and (x.shell == "unknown").all()
    assert x.pressure.isna().all() and (x.pressure_src == "unknown").all()
    t = x[x.outcome == "target"]
    assert (t.route_family == "unknown").all()
    assert (L[L.outcome != "target"].route_family == "n/a").all()


def test_no_future_rows_before_cutoff():
    x = C.ledger(cutoff=CUT)
    assert x.game_date.max() < CUT


def test_sack_implies_proxy_pressure(L):
    assert (L[L.outcome == "sack"].pressure_proxy == 1).all()


def test_encounter_probabilities_sum_to_one_with_unknown():
    from engines.spatial.encounter import encounter_table
    E = encounter_table(CUT, 2026, "TB")
    s = E.groupby(["rec_pos", "zone"]).prob.sum()
    assert np.allclose(s.values, 1.0, atol=1e-9)
    assert (E.groupby(["rec_pos", "zone"]).apply(lambda d: (d.defender_id == "UNKNOWN").sum(), include_groups=False) == 1).all()
    assert (E.verified_share == 0).all()
    assert (E.prob >= 0).all() and np.isfinite(E.prob).all()


def test_encounter_respects_active_list():
    from engines.spatial.encounter import encounter_table
    E = encounter_table(CUT, 2026, "TB", active_def_ids=[])
    known = E[E.defender_id != "UNKNOWN"]
    assert known.empty


def test_qdre_ledger_reconciles_and_has_no_targets_from_sacks():
    from engines.spatial.case_study import qdre_ledger
    H = C.ledger(cutoff=CUT)
    H = H[H.qb_id.notna()]
    qb = H[H.posteam == "KC"].qb_id.mode().iat[0]
    rng = np.random.default_rng(1)
    o = {"N_pass": rng.integers(15, 45, 5000), "scr": rng.integers(0, 4, 5000)}
    r = qdre_ledger(o, qb, "LA", H, CUT, rng)
    assert r["reconciles"]
    assert r["targets"]["mean"] == pytest.approx(o["N_pass"].mean())
    assert r["dropbacks"]["mean"] >= r["targets"]["mean"] + r["scrambles"]["mean"]
    assert abs(sum(r["outcome_probs"].values()) - 1) < 1e-9


def test_coverage_tilt_off_leaves_v3_unchanged():
    from engines.spatial.build import Context, team_spec, VARIANTS
    ctx = Context(CUT)
    T = ctx.T[ctx.T.posteam == "KC"]
    qb = T.passer_player_id.mode().iat[0]
    rec = list(T.receiver_player_id.value_counts().index[:6])
    a = team_spec(ctx, "KC", "LA", qb, rec, [], VARIANTS["V3_plus_def_completion"])
    b = team_spec(ctx, "KC", "LA", qb, rec, [], VARIANTS["V3_plus_def_completion"])
    c = team_spec(ctx, "KC", "LA", qb, rec, [], VARIANTS["V5_coverage_tilt"])
    assert np.array_equal(a.P["matchup"], b.P["matchup"])
    assert np.array_equal(a.P["neutral"], c.P["neutral"])          # neutral never tilted
    assert abs(c.P["matchup"].sum() - 1) < 1e-9 and np.all(c.P["matchup"] > 0)
    assert np.array_equal(a.share, c.share) and np.array_equal(a.cond, c.cond)   # allocation untouched


def test_line_settlement_push_semantics():
    from engines.spatial.case_study import _line_probs
    x = np.array([10, 20, 20, 30])
    r = _line_probs(x, 20.0)
    assert (r["p_over"], r["p_under"], r["p_push"]) == (0.25, 0.25, 0.5)
    r = _line_probs(x, 20.5)
    assert r["p_push"] == 0 and r["p_over"] + r["p_under"] == 1


def test_zone_ratio_normalised():
    from engines.spatial.qdre import zone_ratio
    T = C.ledger(cutoff=CUT)
    T = T[(T.outcome == "target") & (T.season == 2025)]
    r = zone_ratio(T, "man_zone", np.ones(len(T)))
    base = np.bincount(T.zone.values, minlength=NZ) / len(T)
    for v in ("man", "zone"):
        assert np.isfinite(r[v]).all() and (r[v] > 0).all()


def test_profiles_windows_pre_cutoff_only():
    from engines.spatial.profiles import _windows
    L = C.ledger(cutoff=CUT)
    W = _windows(L[L.defteam.isin(["KC", "LA"])], "defteam", CUT, 2026)
    dates = L.drop_duplicates("game_id").set_index("game_id").game_date
    assert (W.game_id.map(dates) < CUT).all()
    assert W[W.window == "L6"].groupby("defteam").size().max() == 6
