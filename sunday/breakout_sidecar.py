"""Opt-in pregame-only receiver research with immutable original-forecast evidence."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from personnel.ledger import _timestamp
from personnel.scenario_adapter import snapshot_from_document
from sunday import kickoff

SKILL = {"QB", "RB", "FB", "WR", "TE"}
OUT = {"ir", "pup", "suspended", "released", "other_reserve", "practice_squad"}
AVAILABLE = {"active_full_expected_workload", "active_limited_expected_workload", "active_unknown_workload"}


def _source(r, cutoff, attestations):
    digest = r.get("source_sha256")
    if (not isinstance(r.get("source_url"), str) or not r["source_url"].startswith("https://")
            or not isinstance(digest, str) or digest not in attestations):
        raise ValueError("source receipt missing or hash not bound to supplied local bytes")
    if _timestamp(r["available_utc"], "source available_utc") > cutoff:
        raise ValueError("source received after cutoff")


def _availability(r):
    if any(c["resolution"] == "unresolved" for c in r["conflicts"]):
        return "unknown", "unresolved_personnel_conflict"
    if (r["roster_status"] in OUT or r["game_day_inactive"] or r["game_designation"] == "out"
            or r["availability"] == "inactive"):
        return "unavailable", "excluded_by_canonical_ledger"
    if r["roster_status"] != "active":
        return "unknown", "roster_status_not_verified_active"
    if r["game_designation"] in {"doubtful", "questionable"}:
        return "unknown", "game_designation_pending"
    if r["availability"] in AVAILABLE:
        return "available", "active_ledger_evidence_not_a_workload_guarantee"
    return "unknown", "gameday_availability_unverified"


def build(repo: Path, game_id: str, base_packet: dict | None, preflight: dict, evidence_path: Path,
          *, as_of: datetime, now: datetime) -> dict:
    result = {"schema": "nfl-sunday-breakout-sidecar/1", "game_id": game_id, "status": "REFUSED",
              "research_only": True, "projection_ready": False, "forecast_changed": False,
              "canonical_forecast_sha256": preflight.get("canonical_sha256"),
              "packet_sha256": (preflight.get("source_packet") or {}).get("sha256"),
              "personnel_fingerprint": None, "team_results": {}, "census": [], "census_verified": False,
              "official_kickoff_utc": None, "as_of_utc": as_of.isoformat(), "reasons": []}
    try:
        if not base_packet or preflight.get("result") not in {"PASS", "PARTIAL"}:
            raise ValueError("base preflight did not admit the game")
        cutoff = _timestamp(as_of, "as_of")
        live_clock = _timestamp(now, "now")
        sched = kickoff.nfl_official_kickoff(repo, game_id)
        if sched["status"] != "OK" or not sched["kickoff_utc"]:
            raise ValueError("authoritative NFL kickoff unavailable")
        tip = sched["kickoff_utc"]
        result["official_kickoff_utc"] = tip.isoformat()
        if cutoff > live_clock or live_clock >= tip or cutoff >= tip:
            raise ValueError("breakout authorization is pregame only")
        if any(_timestamp(sched[k], k) > cutoff for k in ("retrieved_utc", "as_of")):
            raise ValueError("NFL schedule not available by cutoff")
        raw = evidence_path.read_bytes()
        result["breakout_input_sha256"] = hashlib.sha256(raw).hexdigest()
        d = json.loads(raw)
        if (not isinstance(d, dict) or d.get("schema") != "nfl-breakout-input/1"
                or d.get("game_id") != game_id):
            raise ValueError("unsupported breakout input or wrong game identity")
        local = evidence_path.resolve().parent
        attestations = {}
        for digest, rel in d.get("source_artifacts", {}).items():
            relative = Path(rel)
            p = (local / relative).resolve()
            if (relative.is_absolute() or not p.is_relative_to(local) or not re.fullmatch(r"[a-f0-9]{64}", digest)
                    or hashlib.sha256(p.read_bytes()).hexdigest() != digest):
                raise ValueError("source receipt path escapes input directory or hash does not match")
            attestations[digest] = p
        result["source_verification"] = "SUPPLIED_RECEIPT_BYTES_VERIFIED_NO_PROVIDER_AUTHENTICATION"
        source_game = base_packet["game"]
        teams = {source_game["away"], source_game["home"]}
        if len(teams) != 2 or set(d["teams"]) != teams:
            raise ValueError("breakout input must represent both scheduled teams")
        snap = snapshot_from_document(d["personnel_snapshot"])
        if _timestamp(snap.as_of, "personnel snapshot") > cutoff:
            raise ValueError("personnel snapshot after cutoff")
        result["personnel_fingerprint"] = snap.fingerprint
        by_team = {team: [] for team in teams}
        for r in snap.players:
            team = r["team_id"]
            if team not in teams or r["position"] not in SKILL:
                continue
            avail, reason = _availability(r)
            fact_fields = {"team_id", "position", "roster_status", "availability", "game_designation", "game_day_inactive"}
            if any(e["field"] in fact_fields and e.get("source_sha256") not in attestations for e in r["evidence"]):
                avail, reason = "unknown", "personnel_source_receipt_missing"
            row = {"team": team, "player_id": r["player_id"], "player": r["display_name"],
                   "position": r["position"], "roster_status": r["roster_status"],
                   "availability": avail, "availability_reason": reason, "role_status": "unverified",
                   "evidence_ids": sorted(e["evidence_id"] for e in r["evidence"])}
            result["census"].append(row)
            by_team[team].append(row)
        for team in sorted(teams):
            census_source = d["teams"][team]["roster_census"]
            _source(census_source, cutoff, attestations)
            expected = census_source.get("skill_player_ids")
            if (census_source.get("team") != team or census_source.get("complete") is not True
                    or not isinstance(expected, list) or not expected or len(expected) != len(set(expected))
                    or set(expected) != {r["player_id"] for r in by_team[team]}):
                raise ValueError(f"{team}: supplied roster census and canonical ledger disagree or are incomplete")
        result["census_verified"] = True
        completed = 0
        for team in sorted(teams):
            team_input = d["teams"][team]
            try:
                if team_input.get("defending_team") != next(iter(teams - {team})):
                    raise ValueError("defending team does not match scheduled opponent")
                output, plan = _prepare_team(game_id, team, team_input, by_team[team], cutoff, attestations)
                result["team_results"][team] = output
                if plan is not None:
                    quotes, rejected = _quotes(game_id, by_team[team], team_input.get("quotes") or [], cutoff, attestations)
                    output["quote_evidence"] = {"admitted": len(quotes), "rejected": rejected}
                    output.update(_simulate_team(game_id, by_team[team], output, plan, cutoff, quotes))
                    completed += 1
            except (ValueError, TypeError, KeyError, OverflowError, AttributeError) as exc:
                output = result["team_results"].setdefault(team, {"reasons": []})
                output["status"] = "INCOMPLETE"
                output["reasons"].append(str(exc))
        result["status"] = {0: "REFUSED", 1: "RESEARCH_PARTIAL", 2: "RESEARCH_EXECUTED"}[completed]
        if completed != 2:
            result["reasons"].append("one or both team role/budget inputs incomplete; inspect team reasons")
    except (ValueError, KeyError, OSError, TypeError, OverflowError, AttributeError) as exc:
        result["reasons"].append(str(exc))
    return result


def _prepare_team(game_id, team, d, census, cutoff, attestations):
    from engines.breakout_inputs import estimate_role_prior, assess_matchup_context
    from engines.breakout_joint import PlayerPrior
    import math

    reasons = []
    out = {"status": "INCOMPLETE", "reasons": reasons,
           "census_count": len(census), "matchup": None}
    priors = []
    role_rows = d.get("role_observations") or []
    matchup_rows = d.get("matchup_observations") or []
    if any(r.get("source_sha256") not in attestations for r in [*role_rows, *matchup_rows]):
        reasons.append("role/matchup rows have no byte-verified upstream source receipt")
        role_rows, matchup_rows = [], []
    production = d.get("production_priors") or {}
    by_team = {r["player_id"]: r for r in census}
    if any(r.get("player_id") not in by_team for r in role_rows) or not set(production) <= by_team.keys():
        reasons.append("role or production observations contain an identity outside team census")
    opponent = d.get("defending_team")
    if not isinstance(opponent, str) or opponent == team:
        reasons.append("defending team identity not specified")
    else:
        out["matchup"] = assess_matchup_context(matchup_rows,
                                               team=opponent, as_of_utc=cutoff.isoformat())
    unresolved = []
    for pid, r in by_team.items():
        avail = r["availability"]
        if avail == "unavailable":
            r["role_status"] = "excluded_verified"
            priors.append(PlayerPrior(pid, avail, None))
            continue
        if r["position"] == "QB":
            r["role_status"] = "not_modeled_qb_receiving_outside_scope"
            continue
        if avail != "available":
            r["role_status"] = "availability_unverified"
            unresolved.append(pid)
            priors.append(PlayerPrior(pid, "unknown", None))
            continue
        role = estimate_role_prior(role_rows, player_id=pid, as_of_utc=cutoff.isoformat())
        r["role_evidence"] = role
        route_rate = role["route_opportunity"]["overall"]["routes_per_dropback"]
        tprr = role["target_per_route_run"]["estimate"]
        if (role["status"] == "observed_route_sample" and route_rate == 0):
            r["role_status"] = "observed_no_routes_not_hard_gameday_zero"
            unresolved.append(pid)
            priors.append(PlayerPrior(pid, avail, None))
            continue
        if not isinstance(route_rate, (int, float)) or not isinstance(tprr, (int, float)) or route_rate * tprr <= 0:
            r["role_status"] = "missing_supported_target_role"
            unresolved.append(pid)
            priors.append(PlayerPrior(pid, avail, None))
            continue
        p = production.get(pid)
        if p is None:
            r["role_status"] = "target_role_without_verified_production"
            priors.append(PlayerPrior(pid, avail, route_rate * tprr))
        else:
            _source(p, cutoff, attestations)
            vals = tuple(p[k] for k in ("catch_probability", "yards_per_catch_mean", "yards_per_catch_sd"))
            if any(isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v) for v in vals):
                raise ValueError(f"{pid}: malformed production prior")
            priors.append(PlayerPrior(pid, avail, route_rate * tprr, *vals))
            r["role_status"] = "supported_role"
    if not any(r["role_status"] in {"supported_role", "target_role_without_verified_production"} for r in census):
        reasons.append("no supported receiving role to simulate")
    if d.get("sensitivity") is not None:
        reasons.append("no counterfactual suppression configured; require separate validated research input")
    budget = d.get("budget")
    if not isinstance(budget, Mapping):
        reasons.append("original accepted trial-level team designated-target budget absent")
    else:
        _source(budget, cutoff, attestations)
        values = budget.get("team_target_budgets")
        budget_digest = hashlib.sha256(json.dumps(values, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
        if (budget.get("stat_basis") != "designated_receiver_targets_excludes_non_target_attempts"
                or budget.get("team") != team or budget.get("game_id") != game_id or budget.get("method") not in {"MC", "GR", "SPATIAL", "DOOE"}
                or not isinstance(budget.get("scenario"), str) or not budget["scenario"].strip()
                or budget.get("trial_vector_sha256") != budget_digest or not isinstance(values, list)
                or not values or any(type(x) is not int or x < 0 for x in values)
                or budget.get("accepted_trial_count") != len(values)):
            reasons.append("budget does not attest exact accepted designated-target draws")
        else:
            out["budget_receipt"] = {k: budget[k] for k in ("team", "method", "scenario", "stat_basis",
                                                             "source_sha256", "source_url",
                                                             "accepted_trial_count", "trial_vector_sha256")}
    residual = d.get("other_target_prior")
    if residual is not None:
        _source(residual, cutoff, attestations)
        value = residual.get("target_weight")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            reasons.append("unsupported OTHER target allocation prior")
        else:
            priors.append(PlayerPrior("OTHER", "available", value))
    out["unmodeled_named_receiver_ids"] = unresolved
    if unresolved and (not isinstance(residual, Mapping) or sorted(residual.get("covers_unmodeled", [])) != sorted(unresolved)):
        reasons.append("trusted OTHER prior does not explicitly account for each unresolved named receiver")
    params = d.get("allocation_parameters")
    if not isinstance(params, Mapping):
        reasons.append("validated research target allocation concentration missing")
    else:
        _source(params, cutoff, attestations)
        concentration = params.get("concentration")
        if (isinstance(concentration, bool) or not isinstance(concentration, (int, float))
                or not math.isfinite(concentration) or concentration <= 0 or type(params.get("seed")) is not int
                or params["seed"] < 0):
            reasons.append("invalid research concentration or seed")
    if reasons:
        return out, None
    out["status"] = "READY_FOR_RESEARCH"
    return out, {"players": priors, "concentration": params["concentration"], "seed": params["seed"],
                 "team_target_budgets": budget["team_target_budgets"]}


def _simulate_team(game_id, census, output, plan, cutoff, quotes):
    from engines.breakout_joint import simulate_breakout
    import numpy as np
    from dashboard.breakout_board import build_breakout_board

    draws = simulate_breakout(**plan)
    total = sum((series.targets for series in draws.baseline.values()), np.zeros(len(draws.team_target_budgets)))
    if not np.array_equal(total, draws.team_target_budgets):
        raise ValueError("joint target accounting failed")
    players = {}
    series_rows = []
    for pid, series in draws.baseline.items():
        players[pid] = {}
        for key, values in (("targets", series.targets), ("receptions", series.receptions), ("receiving_yards", series.yards)):
            if values is not None:
                lo, med, hi = np.quantile(values, [.1, .5, .9])
                players[pid][key] = {"mean": float(values.mean()), "p10": float(lo), "p50": float(med), "p90": float(hi)}
                if pid != "OTHER" and key in {"targets", "receiving_yards"}:
                    series_rows.append({"game_id": game_id, "player_id": pid, "method": "breakout_research",
                                        "scenario": output["budget_receipt"]["scenario"],
                                        "metric": key, "draws": values, "trial_ids": range(len(values))})
    board_census = [{**r, "game_id": game_id, "player_name": r["player"], "role": r["position"],
                     "disposition": r["role_status"], "tags": _descriptive_tags(r, output["matchup"])}
                    for r in census]
    board = build_breakout_board(board_census, series_rows, quotes, as_of=cutoff.isoformat())
    return {"status": "RESEARCH_EXECUTED", "trial_count": len(draws.team_target_budgets),
            "target_accounting": "verified_per_trial", "player_status": dict(draws.player_status),
            "players": players, "breakout_board": board,
            "simulation_scope": "baseline-opportunity-research-not-exact-market-or-locked-forecast"}


def _quotes(game_id, census, candidates, cutoff, attestations):
    import math

    admitted, rejected = [], []
    ids = {r["player_id"] for r in census}
    for q in candidates:
        try:
            if not isinstance(q, dict) or q.get("game_id") != game_id or q.get("player_id") not in ids:
                raise ValueError("quote identity outside team census")
            _source(q, cutoff, attestations)
            if (_timestamp(q["observed_utc"], "quote observed_utc") > cutoff
                    or _timestamp(q["observed_utc"], "quote observed_utc") > _timestamp(q["available_utc"], "available_utc")):
                raise ValueError("quote timestamp outside evidence cutoff")
            if (not isinstance(q.get("book"), str) or not q["book"].strip()
                    or q.get("market") not in {"receiving_yards", "rec_yds"}
                    or type(q.get("line")) not in (int, float) or not math.isfinite(q["line"])
                    or type(q.get("price")) not in (int, float) or not math.isfinite(q["price"])
                    or abs(q["price"]) < 100):
                raise ValueError("missing receiving-yard book, numeric line, or American price")
            payload = json.loads(attestations[q["source_sha256"]].read_bytes())
            observed = {key: q[key] for key in ("game_id", "player_id", "book", "market",
                                                   "line", "price", "observed_utc")}
            if not any(isinstance(row, Mapping) and all(row.get(k) == v for k, v in observed.items())
                       for row in payload.get("quotes", ())):
                raise ValueError("quote does not match byte-verified receipt contents")
            admitted.append(dict(q))
        except (KeyError, ValueError, TypeError, AttributeError, OSError) as exc:
            rejected.append({"player_id": q.get("player_id") if isinstance(q, dict) else None, "reason": str(exc)})
    return admitted, rejected


def _descriptive_tags(row, matchup):
    rates = (row.get("role_evidence") or {}).get("route_opportunity") or {}
    overall = rates.get("overall") or {}
    alignment = overall.get("routes_by_alignment") or {}
    active_alignments = [k for k, v in alignment.items() if v]
    by_personnel = rates.get("by_personnel") or {}
    active_personnel = [k for k, v in by_personnel.items() if v.get("routes")]
    shell = None
    covered = [x for x in (matchup or {}).get("coverage_observations", ())
               if x.get("one_high_rate") is not None or x.get("two_high_rate") is not None]
    if covered:
        shell = {"scope": "opponent_team_aggregate_not_player_assignment",
                 "observations": len(covered),
                 "source_ids": sorted({x["source_id"] for x in covered})}
    return {
        "defensive_shell": shell,
        "alignment": ({"scope": "observed_history", "route_counts": alignment} if active_alignments else None),
        "personnel": ({"scope": "observed_history", "route_counts": {p: by_personnel[p]["routes"] for p in active_personnel}}
                      if active_personnel else None),
        "scheme": None,
    }
