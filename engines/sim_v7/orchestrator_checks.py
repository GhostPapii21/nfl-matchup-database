"""Single-call game research checklist. Evidence completeness != projection readiness.

The V7 CLI already pulls the board and team contexts in one run; this
orchestrator records exactly which modules have usable observations and
which need a dedicated external capture before analytical certification.
"""
from __future__ import annotations
from datetime import datetime, timezone

from . import opportunity_window as OW


def _ok(x):
    return x is not None and x != {} and x != []


def _check(found, source, note=""):
    return {"status":"AVAILABLE" if found else "MISSING",
            "source":source,"note":note}


def _timestamp_recent(value: str | None, max_age_hours: float) -> bool:
    if not value:
        return False
    try:
        stamp=datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(timezone.utc)
        age=(datetime.now(timezone.utc)-stamp).total_seconds()/3600
        return -0.1<=age<=max_age_hours
    except (ValueError,TypeError,AttributeError):
        return False


def _forecast_recent(board: dict, max_age_hours: float = 12.0) -> bool:
    return _timestamp_recent((board.get("weather") or {}).get("retrieved_utc"),max_age_hours)


def build(board: dict, ctxs: dict, matchup_report: dict, ftn_profile: dict | None = None) -> dict:
    game=board.get("game") or {}
    out={"schema":"sim-v73-game-trigger-checklist/1",
         "game_id":game.get("game_id"),
         "source_mode":"ONE_SHOT_LOCAL_GAME_CONTEXT",
         "real_time_refresh":"NOT_IMPLEMENTED",
         "projection_ready":False,"teams":{}}
    for team, ctx in ctxs.items():
        side=next((x for x in (board.get("sides") or {}).values()
                   if x.get("offense")==team),{})
        cp=side.get("coverage_profile") or {}
        opp=side.get("opportunity") or {}
        off=side.get("offense_produced") or {}
        de=side.get("defense_allowed") or {}
        qb=side.get("qb") or {}
        q=this=qb.get("this_season") or {}
        profiles=(matchup_report.get("sides") or {}).get(team) or {}
        last5=OW.window(ctx)
        checks={
            "official_schedule":_check(_ok(game.get("kickoff_et")),"board.game.kickoff_et"),
            "weather_forecast":_check((matchup_report.get("weather") or {}).get("status")=="MEASURED_FORECAST",
                                      "board.weather","Weather is contextual; actual V7 weather draw adjustment unverified"),
            "weather_forecast_fresh_12h":_check(_forecast_recent(board),
                                           "board.weather.retrieved_utc",
                                           "Weather is stale when not recaptured in the last 12 hours"),
            "home_road_rest":_check(_ok(game.get("home")) and _ok(game.get("away"))
                                     and game.get("home_rest_days") is not None and game.get("away_rest_days") is not None,
                                     "board.game"),
            "recent_five_team_games":_check(last5["team_games"]==5,"ctx.pgame/ctx.games",
                                            "Every team game included, even zero-target and zero-carry player games"),
            "recent_five_target_share":_check(last5["team_games"]==5 and last5["team_pass_attempts"]>0,
                                              "ctx.pgame.tgt / ctx.games.pa"),
            "recent_five_catch_rate":_check(any(p["catch_rate"] is not None for p in last5["players"].values()),
                                            "ctx.pgame.rec / tgt"),
            "receiver_routes_participation":_check(False,"UNAVAILABLE",
                                                    "Route participation not in verified PBP"),
            "offense_personnel_packages":_check(False,"UNAVAILABLE",
                                                "11/12/21 personnel grouping not in verified PBP"),
            "coverage_man_zone":_check(_ok((cp.get("coverage_this_season") or {}).get("man_rate"))
                                        and _ok((cp.get("coverage_this_season") or {}).get("zone_rate")),
                                        "board.coverage_profile.coverage_this_season"),
            "coverage_shells":_check(_ok(cp.get("shells")),"board.coverage_profile.shells",
                                      "Some shells may be from prior season"),
            "defender_cb_safety":_check(_ok((side.get("defenders") or {}).get("coverage")),
                                         "board.defenders.coverage","Aggregate allowed, not WR assignments"),
            "secondary_route_assignments":_check(False,"UNAVAILABLE",
                                                  "Cannot infer defender side or player matchups from aggregates"),
            "defense_pressure_blitz":_check(cp.get("pressure_rate") is not None
                                             and (cp.get("blitz_this_season") or {}).get("blitz_rate") is not None,
                                             "board.coverage_profile"),
            "defense_position_allowances":_check(de.get("games",0)>0,"board.defense_allowed"),
            "run_direction":_check(_ok(side.get("run_game_by_direction"))
                                   and _ok(side.get("run_defense_by_direction")),
                                   "board.run_game_by_direction/run_defense_by_direction"),
            "team_scoring_and_pace":_check(off.get("points_pg") is not None
                                           and off.get("plays_pg") is not None,
                                           "board.offense_produced"),
            "third_down_conversion":_check(off.get("third_down_rate") is not None
                                           and de.get("third_down_rate") is not None,
                                           "board.offense_produced/defense_allowed"),
            "red_zone_team":_check(off.get("red_zone_td_rate") is not None
                                   and de.get("red_zone_td_rate") is not None,
                                   "board.offense_produced/defense_allowed"),
            "red_zone_player_roles":_check(any((v.get("red_zone_targets") or 0)>0
                                             for v in ((side.get("roles") or {}).get("receivers") or []))
                                            or any((v.get("red_zone_carries") or 0)>0
                                             for v in ((side.get("roles") or {}).get("rushers") or [])),
                                            "board.roles","Counts indicate usage; individual TD probability requires separate model"),
            "qb_pressure_blitz_splits":_check(_ok(this.get("vs_blitz")) and _ok(this.get("no_blitz")),
                                              "board.qb.this_season"),
            "qb_deep_short_pass":_check(_ok(side.get("pass_zones"))
                                        and _ok((side.get("pass_zones") or {}).get("offense")),
                                        "board.pass_zones","Zone targets as aggregates, not route-specific QB grades"),
            "official_injuries":_check(_ok(side.get("offense_injuries"))
                                      or _ok(side.get("defense_injuries")),
                                      "board.*_injuries",
                                      "Verify active/inactive list again near kickoff"),
            "verified_official_inactives":_check(_ok(side.get("official_inactives")),
                                                "board.official_inactives",
                                                "May be unavailable until 90 minutes before kickoff"),
            "receiver_opportunity":_check(_ok(opp.get("receivers")),"board.opportunity.receivers"),
            "rusher_opportunity":_check(_ok(opp.get("rushers")),"board.opportunity.rushers"),
            "market_lines":_check(_ok((board.get("books") or {}).get("markets")),
                                  "board.books.markets","Line capture may be stale and needs per-book as-of validation"),
        }
        out["teams"][team]={
            "checks":checks,
            "last_five":last5,
            "team_scoring":{"points_pg":off.get("points_pg"),
                            "plays_pg":off.get("plays_pg"),
                            "third_down_rate":off.get("third_down_rate"),
                            "red_zone_td_rate":off.get("red_zone_td_rate"),
                            "red_zone_drives":off.get("red_zone_drives")},
            "defense":{"third_down_rate_allowed":de.get("third_down_rate"),
                       "red_zone_td_rate_allowed":de.get("red_zone_td_rate")},
            "game_context":{"home":game.get("home")==team,
                            "road":game.get("away")==team,
                            "rest_days":game.get("home_rest_days") if game.get("home")==team
                                        else game.get("away_rest_days")},
            "quarterback_depth_splits": {"vs_blitz":this.get("vs_blitz"),
                                          "no_blitz":this.get("no_blitz"),
                                          "third_down":this.get("third_down"),
                                          "red_zone":this.get("red_zone"),
                                          "deep_short_zone_samples":(side.get("pass_zones") or {}).get("offense")},
            "unsatisfied":[k for k,v in checks.items() if v["status"]=="MISSING"],
        }
    # The advanced scouting adapter is called by the same CLI invocation.
    # Never count 2025 participation as verified 2026 personnel.
    for team,trace in out["teams"].items():
        advanced=(matchup_report.get("sides") or {}).get(team,{}).get("advanced_sources") or {}
        qngs=(advanced.get("qb") or {}).get("ngs") or {}
        qpdf=(advanced.get("qb") or {}).get("pff") or {}
        person=advanced.get("personnel") or {}
        pass_block=advanced.get("pass_protection") or {}
        receivers=advanced.get("receivers") or {}
        checks=trace["checks"]
        starter_pid=str(ctx.players.iloc[0].gsis)
        recent_qb=ctx.pgame[ctx.pgame.gsis.astype(str)==starter_pid]
        recent_qb_att=float(recent_qb["att"].sum()) if "att" in recent_qb else 0.
        checks["starting_qb_recent_same_team_sample"]=_check(
            recent_qb_att>=20,"ctx.pgame.att",
            f"Listed QB has {int(recent_qb_att)} recent team pass attempts; league fallback when sparse")
        # Play-by-play QB hits and sacks are observable, but complete
        # pressure, blitz, coverage and read-sequence targets are NOT.
        # Fail closed rather than treating qb_hit==0 as a clean pocket.
        checks["qb_pressure_target_share_charted"]=_check(
            False,"PLAY_LEVEL_PRESSURE_WITH_RECEIVER_TARGETS",
            "nflverse qb_hit is only a limited contact indicator; no complete was_pressure field")
        team_ftn=(ftn_profile or {}).get("qbs",{}).get(team) or {}
        measured_ftn=(team_ftn.get("status")=="MEASURED" and
                      (ftn_profile or {}).get("play_level_blitz") is True)
        checks["qb_blitz_target_share_charted"]=_check(
            measured_ftn,"FTN_N_BLITZERS_JOINED_BY_GAME_AND_PLAY",
            "FTN blitz is measured; not equivalent to an actual pressured quarterback")
        checks["qb_checkdown_read_charted"]=_check(
            measured_ftn and (ftn_profile or {}).get("read_thrown_checkdowns") is True,
            "FTN_READ_THROWN_CHK",
            "True charted checkdowns only; do not classify all short passes as checkdowns")
        checks["qb_zone_man_target_share_charted"]=_check(
            False,"PLAY_LEVEL_COVERAGE_AND_RECEIVER_ASSIGNMENT",
            "Defensive aggregate man/zone shares cannot assign a specific QB throw or target to coverage")
        checks["qb_first_read_vs_checkdown_charted"]=_check(
            False,"TARGET_READ_PROGRESSIONS",
            "Air yards <= 5 is a short target, not verified first read or checkdown")
        checks["qb_ngs_time_to_throw"]=_check(
            qngs.get("status")=="MEASURED_HISTORICAL" and
            qngs.get("avg_time_to_throw_seconds") is not None,
            "data/ngs/nflverse_ngs_raw/ngs_passing.csv.gz",
            "NGS weekly aggregates may lag the 2026 source cutoff")
        checks["qb_ngs_air_yards"]=_check(
            qngs.get("status")=="MEASURED_HISTORICAL" and
            qngs.get("avg_intended_air_yards") is not None,
            "data/ngs/nflverse_ngs_raw/ngs_passing.csv.gz")
        checks["receiver_ngs_target_depth"]=_check(
            any(x.get("ngs",{}).get("avg_target_depth") is not None for x in receivers.values()),
            "data/ngs/nflverse_ngs_raw/ngs_receiving.csv.gz",
            "Target aDOT is NOT the distribution of all route depths.")
        book=board.get("books") or {}
        checks["sportsbook_odds_api_authenticated"]=_check(
            str(book.get("odds_api_status") or "").upper().startswith("OK"),
            "board.books.odds_api_status",
            "A stored direct sportsbook snapshot does not fix an Odds API HTTP 401")
        checks["sportsbook_lines_fresh_6h"]=_check(
            bool(book.get("markets")) and
            _timestamp_recent(book.get("retrieved_utc"),6),
            "board.books.retrieved_utc",
            "Stored book lines must be refreshed near kickoff for an actionable wager")
        checks["historical_pregame_line_snapshots"]=_check(
            False,"NOT_VALIDATED",
            "Original calibration used proxy lines; historical verified sportsbook prices are not available in the calibrated holdout")
        current_sharp=advanced.get("sharp_public_2026_offense") or {}
        checks["sharp_public_2026_pressure_allowed"]=_check(
            current_sharp.get("status")=="MEASURED_PUBLIC_2026"
            and (current_sharp.get("line") or {}).get("pressure_rate_allowed") is not None,
            "data/coverage/sharp_public_team_scouting_2026.json",
            "Team pressure allowed aggregate; not PFF blocker or protection assignment")
        checks["sharp_public_2026_personnel"]=_check(
            person.get("current_season_verified") is True
            and (person.get("current_2026_offense") or {}).get("packages") is not None,
            "data/coverage/sharp_public_team_scouting_2026.json",
            "2026 season totals, not specific upcoming game formation usage")
        checks["offense_personnel_packages"]=_check(
            person.get("current_season_verified") is True,
            "data/coverage/sharp_public_team_scouting_2026.json",
            "Current team-level 2026 formation shares are available; player-level alignments remain unavailable")
        checks["qb_ngs_through_week11"]=_check(
            qngs.get("status")=="MEASURED_HISTORICAL"
            and qngs.get("latest_week",0)>=11,
            "data/ngs/nflverse_ngs_raw/ngs_passing.csv.gz",
            "NGS source may trail the target Week 12 by multiple weeks")
        # Book lines and public splits cannot be inferred from team trends.
        checks["verified_closing_line"]=_check(
            False,"SAME_BOOK_TIMED_CLOSING_CAPTURE",
            "Only available after a separate pre-kickoff near-close observation; never relabel a board quote")
        checks["verified_ticket_handle_split"]=_check(
            False,"LICENSED_OR_ATTRIBUTED_PUBLIC_BETTING_SPLITS",
            "No authenticated tickets/handle provider connected; do not call market movement 'sharp money'")
        checks["historical_2025_personnel_packages"]=_check(
            bool(person.get("offense_packages")),
            "data/historical/derived_tables/nfl-personnel-2025-2026.csv",
            "2025 only, NOT verified 2026 groupings")
        checks["qb_first_read_pff"]=_check(
            qpdf.get("status")=="MEASURED_LICENSED_EXPORT" and
            "first_read_target_rate" in qpdf.get("columns",[]),
            "data/licensed/pff_qb_passing_2026.csv")
        checks["offensive_line_pass_blocking_pff"]=_check(
            pass_block.get("status")=="MEASURED_LICENSED_EXPORT" and
            "pass_blocking_efficiency" in pass_block.get("columns",[]),
            "data/licensed/pff_pass_blocking_2026.csv")
        checks["receiver_route_depth_pff"]=_check(
            any(x.get("pff",{}).get("status")=="MEASURED_LICENSED_EXPORT"
                and "route_depth" in x.get("pff",{}).get("columns",[]) for x in receivers.values()),
            "data/licensed/pff_receiving_routes_2026.csv")
        checks["receiver_routes_run_pff"]=_check(
            any(x.get("pff",{}).get("status")=="MEASURED_LICENSED_EXPORT"
                and "routes_run" in x.get("pff",{}).get("columns",[]) for x in receivers.values()),
            "data/licensed/pff_receiving_routes_2026.csv")
        trace["unsatisfied"]=[k for k,v in checks.items() if v["status"]=="MISSING"]
        out["all_checks_available"] = bool(out["teams"]) and all(
        not t["unsatisfied"] for t in out["teams"].values())
    out["status"]="COMPLETE" if out["all_checks_available"] else "PARTIAL_SOURCE_COVERAGE"
    return out
