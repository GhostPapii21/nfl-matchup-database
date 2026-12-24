import json

import numpy as np
import pandas as pd
import pytest

from engines.matchup12 import grid, model as M, usage
from engines.matchup12.loop import Loop


def test_zone_names_and_depths():
    assert len(grid.ZONES) == 12
    assert grid.ZONES[0] == "L0" and grid.ZONES[4] == "M1" and grid.ZONES[11] == "R3"
    assert list(grid.DEPTH_OF[[0, 3, 6, 9]]) == [0, 1, 2, 3]


def test_overlap_neutral_is_one():
    p = np.full(12, 1 / 12)
    r = grid.overlap(p, np.ones(12), np.ones(12))
    assert r["mismatch"] == pytest.approx(1.0)
    assert r["qb_fit"] == pytest.approx(1.0) and r["def_fit"] == pytest.approx(1.0)


def test_overlap_rewards_weak_zone_the_player_runs():
    p = np.zeros(12); p[9] = 1.0                    # all deep-left targets
    weak = np.ones(12); weak[9] = 1.5
    assert grid.overlap(p, np.ones(12), weak)["mismatch"] == pytest.approx(1.5)
    weak2 = np.ones(12); weak2[2] = 1.5            # weak zone he never runs
    assert grid.overlap(p, np.ones(12), weak2)["mismatch"] == pytest.approx(1.0)


def test_weather_factor_only_when_triggered():
    params = {"weather": {"wind_mph": 15, "wind_by_depth": [1.04, 0.99, 0.95, 0.74],
                          "freeze_by_depth": [1.25, 0.88, 0.88, 1.0]}}
    assert np.allclose(grid.weather_factor(10, False, params), 1.0)
    f = grid.weather_factor(18, False, params)
    assert f[9] == pytest.approx(0.74) and f[0] == pytest.approx(1.04)
    assert np.allclose(grid.weather_factor(None, False, params), 1.0)


def test_breakout_thresholds():
    pos = np.array(["WR", "WR", "TE", "RB", "RB", "RB"])
    rec = np.array([111, 60, 20, 40, 10, 0])
    rush = np.array([0, 0, 0, 95, 125, 0])
    tds = np.array([0, 0, 1, 1, 0, 0])
    ppr = np.array([15, 23, 12, 20, 13.5, 0])
    assert list(usage.is_breakout(pos, rec, rush, tds, ppr)) == [1, 1, 0, 1, 0, 0]


def _toy(n=400, seed=0):
    r = np.random.default_rng(seed)
    x = r.normal(size=n)
    y = (r.random(n) < 1 / (1 + np.exp(-(x * 2 - 2)))).astype(int)
    return pd.DataFrame({"a": x, "b": r.normal(size=n), "breakout": y, "ppr": 8 + 4 * x + r.normal(size=n)})


def test_fit_predict_learns_signal_and_quantile_covers_90pct():
    df = _toy()
    p = M.fit(df, ["a", "b"])
    assert p["logit"]["w"][0] > 0.5 > abs(p["logit"]["w"][1])
    pr = M.predict(p, df)
    assert 0.85 <= (df.ppr <= pr.q90_ppr).mean() <= 0.95


def test_drift_cap_limits_every_weight():
    a, b = _toy(seed=1), _toy(seed=2).assign(a=lambda d: d.a * 3)
    champ = M.fit(a, ["a", "b"])
    new = M.fit(b, ["a", "b"])
    capped = M.capped_update(champ, new, cap=0.05, floor=0.05)
    wc = np.asarray(champ["logit"]["w"]) * np.asarray(new["sd"]) / np.asarray(champ["sd"])
    lim = 0.05 * np.maximum(np.abs(wc), 0.05) + 1e-12
    assert np.all(np.abs(np.asarray(capped["logit"]["w"]) - wc) <= lim)


def test_precision_at_k():
    df = pd.DataFrame({"s": [0.9, 0.8, 0.1, 0.05], "breakout": [1, 0, 1, 0]})
    assert M.precision_at_k(df, "s", k=2) == 0.5


def test_rollback_to_last_valid(tmp_path):
    lp = Loop(2026, state_dir=str(tmp_path), params={"rollback_window": 2, "k_top": 10, "drift_cap": .05,
                                                     "drift_floor": .05, "ridge": 1.0})
    base = {"version": "v002", "features": ["a"], "tag": "base"}
    good = {"version": "v001", "features": ["a"], "tag": "good"}
    bad = {"version": "v003", "features": ["a"], "tag": "bad"}
    for v in (good, base, bad):
        lp.save(f"snapshots/{v['version']}.json", v)
    lp.save("baseline.json", base)
    lp.log({"event": "valid", "week": 9, "version": "v001"})
    lp.save("champion.json", bad)
    for w, (ch, bs) in enumerate([(2, 4), (3, 4)], start=10):
        lp.log({"event": "tuesday_grade", "week": w, "champion": "v003", "champion_score": {"hits": ch},
                "baseline_score": {"hits": bs}})
    lp._check_rollback(11)
    assert lp.load("champion.json")["version"] == "v001"
    ev = [e for e in lp.ledger() if e["event"] == "rollback"]
    assert ev and ev[-1]["from"] == "v003" and ev[-1]["to"] == "v001"


def test_rollback_falls_back_to_baseline_when_nothing_valid(tmp_path):
    lp = Loop(2026, state_dir=str(tmp_path), params={"rollback_window": 1, "k_top": 10})
    base = {"version": "v002", "features": ["a"]}
    lp.save("baseline.json", base)
    lp.save("champion.json", {"version": "v001", "features": ["a", "b"]})
    lp.log({"event": "tuesday_grade", "week": 9, "champion": "v001", "champion_score": {"hits": 1},
            "baseline_score": {"hits": 3}})
    lp._check_rollback(9)
    assert lp.load("champion.json")["version"] == "v002"


@pytest.mark.skipif(not pd.io.common.file_exists("data/historical/pbp_log/2026"), reason="needs repo data")
def test_features_use_only_earlier_weeks():
    """A player's week-10 usage must equal the same numbers computed from weeks 1-9 rows only."""
    pg = usage.player_games(2026)
    pid = pg[(pg.week < 10) & (pg.targets > 0)].player_id.value_counts().index[0]
    h = pg[pg.player_id == pid]
    u = usage.rolling_usage(h, 10)
    u_trunc = usage.rolling_usage(h[h.week < 10], 10)
    assert u == u_trunc
    g9 = grid.defense_grid(2026, 10)
    t = grid.targets(2026)
    assert g9.n.sum() == len(t[t.week < 10])


def test_vacated_share_goes_to_same_position():
    from engines.matchup12 import context
    sh = pd.DataFrame({"tgt_share": [0.25, 0.20, 0.10, 0.05], "car_share": [0, 0, 0, 0.6],
                       "air_share": [0.3, 0.2, 0.1, 0.0], "pos": ["WR", "WR", "TE", "RB"],
                       "regular": [True, True, True, True]}, index=["wr1", "wr2", "te1", "rb1"])
    v = context.vacated(sh, present={"wr2", "te1", "rb1"}, pos="WR", pid="wr2")
    assert v["vac_tgt"] == pytest.approx(0.25) and v["vac_tgt_same"] == pytest.approx(0.25)
    assert v["inherit_tgt"] == pytest.approx(0.25)          # only WR left inherits the whole WR share
    v_te = context.vacated(sh, present={"wr2", "te1", "rb1"}, pos="TE", pid="te1")
    assert v_te["vac_tgt_same"] == 0 and v_te["inherit_tgt"] == 0


def test_dampened_efficiency_caps_long_plays_and_td_luck():
    from engines.matchup12 import volume_efficiency as V
    plays = pd.DataFrame({"week": [1, 1, 1, 2], "pid": ["a"] * 4, "kind": ["tgt"] * 4,
                          "yds": [80.0, 5.0, 5.0, 5.0], "td": [1, 0, 0, 0], "catch": [1, 1, 1, 1],
                          "yardline_100": [80, 50, 50, 50], "wp": [0.5, 0.5, 0.99, 0.5], "band": [5, 5, 5, 5]})
    e = V.damp_eff_asof(plays, week=3).loc["a"]
    assert e.raw_eff == pytest.approx((1 + 8 + 6 + 3 * 1.5) / 4)
    damp = e.damp_w / e.w
    assert damp < e.raw_eff                          # 80-yd TD counts as 25 yds and the league TD rate (1/4 here)
    assert e.w == pytest.approx(3.3)                 # garbage-time play weighted 0.3


def test_edge_layer_props_are_pre_kickoff_and_flags_off():
    from engines.matchup12 import edge_layer as E
    assert E.FLAGS == {"projection_ready": False, "production_weight": 0.0}
    pr = E.props(2025)
    assert len(pr) and {"rec_line", "rush_line"} & set(pr.columns)
    ko = "2025-10-05T17:00:00Z"
    q = pd.DataFrame({"game_id": ["g"] * 3, "player": ["p"] * 3, "market": ["m"] * 3, "kickoff_utc": [ko] * 3,
                      "snapshot_utc": ["2025-10-05T16:48:00Z", "2025-10-05T17:00:00Z", "2025-10-05T19:00:00Z"],
                      "line": [55.5, 60.5, 70.5]})
    assert E.last_pre_kickoff(q).line.tolist() == [55.5]      # at / after kickoff never used


def test_edge_layer_drive_feats_use_only_earlier_weeks():
    from engines.matchup12 import edge_layer as E
    tab = pd.DataFrame({"week": [1, 2, 3, 1, 2, 3], "posteam": ["A"] * 3 + ["B"] * 3,
                        "conv": [5, 5, 50, 5, 5, 5], "fail": [5, 5, 0, 5, 5, 5], "plays": [60] * 6,
                        "drives": [10] * 6, "tao": [2, 2, 9, 2, 2, 2]})
    f = E.drive_feats(tab, "A", 3)
    assert f["opp_3d_conv_rel"] == pytest.approx(0) and f["opp_three_out_rel"] == pytest.approx(0)
