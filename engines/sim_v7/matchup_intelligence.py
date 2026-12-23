"""Pregame matchup intelligence and auditable evidence tiers for SIM V7.2.

This module reads the same board as the simulator. It does not make unsupported
CB/WR assignments, infer defender alignment, or claim rain was applied to SIM
draws unless the actual sim engine consumed it.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite

from . import matchup_edges as EDGES

SCHEMA = "sim-v72-matchup-intelligence/1"
GATE = ("weather", "coverage", "defenders", "pass_zones", "run_lanes",
        "position_allowances", "quarterback", "receiver_opportunity", "rusher_opportunity")


def _n(x, precision=3):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, precision) if isfinite(v) else None


def _side(board, team):
    for item in (board.get("sides") or {}).values():
        if item.get("offense") == team:
            return item
    return {}


def _weather(board):
    wx = board.get("weather") or {}
    kick = wx.get("at_kickoff") or {}
    span = wx.get("during_game") or {}
    roof = (board.get("game") or {}).get("roof") or wx.get("roof")
    precip = _n(kick.get("precip_chance_pct"))
    wind = _n(kick.get("wind_mph"))
    gust = _n(span.get("wind_mph_max"))
    result = {
        "status": "MEASURED_FORECAST" if wx.get("status") == "OK" and kick else "MISSING",
        "source": wx.get("source"),
        "source_url": wx.get("url"),
        "retrieved_utc": wx.get("retrieved_utc"),
        "kickoff_utc": wx.get("kickoff_utc"),
        "roof": roof,
        "at_kickoff": kick,
        "during_game": span,
        "flags": list(wx.get("flags") or []),
        "board_verdict": board.get("weather_verdict"),
        "sim_weather_consumption": "CONTEXTUAL_ONLY_IN_RUN_RECEIPT; NUMERIC_ADJUSTMENT_NOT_APPLIED",
        "effects": [],
    }
    if not kick:
        result["effects"].append("No verified kickoff forecast. Weather impact unavailable.")
    elif str(roof).lower() in ("dome", "closed"):
        result["effects"].append("Enclosed stadium; outdoor precipitation/wind impact is not assumed.")
    else:
        if precip is not None and precip >= 50:
            result["effects"].append("Precipitation risk: monitor grip, receiver routes and passing depth; no automatic yards penalty.")
        if max([x for x in (wind, gust) if x is not None], default=0) >= 15:
            result["effects"].append("Wind risk: monitor downfield passing, kicking and throw location; no automatic yards penalty.")
        if not result["effects"]:
            result["effects"].append("No major precipitation or wind flag from the captured forecast.")
    return result


def _lanes(offense, defense):
    off = {x["direction"]: x for x in offense or [] if x.get("direction")}
    de = {x["direction"]: x for x in defense or [] if x.get("direction")}
    rows = []
    for direction in sorted(set(off) & set(de)):
        attack, allowed = off[direction], de[direction]
        att, den = int(attack.get("carries") or 0), int(allowed.get("carries") or 0)
        rows.append({
            "direction": direction, "offense_carries": att,
            "offense_ypc": _n(attack.get("ypc")), "defense_allowed_carries": den,
            "defense_allowed_ypc": _n(allowed.get("ypc")),
            "joint_ypc_indicator": _n((float(attack.get("ypc") or 0) + float(allowed.get("ypc") or 0))/2)
                if att >= 15 and den >= 15 else None,
            "evidence_tier": "measured_directional_aggregate" if att >= 15 and den >= 15 else "small_sample",
            "caution": "Offense direction convention vs defensive rush direction must be verified before asserting defender-side alignment.",
        })
    return sorted(rows, key=lambda v: (v["joint_ypc_indicator"] is None,
                                       -(v["joint_ypc_indicator"] or -99)))


def _pass_zones(zones):
    off = {x.get("zone"): x for x in zones.get("offense") or []}
    de = {x.get("zone"): x for x in zones.get("defense_allowed") or []}
    rows = []
    for zone in sorted(set(off) & set(de)):
        a, b = off[zone], de[zone]
        aa, bb = int(a.get("attempts") or 0), int(b.get("attempts") or 0)
        rows.append({
            "zone": zone, "offense_attempts": aa, "defense_allowed_attempts": bb,
            "offense_ypa": _n(a.get("yards_per_attempt")),
            "defense_allowed_ypa": _n(b.get("yards_per_attempt")),
            "offense_completion": _n(a.get("completion_rate")),
            "defense_allowed_completion": _n(b.get("completion_rate")),
            "joint_ypa_indicator": _n((float(a.get("yards_per_attempt") or 0) +
                                       float(b.get("yards_per_attempt") or 0))/2)
                                if aa >= 15 and bb >= 15 else None,
            "evidence_tier": "measured_zone_aggregate" if aa >= 15 and bb >= 15 else "small_sample",
            "caution": "Pass-zone aggregates do not establish a particular CB, safety, or WR matchup.",
        })
    return sorted(rows, key=lambda x: (x["joint_ypa_indicator"] is None,
                                       -(x["joint_ypa_indicator"] or -99)))


def _defenders(side):
    block = side.get("defenders") or {}
    baseline = (block.get("league") or {}).get("yards_per_target")
    out = []
    for x in block.get("coverage") or []:
        if x.get("position") not in ("CB", "S"):
            continue
        tgt = int(x.get("targets") or 0)
        ypt = _n(x.get("yards_per_target"))
        baseline_num = _n(baseline)
        out.append({
            "player": x.get("player"), "position": x.get("position"),
            "targets": tgt, "completions_allowed": x.get("completions"),
            "yards_allowed": x.get("yards"), "yards_per_target": ypt,
            "td_allowed": x.get("td_allowed"), "interceptions": x.get("interceptions"),
            "missed_tackles": x.get("missed_tackles"),
            "league_yards_per_target": baseline_num,
            "allowance_signal": (
                "potential_vulnerability" if tgt >= 20 and ypt is not None
                and baseline_num is not None and ypt >= baseline_num*1.1
                else "not_established"
            ),
            "evidence_tier": "measured_defender_aggregate" if tgt >= 20 else "small_sample",
            "assignment": "UNAVAILABLE",
            "field_side": "UNAVAILABLE",
            "coverage_shell_assignment": "UNAVAILABLE",
        })
    return sorted(out, key=lambda x: x["yards_per_target"] or 0, reverse=True)


def _position_allowance(side):
    da = side.get("defense_allowed") or {}
    keys = {
        "WR": ("wr_targets_pg", "wr_receptions_pg", "wr_rec_yards_pg", "wr_rec_td"),
        "TE": ("te_targets_pg", "te_receptions_pg", "te_rec_yards_pg", "te_rec_td"),
        "RB_receiving": ("rb_targets_pg", "rb_receptions_pg", "rb_rec_yards_pg", "rb_rec_td"),
        "RB_rushing": ("rb_carries_pg", None, "rb_rush_yards_pg", "rush_td"),
        "QB_rushing": (None, None, "qb_rush_yards_pg", None),
    }
    out = {}
    for name, ks in keys.items():
        out[name] = {"attempts_or_targets_pg": _n(da.get(ks[0])) if ks[0] else None,
                     "receptions_pg": _n(da.get(ks[1])) if ks[1] else None,
                     "yards_pg": _n(da.get(ks[2])) if ks[2] else None,
                     "td_total_team": _n(da.get(ks[3])) if ks[3] else None,
                     "games": da.get("games"),
                     "evidence_tier": "measured_team_positional_allowance" if da.get("games") else "missing"}
    return out


def _quarterback(side):
    qb = side.get("qb") or {}
    cp = side.get("coverage_profile") or {}
    now = qb.get("this_season") or {}
    recent = qb.get("recent_starts") or []
    return {"player": qb.get("player"), "player_id": qb.get("player_id"),
            "current_profile": now, "recent_starts": recent,
            "pressure_rate_defense_board": _n(cp.get("pressure_rate")),
            "blitz_rate_defense_board": _n((cp.get("blitz_this_season") or {}).get("blitz_rate")),
            "historical_vs_man": (qb.get("last_season") or {}).get("vs_man"),
            "historical_vs_zone": (qb.get("last_season") or {}).get("vs_zone"),
            "historical_vs_pressure": (qb.get("last_season") or {}).get("pressured"),
            "historical_vs_clean": (qb.get("last_season") or {}).get("clean"),
            "note": "Historical coverage and pressure splits are not verified same-week route-level matchups.",
            "evidence_tier": "measured_board_splits" if now or qb.get("last_season") else "missing"}


def _role_opportunity(side, kind):
    rows = ((side.get("opportunity") or {}).get(kind) or [])
    key = "target" if kind == "receivers" else "carry"
    out = []
    for x in rows:
        inp = x.get("inputs") or {}
        share = _n(inp.get(key+"_share_used"))
        out.append({"player": x.get("player"), "player_id": x.get("player_id"),
                    "position": x.get("pos"), "opportunity_share": share,
                    "expected_count": _n(x.get("targets_mean") if kind == "receivers" else x.get("carries_mean")),
                    "yards_mean_board": _n(x.get("yards_mean")),
                    "evidence_tier": "measured_pregame_board" if share is not None and x.get("player_id") else "missing",
                    "note": "Role-share input is blended with player history in MC/Bias; GR remains an empirical drive resampler."})
    return out


def build(board: dict, *, cutoff: str | None = None) -> dict:
    game = board.get("game") or {}
    weather = _weather(board)
    report = {"schema": SCHEMA, "game_id": game.get("game_id"), "weather": weather,
              "source_cutoff": cutoff, "sides": {}, "projection_ready": False}
    for team in (game.get("away"), game.get("home")):
        if not team:
            continue
        side = _side(board, team)
        cp = side.get("coverage_profile") or {}
        shell = (cp.get("coverage_this_season") or {})
        opponents = side.get("defense") or None
        defense = opponents if isinstance(opponents,str) else (game.get("home") if team == game.get("away") else game.get("away"))
        rows = _defenders(side)
        positions = _position_allowance(side)
        pass_zones = _pass_zones(side.get("pass_zones") or {})
        runs = _lanes(side.get("run_game_by_direction"), side.get("run_defense_by_direction"))
        receiver_op = _role_opportunity(side, "receivers")
        rush_op = _role_opportunity(side, "rushers")
        qb = _quarterback(side)
        gates = {
            "weather": weather["status"] == "MEASURED_FORECAST",
            "coverage": bool(shell.get("man_rate") is not None and shell.get("zone_rate") is not None),
            "defenders": bool(rows),
            "pass_zones": bool(pass_zones),
            "run_lanes": bool(runs),
            "position_allowances": bool((side.get("defense_allowed") or {}).get("games")),
            "quarterback": qb["evidence_tier"] != "missing",
            "receiver_opportunity": any(r["evidence_tier"] != "missing" for r in receiver_op),
            "rusher_opportunity": any(r["evidence_tier"] != "missing" for r in rush_op),
        }
        coverage_inputs = {"man_rate": _n(shell.get("man_rate")), "zone_rate": _n(shell.get("zone_rate")),
                           "pressure_rate": _n(cp.get("pressure_rate")),
                           "blitz_rate": _n((cp.get("blitz_this_season") or {}).get("blitz_rate"))}
        report["sides"][team] = {
            "offense": team, "opposing_defense": defense,
            "coverage": {"man_rate": _n(shell.get("man_rate")), "zone_rate": _n(shell.get("zone_rate")),
                         "two_high_rate": _n(shell.get("two_high_rate")),
                         "one_high_rate": _n(shell.get("one_high_rate")),
                         "shells": cp.get("shells") or [], "pressure_rate": _n(cp.get("pressure_rate")),
                         "blitz_rate": _n((cp.get("blitz_this_season") or {}).get("blitz_rate")),
                         "measured_season": shell.get("season"),
                         "source": shell.get("source"), "source_updated": shell.get("source_updated"),
                         "historic_shell_season": cp.get("season"),
                         "caution": "Shell-specific patterns may be from a prior season. Coverage rates do not identify individual assignments."},
            "defensive_secondary": rows,
            "pass_zones": pass_zones, "rushing_lanes": runs,
            "position_allowances": positions, "quarterback": qb,
            "passing_outlook": EDGES.quarterback_outlook(qb, coverage_inputs, weather),
            "player_edge_hypotheses": EDGES.player_hypotheses(side, pass_zones, runs),
            "receiver_opportunities": receiver_op, "rusher_opportunities": rush_op,
            "pregame_edge_signals": list(side.get("edges") or [])[:12],
            "gates": gates, "gaps": [k for k, ok in gates.items() if not ok],
            "receiver_defender_assignments": "UNAVAILABLE",
            "safety_deep_zone_assignments": "UNAVAILABLE",
            "note": "All edge signals are hypothesis generators, not individual coverage assignments or validated betting probabilities."}
    report["gate"] = "COMPLETE_EVIDENCE" if report["sides"] and all(
        not side["gaps"] for side in report["sides"].values()) else "PARTIAL_EVIDENCE"
    report["calibration_status"] = "EXPERIMENTAL_UNVALIDATED"
    return report


def attach_sim_projections(report: dict, unconditional_records: list, ctxs: dict | None = None) -> None:
    """Connect *simulated* opportunity, QB passing and player outcomes to evidence report.

    Preserve method separation and original distributions; never construct a new
    betting probability from the contextual audit.
    """
    metrics = {"pass_att", "pass_cmp", "pass_yds", "rush_att", "rush_yds",
               "targets", "receptions", "rec_yds", "rush_rec_yds"}
    indexed = {}
    for record in unconditional_records:
        market = record.get("market")
        if (record.get("scenario") != "unconditional"
                or record.get("execution_status") != "OK"
                or market not in metrics or not record.get("player_id")):
            continue
        key = (record["player_id"], record.get("method"))
        indexed.setdefault(key, {})[market] = record.get("distribution")
    from . import opportunity_window as OW
    windows={t: OW.window(ctx) for t,ctx in (ctxs or {}).items()}
    for team,side in report.get("sides", {}).items():
        w=windows.get(team, {})
        side["last_five_opportunity"]={
            "team_games":w.get("team_games"),
            "team_pass_attempts":w.get("team_pass_attempts"),
            "team_rush_attempts":w.get("team_rush_attempts"),
            "source_cutoff":w.get("source_cutoff"),
            "includes_zero_player_stat_games":True,
        }
        qb = side.get("quarterback") or {}
        qid = qb.get("player_id")
        side["passing_outlook"]["simulated"] = {
            method: {m: indexed.get((qid, method), {}).get(m)
                     for m in ("pass_att", "pass_cmp", "pass_yds")}
            for method in ("mc", "bias", "gr")
        } if qid else {}
        for row in side.get("player_edge_hypotheses", []):
            pid = row.get("player_id")
            row["simulated"] = {
                method: {m: indexed.get((pid, method), {}).get(m)
                         for m in (("rush_att", "rush_yds") if row["market"] == "rushing"
                                   else ("targets", "receptions", "rec_yds"))}
                for method in ("mc", "bias", "gr")
            }
        for row in side.get("player_edge_hypotheses", []):
            p=(w.get("players") or {}).get(row.get("player_id")) or {}
            row["recent_five"]=p or {"status":"MISSING"}
            if row.get("market")=="receiving":
                row["yardage_feasibility"]={
                    str(y):OW.target_requirement(y,p.get("catch_rate"),p.get("yards_per_catch"))
                    for y in (50,80,100)
                }
                proj=row.get("simulated",{}).get("mc",{})
                median_t=(proj.get("targets") or {}).get("median")
                eighty=row["yardage_feasibility"]["80"]
                row["eighty_yard_opportunity_check"]={
                    "model_median_targets":median_t,
                    "last_five_targets_per_team_game":p.get("targets_per_team_game"),
                    "needed_targets_illustrative":eighty.get("required_targets"),
                    "volume_support":(
                        "MEDIAN_VOLUME_SUFFICIENT" if median_t is not None
                        and eighty.get("required_targets") is not None
                        and median_t >= eighty["required_targets"]
                        else "MEDIAN_VOLUME_BELOW_ILLUSTRATIVE_NEED"
                        if median_t is not None and eighty.get("required_targets") is not None
                        else "UNAVAILABLE"),
                    "probability_statement":"NOT_CALIBRATED; use simulated threshold draws for probability",
                }
        side["passing_outlook"]["note"] = (
            "See simulated MC/Bias/GR probability distributions. Research-only, uncalibrated."
        )


def markdown(report: dict) -> str:
    wx = report["weather"]
    lines = [f"# Matchup intelligence: {report.get('game_id')}",
             "", f"Weather ({wx['status']}): {wx.get('at_kickoff') or 'unavailable'}",
             f"Weather effect: {'; '.join(wx['effects'])}",
             "Weather model integration: NOT VERIFIED; this report does not modify simulation outcomes.",
             ""]
    for team, row in report["sides"].items():
        c = row["coverage"]
        lines.extend([f"## {team} offense vs {row['opposing_defense']} defense",
                      f"Coverage man={c['man_rate']} zone={c['zone_rate']} two-high={c['two_high_rate']} one-high={c['one_high_rate']}; pressure={c['pressure_rate']} blitz={c['blitz_rate']}",
                      "Secondary players (aggregate allowances, NOT confirmed receiver assignments):"])
        for r in row["defensive_secondary"][:8]:
            lines.append(f"- {r['player']} ({r['position']}): {r['targets']} targets allowed, {r['yards_per_target']} yards/target; signal={r['allowance_signal']}, assigned field side UNAVAILABLE")
        advanced=row.get("advanced_sources") or {}
        line=advanced.get("pass_protection") or {}
        person=advanced.get("personnel") or {}
        qb_ngs=(advanced.get("qb") or {}).get("ngs") or {}
        qb_pff=(advanced.get("qb") or {}).get("pff") or {}
        lines.extend([
            "Advanced scouting source audit:",
            "- QB measured NGS average time to throw (seconds): {} (through week {}, lag {} weeks)".format(
                qb_ngs.get("avg_time_to_throw_seconds"),qb_ngs.get("latest_week"),qb_ngs.get("lag_weeks")),
            "- QB NGS intended air yards: {}; completed air yards: {}".format(
                qb_ngs.get("avg_intended_air_yards"),qb_ngs.get("avg_completed_air_yards")),
            "- PFF QB first-read/pressure split: {} (no substitution from NGS aggregates)".format(qb_pff.get("status")),
            "- Sharp 2026 team protection: {}".format(
                (advanced.get("sharp_public_2026_offense") or {}).get("line") or "UNAVAILABLE"),
            "- Sharp 2026 opponent team protection context: {}".format(
                (advanced.get("sharp_public_2026_opponent") or {}).get("line") or "UNAVAILABLE"),
            "- Sharp 2026 offensive grouping frequency: {}".format(
                (person.get("current_2026_offense") or {}).get("packages") or "UNAVAILABLE"),
            "- PFF pass blocking and OL protection: {}".format(line.get("status")),
            "- Offensive personnel: {} [{}]".format(person.get("status"),", ".join(person.get("source_seasons") or [])),
            "- 11/12/21 packages (season-labeled): {}".format(
                [(x["package"],x["plays"],x.get("usage_share")) for x in
                 (person.get("offense_packages") or []) if x["package"] in ("11","12","21")]),
            "- Opposing nickel/base/dime package responses: {}".format(
                [(x["package"],x.get("nickel_rate"),x.get("base_rate"),x.get("dime_rate"))
                 for x in (person.get("opponent_defense_vs_packages") or []) if x["package"] in ("11","12","21")]),
            "- Pass protection team-level proxy (NOT pass-block win rate): {}".format(
                advanced.get("protection_proxy")),
        ])
        for pid,detail in list((advanced.get("receivers") or {}).items())[:10]:
            ngs=detail.get("ngs") or {}
            pff=detail.get("pff") or {}
            lines.append("- WR/TE/RB {}: NGS targeted aDOT {}, separation {}, cushion {} (last week {}); routes and first read: {}".format(
                pid,ngs.get("avg_target_depth"),ngs.get("avg_separation"),ngs.get("avg_cushion"),
                ngs.get("latest_week"),pff.get("status")))
        lines.append("QB: "+str(row["quarterback"].get("player") or "UNAVAILABLE"))
        for k,v in row["position_allowances"].items():
            lines.append(f"- {k} allowed: {v['receptions_pg']} receptions/game, {v['yards_pg']} yards/game, sample {v['games']} games")
        lines.append("Best supported passing zones (aggregate, not defender alignment):")
        for z in row["pass_zones"][:3]:
            lines.append(f"- {z['zone']}: offense {z['offense_ypa']} YPA / defense allowed {z['defense_allowed_ypa']} YPA; {z['evidence_tier']}")
        lines.append("Rush-lane candidates (direction alignment not verified):")
        for z in row["rushing_lanes"][:3]:
            lines.append(f"- {z['direction']}: offense {z['offense_ypc']} YPC / defense allowed {z['defense_allowed_ypc']} YPC; {z['evidence_tier']}")
        lines.append("Conditional player edges (NOT confirmed man-to-man assignments):")
        for e in row["player_edge_hypotheses"][:12]:
            lines.append("- {} ({}): {}; share={}; opponent yards/game={}; no CB/safety assignment".format(
                e["player"], e["market"], e["signal"], e["opportunity_share"], e["opponent_allowance_pg"]))
        lines.append("Simulated QB passing (unconditional MC, independent of matchup narrative):")
        qm = row["passing_outlook"].get("simulated", {}).get("mc", {})
        for k, label in (("pass_att", "attempts"), ("pass_cmp", "completions"), ("pass_yds", "passing yards")):
            d = qm.get(k) or {}
            lines.append("- {}: median={}, mean={}, P25={} to P75={}".format(
                label, d.get("median"), d.get("mean"), d.get("p25"), d.get("p75")))
        lines.append("QB throwing outlook:")
        for reason in row["passing_outlook"]["reasons"]:
            lines.append("- " + reason)
        lines.append("Model projection medians (MC, conditional labels remain experimental):")
        for e in row["player_edge_hypotheses"][:12]:
            mc = e.get("simulated", {}).get("mc", {})
            stat = "rush_yds" if e["market"] == "rushing" else "rec_yds"
            dist = mc.get(stat) or {}
            lines.append("- {} {}: median {} yds; P25 {} / P75 {}".format(
                e["player"], e["market"], dist.get("median"), dist.get("p25"), dist.get("p75")))
        lines.append("Last-five opportunity / 80-yard feasibility (arithmetic diagnostic):")
        for e in row["player_edge_hypotheses"][:12]:
            if e["market"]!="receiving":
                continue
            last=e.get("recent_five") or {}
            need=e.get("eighty_yard_opportunity_check") or {}
            lines.append("- {}: last5 targets/game={}, share={}, catch rate={}, YPR={}, 80yd needs ~{} targets; MC median={} targets; {}".format(
                e["player"],last.get("targets_per_team_game"),last.get("target_share"),
                last.get("catch_rate"),last.get("yards_per_catch"),
                need.get("needed_targets_illustrative"),need.get("model_median_targets"),
                need.get("volume_support")))
        lines.append("Receivers with board opportunity:")
        for x in row["receiver_opportunities"][:7]:
            lines.append(f"- {x['player']} ({x['position']}): target share {x['opportunity_share']}, expected targets {x['expected_count']} [board]")
        lines.append("Rushing opportunity:")
        for x in row["rusher_opportunities"][:5]:
            lines.append(f"- {x['player']}: carry share {x['opportunity_share']}, expected carries {x['expected_count']} [board]")
        lines.extend([f"Gaps: {', '.join(row['gaps']) or 'none among required aggregate categories'}",
                      "Player-versus-CB and deep-safety assignments: UNAVAILABLE without play-level route alignment.",
                      ""])
    if report.get("recalled_research_context"):
        lines.extend(["## Recalled research context", "Quarantined context only. No numerical adjustment.", ""])
        for row in report["recalled_research_context"]:
            lines.extend([f"- [{row['use']}] {row['reasoning']}",
                          f"  Evidence: {row.get('evidence')}",
                          f"  Limitations: {row.get('limitations')}"])
        lines.append("")
    lines.extend([f"Evidence gate: {report['gate']}",
                  "Research only. This is an auditable matchup explanation, not a wager or a certified projection."])
    return "\n".join(lines) + "\n"


def attach_recalled_research(report, receipt, home, away):
    """Apply quarantined research to explanatory context without changing model inputs."""
    teams = {home, away}
    context = []
    for lesson in (receipt or {}).get("external_lessons", []):
        if (lesson.get("source_type") != "reconciled_research_intake_v1"
                or lesson.get("numeric_weight") != 0
                or lesson.get("activation_status") != "quarantined"
                or not teams.intersection(lesson.get("teams") or [])):
            continue
        ident = lesson.get("intake_id") or ""
        prefix = ident.split("-")[0].upper()
        defense_profile = ("role-ledger" in ident or "-receiver-role-w" in ident or ident.endswith("role-w14-2026")
                           or "te-role-allowance" in ident)
        if defense_profile and prefix in teams:
            offense = away if prefix == home else home
            use = "current_opponent_role_context"
            reasoning = f"Review {prefix}'s role allowances against {offense}'s current deployment. Individual alignment and coverage require separate evidence."
        elif defense_profile:
            offense = None
            use = "historical_counterexample"
            reasoning = f"Use the {prefix} profile as a historical comparison only. It does not establish the current opponent's weakness."
        else:
            offense = None
            use = "historical_or_method_context"
            reasoning = "Separate opportunity, conversion and availability before attributing an individual receiving result."
        context.append({"lesson_key": lesson["lesson_key"], "rid": lesson["rid"],
                        "use": use, "offense": offense, "reasoning": reasoning,
                        "claim": lesson.get("mechanism"),
                        "evidence": lesson.get("supporting_evidence"),
                        "limitations": lesson.get("caveats"), "numeric_weight": 0,
                        "source_ref": lesson.get("source_ref")})
    report["recalled_research_context"] = context
    return context
