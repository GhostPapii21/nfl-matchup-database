from engines.breakout_radar_defense import opponent_defense_trigger

CUTOFF="2026-12-06T18:00:00Z"


def sample():
    rows=[]
    for i in range(1, 8):
        d=["A","B","C","D"][(i-4)%4]
        players=[("x","WR"),("y","TE"),("z","RB"),("z","RB")]
        if i==4:
            players=[("z","RB")]*3+[("y","TE")]
        for j,(p,pos) in enumerate(players):
            rows.append(dict(game_id=f"g{i}",play_id=str(j),game_date=f"2026-11-{i:02}",
                             offense="O",defense=d,player_id=p,position=pos,air_yards=[4,10,22,None][j],
                             qb_hit=j==0,sack=False))
    return rows


def test_history_depth_and_defense_rank():
    r=opponent_defense_trigger(sample(),defense="A",as_of_utc=CUTOFF,min_games=1,league_min_teams=4)
    assert r["roles"]["WR1"]["opponents_facing_defense"]["target_share"]==0
    assert r["roles"]["WR1"]["ascending_allowed_share_rank"]==1 and r["trigger_roles"]==["WR1"]
    assert r["depth_target_counts"]=={"short":1,"middle":1,"deep":1}
    assert r["pressure_proxy"]["rate"]==.25 and r["unknown_depth_targets"]==1
    assert r["measured_pressure"] is None and r["applied_multiplier"] is None
    # Allowing more WR1 share is not target suppression.
    higher = [dict(row, player_id="x", position="WR")
              if row["game_id"] == "g4" and row["play_id"] != "3" else row for row in sample()]
    opposite = opponent_defense_trigger(higher,defense="A",as_of_utc=CUTOFF,min_games=1,league_min_teams=4)
    assert opposite["roles"]["WR1"]["league_minus_defense_share"] < 0
    assert opposite["roles"]["WR1"]["trigger"] is False



def test_cutoff_conflicts_and_unknown_are_fail_closed():
    rows=sample()
    later=dict(rows[0],game_date="2026-12-06",qb_hit=True)
    std=opponent_defense_trigger(rows,defense="A",as_of_utc=CUTOFF)
    assert std==opponent_defense_trigger(rows+[later],defense="A",as_of_utc=CUTOFF)
    assert std["roles"]["WR1"]["top_quartile"] is None
    row=dict(rows[-1], game_id="unknown",play_id="n",defense="A",qb_hit=False,sack=None,player_id=None)
    got=opponent_defense_trigger(rows+[row],defense="A",as_of_utc=CUTOFF)
    assert got["unknown_pressure_proxy_dropbacks"]==1


def test_batch_matches_wrapper_and_absent_team_has_no_signal():
    from engines.breakout_radar_defense import defense_reports
    kwargs=dict(as_of_utc=CUTOFF,min_games=1,league_min_teams=4)
    rows=sample()
    all_reports=defense_reports(rows, **kwargs)
    assert set(all_reports)=={"A","B","C","D"}
    assert all(report==opponent_defense_trigger(rows,defense=team,**kwargs) for team,report in all_reports.items())
    assert opponent_defense_trigger(rows,defense="UNKNOWN",**kwargs)["status"]=="no_defense_data"


def test_location_depth_keeps_missing_fields_unknown():
    rows=sample()
    for row in rows:
        if row["game_id"]=="g4":
            row["pass_location"]={"0":"left","1":"middle","2":"right","3":"slot"}[row["play_id"]]
    r=opponent_defense_trigger(rows,defense="A",as_of_utc=CUTOFF)
    cells=r["location_depth_target_counts"]
    assert cells["left"]["short"]==cells["middle"]["middle"]==cells["right"]["deep"]==1
    assert cells["unknown"]["unknown"]==r["unknown_location_targets"]==1
    assert sum(sum(v.values()) for v in cells.values())==r["named_targets"]
    assert opponent_defense_trigger(sample(),defense="A",as_of_utc=CUTOFF)["unknown_location_targets"]==4
