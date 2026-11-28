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


def _forecast_recent(board: dict, max_age_hours: float = 12.0) -> bool:
    captured=(board.get("weather") or {}).get("retrieved_utc")
    if not captured:
        return False
    try:
        stamp=datetime.fromisoformat(captured.replace("Z","+00:00")).astimezone(timezone.utc)
        age=(datetime.now(timezone.utc)-stamp).total_seconds()/3600
        return -0.1<=age<=max_age_hours
    except (ValueError,TypeError,AttributeError):
        return False


def build(board: dict, ctxs: dict, matchup_report: dict) -> dict:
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
    out["all_checks_available"] = bool(out["teams"]) and all(
        not t["unsatisfied"] for t in out["teams"].values())
    out["status"]="COMPLETE" if out["all_checks_available"] else "PARTIAL_SOURCE_COVERAGE"
    return out
