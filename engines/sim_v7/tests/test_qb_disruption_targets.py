"""Pressure/blitz MUST NOT be inferred from qb_hit-only PBP."""
import pandas as pd
from engines.sim_v7.qb_disruption_targets import summarize,from_repo

def test_contact_targets_excludes_sacks_and_preserves_real_targets():
    rows=[
      dict(season=2026,week=10,passer_player_name="S.Darnold",posteam="SEA",
           qb_dropback=1,two_point_attempt=0,qb_hit=1,sack=1,
           pass_attempt=1,receiver_player_id=None,receiver_player_name=None,
           complete_pass=0,passing_yards=0,epa=-2,air_yards=None),
      dict(season=2026,week=10,passer_player_name="S.Darnold",posteam="SEA",
           qb_dropback=1,two_point_attempt=0,qb_hit=1,sack=0,
           pass_attempt=1,receiver_player_id="WR",receiver_player_name="J.Smith-Njigba",
           complete_pass=1,passing_yards=8,epa=.5,air_yards=4),
      dict(season=2026,week=10,passer_player_name="S.Darnold",posteam="SEA",
           qb_dropback=1,two_point_attempt=0,qb_hit=0,sack=0,
           pass_attempt=1,receiver_player_id="TE",receiver_player_name="A.Barner",
           complete_pass=1,passing_yards=14,epa=.3,air_yards=9)]
    d=summarize(pd.DataFrame(rows),"S.Darnold","SEA",2026,12)
    hit=d["states"]["recorded_qb_hit"]
    assert hit["dropbacks"]==2 and hit["sacks"]==1
    assert hit["passes_with_identified_receiver"]==1
    assert hit["destinations"][0]["player"]=="J.Smith-Njigba"
    assert hit["destinations"][0]["short_target_count"]==1
    assert d["quality_gate"]=="INSUFFICIENT_QB_SAMPLE"
    assert d["true_pressure_charting_available"] is False


def test_sea_sf_qb_splits_have_actual_source_only():
    x=from_repo("2026_12_SEA_SF")
    sea=x["quarterbacks"]["SEA"];sf=x["quarterbacks"]["SF"]
    assert sea["starter"]=="Sam Darnold" and sf["starter"]=="Mac Jones"
    assert any(z["season"]==2026 for z in sea["sample_by_season"])
    assert any(z["season"]==2025 for z in sf["sample_by_season"])
    for q in (sea,sf):
      assert "NO_TRUE_BLITZ_PRESSURE" in q["status"]
      for z in q["sample_by_season"]:
        assert z["states"]["recorded_qb_hit"]["passes_with_identified_receiver"]<=z["states"]["recorded_qb_hit"]["dropbacks"]
    assert x["not_valid_for_calibrated_pressure_target_model"]
