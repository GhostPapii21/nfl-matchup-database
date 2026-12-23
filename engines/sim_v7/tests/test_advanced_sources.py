"""Advanced-scouting adapter source/cutoff/provenance safety tests."""
from pathlib import Path

import pandas as pd
from engines.sim_v7 import advanced_sources as A


def test_ngs_timing_and_target_depth_genuine_files():
    qb=A.ngs_qb("00-0036442",cutoff_week=11)
    rec=A.ngs_receiver("00-0036900",cutoff_week=11)
    assert qb["status"]=="MEASURED_HISTORICAL"
    assert 1.5 < qb["avg_time_to_throw_seconds"] < 4.5
    assert qb["latest_week"]<=11 and qb["lag_weeks"]>=0
    assert rec["status"]=="MEASURED_HISTORICAL"
    assert rec["avg_target_depth"] is not None
    assert rec["route_depth_distribution"]=="UNAVAILABLE"
    assert rec["first_read_target_share"]=="UNAVAILABLE"


def test_prior_season_personnel_explicitly_downgraded():
    p=A.personnel("CIN","NO")
    assert p["status"]=="HISTORICAL_ONLY"
    assert p["current_season_verified"] is False
    assert all("2025" in x["season"] for x in p["offense_packages"])
    assert any(x["package"]=="11" for x in p["offense_packages"])
    assert any(x["package"]=="12" for x in p["offense_packages"])


def test_license_fails_closed_and_schema_not_inferred(tmp_path,monkeypatch):
    monkeypatch.setattr(A.D,"REPO",str(tmp_path))
    assert A.pff_offensive_line("CIN",cutoff_week=11)["status"]=="MISSING_LICENSED_EXPORT"
    rel=tmp_path/A.PFF_QB
    rel.parent.mkdir(parents=True)
    pd.DataFrame([{"player_gsis_id":"00-0036442","season":2026,"week":11,
                   "avg_time_to_throw":2.5}]).to_csv(rel,index=False)
    assert A.pff_qb("00-0036442",cutoff_week=11)["status"]=="REJECTED_PROVENANCE"
    pd.DataFrame([{"player_gsis_id":"00-0036442","season":2026,"week":11,
                   "source":"PFF licensed","captured_utc":"2026-11-25T00:00:00Z",
                   "first_read_target_rate":.63}]).to_csv(rel,index=False)
    assert A.pff_qb("00-0036442",cutoff_week=11)["status"]=="MEASURED_LICENSED_EXPORT"
    assert A.pff_qb("not-real",cutoff_week=11)["status"]=="MISSING_PLAYER_TEAM"


def test_no_future_weeks_are_accepted(tmp_path,monkeypatch):
    monkeypatch.setattr(A.D,"REPO",str(tmp_path))
    rel=tmp_path/A.PFF_QB
    rel.parent.mkdir(parents=True)
    pd.DataFrame([
        {"player_gsis_id":"p1","season":2026,"week":12,
         "source":"PFF","captured_utc":"2026-11-30T10:00:00Z","first_read_target_rate":.9}
    ]).to_csv(rel,index=False)
    assert A.pff_qb("p1",cutoff_week=11)["status"]=="MISSING_PLAYER_TEAM"
