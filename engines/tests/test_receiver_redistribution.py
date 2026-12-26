import numpy as np
import pandas as pd
import pytest

from engines import receiver_redistribution as R


def test_depth_buckets():
    assert R.depth_bucket(-3) == "behind" and R.depth_bucket(0) == "short" and R.depth_bucket(9.9) == "short"
    assert R.depth_bucket(10) == "inter" and R.depth_bucket(19) == "inter" and R.depth_bucket(20) == "deep"
    assert R.depth_bucket(float("nan")) is None


def test_redistribute_conserves_total_and_never_double_counts():
    base = {"evans": 0.20, "samuel": 0.20, "allen": 0.15, "kittle": 0.20, "cmc": 0.15}
    out = R.redistribute(base, {"evans": 1.0})
    assert out["evans"] == 0
    assert sum(out.values()) == pytest.approx(sum(base.values()))
    # proportional to remaining shares
    assert out["samuel"] - 0.20 == pytest.approx(0.20 * 0.20 / 0.70, abs=1e-4)
    both = R.redistribute(base, {"evans": 1.0, "samuel": 1.0})
    assert sum(both.values()) == pytest.approx(sum(base.values()))
    assert both["allen"] == pytest.approx(0.15 + 0.40 * 0.15 / 0.50, abs=1e-4)
    # a limited player gives up part of his share and does not absorb anyone else's
    lim = R.redistribute(base, {"evans": 1.0, "samuel": 0.35})
    assert lim["samuel"] == pytest.approx(0.13, abs=1e-4)
    assert sum(lim.values()) == pytest.approx(sum(base.values()))


def _toy_targets():
    rows = []
    # week 1-2: DEF allows big deep plays; other defenses average
    for wk in (1, 2):
        for off, de in (("A", "DEF"), ("B", "X"), ("A", "X"), ("B", "DEF")):
            for i in range(10):
                deep = i < 5
                epa = (1.0 if de == "DEF" else 0.2) if deep else 0.0
                rows.append(dict(game_id=f"g{wk}{off}{de}", week=wk, season=2026, posteam=off, defteam=de,
                                 receiver_player_id="deepguy" if deep else "shortguy", receiver_player_name="x",
                                 pos="WR", air_yards=25.0 if deep else 2.0, pass_location="left", epa=epa,
                                 yds=20.0 if deep else 4.0, complete_pass=1, yards_after_catch=1.0, success=int(epa > 0),
                                 explosive=int(deep), fd=0))
    t = pd.DataFrame(rows)
    t["depth"] = t.air_yards.map(R.depth_bucket)
    t["side"] = t.pass_location
    return t


def test_defense_cells_use_prior_weeks_only_and_adjust_for_offense():
    t = _toy_targets()
    c1 = R.defense_cells(t, "DEF", before_week=1)
    assert c1.empty                                    # nothing before week 1
    c = R.defense_cells(t, "DEF", before_week=3).set_index(["depth", "side"])
    assert c.loc[("deep", "left"), "adj_epa"] > 0.3     # 0.8 over expectation, shrunk
    assert abs(c.loc[("short", "left"), "adj_epa"]) < 1e-9
    # a later week does not leak into an earlier cutoff
    t2 = pd.concat([t, t.assign(week=5, epa=-5.0)])
    c2 = R.defense_cells(t2, "DEF", before_week=3).set_index(["depth", "side"])
    assert c2.loc[("deep", "left"), "adj_epa"] == pytest.approx(c.loc[("deep", "left"), "adj_epa"])


def test_compatibility_and_archetype():
    t = _toy_targets()
    cells = R.defense_cells(t, "DEF", before_week=3)
    deep = R.receiver_mix(t, "deepguy", 3)
    short = R.receiver_mix(t, "shortguy", 3)
    assert R.compatibility(deep, cells) > R.compatibility(short, cells)
    assert R.archetype(deep, "WR") == "vertical"
    assert R.archetype({"n": 3}, "WR") == "insufficient_sample"
    assert R.archetype({"n": 40, "adot": 2.0, "deep_share": 0.0, "middle_share": 0.2, "yac_per_rec": 9.0, "screen_share": 0.4}, "WR") == "yac_screen"


def test_paired_bootstrap_ci_detects_improvement():
    rng = np.random.default_rng(0)
    a = rng.uniform(1, 2, 400)
    b = a - 0.1
    lo, hi = R.paired_bootstrap_ci(a, b, np.repeat(np.arange(100), 4), n=300)
    assert hi < 0 and lo == pytest.approx(-0.1)
