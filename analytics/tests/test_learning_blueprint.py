import time

import pandas as pd
import pytest

from analytics import pit_data as D
from analytics.learning_blueprint import ZONES, Blueprint, intersection, shrink

AS_OF = "2026-11-13T01:14:00Z"   # one minute before week 10's first kickoff


@pytest.fixture(scope="module")
def bp():
    return Blueprint.build(AS_OF, with_weather=False)


def test_point_in_time(bp):
    assert pd.Timestamp(bp.max_data_ts) < pd.Timestamp(AS_OF)
    assert max(bp.sources["weeks"]) == 9
    # every week-10 game kicks off after as_of, so none of its plays can be inside
    g = D.games()
    wk10 = g[(g.season == 2026) & (g.week == 10)]
    assert (wk10.kickoff_ts > pd.Timestamp(AS_OF)).all()
    for gid in wk10.game_id:
        bp.check_before(D.kickoff_of(gid))


def test_check_before_rejects_leak(bp):
    with pytest.raises(ValueError):
        bp.check_before(pd.Timestamp(bp.max_data_ts) - pd.Timedelta(minutes=1))


def test_asof_filter_strict():
    p = D.plays_2026()
    cut = p.avail_ts.sort_values().iloc[1000]
    kept = D.asof_filter(p, cut)
    assert (kept.avail_ts < cut).all() and not (kept.avail_ts == cut).any()


def test_layers_and_recall_speed(bp):
    d = bp.recall("defense", "BAL")
    assert {"rate_4man", "rate_5plus", "vs_4man", "vs_5plus", "situational_5plus"} <= set(d)
    assert d["rate_sim_pressure"] is None      # unobservable, never guessed
    qb = bp.team_qb("CIN")
    q = bp.recall("qb", qb)
    assert {"archetype", "vs_4man", "vs_5plus", "checkdown_tree", "drive_index"} <= set(q)
    assert set(bp.recall("spatial")["defenses"]["BAL"]) <= set(ZONES)
    rid = q["checkdown_tree"]["receivers"][0]["gsis"]
    t0 = time.perf_counter()
    for _ in range(2000):
        bp.recall("defense", "BAL")
        bp.recall("qb", qb)
        bp.recall("team", "CIN")
    per = (time.perf_counter() - t0) / 6000
    assert per < 1e-4, f"recall too slow: {per * 1e6:.1f} us"
    x = intersection(bp.layers["spatial"], qb, rid, "BAL")
    assert x["score"] is None or 0.3 < x["score"] < 3


def test_shrink():
    assert shrink(0, 0, 0.3, 50) == pytest.approx(0.3)
    assert 0.3 < shrink(10, 20, 0.3, 50) < 0.5


def test_parse_weather():
    assert D.parse_weather("Cloudy Temp: 46° F, Humidity: 75%, Wind: NW 15 mph") == (15.0, 46.0, False)
    assert D.parse_weather("Rain Temp: 40° F, Wind: 9 mph")[2] is True


def test_spatial_intersection_never_labels_targets_as_routes():
    from analytics.learning_blueprint import intersection

    spatial = {
        "qbs": {"qb": {"zones": {z: {"share_shrunk": 1 / len(ZONES)} for z in ZONES}}},
        "receivers": {"wr": {"zones": {z: 1 / len(ZONES) for z in ZONES}}},
        "defenses": {"DEF": {z: {"vuln_index": 1.2} for z in ZONES}},
    }
    result = intersection(spatial, "qb", "wr", "DEF")
    assert result["score"] == 1.2
    assert result["zones"]
    assert all("route_share" not in row for row in result["zones"])
    assert all(row["share_basis"] == "observed_targets_not_routes" for row in result["zones"])
    assert all("receiver_target_zone_share" in row for row in result["zones"])
