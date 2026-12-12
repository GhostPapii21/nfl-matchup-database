import json
import os

import pandas as pd
import pytest

from sim.grade_theses import domain_grades, grade_week
from sim.sunday_slate_engine import generate_sunday_breakdown, render_markdown, store_theses

GAMES = ["2026_13_CIN_CLE", "2026_13_GB_NO"]


@pytest.fixture(scope="module")
def rep():
    g = __import__("analytics.pit_data", fromlist=["games"]).games()
    wk = g[(g.season == 2026) & (g.week == 13) & g.game_id.isin(GAMES)]
    assert len(wk) == 2, "fixture games missing"
    date = wk.gameday.iloc[0]
    as_of = wk.kickoff_ts.min() - pd.Timedelta(hours=2)
    return generate_sunday_breakdown(13, date, n_sims=40, as_of=as_of, store=False,
                                     game_ids=list(wk[wk.gameday == date].game_id))


def test_report_complete(rep):
    md = render_markdown(rep)
    for h in ("Game script and drive sustainability", "Trench, blitz and QB pressure battle",
              "Spatial and route matchup edges", "Player projections and takeaways"):
        assert md.count(h) == len(rep["games"])
    for g in rep["games"]:
        assert pd.Timestamp(rep["max_data_ts"]) < pd.Timestamp(g["kickoff_ts"])
        assert pd.Timestamp(rep["as_of"]) < pd.Timestamp(g["kickoff_ts"])
        assert g["players"], "no player projections"
        for p in g["players"]:
            for k in ("rec_yds", "rush_yds"):
                assert p[k]["p25"] <= p[k]["p50"] <= p[k]["p75"]
        for t in (g["home"], g["away"]):
            assert set(g["teams"][t]["mechanisms"]) >= {"blitz_rate_faced", "pressure_rate",
                                                         "short_share_under_stress", "third_down_conv"}


def test_as_of_after_kickoff_rejected():
    with pytest.raises(ValueError):
        generate_sunday_breakdown(13, "2026-12-06", n_sims=5, as_of="2026-12-07T23:00:00Z", store=False)


def test_retro_run_never_stored_as_pregame(rep, tmp_path):
    late = dict(rep, created_at="2026-12-20T00:00:00+00:00")
    assert store_theses(late, root=str(tmp_path)) == []


def test_thesis_store_and_grade_roundtrip(rep, tmp_path):
    early = dict(rep, created_at=rep["as_of"])
    paths = store_theses(early, root=str(tmp_path / "theses"))
    assert len(paths) == len(rep["games"])
    th = json.load(open(paths[0]))
    assert pd.Timestamp(th["created_at"]) < pd.Timestamp(th["kickoff_ts"])
    led = str(tmp_path / "grades.jsonl")
    rows = grade_week(13, root=str(tmp_path / "theses"), ledger=led, now="2026-12-12T00:00:00Z")
    kinds = {r["kind"] for r in rows}
    assert "mech:blitz_rate_faced" in kinds and "mech:points" in kinds
    assert any(k.startswith("player:") for k in kinds)
    assert grade_week(13, root=str(tmp_path / "theses"), ledger=led, now="2026-12-12T00:00:00Z") == []
    d = domain_grades(led, str(tmp_path / "domain.json"))
    assert "trench_blitz" in d["domains"]
