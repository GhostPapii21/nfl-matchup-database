from engines.breakout_proxies import alignment_proxy, build_candidate_plan, personnel_group, target_share_suppression_proxy

NOW = "2026-12-06T18:00:00Z"
BASE = {"source_id":"fixture", "source_sha256":"f"*64,"event_utc":"2026-11-29T23:00:00Z",
        "available_utc":"2026-11-30T00:30:00Z"}


def test_personnel_and_alignment_are_deterministic_not_charted():
    pkg = "1 C, 2 G, 1 QB, 1 RB, 2 T, 2 TE, 2 WR"
    assert personnel_group(pkg) == "12"
    assert personnel_group("1 C, 1 FB, 2 G, 1 QB, 1 RB, 2 T, 1 TE, 2 WR") is None
    base = dict(BASE, game_id="g", player_id="x", position="TE", personnel=pkg, air_yards=4,
                source_kind="historical_personnel_target_join")
    rows = [dict(base, play_id=str(i)) for i in range(6)]
    x=alignment_proxy(rows+[dict(base,play_id="1",air_yards=500,available_utc=NOW)], player_id="x",as_of_utc=NOW)
    assert x==alignment_proxy(rows,player_id="x",as_of_utc=NOW)
    assert x["by_personnel"]["12"]["deterministic_alignment_proxy"]=="inline_proxy"
    assert x["observed_alignment"] is None
    assert x["by_personnel"]["13"]["historical_adot"] is None
    assert build_candidate_plan({"x":x},{},as_of_utc=NOW)["scheme_alignment"]=={"x":{"12":"inline_proxy"}}


def test_suppression_requires_forecast_role_and_real_dated_shell():
    base=dict(BASE,offense="KC",role="WR1",player_id="x", eligible_team_targets=20,
              actual_kickoff_utc="2026-11-29T18:01:00Z",role_frozen_utc="2026-11-29T15:00:00Z",
              source_kind="pregame_role_target_ledger")
    rows=[dict(base,game_id=str(i),defense="LA" if i<3 else "ATL",targets=2 if i<3 else 10) for i in range(6)]
    rows.append(dict(base,game_id="bad",defense="LA",targets=20,role_frozen_utc=base["actual_kickoff_utc"]))
    s=dict(BASE,team="LA",scope="team_aggregate",snapshot_id="w12",pre_snap_two_high_rate=.5,
           source_kind="dated_pre_snap_two_high")
    fn=lambda ss:target_share_suppression_proxy(rows,ss,defense="LA",role="WR1",as_of_utc=NOW)
    assert fn([dict(s,source_kind="sharp_mofo")])["shell_weighted_suppression_proxy"] is None
    assert fn([dict(s,event_utc=None)])["shell_weighted_suppression_proxy"] is None
    assert fn([dict(s,available_utc=NOW)])["shell_weighted_suppression_proxy"] is None
    r=fn([s])
    assert r["opponents_facing_defense"]["games"]==3
    assert r["shell_weighted_suppression_proxy"]==.2 and r["applied_multiplier"] is None
    p=build_candidate_plan({},{"x":r},as_of_utc=NOW)
    assert p["target_multipliers"]=={"x":.85}
    assert not build_candidate_plan({},{"x":fn([])},as_of_utc=NOW)["target_multipliers"]


def test_conflicting_records_cannot_supply_shell_or_alignment():
    s=dict(BASE,team="LA",scope="team_aggregate",snapshot_id="w12",pre_snap_two_high_rate=.5,
           source_kind="dated_pre_snap_two_high")
    r=target_share_suppression_proxy([], [s,dict(s,pre_snap_two_high_rate=.7)],
                                     defense="LA",role="TE1",as_of_utc=NOW)
    assert r["shell_evidence"] is None and r["conflicting_shell_snapshots"]==1


def test_requested_underneath_boundary_and_rb_outlet_not_alignment():
    base=dict(BASE,game_id="g",play_id="1",player_id="r",position="RB",personnel="11",
              source_kind="historical_personnel_target_join")
    fn=lambda a:alignment_proxy([dict(base,air_yards=a)],player_id="r",as_of_utc=NOW,min_targets=1)
    assert fn(8.49)["by_personnel"]["11"]["deterministic_alignment_proxy"]=="outlet_proxy"
    assert fn(8.5)["by_personnel"]["11"]["deterministic_alignment_proxy"] is None
    assert fn(7.0)["by_personnel"]["11"]["observed_alignment"] is None


def test_fallback_roles_use_only_earlier_three_games_and_all_targets_in_denominator():
    from engines.breakout_proxies import pbp_target_share_fallback
    def game(n, deff, players):
        return [dict(game_id=f"g{n}", play_id=str(i), game_date=f"2026-11-{n:02}",
                     offense="KC", defense=deff, player_id=p, position=pos)
                for i,(p,pos) in enumerate(players)]
    rows = sum([game(n,"LA",[("a","WR"),("b","TE"),("c",None)]) for n in range(1,4)], [])
    rows += game(4,"LA",[("z","WR")]*3+[("a","WR"),("b","TE"),("c",None)])
    rows += game(5,"ATL",[("z","WR"),("b","TE")])
    out=pbp_target_share_fallback(rows,defense="LA",as_of_utc=NOW,min_games=1)
    assert out["roles"]["WR1"]["opponents_facing_defense"]["target_share"] == 1/6
    assert out["roles"]["WR1"]["league_excluding_defense"]["target_share"] == 0
    assert out["shell_weighted_suppression_proxy"] is None
    later=[dict(row,game_date="2026-12-06") for row in game(10,"LA",[("a","WR")]*100)]
    assert out==pbp_target_share_fallback(rows+later,defense="LA",as_of_utc=NOW,min_games=1)
