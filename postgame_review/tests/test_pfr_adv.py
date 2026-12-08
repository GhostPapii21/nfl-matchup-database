import numpy as np
import pandas as pd
import pytest

from postgame_review import contact_review as C
from postgame_review import features as FE
from postgame_review import pfr_adv as P

pytest.importorskip("pyarrow")


def test_stored_seasons_complete():
    rows = {r["season"]: r for r in P.coverage_rows(range(2018, 2026))}
    for s, r in rows.items():
        for k in P.KINDS:
            assert r[k] is not None, (s, k)
            assert r[k]["games"] == (256 if s <= 2020 else 271 if s == 2022 else 272)


def test_ids_map_to_gsis():
    o = P.offense_games(2025)
    assert o.gsis_id.notna().mean() > 0.99
    d = P.defense_games(2025)
    assert {"cov_tgt", "cov_yds", "missed_tackles"} <= set(d.columns)


def test_roll_prior_never_sees_current_or_later_games():
    df = pd.DataFrame({"k": ["a"] * 4, "ord": [1, 2, 3, 4], "v": [1.0, 10.0, 100.0, 1000.0]})
    r = FE._roll_prior(df, "k", ["v"], 12)
    assert r.v.tolist() == [0.0, 1.0, 11.0, 111.0]
    df2 = df.assign(v=[1.0, 10.0, 100.0, -5.0])     # change the last game only
    assert FE._roll_prior(df2, "k", ["v"], 12).v.tolist()[:4] == [0.0, 1.0, 11.0, 111.0]


def test_pfr_groups_are_opt_in():
    assert not set(FE.PFR_GROUPS) & set(FE.GROUPS)


def test_section_renders_for_a_stored_game():
    R = C.week_rows(2026, 12)
    s = C.section("2026_12_CAR_TB", R)
    assert C.MARK in s and "Chuba Hubbard" in s and "missed tackles" in s
    assert C.section("2026_12_NOPE_NOPE", R) == ""
