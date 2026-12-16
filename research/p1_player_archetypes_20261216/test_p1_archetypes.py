"""Tests for P1 archetype intelligence (BNRN-28). Research only."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import archetypes as A  # noqa: E402

OUT = os.path.join(HERE, "out")


@pytest.fixture(scope="module")
def S():
    return A.load_sources()


@pytest.fixture(scope="module")
def PG(S):
    return A.player_games(S)


def _truncate(S, week):
    T = dict(S)
    T["pbp"] = S["pbp"][S["pbp"].week < week]
    T["snaps"] = S["snaps"][S["snaps"].week < week]
    T["pfr_rec"] = S["pfr_rec"][S["pfr_rec"].week < week]
    T["pfr_rush"] = S["pfr_rush"][S["pfr_rush"].week < week]
    T["ngs"] = S["ngs"][S["ngs"].week < week]
    return T


@pytest.mark.parametrize("week", [8, 12])
def test_no_future_leakage(S, PG, week):
    """A profile built from the full season equals one built from sources truncated to weeks < week."""
    full = A.profile_asof(PG, week, S["roster"], S["ngs"], S["injuries"], S["hist_routes"])
    T = _truncate(S, week)
    trunc = A.profile_asof(A.player_games(T), week, T["roster"], T["ngs"], T["injuries"], T["hist_routes"])
    assert len(full) == len(trunc) > 0
    a = full.set_index("player_id").sort_index()
    b = trunc.set_index("player_id").sort_index()
    num = [c for c in a.columns if c.startswith("A_") and not c.endswith("_status")] + ["tgt_share", "carry_share", "adot"]
    pd.testing.assert_frame_equal(a[num], b[num], check_exact=False, atol=1e-9)
    st = [c for c in a.columns if c.endswith("_status")]
    assert (a[st].fillna("").values == b[st].fillna("").values).all()


def test_scores_bounded_and_statuses(S, PG):
    p = A.profile_asof(PG, 15, S["roster"])
    sc = [c for c in p.columns if c.startswith("A_") and not c.endswith("_status")]
    v = p[sc].stack().dropna()
    assert ((v >= 0) & (v <= 1)).all()
    ok = {"member", "partial", "non_member", "insufficient_evidence", "not_applicable", "not_classifiable"}
    for c in p.columns:
        if c.endswith("_status"):
            assert set(p[c].unique()) <= ok
    for arch in A.NOT_CLASSIFIABLE:
        assert p[f"A_{arch}"].isna().all()
    # thin evidence never yields a member label
    for arch, (_p, _f, ev, mn) in A.ARCHETYPES.items():
        col = f"A_{arch}_status"
        thin = p[(p[col] != "not_applicable") & (p[ev if ev in p else "games"] < mn)]
        assert (thin[col] == "insufficient_evidence").all()


def test_all_32_teams_and_thin_players_kept(S, PG):
    p = A.profile_asof(PG, 15, S["roster"])
    assert p.team.nunique() == 32
    for pos in ("WR", "TE", "RB"):
        assert p[p.pos == pos].team.nunique() == 32
    thin = p[p.thin_reason != ""]
    assert len(thin) > 0 and thin.player.notna().all()


def test_flags_zero_weight(S, PG):
    p = A.profile_asof(PG, 15, S["roster"])
    assert (p.projection_ready == False).all() and (p.production_weight == 0.0).all()  # noqa: E712
    if os.path.exists(os.path.join(OUT, "profiles_by_week.csv.gz")):
        h = pd.read_csv(os.path.join(OUT, "profiles_by_week.csv.gz"), usecols=["projection_ready", "production_weight"])
        assert (~h.projection_ready.astype(bool)).all() and (h.production_weight == 0).all()


def test_migration_conserves_team_targets(S, PG):
    ev = A.migration_events(PG, S["snaps"], 14)
    assert len(ev) > 0
    for _, g in ev.groupby(["game_id", "absent_primary"]):
        assert abs(g.event_share.sum() - 1.0) < 1e-6          # absent primary has zero share in the event game
        assert g.base_share.sum() < 1.0                         # his baseline share was removed from the pool
        assert not (g.player_id == g.absent_primary.iat[0]).any()


def test_def_injury2_tags_need_membership_and_opportunity(S, PG):
    prof = A.profile_asof(PG, 11, S["roster"])
    miss, ben = A.def_injury_2(S, prof, 11)
    assert len(miss) > 0
    assert set(miss.responsibility) <= set(A.RESP_BENEFICIARIES) | {"unclassified"}
    t = ben[ben.tagged_beneficiary]
    assert (t.archetype_score >= 0.65).all()
    assert ((t.pos.isin(["WR", "TE"]) & (t.tgt_share >= 0.15)) | (t.pos == "RB")).all()
    assert (ben[~ben.tagged_beneficiary].not_tagged_reasons != "").all()
    assert (miss.production_weight == 0).all()


def test_qb_allocation_shares(S):
    alloc, _rk = A.qb_allocation(S, 14)
    a = alloc[alloc.situation == "all"].groupby(["team", "qb_id"]).share_with_qb.sum()
    assert ((a > 0.98) & (a < 1.02)).all()
