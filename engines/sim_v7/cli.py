"""sim_v7 CLI + callable interface (integration contract for PR #163 / NFL-85 / NFL-92).

  python3 -m engines.sim_v7.cli run --game 2026_12_NO_CIN --n 100000 --out runs/sim_v7_2026-11-28/out/
  python3 -m engines.sim_v7.cli run --slate 2026-11-29 --n 100000 --out ...
  python3 -m engines.sim_v7.cli smoke

Python:
  from engines.sim_v7.cli import simulate_game
  doc = simulate_game("2026_12_NO_CIN", n=100_000)   # -> dict with "records": [...]

Inputs (read-only): dashboard/data/<game_id>.json (schedule, consensus spread/total, book prop lines, injury
lists) and nflverse pbp 2024-26. Outputs never touch a database; nothing is promoted to projection_ready.
"""
from __future__ import annotations

import argparse
import ctypes
import glob
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import numpy as np

from engines import input_manifest as IM
from engines import market_contract as MC

from . import data as D
from . import engine as E
from . import ensemble as ENS
from . import defensive as DEF
from . import matchup_intelligence as MI
from . import advanced_sources as AS
from . import calibration_gate as CG
from . import calibration_compat as CC
from . import book_pricing as BP
from . import personnel_receipts as PR
from . import starter_evidence as SE
from .roster_input import load_snapshot
from .qb_resolver import QBResolutionError, resolve_starting_qb

CALIB_FILE = os.path.join(os.path.dirname(__file__), "calibration_v7.json")
BOOK_MARKETS = {"receptions": "receptions", "receiving_yards": "rec_yds", "rushing_yards": "rush_yds",
                "passing_yards": "pass_yds", "passing_tds": "pass_td", "passing_completions": "pass_cmp",
                "passing_attempts": "pass_att", "rushing_attempts": "rush_att",
                "rush_rec_yards":"rush_rec_yds", "carries":"rush_att", "targets":"targets"}
# "reserve list" and the non-football labels come from the board's weekly-roster fill-in (dashboard.extras.roster_reserve)
OUT_STATUSES = {"out", "injured reserve", "doubtful", "physically unable to perform", "suspended", "reserve list",
                "non-football injury", "non-football illness"}


def norm(name: str) -> str:
    s = re.sub(r"[^a-z ]", "", str(name).lower().replace("-", " "))
    return " ".join(w for w in s.split() if w not in {"jr", "sr", "ii", "iii", "iv", "v"})


RESERVE_STATUSES = {"RES", "SUS", "PUP", "NON", "EXE"}


def _replay_roster(rel: str, week: int, teams: set):
    """An archived replay's roster: each team's latest weekly rows up to `week`."""
    import pandas as pd
    r = pd.read_parquet(os.path.join(D.REPO, rel))
    r = r[r.team.map(lambda t: D.NV.get(t, t)).isin(teams) & (r.week <= week) & r.gsis_id.notna()]
    last = r.groupby("team").week.transform("max")
    return r[r.week == last]


def load_calib():
    return json.load(open(CALIB_FILE)) if os.path.exists(CALIB_FILE) else None


def _load_qb_scenario_file(path: str | None, game_id: str, as_of: str, cutoff: str) -> dict | None:
    if not path:
        return None
    scenario = json.load(open(path))
    if scenario.get("schema") != "simv7-qb-scenario-run/1":
        raise QBResolutionError("QB_SCENARIO_SCHEMA_INVALID", "unsupported QB scenario file schema")
    if scenario.get("game_id") != game_id:
        raise QBResolutionError("QB_SCENARIO_GAME_MISMATCH", f"scenario file is for {scenario.get('game_id')}")
    if scenario.get("as_of") != as_of:
        raise QBResolutionError("QB_SCENARIO_CUTOFF_MISMATCH", "scenario and run personnel cutoffs differ")
    if scenario.get("source_cutoff") != cutoff:
        raise QBResolutionError("QB_SCENARIO_PBP_CUTOFF_MISMATCH", "scenario and run play-by-play cutoffs differ")
    if not scenario.get("scenario_id") or not isinstance(scenario.get("team_qbs"), dict):
        raise QBResolutionError("QB_SCENARIO_CONFIG_INVALID", "scenario_id and team_qbs are required")
    if "probabilities" in scenario and scenario["probabilities"] is not None:
        raise QBResolutionError("QB_SCENARIO_PROBABILITY_FORBIDDEN",
            "this execution uses separate conditional configurations, not scenario weights")
    return scenario


def _board_path(game_id: str) -> str:
    return os.path.join(D.REPO, "dashboard", "data", f"{game_id}.json")


def _read_board(game_id: str) -> tuple[dict, str]:
    path = _board_path(game_id)
    return json.load(open(path)), D.sha256_file(path)


def game_config(game_id: str, as_of: str | None = None,
                qb_scenario_file: str | None = None, *, roster_snapshot: str | None = None,
                manifest: dict | None = None, replay: IM.ReplayInputs | None = None,
                _validate_board=None) -> tuple[dict, dict]:
    """Engine config for one board. Needs a current-week input manifest, or an explicitly labelled archived replay."""
    b, board_file_sha256 = _read_board(game_id)
    if _validate_board is not None:
        _validate_board(b)
    if (manifest is None) == (replay is None):
        raise IM.InputManifestError("INPUT_MANIFEST_REQUIRED",
                                    f"{game_id}: pass exactly one of a current-week manifest or a labelled replay")
    if manifest is not None:
        IM.validate(manifest, repo=D.REPO, game_id=game_id, as_of=as_of, board=b)
        pinned = manifest["inputs"]["roster"]["path"]
        if roster_snapshot not in (None, pinned):
            raise IM.InputManifestError("ROSTER_NOT_IN_MANIFEST", f"{roster_snapshot} is not {pinned}")
        roster_snapshot, cutoff = pinned, manifest["cutoff"]
        D.use_pbp_2026(manifest["inputs"]["pbp_2026"]["path"])
        input_receipt = manifest
    else:
        cutoff = replay.cutoff
        D.use_pbp_2026(IM.registered("pbp_2026"))
        input_receipt = {"schema": IM.SCHEMA, "mode": "ARCHIVED_REPLAY", "label": replay.label, "game_id": game_id,
                         "cutoff": cutoff, "projection_ready": False}
    g = b["game"]
    home, away = D.NV.get(g["home"], g["home"]), D.NV.get(g["away"], g["away"])
    try:
        kickoff = IM.board_kickoff(b)[0].isoformat()
    except IM.InputManifestError:
        if manifest is not None:
            raise
        kickoff = None   # old replay boards may have no clock
    market_input = MC.resolve(b, as_of=as_of or datetime.now(timezone.utc).isoformat(), kickoff=kickoff)
    hs, implied = market_input["home_spread"], market_input["implied"]   # negative spread = home favored
    fav = home if (hs is None or hs <= 0) else away
    if roster_snapshot is not None and g.get("game_id") != game_id:
        raise ValueError("roster snapshot cannot be bound to a different game")
    excl = set()
    pl = D.load_players()
    for side in b.get("sides", {}).values():
        for inj in side.get("offense_injuries", []) or []:
            st = {str(inj.get("espn") or "").lower(), str(inj.get("game_status") or "").lower()}
            if st & OUT_STATUSES:
                m = pl[(pl.display_name.map(norm) == norm(inj.get("player"))) & pl.latest_team.map(lambda t: D.NV.get(t, t)).isin([home, away])]
                excl.update(m.gsis_id.tolist())
    # Long-term reserve lists (IR, suspension, PUP) drop off the weekly injury report, so a star on IR can be missing
    # from the board's list entirely (Week 13: Puka Nacua). Their latest nflverse roster status still says RES, so they
    # are excluded unless the board lists them as active this week. Players back from a multi-week absence (Kenneth
    # Walker III, Week 13) had no usage in the last 3 team games, the modeled window; the board listing them active
    # brings them back in as "returning" from their earlier usage this season.
    listed = {}
    for side in b.get("sides", {}).values():
        for inj in side.get("offense_injuries", []) or []:
            listed[norm(inj.get("player"))] = str(inj.get("espn") or inj.get("game_status") or "").lower()
    returning = set()
    source_manifest = b.get("sources") or {}
    roster_source = source_manifest.get("rosters") or {}
    official_exclusions = set()
    if roster_snapshot is not None:
        ros, roster_input = load_snapshot(roster_snapshot, repo=D.REPO, board=b, as_of=as_of,
                                          teams={home, away}, team_aliases=D.NV)
        for side in b.get("sides", {}).values():
            team = D.NV.get(side.get("offense"), side.get("offense"))
            if team not in {home, away}:
                continue
            same_team = ros[ros.team == team]
            hard_names = {norm(i.get("player")) for i in side.get("offense_injuries", []) or []
                          if {str(i.get("espn") or "").lower(), str(i.get("game_status") or "").lower()}
                          & OUT_STATUSES}
            hard_names |= {norm(n) for n in side.get("official_inactives") or []}
            # Use current stable identities, even if the historical player dimension has an old team.
            official_exclusions.update(same_team.loc[same_team.full_name.map(norm).isin(hard_names), "gsis_id"])
        excl |= official_exclusions
    else:
        if not replay.roster_path:
            raise IM.InputManifestError("ROSTER_REQUIRED", f"{replay.label} names no roster")
        ros = _replay_roster(replay.roster_path, int(game_id.split("_")[1]), {home, away})
        legacy = os.path.join(D.REPO, replay.roster_path)
        with open(os.path.splitext(legacy)[0] + ".provenance.json", encoding="utf-8") as fp:
            provenance = json.load(fp)
        actual = D.sha256_file(legacy)
        roster_input = {"mode": "ARCHIVED_REPLAY_ROSTER", "path": replay.roster_path, "sha256": actual,
                        "url": provenance.get("source_url"),
                        "retrieved_utc": provenance.get("pulled_utc"),
                        "week_by_team": {k: int(v) for k, v in ros.groupby("team").week.max().items()},
                        "membership_only": True,
                        "board_sha256_matches": actual == roster_source.get("sha256")}
    actives = None
    if manifest is not None:
        actives = PR.read_actives(game_id, (away, home), ros, as_of=as_of, kickoff=kickoff,
                                  inactives_dir=os.path.join(D.REPO, PR.INACTIVES_DIR))
        for row in actives.values():
            excl.update(row.get("inactive_player_ids", ()))   # only a CONFIRMED official list has these
    for x in ros.itertuples(index=False):
        st = listed.get(norm(x.full_name))
        if x.status in RESERVE_STATUSES and (st is None or st in OUT_STATUSES):
            excl.add(x.gsis_id)
        elif x.status in ("INA", "RES") and st in ("active", "questionable", "probable"):
            returning.add(x.gsis_id)
    returning -= excl

    # Stable GSIS identities come from the current (latest available) weekly
    # roster. If the listed QB is unavailable or missing, only a structured,
    # source-linked point-in-time resolution can select a replacement. Never
    # choose the next depth-chart name or a prior-game QB implicitly.
    # The PBP cutoff is intentionally separate from the point-in-time personnel
    # cutoff. Reusing the historical PBP cutoff would reject current reports;
    # omitting an explicit as-of uses the execution timestamp, never game result.
    source_as_of = as_of or datetime.now(timezone.utc).isoformat()
    qb_scenario = _load_qb_scenario_file(qb_scenario_file, game_id, source_as_of, cutoff)
    if qb_scenario is not None:
        declared_roster = qb_scenario.get("roster_snapshot") or {}
        if (declared_roster.get("sha256") != roster_input["sha256"]
                or declared_roster.get("sha256") != roster_source.get("sha256") or
                declared_roster.get("retrieved_utc") != roster_source.get("retrieved_utc")):
            raise QBResolutionError("QB_SCENARIO_ROSTER_HASH_MISMATCH",
                "scenario roster snapshot does not match the game board source manifest")
    roster_snapshot_available = True
    try:
        roster_retrieved = datetime.fromisoformat(
            str(roster_source["retrieved_utc"]).replace("Z", "+00:00"))
        point_in_time = datetime.fromisoformat(source_as_of.replace("Z", "+00:00"))
        if roster_retrieved.tzinfo is None or point_in_time.tzinfo is None:
            roster_snapshot_available = False
        else:
            roster_snapshot_available = roster_retrieved <= point_in_time
    except (KeyError, TypeError, ValueError):
        roster_snapshot_available = False
    roster_qbs: dict[str, list[dict]] = {home: [], away: []}
    for row in (ros.itertuples(index=False) if roster_snapshot_available else []):
        team = D.NV.get(str(getattr(row, "team", "")), str(getattr(row, "team", "")))
        position = str(getattr(row, "position", getattr(row, "position_group", "")) or "").upper()
        pid = str(getattr(row, "gsis_id", "") or "")
        if team not in roster_qbs or not pid:
            continue
        if position == "QB":
            roster_qbs[team].append({"player_id": pid,
                "player_name": str(getattr(row, "full_name", "") or ""),
                "team_id": team, "position": "QB",
                "roster_status": str(getattr(row, "status", "") or "")})

    starter_qbs = {D.NV.get(k, k): v for k, v in (g.get("listed_qbs") or {}).items()}
    starter_qb_ids: dict[str, str] = {}
    starter_qb_names: dict[str, str] = {}
    qb_resolution: dict[str, dict] = {}
    # A named scenario carries its own evidence, so the shared file applies only to normal runs.
    filed_evidence, evidence_file = SE.load(D.REPO, game_id) if qb_scenario is None else ({}, None)
    for team in (away, home):
        name = starter_qbs.get(team)
        selected = (qb_scenario or {}).get("team_qbs", {}).get(team)
        selected_id = str((selected or {}).get("player_id") or "")
        selected_mode = str((selected or {}).get("mode") or "")
        # Require the listed player to resolve to one known QB identity on the
        # current roster and not be excluded. This path preserves the board's
        # eligible listed starter; it is not a backup-selection rule.
        matches = [c for c in roster_qbs.get(team, []) if name and
                   norm(c.get("player_name")) == norm(name)]
        # The player dimension can lag a weekly roster during a transaction or
        # late-season return (for example a QB whose latest player-table team
        # remains the prior club). The team-filtered weekly roster is the
        # point-in-time identity source; retain its stable GSIS ID.
        filed = filed_evidence.get(team, [])
        if (qb_scenario is None and len(matches) == 1 and matches[0]["player_id"] not in excl
                and not SE.names_other_starter(filed, team=team, as_of=source_as_of,
                                               listed_player_id=matches[0]["player_id"])):
            pid = matches[0]["player_id"]
            starter_qb_ids[team] = pid
            starter_qb_names[team] = matches[0]["player_name"] or str(name)
            chart = source_manifest.get("depth_charts") or {}
            receipt = {"status": "LISTED_QB_ELIGIBLE", "player_id": pid,
                       "player_name": starter_qb_names[team], "team_id": team,
                       "as_of": source_as_of,
                       "roster_source": roster_input,
                       "depth_chart_source": {k: chart.get(k) for k in ("url", "retrieved_utc", "sha256")}}
            qb_resolution[team] = receipt | {"fingerprint": hashlib.sha256(
                json.dumps(receipt, sort_keys=True).encode()).hexdigest()}
            continue

        structured = list((g.get("qb_evidence") or {}).get(team, [])) + list(filed)
        if qb_scenario is not None:
            structured += list((qb_scenario.get("team_evidence") or {}).get(team, []))
        # The weekly roster is candidate/roster-membership evidence only. It
        # does not announce who starts this upcoming game. nflverse's ACT and
        # INA values describe participation in the roster's week, so both are
        # current-roster members here; the packet's independent injury
        # exclusions remain hard exclusions for this run.
        roster_evidence = []
        roster_url = str(roster_input.get("url") or "")
        roster_observed = str(roster_input.get("retrieved_utc") or "")
        if roster_url.startswith("https://") and roster_observed:
            for candidate in roster_qbs.get(team, []):
                roster_status = str(candidate.get("roster_status") or "").upper()
                if roster_status in {"ACT", "INA"}:
                    roster_evidence.append({
                        "player_id": candidate["player_id"], "team_id": team,
                        "position": "QB", "source_kind": "nflverse_roster",
                        "status": "active_roster", "source_url": roster_url,
                        "published_at": roster_observed, "retrieved_at": roster_observed,
                        "effective_at": roster_observed,
                        "detail": ("Latest available weekly roster; nflverse publication time is "
                                   "not exposed in the packet, so retrieval time is the conservative "
                                   "first-known timestamp. Membership does not establish next-game start."),
                    })
        structured = list(structured) + roster_evidence
        # The board's injury/depth-chart text and ``next_up`` field do not carry
        # enough source provenance to establish a replacement. Do not convert
        # them into probabilities or assume the backup starts.
        candidates = list(roster_qbs.get(team, []))
        by_id = {c["player_id"]: c for c in candidates}
        for row in (pl.itertuples(index=False) if roster_snapshot_available else []):
            pid = str(row.gsis_id)
            row_team = D.NV.get(str(row.latest_team), str(row.latest_team))
            if row_team == team and str(row.position_group).upper() == "QB":
                by_id.setdefault(pid, {"player_id": pid, "player_name": str(row.display_name),
                                       "team_id": team, "position": "QB"})
        resolver_exclusions = set(excl)
        # The weekly board can retain last week's "out" tag. For a named
        # conditional scenario, roster membership is still checked, and any
        # current official inactive/injury evidence below remains a hard veto.
        if selected_mode == "conditional" and selected_id:
            conditional_ids = {str(row.get("player_id")) for row in structured
                               if str(row.get("status", "")).casefold() == "scenario"
                               and row.get("condition") and row.get("probability") is None}
            resolver_exclusions -= conditional_ids - official_exclusions
        resolved = resolve_starting_qb(team_id=team, candidates=by_id.values(),
            evidence=structured, as_of=source_as_of,
            listed_name=(str(name) if name else None),
            listed_player_id=(matches[0]["player_id"] if matches else None),
            excluded_player_ids=resolver_exclusions)
        if qb_scenario is not None:
            if not selected_id or selected_mode not in {"confirmed", "expected", "conditional"}:
                raise QBResolutionError("QB_SCENARIO_SELECTION_INVALID", f"{team}: selected QB id/mode missing")
            candidates_by_id = {str(c.get("player_id")): c for c in by_id.values()}
            if selected_id in official_exclusions:
                raise QBResolutionError("QB_SCENARIO_OFFICIALLY_OUT", f"{team}: selected QB is out")
            if selected_id not in candidates_by_id:
                raise QBResolutionError("QB_SCENARIO_ID_NOT_ON_CURRENT_ROSTER",
                    f"{team}: selected QB {selected_id} is absent from the cutoff-valid weekly roster")
            if resolved.status == "EXPECTED_STARTER":
                if selected_mode not in {"confirmed", "expected"} or resolved.starter_player_id != selected_id:
                    raise QBResolutionError("QB_SCENARIO_EXPECTED_STARTER_MISMATCH",
                        f"{team}: scenario selection conflicts with the verified starter", resolved.to_dict())
            elif resolved.status == "CONDITIONAL_SCENARIOS":
                valid_ids = {str(row["player_id"]) for row in resolved.scenarios}
                if selected_mode != "conditional" or selected_id not in valid_ids:
                    raise QBResolutionError("QB_SCENARIO_NOT_SUPPORTED",
                        f"{team}: selected player is not a supported conditional scenario", resolved.to_dict())
            else:
                raise QBResolutionError("QB_SCENARIO_NOT_SUPPORTED",
                    f"{team}: resolver returned {resolved.status}", resolved.to_dict())
            candidate = candidates_by_id[selected_id]
            starter_qbs[team] = candidate.get("player_name") or name or ""
            starter_qb_ids[team] = selected_id
            starter_qb_names[team] = starter_qbs[team]
            receipt = resolved.to_dict()
            receipt.update({"selected_player_id": selected_id, "selected_mode": selected_mode,
                            "selected_condition": (selected or {}).get("condition"),
                            "probability": None})
            qb_resolution[team] = receipt | {"roster_source": roster_input}
            if selected_mode == "conditional":
                excl.discard(selected_id)
        else:
            if resolved.status in {"SUPPORTED_SCENARIOS", "CONDITIONAL_SCENARIOS"}:
                raise QBResolutionError("QB_SCENARIO_SELECTION_REQUIRED",
                    f"{team}: scenario evidence requires an explicit per-run scenario selection", resolved.to_dict())
            starter_qbs[team] = resolved.starter_name or (str(name) if name else "")
            starter_qb_ids[team] = str(resolved.starter_player_id)
            starter_qb_names[team] = resolved.starter_name or str(name)
            qb_resolution[team] = resolved.to_dict() | {"roster_source": roster_input}
            if filed:
                qb_resolution[team]["evidence_file"] = evidence_file

    receipts = {"status": "NOT_EVALUATED_ARCHIVED_REPLAY"}
    if manifest is not None:
        receipts = PR.require_usable(PR.build(game_id, (away, home), ros, qb_resolution, as_of=as_of, kickoff=kickoff,
                                              inactives_dir=None, actives=actives))
    cfg = dict(game_id=game_id, home=home, away=away, cutoff=cutoff, fav=fav, implied=implied,
               market_input=market_input, input_manifest=input_receipt, personnel_receipts=receipts,
               returning=sorted(returning), roster_input=roster_input,
               starter_qbs=starter_qbs, starter_qb_ids=starter_qb_ids,
               starter_qb_names=starter_qb_names, qb_resolution=qb_resolution,
               qb_scenario_id=(qb_scenario or {}).get("scenario_id"),
               qb_scenario_file=(os.path.relpath(qb_scenario_file, D.REPO)
                                 if qb_scenario_file and os.path.commonpath([os.path.abspath(qb_scenario_file), D.REPO]) == D.REPO
                                 else qb_scenario_file),
               qb_scenario_file_sha256=(D.sha256_file(qb_scenario_file) if qb_scenario_file else None),
               qb_injury_uncertainty=(qb_scenario or {}).get("injury_uncertainty", {}),
               qb_resolution_fingerprint=hashlib.sha256(
                   json.dumps(qb_resolution, sort_keys=True).encode()).hexdigest(),
               exclude=sorted(excl), market_source=market_input["label"], board_file=os.path.relpath(_board_path(game_id), D.REPO),
               board_sha256=board_file_sha256)
    # Keep every downstream QB-specific diagnostic on the resolved branch.
    # Several profile builders consume board.game.listed_qbs instead of cfg;
    # leaving packet names here would make them disagree with MC/GR inputs.
    b["game"]["listed_qbs"] = dict(starter_qbs)
    b["game"]["listed_qb_ids"] = dict(starter_qb_ids)
    b["game"]["qb_scenario_id"] = (qb_scenario or {}).get("scenario_id")
    cfg["defensive_profiles"] = {D.NV.get(t, t): p for t, p in DEF.profiles(b, cutoff=cutoff).items()}
    return cfg, b


def book_lines(board: dict, ctxs: dict) -> dict:
    """{(gsis, our_market): [{book, line}]} plus game-level {'spread'|'total': [...]}."""
    name2id = {}
    for ctx in ctxs.values():
        for gs, nm in zip(ctx.players.gsis, ctx.players.name):
            name2id[norm(nm)] = gs
    out = {}
    for key, mk in board.get("books", {}).get("markets", {}).items():
        kind, _, who = key.partition("|")
        books = mk.get("books", {})
        lines = [dict(book=bk, line=v["line"]) for bk, v in books.items()
                 if bk in MC.APPROVED_BOOKS and v.get("line") is not None]
        if kind in ("spread", "total"):
            out[kind] = dict(sides=mk.get("sides"), lines=lines)
        elif kind in BOOK_MARKETS and norm(who) in name2id:
            out.setdefault((name2id[norm(who)], BOOK_MARKETS[kind]), []).extend(lines)
    return out


def _player_series(X: dict, ctx) -> dict:
    res = {}
    for gs, role in zip(ctx.players.gsis, ctx.players.role):
        stats = E.QB_STATS if role == "QB" else E.SK_STATS
        for st in stats:
            res[(gs, E.MARKET[st])] = X[f"{gs}|{st}"]
        if role != "QB":
            res[(gs, "anytime_td")] = (X[f"{gs}|rectd"] + X[f"{gs}|rushtd"] > 0).astype(np.float32)
            res[(gs, "rush_rec_yds")] = X[f"{gs}|recyds"] + X[f"{gs}|rushyds"]
    return res


def _exact_team_score_status(X, cfg):
    """A realized score must stay on football's integer lattice before settlement."""
    keys = [f"{t}|{p}" for t in (cfg["home"], cfg["away"])
            for p in ("pts", "q1", "q2", "q3", "q4")]
    if any(k not in X for k in keys):
        return "REFUSED_UNRECONCILED_TEAM_SCORE_DRAWS"
    arrays = [np.asarray(X[k], dtype=np.float64) for k in keys]
    if any(x.ndim != 1 or x.shape != arrays[0].shape for x in arrays):
        return "REFUSED_UNRECONCILED_TEAM_SCORE_DRAWS"
    if any(not x.size or not np.all(np.isfinite(x) & (x >= 0) & (x == np.floor(x)))
           for x in arrays):
        return "REFUSED_INVALID_TEAM_SCORE_DRAWS"
    if any(not np.array_equal(arrays[i], sum(arrays[i+1:i+5])) for i in (0, 5)):
        return "REFUSED_UNRECONCILED_TEAM_SCORE_DRAWS"
    return "OK"


def _game_records(X, cfg, fav, dog, lines):
    h, a = cfg["home"], cfg["away"]
    recs = []
    status = _exact_team_score_status(X, cfg)
    if status != "OK":
        points = [f"{t}{p}_points" for t in (h, a)
                  for p in ("", "_1h", "_q1", "_q2", "_q3", "_q4")]
        return [dict(player_id=None, market=k, distribution=None, line_probabilities=[],
                     execution_status=status)
                for k in [*points, "total_points", "home_margin",
                          *(f"q{i}_winner" for i in (1, 2, 3, 4)),
                          "1h_winner", "game_winner_regulation"]]
    hq = np.stack([X[f"{h}|q{i}"] for i in (1, 2, 3, 4)], 1)
    aq = np.stack([X[f"{a}|q{i}"] for i in (1, 2, 3, 4)], 1)
    series = {f"{h}_points": X[f"{h}|pts"], f"{a}_points": X[f"{a}|pts"], "total_points": X[f"{h}|pts"] + X[f"{a}|pts"],
              "home_margin": X[f"{h}|pts"] - X[f"{a}|pts"], f"{h}_1h_points": hq[:, :2].sum(1), f"{a}_1h_points": aq[:, :2].sum(1)}
    for i in range(4):
        series[f"{h}_q{i+1}_points"], series[f"{a}_q{i+1}_points"] = hq[:, i], aq[:, i]
    for k, v in series.items():
        lp = []
        if k == "total_points" and "total" in lines:
            lp = E.line_probs(v, lines["total"]["lines"])
        if k == "home_margin" and "spread" in lines:   # book spread is quoted for sides[0]
            s0 = lines["spread"]["sides"][0]
            lp = [dict(book=L["book"], line=L["line"], side=s0,
                       p_cover=round(float(((v if s0 == h else -v) + L["line"] > 0).mean()), 5),
                       p_push=round(float(((v if s0 == h else -v) + L["line"] == 0).mean()), 5)) for L in lines["spread"]["lines"]]
        recs.append(dict(player_id=None, market=k, distribution=E.summarize(v), line_probabilities=lp))
    def wl(x, y):
        return dict(home=round(float((x > y).mean()), 5), away=round(float((x < y).mean()), 5), tie=round(float((x == y).mean()), 5))
    for i in range(4):
        recs.append(dict(player_id=None, market=f"q{i+1}_winner", distribution=wl(hq[:, i], aq[:, i]), line_probabilities=[]))
    recs.append(dict(player_id=None, market="1h_winner", distribution=wl(hq[:, :2].sum(1), aq[:, :2].sum(1)), line_probabilities=[]))
    recs.append(dict(player_id=None, market="game_winner_regulation", distribution=wl(X[f"{h}|pts"], X[f"{a}|pts"]),
                     line_probabilities=[], note="regulation only; no overtime simulated"))
    return recs


def _calib_status(method: str, market: str, calib: dict | None, is_residual: bool) -> str:
    """After defensive integration, never inherit prior VALIDATED labels."""
    if is_residual:
        base = "RESIDUAL_EXPERIMENTAL_UNVALIDATED"
    elif method != "bias":
        return "NOT_APPLICABLE"
    else:
        prior = (calib or {}).get("markets", {}).get(market, {}).get("status", "UNCALIBRATED_MARKET_PASSTHROUGH")
        base = "EXPERIMENTAL_UNVALIDATED_DEFENSE_CHANGED"
        if prior:
            base = f"{base}|prior={prior}"
    return base


def _unconditional_from_cells(method_result: dict, key_series_fn) -> list:
    """Mixture of scenario-conditional draws weighted by actual scenario frequencies."""
    cells = method_result.get("cells") or {}
    freq = method_result.get("scenario_frequency") or {}
    if not cells or not freq:
        return []
    bags = {}
    for s, cell in cells.items():
        X = cell.get("X") or {}
        w = float(freq.get(s, 0.0))
        if not X or w <= 0:
            continue
        series = key_series_fn(X)
        for k, v in series.items():
            bags.setdefault(k, []).append((w, np.asarray(v)))
    out = []
    for k, parts in bags.items():
        chunks = []
        total_w = sum(w for w, _ in parts) or 1.0
        for w, arr in parts:
            take = max(int(round(len(arr) * (w / total_w))), 1)
            chunks.append(arr[:take].astype(np.float64))      # copy only what is kept
        mix = np.concatenate(chunks) if chunks else np.zeros(1)
        player_id, market = k if isinstance(k, tuple) else (None, k)
        out.append(dict(player_id=player_id, market=market, distribution=E.summarize(mix),
                        draws=mix, scenario="unconditional", scenario_frequency=freq,
                        note="mixture of exhaustive scenarios weighted by acceptance frequencies"))
    return out


def apply_personnel(cfg: dict, scen: dict | None) -> dict:
    """Opt-in personnel scenario (research): {"label", "exclude_add": [gsis], "workload": {gsis: {"carry": r, "target": r}},
    "evidence": [...]}. None -> cfg unchanged (production default). Inactive players are excluded outright."""
    if not scen:
        return cfg
    cfg = dict(cfg)
    cfg["exclude"] = sorted(set(cfg.get("exclude", ())) | set(scen.get("exclude_add", ())))
    cfg["returning"] = sorted(set(cfg.get("returning", ())) - set(cfg["exclude"]))
    if scen.get("starter_qbs"):   # conditional QB branch: {team: name}, with {team: gsis} in starter_qb_ids
        cfg["starter_qbs"] = {**cfg.get("starter_qbs", {}), **scen["starter_qbs"]}
        ids = dict(cfg.get("starter_qb_ids") or {})
        for team in scen["starter_qbs"]:   # a name override never keeps the board's stable id for another player
            sid = (scen.get("starter_qb_ids") or {}).get(team)
            if sid:
                ids[team] = sid
            else:
                ids.pop(team, None)
        cfg["starter_qb_ids"] = ids
    wl = {k: v for k, v in (scen.get("workload") or {}).items() if k not in cfg["exclude"]}
    if wl:
        cfg["workload"] = wl
    cfg["personnel_scenario"] = {"label": scen.get("label"), "exclude_add": sorted(scen.get("exclude_add", ())),
                                 "workload": wl, "starter_qbs": scen.get("starter_qbs") or {},
                                 "evidence": scen.get("evidence", [])}
    if scen.get("ledger_fingerprint"):
        cfg["personnel_scenario"]["ledger_fingerprint"] = scen["ledger_fingerprint"]
        cfg["personnel_scenario"]["ledger_as_of"] = scen["ledger_as_of"]
    return cfg


def release_memory():
    """Hand freed memory back to the system. Without this Linux keeps about 450 MB of finished draws set aside. No effect elsewhere."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def simulate_game(game_id: str, n: int = 100_000, seed: int = 20261129, methods=E.METHODS, scenarios=E.SCENARIOS,
                  batch: int = 100_000, log=print, include_residual: bool = True,
                  as_of: str | None = None, qb_scenario_file: str | None = None,
                  lesson_recall: dict | None = None, require_lesson_recall: bool = False,
                  forecast_at: str | None = None, kickoff: str | None = None,
                  require_official_kickoff: bool = False, paired_archive_path=None, personnel: dict | None = None,
                  ghost6_recall_mode: str | None = None, ghost6_recall_receipt: dict | None = None,
                  ghost6_recall_out_dir: str | None = None,
                  roster_snapshot: str | None = None, manifest: dict | None = None,
                  replay: IM.ReplayInputs | None = None) -> dict:
    if require_lesson_recall and replay is not None:
        raise IM.InputManifestError("REPLAY_NOT_ALLOWED_IN_PRODUCTION", replay.label)
    # Enforce Ghost6 recall at the shared callable boundary, not only in the CLI wrapper.
    from ghost6.core import BlockedError
    from ghost6.recall import allowed as ghost6_allowed, default_mode as ghost6_default_mode, guard as ghost6_guard
    recall_mode = ghost6_recall_mode or ghost6_default_mode()
    if ghost6_recall_receipt is None:
        receipts = ghost6_guard("sim_v7.cli.simulate_game", [game_id], as_of,
                                out_dir=ghost6_recall_out_dir, mode=recall_mode)
        ghost6_recall_receipt = receipts[0]
    if ghost6_recall_receipt.get("game_id") != game_id:
        raise BlockedError("Ghost6 recall receipt game_id does not match requested simulation")
    if game_id not in ghost6_allowed([ghost6_recall_receipt], mode=recall_mode):
        raise BlockedError(f"Ghost6 mandatory recall blocked {game_id}: {ghost6_recall_receipt.get('blockers', [])}")
    config_options = {}
    archive_cells = []
    if paired_archive_path is not None:
        if not require_lesson_recall:
            raise ValueError("paired archival requires protected pregame simulation")
        from . import paired_archive

        code_sha = paired_archive.clean_revision(D.REPO)
    if require_lesson_recall:
        from engines.autonomous_learning import stamp
        from .lesson_gate import require_game_recall, validate_operational_board
        require_game_recall(lesson_recall, game_id=game_id, forecast_at=forecast_at, kickoff=kickoff)
        if as_of is not None and stamp(as_of) != stamp(forecast_at):
            raise ValueError("simulation as-of differs from the lesson recall forecast time")
        as_of = forecast_at
        config_options["_validate_board"] = lambda b: validate_operational_board(
            b, repo=D.REPO, game_id=game_id, forecast_at=forecast_at, kickoff=kickoff,
            require_official=require_official_kickoff)
    if manifest is not None and as_of is None:
        as_of = manifest.get("as_of")
    config_options |= {k: v for k, v in (("roster_snapshot", roster_snapshot), ("manifest", manifest),
                                         ("replay", replay)) if v is not None}
    t0 = time.time()
    cfg, board = game_config(game_id, as_of=as_of, qb_scenario_file=qb_scenario_file, **config_options)
    scenario = (personnel or {}).get(game_id)
    if scenario and "ledger_snapshot" in scenario:
        from personnel.scenario_adapter import scenario_from_snapshot
        scenario = dict(scenario)
        snapshot = scenario.pop("ledger_snapshot")
        scenario = scenario_from_snapshot(snapshot, scenario, {cfg["home"], cfg["away"]},
                                          as_of or datetime.now(timezone.utc).isoformat(),
                                          (board.get("weather") or {}).get("kickoff_utc"))
    cfg = apply_personnel(cfg, scenario)
    draw_receipts = None
    if require_lesson_recall:
        from .lesson_draw import draw_for, recall_defenses
        from .lesson_gate import LEDGER
        _doc, draw_receipts, feats = recall_defenses(
            game_id, forecast_at, kickoff, LEDGER,
            require_validated_activation=require_official_kickoff,
        )
        cfg["lesson_draw"] = draw_for(draw_receipts, feats)
        cfg["shared_intelligence_recall"] = {"lesson_recall": lesson_recall, "forecast_at": forecast_at,
                                              "kickoff": kickoff}
    calib = load_calib()
    calib_gate=CG.calibration_eligibility(calib,E.ENGINE_VERSION,
        kickoff_utc=kickoff if require_lesson_recall else (board.get("weather") or {}).get("kickoff_utc"))
    if require_lesson_recall:
        calib_gate = CG.operational_bias_eligibility(calib, calib_gate, forecast_at=forecast_at)
    bias_refused = require_lesson_recall and not calib_gate["eligible"]
    # Protected route with no eligible artifact: run Bias as an explicit identity (no-op) map instead of
    # dropping every Bias cell. The legacy map is never applied; eligibility and acceptance are unchanged.
    bias_resolution = (CC.resolve_protected_bias(calib, calib_gate, E.ENGINE_VERSION)
                       if require_lesson_recall else None)
    bias_identity = bool(bias_refused and bias_resolution and bias_resolution["identity_fallback"])
    run_calib = bias_resolution["run_artifact"] if bias_identity else (None if bias_refused else calib)
    # One method at a time, and its draws are dropped once its records are written. Holding all three needed 2.2 GB and
    # Render allows 2. Every method has its own seed, so the numbers are the same as when they ran together.
    def run_methods(some):
        return E.run_cells(cfg, some, scenarios, n=n, seed=seed, batch=batch, calib=run_calib, log=log,
                           calibration_eligible=calib_gate["eligible"], include_residual=include_residual)
    run = run_methods(())
    ctxs = run["ctxs"]
    lines = book_lines(board, ctxs)
    from .weather_context import build_weather_context
    weather_context = build_weather_context(board)
    input_hash = D.context_hash(cfg, {t: c.game_ids for t, c in ctxs.items()}, E.ENGINE_VERSION,
                                (calib or {}).get("as_of"), "defense_v1", "opportunity_v6", "share_gauge_v1", "last_five_v1", "ensemble_v1",
                                "game_trigger_v1", weather_context["forecast_sha256"])
    names = {gs: (nm, c.team, pos) for c in ctxs.values() for gs, nm, pos in zip(c.players.gsis, c.players.name, c.players.pos)}
    records = []
    residual_records = []
    unconditional_records = []
    unconditional_draws = {}
    for method in methods:
        part = run_methods((method,))
        R = run["results"][method] = part["results"][method]
        if method == "gr":
            run["gr_board_inputs"] = part.get("gr_board_inputs")
        if "cells" not in R:
            for s in list(scenarios) + ([E.RESIDUAL_SCENARIO] if include_residual else []):
                records.append(dict(game_id=game_id, player_id=None, market="*", method=method, scenario=s, trial_count=0,
                                    seed=None, distribution=None, line_probabilities=[], calibration_status="MISSING",
                                    input_hash=input_hash, source_cutoff=cfg["cutoff"],
                                    execution_status=("REFUSED_INELIGIBLE_CALIBRATION_ARTIFACT"
                                                      if method == "bias" and bias_refused and calib and not bias_identity
                                                      else R["execution_status"])))
            continue
        exact_scores = "OK"
        skill_ids = [gs for ctx in ctxs.values() for gs, role in zip(ctx.players.gsis, ctx.players.role)
                     if role != "QB"]
        for s, cell in R["cells"].items():
            X = cell["X"]
            score_status = _exact_team_score_status(X, cfg)
            if exact_scores == "OK" and score_status != "OK" and (R.get("scenario_frequency") or {}).get(s, 0) > 0:
                exact_scores = score_status
            is_res = bool(cell.get("is_residual"))
            common = dict(game_id=game_id, method=method, scenario=s, trial_count=cell["trial_count"], seed=R["seed"],
                          input_hash=input_hash, source_cutoff=cfg["cutoff"], execution_status=cell["execution_status"],
                          scenario_acceptance_rate=cell["acceptance_rate"], raw_trials_generated=R["raw_trials"],
                          scenario_frequency=(R.get("scenario_frequency") or {}).get(s),
                          is_residual=is_res)
            bucket = residual_records if is_res else records
            for r in _game_records(X, cfg, run["fav"], run["dog"], lines):
                cs = _calib_status(method, r["market"], calib, is_res)
                bucket.append({**common, **r, "calibration_status": cs})
            if not X:
                continue
            if paired_archive_path is not None and cell["execution_status"] == "OK" and score_status == "OK":
                archive_cells.append((method, s, R["seed"], {
                    gs: (X[f"{gs}|rushyds"], X[f"{gs}|recyds"]) for gs in skill_ids
                }))
            for ctx in ctxs.values():
                for (gs, mk), v in _player_series(X, ctx).items():
                    cs = _calib_status(method, mk, calib, is_res)
                    nm, team, pos = names[gs]
                    bucket.append(dict(common, player_id=gs, player_name=nm, team=team, position=pos, market=mk,
                                       distribution=E.summarize(v), line_probabilities=E.line_probs(v, lines.get((gs, mk), [])),
                                       calibration_status=cs))
        def series_fn(X):
            out = {}
            h, a = cfg["home"], cfg["away"]
            if exact_scores == "OK":
                out[f"{h}_points"] = X[f"{h}|pts"]
                out[f"{a}_points"] = X[f"{a}|pts"]
                out["total_points"] = X[f"{h}|pts"] + X[f"{a}|pts"]
                out["home_margin"] = X[f"{h}|pts"] - X[f"{a}|pts"]
            for ctx in ctxs.values():
                for (gs, mk), v in _player_series(X, ctx).items():
                    out[(gs, mk)] = v
            return out
        if exact_scores != "OK":
            for mk in (f"{cfg['home']}_points", f"{cfg['away']}_points", "total_points", "home_margin"):
                unconditional_records.append(dict(game_id=game_id, player_id=None, market=mk,
                    method=method, scenario="unconditional", seed=R["seed"], input_hash=input_hash,
                    source_cutoff=cfg["cutoff"], trial_count=sum(c["trial_count"] for c in R["cells"].values()),
                    execution_status=exact_scores, distribution=None, line_probabilities=[],
                    calibration_status="EXPERIMENTAL_UNVALIDATED_DEFENSE_CHANGED"))
        unconditional_components = {}
        archive_unconditional = (paired_archive_path is not None and include_residual and exact_scores == "OK"
                                 and all(cell["execution_status"] == "OK" for cell in R["cells"].values()))
        for u in _unconditional_from_cells(R, series_fn):
            pid = u.get("player_id")
            mk = u["market"]
            draws = u.pop("draws", None)
            if draws is not None and pid is not None:
                unconditional_draws.setdefault(method, {})[(pid, mk)] = draws
            if archive_unconditional and pid in skill_ids and mk in ("rush_yds", "rec_yds"):
                unconditional_components.setdefault(pid, {})[mk] = draws
            lp = []
            if draws is not None and pid is not None:
                lp = E.line_probs(draws, lines.get((pid, mk), []))
            elif draws is not None and exact_scores == "OK" and mk == "total_points" and "total" in lines:
                lp = E.line_probs(draws, lines["total"]["lines"])
            row = dict(game_id=game_id, method=method, scenario="unconditional",
                       trial_count=len(draws),
                       seed=R["seed"], input_hash=input_hash, source_cutoff=cfg["cutoff"],
                       execution_status="OK", distribution=u["distribution"],
                       line_probabilities=lp,
                       calibration_status="EXPERIMENTAL_UNVALIDATED_DEFENSE_CHANGED",
                       scenario_frequency=R.get("scenario_frequency"),
                       note=u.get("note"))
            # Pre-register actual simulation-draw probabilities at fixed research
            # thresholds. Never infer hit rates from quantile summaries or books.
            if draws is not None and pid is not None:
                from .prospective import threshold_probs
                row["audit_threshold_probabilities"] = threshold_probs(mk, draws)
            if pid:
                nm, team, pos = names[pid]
                row.update(player_id=pid, player_name=nm, team=team, position=pos, market=mk)
            else:
                row.update(player_id=None, market=mk)

            unconditional_records.append(row)
        if unconditional_components:
            archive_cells.append((method, "unconditional", R["seed"], {
                gs: (parts["rush_yds"], parts["rec_yds"]) for gs, parts in unconditional_components.items()
            }))
        for cell in R["cells"].values():
            cell["X"] = X = None
        release_memory()
    ensemble_records = ENS.records(unconditional_draws, ctxs, lines, cfg["cutoff"],
                                   dict(game_id=game_id, input_hash=input_hash, source_cutoff=cfg["cutoff"],
                                        execution_status="OK"))
    # Actual sportsbook prices are measured per book/market/line; research
    # values must not be described as validated edges before a true holdout.
    price_comparison=BP.evaluate(board,game_id,unconditional_records+ensemble_records,
                                 calibrated=calib_gate["eligible"])
    matchup_report = MI.build(board, cutoff=cfg["cutoff"])
    meta = dict(engine=E.ENGINE_VERSION, matchup_intelligence=matchup_report,
                matchup_intelligence_gate=matchup_report["gate"],
                weather_execution=weather_context,
                input_manifest=cfg.get("input_manifest"), market_input=cfg.get("market_input"),
                personnel_receipts=cfg.get("personnel_receipts"),
                gr_board_inputs=run.get("gr_board_inputs") or {"status": "OFF"},
                not_original_sim_v6=True, game=cfg, fav=run["fav"],
                methods={m: run["results"][m].get("seconds") for m in methods},
                players={t: c.players.to_dict("records") for t, c in ctxs.items()},
                history_games={t: c.game_ids for t, c in ctxs.items()},
                probability_calibration_gate=calib_gate,
                sportsbook_price_comparison=price_comparison,
                bias_reweighting_mode=("MATCHING_ENGINE_JOINT_PIT" if calib_gate["eligible"]
                                       else CC.IDENTITY_MODE if bias_identity
                                       else "REFUSED_UNVALIDATED_ARTIFACT" if bias_refused
                                       else "LEGACY_EXPERIMENTAL_JOINT_SENSITIVITY"),
                bias_calibration_compatibility=(bias_resolution["provenance"] if bias_resolution else None),
                calibration_artifact=dict(file=os.path.relpath(CALIB_FILE, D.REPO), as_of=(calib or {}).get("as_of"),
                                          K=(calib or {}).get("K_selected"),
                                          status_after_defense="EXPERIMENTAL_UNVALIDATED_VERSION_AND_FEATURE_MISMATCH",
                                          note="prior holdout labels not inherited after defensive integration") if calib else None,
                defensive_integration={t: {
                    "status": p.get("status"),
                    "integration": p.get("integration"),
                    "calibration_status": p.get("calibration_status"),
                    "scramble_status": (p.get("scramble") or {}).get("status"),
                    "coverage_alloc_status": (p.get("coverage_allocation") or {}).get("status"),
                    "sharp_status": (p.get("sharp_defense") or {}).get("status"),
                    "charting": ((p.get("coverage_allocation") or {}).get("charting")),
                    "opportunity": {"status": (p.get("opportunity") or {}).get("status"),
                                    "receivers": len((p.get("opportunity") or {}).get("receivers") or {}),
                                    "rushers": len((p.get("opportunity") or {}).get("rushers") or {}),
                                    "source_cutoff": (p.get("opportunity") or {}).get("source_cutoff")},
                } for t, p in (cfg.get("defensive_profiles") or {}).items()},
                provenance=D.provenance(), runtime_seconds=round(time.time() - t0, 2),
                status="RESEARCH_ONLY_NOT_PROJECTION_READY",
                scenario_definitions={"favorite_controls": "fav leads at half and wins by >=10",
                                      "competitive": "|half margin|<=6 and |final margin|<=7",
                                      "underdog_chases": "dog trails by >=7 at half and final fav margin <10",
                                      "residual": "exhaustive complement of the three primary scripts",
                                      "unconditional": "mixture weighted by actual scenario frequencies"},
                scenario_frequency_by_method={m: run["results"][m].get("scenario_frequency")
                                              for m in methods if "cells" in run["results"][m]},
                ghost6_recall=ghost6_recall_receipt,
                execution_class=("AUDIT_ONLY" if recall_mode == "audit" else "RESEARCH_ONLY"),
                production_eligible=False)
    MI.attach_recalled_research(matchup_report, ghost6_recall_receipt, cfg["home"], cfg["away"])
    MI.attach_sim_projections(matchup_report, unconditional_records, ctxs)
    advanced={}
    for team,ctx in ctxs.items():
        qb_rows=ctx.players[ctx.players.role=="QB"]
        qb_id=str(qb_rows.iloc[0].gsis) if len(qb_rows) else None
        receiver_ids=[str(row.gsis) for row in ctx.players.itertuples(index=False)
                      if row.role!="QB"]
        advanced[team]=AS.team_intelligence(board,team,qb_id,receiver_ids,cutoff_week=IM.input_week(board))
        if team in matchup_report["sides"]:
            matchup_report["sides"][team]["advanced_sources"]=advanced[team]
    meta["advanced_scouting"]=advanced
    # Conditional market tendencies must be calculated strictly from previous
    # completed seasons. This is research evidence, NOT a calibrated feature
    # adjustment to the current simulator.
    from . import historical_market_priors as HP
    from . import market_clv_archive as MCA
    meta["historical_market_trends"] = HP.load(forecast_season=int(cfg.get("season",2026)))
    meta["historical_market_trends_recent3"] = HP.load(forecast_season=int(cfg.get("season",2026)),lookback_seasons=3)
    meta["pregame_book_snapshot"] = {
        "status":"CAPTURED_SOURCE_ONLY_NOT_VERIFIED_CLOSE",
        "quotes":len(MCA.board_quotes(board)),
        "source_retrieved_utc":(board.get("books") or {}).get("retrieved_utc"),
        "opening_line_verified":False,"closing_line_verified":False,
        "tickets_handle":"MISSING_VERIFIED_SOURCE",
        "clv_grade":"NOT_AVAILABLE_UNTIL_SAME_BOOK_CLOSING_QUOTE",
        "policy":"Historical trend rates do not enter V7.3 simulations until independent holdout calibration."
    }
    from . import orchestrator_checks as OC
    from . import ngs_route_matchups as NGS_ROUTES
    meta["ngs_route_matchups"] = NGS_ROUTES.build(board)
    from . import qb_disruption_targets as QB_DISRUPTION
    meta["qb_disruption_targets"] = QB_DISRUPTION.from_repo(game_id,board)
    from . import ftn_blitz_target_profiles as FTN
    meta["ftn_blitz_target_profiles"] = FTN.build(game_id,board)
    meta["orchestrator_trigger"] = OC.build(board, ctxs, matchup_report, ftn_profile=meta["ftn_blitz_target_profiles"])
    if require_lesson_recall:
        meta["lesson_recall"] = lesson_recall
        meta["lesson_draw"] = cfg.get("lesson_draw")
        meta["lesson_draw_recall"] = draw_receipts
        meta["shared_intelligence"] = run.get("shared_intelligence")
        meta["projection_ready"] = False
    if paired_archive_path is not None:
        meta["paired_archive"] = paired_archive.write(
            paired_archive_path, game_id=game_id, forecast_at=forecast_at, kickoff=kickoff,
            source_cutoff=cfg["cutoff"], input_hash=input_hash, code_sha=code_sha, cells=archive_cells,
        )
    meta["projection_ready"] = False
    if bias_identity:
        for rec in records + residual_records + unconditional_records:
            if rec.get("method") == "bias":
                rec["calibration_status"] = CC.IDENTITY_STATUS
    return dict(meta=meta, records=records, residual_records=residual_records,
                unconditional_records=unconditional_records, ensemble_records=ensemble_records)


def write_refusal(game_id: str, error: Exception, out_dir: str, as_of: str | None) -> str:
    """A game that cannot run leaves its reason on disk, so a missing output is never mistaken for a skipped one."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{game_id}.refusal.json")
    with open(path, "w") as f:
        json.dump({"schema": "sim-v7-refusal/1", "game_id": game_id, "status": "REFUSED", "as_of": as_of,
                   "code": getattr(error, "code", type(error).__name__), "detail": str(error),
                   "projection_ready": False}, f, indent=2)
    return path


def write(doc: dict, out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    gid = doc["meta"]["game"]["game_id"]
    p = os.path.join(out_dir, f"{gid}.sim_v7.json")
    with open(p, "w") as f:
        json.dump(doc, f, default=float)
    with open(os.path.join(out_dir, f"{gid}.personnel_receipts.json"), "w") as f:
        json.dump(doc["meta"].get("personnel_receipts"), f, indent=2, default=str)
    # Always save bookmaker evidence beside the model output for provenance.
    price_path=os.path.join(out_dir, f"{gid}.fanduel_draftkings_prices.json")
    with open(price_path,"w") as f:
        json.dump(doc["meta"]["sportsbook_price_comparison"],f,indent=2,default=float)
    # Matchup explanations are traceable to the same pregame board.
    mp = os.path.join(out_dir, f"{gid}.matchup.md")
    with open(mp, "w") as f:
        f.write(MI.markdown(doc["meta"]["matchup_intelligence"]))
        from . import ngs_route_matchups as NGS_ROUTES
        f.write(NGS_ROUTES.markdown(doc["meta"]["ngs_route_matchups"]))
        from . import qb_disruption_targets as QB_DISRUPTION
        f.write(QB_DISRUPTION.markdown(doc["meta"]["qb_disruption_targets"]))
        from . import ftn_blitz_target_profiles as FTN
        f.write(FTN.markdown(doc["meta"]["ftn_blitz_target_profiles"]))
    # Residual + unconditional kept beside primary artifact for Sunday receipts
    if doc.get("residual_records") is not None:
        rp = os.path.join(out_dir, f"{gid}.sim_v7.residual.json")
        with open(rp, "w") as f:
            json.dump({"meta": doc["meta"], "residual_records": doc["residual_records"],
                       "unconditional_records": doc.get("unconditional_records", [])}, f, default=float)
    # Rico t580u: every game run also emits the receiver/TE breakdown (receiver_breakdown.{csv,json,md}) beside the
    # sim output and appends its markdown to <gid>.matchup.md. Observational only: it never changes records, gates or
    # projection_ready. Fail-soft: a missing hook or input is written down as MISSING, never filled in.
    _receiver_breakdown(doc, out_dir, mp)
    return p


RECEIVER_HOOKS = ("engines.sim_v7.receiver_breakdown", "tools.receiver_breakdown")


def _receiver_breakdown(doc: dict, out_dir: str, matchup_md: str | None) -> dict:
    import importlib
    gid = doc["meta"]["game"]["game_id"]
    status = {"schema": "receiver-breakdown-hook/1", "game_id": gid, "projection_ready": False}
    mod = None
    for name in RECEIVER_HOOKS:
        try:
            mod = importlib.import_module(name)
            status["hook"] = name
            break
        except ImportError:
            continue
    if mod is None or not hasattr(mod, "emit"):
        status.update(status="MISSING", reason="receiver breakdown hook not installed (" + ", ".join(RECEIVER_HOOKS) + ")")
    else:
        try:
            res = mod.emit(doc, out_dir) or {}
            status.update(status=res.get("status", "OK"), files=res.get("files", []), rows=res.get("rows"))
            md = res.get("markdown")
            if md and matchup_md:
                with open(matchup_md, "a") as f:
                    f.write("\n\n" + md)
        except Exception as ex:  # never let the breakdown break the sim run
            status.update(status="FAILED", reason=repr(ex))
    if status["status"] != "OK" and matchup_md:
        with open(matchup_md, "a") as f:
            f.write(f"\n\n## Receiver/TE breakdown\n\n{status['status']}: {status.get('reason', '')}\n")
    with open(os.path.join(out_dir, f"{gid}.receiver_breakdown.status.json"), "w") as f:
        json.dump(status, f, indent=1)
    return status


def acceptance_receipt(doc: dict, n_required: int = 100_000) -> dict:
    """Sunday-stack receipt: 3 methods x 3 primary scenarios x n_required, residual separate."""
    if type(n_required) is not int or n_required <= 0:
        raise ValueError("required accepted trials must be a positive integer")
    meta = doc.get("meta") or {}
    game_id = (meta.get("game") or {}).get("game_id")
    gate = meta.get("probability_calibration_gate") or {}
    bias_eligible = (gate.get("eligible") is True
                     and meta.get("bias_reweighting_mode") == "MATCHING_ENGINE_JOINT_PIT"
                     and gate.get("engine") == gate.get("artifact_engine") == meta.get("engine")
                     and bool(meta.get("engine")))
    primary = {}
    refusals = {}
    residual = {}
    for r in doc.get("records") or []:
        key = (r.get("method"), r.get("scenario"))
        if r.get("market") == "total_points":
            primary.setdefault(key, []).append(r)
        elif r.get("market") == "*" and str(r.get("execution_status", "")).startswith("REFUSED"):
            refusals[key] = r["execution_status"]
    for r in doc.get("residual_records") or []:
        if r.get("market") != "total_points":
            continue
        residual[(r["method"], r["scenario"])] = r
    expected_keys = [(m, s) for m in E.METHODS for s in E.PRIMARY_SCENARIOS]
    hashes = {r.get("input_hash") for key in expected_keys for r in primary.get(key, [])}
    cutoffs = {r.get("source_cutoff") for key in expected_keys for r in primary.get(key, [])}
    cells = []
    for m, s in expected_keys:
        rows = primary.get((m, s), [])
        row = rows[0] if len(rows) == 1 else {}
        trials = row.get("trial_count", 0)
        status = row.get("execution_status", refusals.get((m, s), "MISSING"))
        if len(rows) > 1:
            status = "REFUSED_DUPLICATE_PRIMARY_CELL"
        elif row and (m, s) in refusals:
            status = "REFUSED_CONTRADICTORY_PRIMARY_CELL"
        elif status == "OK":
            if type(trials) is not int or trials != n_required:
                status = "REFUSED_WRONG_ACCEPTED_TRIAL_COUNT"
            elif (not game_id or row.get("game_id") != game_id or row.get("player_id") is not None
                  or row.get("is_residual") is not False):
                status = "REFUSED_WRONG_PRIMARY_CELL_SCOPE"
            elif (len(hashes) != 1 or not row.get("input_hash")
                  or len(cutoffs) != 1 or not row.get("source_cutoff")):
                status = "REFUSED_INCONSISTENT_PRIMARY_CELL_INPUTS"
            elif (type(row.get("seed")) is not int
                  or type(row.get("raw_trials_generated")) is not int
                  or row["raw_trials_generated"] < trials
                  or not row.get("distribution")):
                status = "REFUSED_MISSING_PRIMARY_CELL_EVIDENCE"
            elif m == "bias" and not bias_eligible:
                status = "REFUSED_BIAS_NOT_CALIBRATED"
        cells.append(dict(method=m, scenario=s, trial_count=trials, status=status,
                          acceptance_rate=row.get("scenario_acceptance_rate")))
    ok = all(c["status"] == "OK" for c in cells)
    res_cells = []
    for m in E.METHODS:
        row = residual.get((m, E.RESIDUAL_SCENARIO))
        res_cells.append(dict(method=m, scenario=E.RESIDUAL_SCENARIO,
                              trial_count=(row or {}).get("trial_count", 0),
                              status=(row or {}).get("execution_status", "MISSING"),
                              acceptance_rate=(row or {}).get("scenario_acceptance_rate")))
    return {
        "schema": "sim-v7-acceptance-receipt/1",
        "engine_id": "sim_v7",
        "engine_version": doc.get("meta", {}).get("engine"),
        "entrypoint": "engines.sim_v7.cli:simulate_game",
        "not_original_sim_v6": True,
        "projection_ready": False,
        "fallback_used": False,
        "status": "EXECUTED" if ok else "PARTIAL",
        "trials_required_per_primary_cell": n_required,
        "primary_cells_required": 9,
        "primary_cells": cells,
        "residual_cells": res_cells,
        "scenario_frequency_by_method": doc.get("meta", {}).get("scenario_frequency_by_method"),
        "defensive_integration": doc.get("meta", {}).get("defensive_integration"),
        "calibration": doc.get("meta", {}).get("calibration_artifact"),
        "input_hash": next(iter(hashes)) if len(hashes) == 1 else None,
        "source_cutoff": next(iter(cutoffs)) if len(cutoffs) == 1 else None,
        "game_id": game_id,
        "runtime_seconds": doc.get("meta", {}).get("runtime_seconds"),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--game", action="append")
    r.add_argument("--slate", help="YYYY-MM-DD: every dashboard board with that date")
    r.add_argument("--n", type=int, default=100_000)
    r.add_argument("--seed", type=int, default=20261129)
    r.add_argument("--out", required=True)
    r.add_argument("--input-manifest", help="manifest file, or directory of <game_id>.input_manifest.json (required; "
                                            "build with python3 -m tools.build_input_manifest)")
    r.add_argument("--cutoff", help="first date NOT used by any input; must match the manifest")
    r.add_argument("--as-of", help="UTC/offset forecast time; must match the manifest (default: the manifest's)")
    r.add_argument("--roster-snapshot", help="archived nflverse parquet bound to board hash and pregame cutoff")
    r.add_argument("--qb-scenario-file", help="locked per-configuration QB evidence and conditional selection JSON")
    r.add_argument("--personnel", help="opt-in research scenario JSON {game_id: {label, exclude_add, workload, starter_qbs, evidence}}")
    r.add_argument("--intelligence-run", help="run folder holding the verified pre-projection chain; without it the result can never be certified")
    r.add_argument("--archive-paired-draws", action="store_true", help="write immutable paired Parquet draws")
    s = sp.add_parser("smoke")
    s.add_argument("--game", default="2026_12_NO_CIN")
    a = ap.parse_args(argv)
    if a.cmd == "smoke":
        # Pin as_of: it feeds input_hash, so two unpinned runs always differed by wall-clock time only.
        pinned = datetime.now(timezone.utc).isoformat()
        d1 = simulate_game(a.game, n=2000, seed=1, batch=10_000, log=lambda *_: None,
                           ghost6_recall_mode="audit", as_of=pinned, replay=IM.WEEK12_REPLAY)
        d2 = simulate_game(a.game, n=2000, seed=1, batch=10_000, log=lambda *_: None,
                           ghost6_recall_mode="audit", as_of=pinned, replay=IM.WEEK12_REPLAY)
        same = json.dumps(d1["records"], default=float) == json.dumps(d2["records"], default=float)
        print(json.dumps(dict(deterministic=same, records=len(d1["records"])), indent=1))
        return 0 if same else 1
    games = list(a.game or [])
    if a.slate:
        for f in sorted(glob.glob(os.path.join(D.REPO, "dashboard", "data", "2026_*.json"))):
            try:
                if json.load(open(f))["game"]["date"] == a.slate:
                    games.append(os.path.basename(f)[:-5])
            except Exception:
                pass
    games = list(dict.fromkeys(games))
    chain = {"status": "NOT_SUPPLIED", "protected_certification": "BLOCKED", "why": "simulated outside the mandatory intelligence chain; research only"}
    if a.intelligence_run:
        from engines.intelligence.contract import IntelligenceGateError
        from engines.intelligence.pipeline import require_ready_for_simulation
        try:
            if len(games) != 1:
                raise IntelligenceGateError("one intelligence run covers one game")
            chain = require_ready_for_simulation(a.intelligence_run, games[0], a.as_of)
        except IntelligenceGateError as ex:
            print(f"REFUSED INTELLIGENCE_GATE_BLOCKED {ex}", file=sys.stderr)
            return 2
    if not games:
        print('No games selected', file=sys.stderr)
        return 2
    try:
        manifests = {gid: IM.load(a.input_manifest, gid) for gid in games}
        times = {m.get("as_of") for m in manifests.values()}
        if a.as_of is None:
            if len(times) != 1:
                raise IM.InputManifestError("MANIFEST_AS_OF_MISMATCH", "the slate's manifests have different times")
            a.as_of = times.pop()
        if chain.get("evidence_cutoff", a.as_of) != a.as_of:
            raise IM.InputManifestError("INTELLIGENCE_TIME_MISMATCH", f"chain cutoff {chain['evidence_cutoff']} is not {a.as_of}")
        for gid, m in manifests.items():
            if a.cutoff and a.cutoff != m.get("cutoff"):
                raise IM.InputManifestError("MANIFEST_CUTOFF_MISMATCH", f"{gid}: {m.get('cutoff')} is not {a.cutoff}")
    except IM.InputManifestError as ex:
        print(f"REFUSED {ex}", file=sys.stderr)
        return 2
    # Mandatory Ghost6 recall: a receipt per game in <out>/ghost6_recall/; BLOCKED games are not simulated.
    from ghost6.recall import allowed, guard
    games = allowed(guard("sim_v7.cli.run", games, a.as_of, out_dir=a.out))
    if not games:
        print('Every selected game is BLOCKED by mandatory recall (see ghost6_recall receipts)', file=sys.stderr)
        return 3
    failed = False
    for gid in games:
        t0 = time.time()
        try:
            pers = json.load(open(a.personnel)) if getattr(a, "personnel", None) else None
            from .lesson_gate import receipt_for_board
            board_path = os.path.join(D.REPO, "dashboard", "data", f"{gid}.json")
            if not os.path.isfile(board_path):
                raise FileNotFoundError(f"pregame board missing: {board_path}")
            with open(board_path) as board_file:
                board = json.load(board_file)
            receipt, forecast_at, kickoff = receipt_for_board(
                gid, board, a.as_of, repo=D.REPO)
            ghost6_receipts = guard("sim_v7.cli.run", [gid], a.as_of, out_dir=a.out)
            ghost6_receipt = ghost6_receipts[0]
            doc = simulate_game(gid, n=a.n, seed=a.seed, log=lambda m: print(m, flush=True),
                                as_of=a.as_of, qb_scenario_file=a.qb_scenario_file, roster_snapshot=a.roster_snapshot,
                                manifest=manifests[gid],
                                ghost6_recall_receipt=ghost6_receipt, ghost6_recall_out_dir=a.out,
                                lesson_recall=receipt, require_lesson_recall=True,
                                forecast_at=forecast_at, kickoff=kickoff, require_official_kickoff=True,
                                paired_archive_path=(os.path.join(a.out, f"{gid}.paired-draws.parquet")
                                                     if a.archive_paired_draws else None),
                                personnel=pers)
            doc["meta"]["intelligence_chain"] = chain
            p = write(doc, a.out)
            print(f"{gid}: {len(doc['records'])} records -> {p} ({time.time()-t0:.1f}s)", flush=True)
        except Exception as ex:
            failed = True
            print(f"{gid}: FAILED {ex!r}", flush=True)
            write_refusal(gid, ex, a.out, a.as_of)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
