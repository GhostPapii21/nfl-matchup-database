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
import glob
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import numpy as np

from engines.exact_market import require_fresh_output, retained

from . import data as D
from . import engine as E
from . import defensive as DEF
from . import matchup_intelligence as MI
from . import advanced_sources as AS
from . import calibration_gate as CG
from . import book_pricing as BP
from .qb_resolver import QBResolutionError, resolve_starting_qb

CALIB_FILE = os.path.join(os.path.dirname(__file__), "calibration_v7.json")
SOURCE_CUTOFF = "2026-11-24"   # first date NOT included (pbp through 2026-11-23, week 11)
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
ROSTER_2026 = "data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet"


ROSTER_2026_REFRESH = "data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261202T1208Z.parquet"
ROSTER_SOURCE_URL = "https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.parquet"
PINNED_ROSTERS = {
    "7b9f59cae82c8ce9fcabb1e0673ace043dbe1944689701612eef307526b95653":
        (ROSTER_2026, "2026-12-01T15:07:00+00:00"),
    "83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1":
        (ROSTER_2026_REFRESH, "2026-12-02T12:08:54+00:00"),
}


def _latest_roster(week: int, teams: set, relpath: str = ROSTER_2026):
    """Each team's latest published nflverse weekly roster up to `week`."""
    import pandas as pd
    r = pd.read_parquet(os.path.join(D.REPO, relpath))
    r = r[r.team.map(lambda t: D.NV.get(t, t)).isin(teams) & (r.week <= week) & r.gsis_id.notna()]
    last = r.groupby("team").week.transform("max")
    return r[r.week == last]


def load_calib():
    return json.load(open(CALIB_FILE)) if os.path.exists(CALIB_FILE) else None


def _load_qb_scenario_file(path: str | None, game_id: str, as_of: str) -> dict | None:
    if not path:
        return None
    scenario = json.load(open(path))
    if scenario.get("schema") != "simv7-qb-scenario-run/1":
        raise QBResolutionError("QB_SCENARIO_SCHEMA_INVALID", "unsupported QB scenario file schema")
    if scenario.get("game_id") != game_id:
        raise QBResolutionError("QB_SCENARIO_GAME_MISMATCH", f"scenario file is for {scenario.get('game_id')}")
    if scenario.get("as_of") != as_of:
        raise QBResolutionError("QB_SCENARIO_CUTOFF_MISMATCH", "scenario and run personnel cutoffs differ")
    if scenario.get("source_cutoff") != SOURCE_CUTOFF:
        raise QBResolutionError("QB_SCENARIO_PBP_CUTOFF_MISMATCH", "scenario and run play-by-play cutoffs differ")
    if not scenario.get("scenario_id") or not isinstance(scenario.get("team_qbs"), dict):
        raise QBResolutionError("QB_SCENARIO_CONFIG_INVALID", "scenario_id and team_qbs are required")
    if "probabilities" in scenario and scenario["probabilities"] is not None:
        raise QBResolutionError("QB_SCENARIO_PROBABILITY_FORBIDDEN",
            "this execution uses separate conditional configurations, not scenario weights")
    return scenario


def game_config(game_id: str, as_of: str | None = None,
                qb_scenario_file: str | None = None) -> tuple[dict, dict]:
    path = os.path.join(D.REPO, "dashboard", "data", f"{game_id}.json")
    b = json.load(open(path))
    g = b["game"]
    home, away = D.NV.get(g["home"], g["home"]), D.NV.get(g["away"], g["away"])
    hs, tot = b["market"].get("home_spread"), b["market"].get("total")
    implied = None
    if hs is not None and tot is not None:   # dashboard home_spread: negative = home favoured
        implied = {home: (tot - hs) / 2, away: (tot + hs) / 2}
    fav = home if (hs is None or hs <= 0) else away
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

    # Stable GSIS identities come from the current (latest available) weekly
    # roster. If the listed QB is unavailable or missing, only a structured,
    # source-linked point-in-time resolution can select a replacement. Never
    # choose the next depth-chart name or a prior-game QB implicitly.
    # The PBP cutoff is intentionally separate from the point-in-time personnel
    # cutoff. Reusing the historical PBP cutoff would reject current reports;
    # omitting an explicit as-of uses the execution timestamp, never game result.
    source_as_of = as_of or datetime.now(timezone.utc).isoformat()
    qb_scenario = _load_qb_scenario_file(qb_scenario_file, game_id, source_as_of)
    source_manifest = b.get("sources") or {}
    board_roster = source_manifest.get("rosters") or {}
    declared_roster = (qb_scenario or {}).get("roster_snapshot") or {}
    board_hash = board_roster.get("sha256")
    if qb_scenario is not None and (
            board_hash not in PINNED_ROSTERS
            or declared_roster.get("sha256") != board_hash
            or declared_roster.get("retrieved_utc") != board_roster.get("retrieved_utc")):
        raise QBResolutionError("QB_SCENARIO_ROSTER_HASH_MISMATCH",
            "scenario roster snapshot does not match a pinned game board roster")
    # The latest board and the resolver's local file are distinct inputs.
    # Report the actual file, and never pair unverified bytes with a board hash.
    actual_hash = board_hash if board_hash in PINNED_ROSTERS else next(iter(PINNED_ROSTERS))
    actual_path, pinned_as_of = PINNED_ROSTERS[actual_hash]
    roster_observed = board_roster.get("retrieved_utc") if actual_hash == board_hash else pinned_as_of
    roster_source = {"url": ROSTER_SOURCE_URL, "retrieved_utc": roster_observed,
                     "sha256": actual_hash, "local_path": actual_path}
    absolute_roster = os.path.join(D.REPO, actual_path)
    if not os.path.isfile(absolute_roster) or D.sha256_file(absolute_roster) != actual_hash:
        raise QBResolutionError("QB_ROSTER_BYTES_MISMATCH",
            f"local roster bytes do not match the pinned checksum: {actual_path}")
    try:
        roster_retrieved = datetime.fromisoformat(str(roster_observed).replace("Z", "+00:00"))
        point_in_time = datetime.fromisoformat(source_as_of.replace("Z", "+00:00"))
        roster_snapshot_available = (
            roster_retrieved.tzinfo is not None and point_in_time.tzinfo is not None
            and roster_retrieved <= point_in_time)
    except (TypeError, ValueError):
        roster_snapshot_available = False
    if qb_scenario is not None and not roster_snapshot_available:
        raise QBResolutionError("QB_SCENARIO_ROSTER_AFTER_CUTOFF",
            "pinned roster was not observed by the scenario cutoff")
    returning = set()
    week = int(game_id.split("_")[1])
    if roster_snapshot_available:
        ros = _latest_roster(week, {home, away}, actual_path)
        previous = _latest_roster(week - 1, {home, away}, actual_path)
        previous_status = dict(zip(previous.gsis_id, previous.status))
    else:
        ros = ()
        previous_status = {}
    for x in (ros.itertuples(index=False) if roster_snapshot_available else []):
        st = listed.get(norm(x.full_name))
        if x.status in RESERVE_STATUSES and (st is None or st in OUT_STATUSES):
            excl.add(x.gsis_id)
        elif (
            (x.status in ("INA", "RES") or previous_status.get(x.gsis_id) in ("INA", "RES"))
            and st in ("active", "questionable", "probable")
        ):
            returning.add(x.gsis_id)
    returning -= excl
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
        if qb_scenario is None and len(matches) == 1 and matches[0]["player_id"] not in excl:
            pid = matches[0]["player_id"]
            starter_qb_ids[team] = pid
            starter_qb_names[team] = matches[0]["player_name"] or str(name)
            chart = source_manifest.get("depth_charts") or {}
            receipt = {"status": "LISTED_QB_ELIGIBLE", "player_id": pid,
                       "player_name": starter_qb_names[team], "team_id": team,
                       "as_of": source_as_of,
                       "roster_source": {k: roster_source.get(k) for k in ("url", "retrieved_utc", "sha256")},
                       "depth_chart_source": {k: chart.get(k) for k in ("url", "retrieved_utc", "sha256")}}
            qb_resolution[team] = receipt | {"fingerprint": hashlib.sha256(
                json.dumps(receipt, sort_keys=True).encode()).hexdigest()}
            continue

        structured = list((g.get("qb_evidence") or {}).get(team, []))
        if qb_scenario is not None:
            structured += list((qb_scenario.get("team_evidence") or {}).get(team, []))
        # The weekly roster is candidate/roster-membership evidence only. It
        # does not announce who starts this upcoming game. nflverse's ACT and
        # INA values describe participation in the roster's week, so both are
        # current-roster members here; the packet's independent injury
        # exclusions remain hard exclusions for this run.
        roster_evidence = []
        roster_url = str(roster_source.get("url") or "")
        roster_observed = str(roster_source.get("retrieved_utc") or "")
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
            resolver_exclusions -= conditional_ids
        resolved = resolve_starting_qb(team_id=team, candidates=by_id.values(),
            evidence=structured, as_of=source_as_of,
            listed_name=(str(name) if name else None),
            listed_player_id=(matches[0]["player_id"] if matches else None),
            excluded_player_ids=resolver_exclusions)
        if qb_scenario is not None:
            if not selected_id or selected_mode not in {"confirmed", "expected", "conditional"}:
                raise QBResolutionError("QB_SCENARIO_SELECTION_INVALID", f"{team}: selected QB id/mode missing")
            candidates_by_id = {str(c.get("player_id")): c for c in by_id.values()}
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
            qb_resolution[team] = receipt
            if selected_mode == "conditional":
                excl.discard(selected_id)
        else:
            if resolved.status in {"SUPPORTED_SCENARIOS", "CONDITIONAL_SCENARIOS"}:
                raise QBResolutionError("QB_SCENARIO_SELECTION_REQUIRED",
                    f"{team}: scenario evidence requires an explicit per-run scenario selection", resolved.to_dict())
            starter_qbs[team] = resolved.starter_name or (str(name) if name else "")
            starter_qb_ids[team] = str(resolved.starter_player_id)
            starter_qb_names[team] = resolved.starter_name or str(name)
            qb_resolution[team] = resolved.to_dict()

    cfg = dict(game_id=game_id, home=home, away=away, cutoff=SOURCE_CUTOFF, fav=fav, implied=implied,
               returning=sorted(returning),
               starter_qbs=starter_qbs, starter_qb_ids=starter_qb_ids,
               starter_qb_names=starter_qb_names, qb_resolution=qb_resolution,
               qb_roster_source=roster_source,
               qb_scenario_id=(qb_scenario or {}).get("scenario_id"),
               qb_scenario_file=(os.path.relpath(qb_scenario_file, D.REPO)
                                 if qb_scenario_file and os.path.commonpath([os.path.abspath(qb_scenario_file), D.REPO]) == D.REPO
                                 else qb_scenario_file),
               qb_scenario_file_sha256=(D.sha256_file(qb_scenario_file) if qb_scenario_file else None),
               qb_injury_uncertainty=(qb_scenario or {}).get("injury_uncertainty", {}),
               qb_resolution_fingerprint=hashlib.sha256(
                   json.dumps(qb_resolution, sort_keys=True).encode()).hexdigest(),
               exclude=sorted(excl), market_source=b["market"].get("source"), board_file=os.path.relpath(path, D.REPO),
               board_sha256=D.sha256_file(path))
    # Keep every downstream QB-specific diagnostic on the resolved branch.
    # Several profile builders consume board.game.listed_qbs instead of cfg;
    # leaving packet names here would make them disagree with MC/GR inputs.
    b["game"]["listed_qbs"] = dict(starter_qbs)
    b["game"]["listed_qb_ids"] = dict(starter_qb_ids)
    b["game"]["qb_scenario_id"] = (qb_scenario or {}).get("scenario_id")
    cfg["defensive_profiles"] = {D.NV.get(t, t): p for t, p in DEF.profiles(b, cutoff=SOURCE_CUTOFF).items()}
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
        lines = [dict(book=bk, line=v["line"]) for bk, v in books.items() if v.get("line") is not None]
        if kind in ("spread", "total"):
            out[kind] = dict(sides=mk.get("sides"), lines=lines)
        elif kind in BOOK_MARKETS and norm(who) in name2id:
            out.setdefault((name2id[norm(who)], BOOK_MARKETS[kind]), []).extend(lines)
    return out


def _player_series(X: dict, ctx, *, exact_markets=False) -> dict:
    res = {}
    for gs, role in zip(ctx.players.gsis, ctx.players.role):
        stats = E.QB_STATS if role == "QB" else E.SK_STATS
        for st in stats:
            res[(gs, E.MARKET[st])] = X[f"{gs}|{st}"]
        if role != "QB":
            res[(gs, "anytime_td")] = (X[f"{gs}|rectd"] + X[f"{gs}|rushtd"] > 0).astype(np.float32)
            res[(gs, "rush_rec_yds")] = X[f"{gs}|recyds"] + X[f"{gs}|rushyds"]
            if exact_markets:
                res[(gs, "touchdowns")] = X[f"{gs}|rectd"] + X[f"{gs}|rushtd"]
    return res


def _game_records(X, cfg, fav, dog, lines, *, exact_markets=False):
    h, a = cfg["home"], cfg["away"]
    recs = []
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
        recs.append(dict(player_id=None, market=k, distribution=E.summarize(v), line_probabilities=lp,
                         **retained(exact_markets, v, stat_basis="native_regulation_scores_no_overtime")))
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
        if not X:
            continue
        series = key_series_fn(X)
        w = float(freq.get(s, 0.0))
        if w <= 0:
            continue
        for k, v in series.items():
            bags.setdefault(k, []).append((w, np.asarray(v, dtype=np.float64)))
    out = []
    for k, parts in bags.items():
        chunks = []
        total_w = sum(w for w, _ in parts) or 1.0
        for w, arr in parts:
            take = max(int(round(len(arr) * (w / total_w))), 1)
            chunks.append(arr[:take])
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
    extra_return = set(scen.get("returning_add", ())) if scen.get("ledger_fingerprint") else set()
    cfg["returning"] = sorted((set(cfg.get("returning", ())) | extra_return) - set(cfg["exclude"]))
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
    if scen.get("ledger_fingerprint"):
        from personnel.scenario_adapter import PersonnelError
        conflicts = set(scen.get("workload") or {}) & set(cfg["exclude"])
        if conflicts:
            raise PersonnelError(f"ledger scenario contradicts base exclusions: {sorted(conflicts)}")
    wl = {k: v for k, v in (scen.get("workload") or {}).items() if k not in cfg["exclude"]}
    if wl:
        cfg["workload"] = wl
    cfg["personnel_scenario"] = {"label": scen.get("label"), "exclude_add": sorted(scen.get("exclude_add", ())),
                                 "workload": wl, "starter_qbs": scen.get("starter_qbs") or {},
                                 "evidence": scen.get("evidence", [])}
    if scen.get("ledger_fingerprint"):
        cfg["personnel_scenario"]["ledger_fingerprint"] = scen["ledger_fingerprint"]
        cfg["personnel_scenario"]["ledger_as_of"] = scen["ledger_as_of"]
        cfg["personnel_scenario"]["personnel_scenario_fingerprint"] = scen["personnel_scenario_fingerprint"]
        from personnel.scenario_adapter import applied_personnel_receipt
        cfg["personnel_receipt"] = applied_personnel_receipt(cfg)
    return cfg


def _save_target_budgets(directory, run, cfg, input_hash, seed, batch, provenance, alignment_review=None, target_share_review=None):
    from engines.trial_targets import Archive, BUCKETS, partition

    with Archive(directory, cfg["game_id"], "sim_v7", input_hash=input_hash,
                 cutoff=cfg["cutoff"], seed=seed, batch_size=batch, provenance=provenance,
                 engine_version=E.ENGINE_VERSION, personnel_receipt=cfg.get("personnel_receipt"),
                 research_budget_profiles={t: plan["research_target_budget"] for t, plan in run["plans"].items()
                                           if "research_target_budget" in plan},
                 breakout_proxy_plans=cfg.get("breakout_proxy_plans"),
                 historical_alignment_review=alignment_review,
                 historical_target_share_review=target_share_review,
                 derived_method_note="Bias is derived from MC; no independent budget exported.",
                 target_split_seed_derivation="seed_for(base_seed, game_id, method, target_budget_v1)",
                 p90_note="Same-trial descriptive association. Includes ties at P20 and matches team target volume.") as archive:
        for method in ("mc", "gr"):
            result = run["results"].get(method, {})
            for scenario, cell in result.get("cells", {}).items():
                x = cell["X"]
                for team, ctx in run["ctxs"].items():
                    basis = ("native_named_and_other_completions_with_historical_residual_split"
                             if method == "mc" else "replayed_integer_pbp_drive_counts")
                    native_budget = x.get(f"{team}|budget_receiver_target_budget")
                    if native_budget is not None:
                        basis = "experimental_preallocation_pbp_hit_adjusted_split"
                    if cell["execution_status"] != "OK":
                        archive.add(team, method, scenario, basis, unavailable=cell["execution_status"])
                        continue
                    if f"{team}|budget_pass_attempts" not in x:
                        archive.add(team, method, scenario, basis,
                                    unavailable="legacy workload reallocates non-target attempts; no recoverable split")
                        continue
                    ids = [str(row.gsis) for row in ctx.players.itertuples(index=False) if row.role != "QB"]
                    stat = "tgt" if method == "mc" else "budget_native_targets"
                    arr = np.column_stack([x[f"{pid}|{stat}"] for pid in ids]) if ids else np.empty((cell["trial_count"], 0))
                    flags = {k: x[f"{team}|budget_{k}"] for k in BUCKETS}
                    if native_budget is not None:
                        flags["batted_passes"] = x[f"{team}|budget_batted_passes"]
                    archive.add(team, method, scenario, basis, partition(
                        ids, arr, x[f"{team}|budget_other_receiver_targets"],
                        pass_attempts=x[f"{team}|budget_pass_attempts"],
                        non_targets=sum(v for k, v in flags.items() if k != "unclassified_attempts"),
                        receiver_target_budget=native_budget, **flags))
    return archive.receipt()


def _historical_target_share_review(cfg, cutoff_et):
    """Point-in-time-ordered PBP roles, not charting or a suppression multiplier."""
    import pandas as pd
    from engines.breakout_proxies import pbp_target_share_fallback

    season = int(cfg["game_id"].split("_", 1)[0])
    path = os.path.join(D.REPO, D.PBP_FILES[season])
    cols = ["game_id", "play_id", "game_date", "season_type", "posteam", "defteam",
            "receiver_player_id", "pass_attempt", "sack", "two_point_attempt"]
    p = pd.read_parquet(path, columns=cols)
    p = p[(p.game_date.astype(str) < cfg["cutoff"]) & p.season_type.eq("REG") &
          p.pass_attempt.eq(1) & p.sack.ne(1) & p.two_point_attempt.ne(1)].dropna(
          subset=["posteam", "defteam", "receiver_player_id", "play_id"])
    positions = D.load_players().drop_duplicates("gsis_id", keep=False).set_index("gsis_id")["position_group"]
    p = p.assign(position=p.receiver_player_id.map(positions), play_id=p.play_id.astype(str),
                 game_date=p.game_date.astype(str))
    rows = p.rename(columns={"posteam": "offense", "defteam": "defense", "receiver_player_id": "player_id"}).to_dict("records")
    return {team: pbp_target_share_fallback(rows, defense=team, as_of_utc=cutoff_et.isoformat())
            for team in (cfg["home"], cfg["away"])}


def simulate_game(game_id: str, n: int = 100_000, seed: int = 20261129, methods=E.METHODS, scenarios=E.SCENARIOS,
                  batch: int = 100_000, log=print, include_residual: bool = True,
                  as_of: str | None = None, qb_scenario_file: str | None = None, personnel: dict | None = None,
                  exact_markets: bool = False, target_budget_dir=None,
                  research_target_budget: bool = False, breakout_proxy_plans=None) -> dict:
    t0 = time.time()
    cfg, board = game_config(game_id, as_of=as_of, qb_scenario_file=qb_scenario_file)
    scenario = (personnel or {}).get(game_id)
    if scenario and "ledger_snapshot" in scenario:
        from personnel.scenario_adapter import scenario_from_snapshot
        scenario = dict(scenario)
        snapshot = scenario.pop("ledger_snapshot")
        scenario = scenario_from_snapshot(snapshot, scenario, {cfg["home"], cfg["away"]},
                                          as_of or datetime.now(timezone.utc).isoformat(),
                                          (board.get("weather") or {}).get("kickoff_utc"))
    elif scenario and {"ledger_fingerprint", "ledger_as_of", "personnel_scenario_fingerprint",
                       "returning_add"} & set(scenario):
        from personnel.scenario_adapter import PersonnelError
        raise PersonnelError("ledger-derived fields require a verified ledger_snapshot")
    cfg = apply_personnel(cfg, scenario)
    if breakout_proxy_plans and not research_target_budget:
        raise ValueError("proxy plans require research_target_budget")
    if research_target_budget:
        cfg["research_target_budget"] = True
        cfg["breakout_proxy_plans"] = breakout_proxy_plans or {}
    calib = load_calib()
    calib_gate=CG.calibration_eligibility(calib,E.ENGINE_VERSION,
        kickoff_utc=(board.get("weather") or {}).get("kickoff_utc"))
    if research_target_budget:
        calib_gate = dict(calib_gate, eligible=False, research_scope="candidate not calibrated")
    run = E.run_cells(cfg, methods, scenarios, n=n, seed=seed, batch=batch, calib=calib, log=log,
                      calibration_eligible=calib_gate["eligible"],
                      include_residual=include_residual,
                      **({"save_target_budgets": True} if target_budget_dir is not None else {}),
                      **({"research_target_budget": True} if research_target_budget else {}))
    ctxs = run["ctxs"]
    lines = book_lines(board, ctxs)
    input_hash = D.context_hash(cfg, {t: c.game_ids for t, c in ctxs.items()}, E.ENGINE_VERSION,
                                (calib or {}).get("as_of"), "defense_v1", "opportunity_v1", "last_five_v1", "game_trigger_v1")
    names = {gs: (nm, c.team, pos) for c in ctxs.values() for gs, nm, pos in zip(c.players.gsis, c.players.name, c.players.pos)}
    records = []
    residual_records = []
    unconditional_records = []
    for method in methods:
        keep_exact = exact_markets and method in {"mc", "gr"}
        R = run["results"][method]
        if "cells" not in R:
            for s in list(scenarios) + ([E.RESIDUAL_SCENARIO] if include_residual else []):
                records.append(dict(game_id=game_id, player_id=None, market="*", method=method, scenario=s, trial_count=0,
                                    seed=None, distribution=None, line_probabilities=[], calibration_status="MISSING",
                                    input_hash=input_hash, source_cutoff=SOURCE_CUTOFF, execution_status=R["execution_status"]))
            continue
        for s, cell in R["cells"].items():
            X = cell["X"]
            is_res = bool(cell.get("is_residual"))
            common = dict(game_id=game_id, method=method, scenario=s, trial_count=cell["trial_count"], seed=R["seed"],
                          input_hash=input_hash, source_cutoff=SOURCE_CUTOFF, execution_status=cell["execution_status"],
                          scenario_acceptance_rate=cell["acceptance_rate"], raw_trials_generated=R["raw_trials"],
                          scenario_frequency=(R.get("scenario_frequency") or {}).get(s),
                          is_residual=is_res)
            bucket = residual_records if is_res else records
            for r in _game_records(X, cfg, run["fav"], run["dog"], lines, exact_markets=keep_exact):
                cs = _calib_status(method, r["market"], calib, is_res)
                bucket.append(dict(common, **r, calibration_status=cs))
            for ctx in ctxs.values():
                for (gs, mk), v in _player_series(X, ctx, exact_markets=keep_exact).items():
                    cs = _calib_status(method, mk, calib, is_res)
                    nm, team, pos = names[gs]
                    bucket.append(dict(common, player_id=gs, player_name=nm, team=team, position=pos, market=mk,
                                       distribution=E.summarize(v), line_probabilities=E.line_probs(v, lines.get((gs, mk), [])),
                                       calibration_status=cs,
                                       **retained(keep_exact, v, stat_basis="native_regulation_player_no_overtime")))
        def series_fn(X):
            out = {}
            h, a = cfg["home"], cfg["away"]
            out[f"{h}_points"] = X[f"{h}|pts"]
            out[f"{a}_points"] = X[f"{a}|pts"]
            out["total_points"] = X[f"{h}|pts"] + X[f"{a}|pts"]
            out["home_margin"] = X[f"{h}|pts"] - X[f"{a}|pts"]
            for ctx in ctxs.values():
                for (gs, mk), v in _player_series(X, ctx, exact_markets=keep_exact).items():
                    out[(gs, mk)] = v
            return out
        for u in _unconditional_from_cells(R, series_fn):
            pid = u.get("player_id")
            mk = u["market"]
            draws = u.pop("draws", None)
            lp = []
            if draws is not None and pid is not None:
                lp = E.line_probs(draws, lines.get((pid, mk), []))
            elif draws is not None and mk == "total_points" and "total" in lines:
                lp = E.line_probs(draws, lines["total"]["lines"])
            row = dict(game_id=game_id, method=method, scenario="unconditional",
                       trial_count=sum(c["trial_count"] for c in R["cells"].values()),
                       seed=R["seed"], input_hash=input_hash, source_cutoff=SOURCE_CUTOFF,
                       execution_status="OK", distribution=u["distribution"],
                       line_probabilities=lp,
                       calibration_status="EXPERIMENTAL_UNVALIDATED_DEFENSE_CHANGED",
                       scenario_frequency=R.get("scenario_frequency"),
                       note=u.get("note"),
                       **retained(keep_exact and draws is not None, draws,
                                  stat_basis=("native_regulation_mixture_player_no_overtime" if pid else
                                              "native_regulation_mixture_scores_no_overtime")))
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
    # Actual sportsbook prices are measured per book/market/line; research
    # values must not be described as validated edges before a true holdout.
    price_comparison=BP.evaluate(board,game_id,unconditional_records,
                                 calibrated=calib_gate["eligible"])
    matchup_report = MI.build(board)
    meta = dict(engine=E.ENGINE_VERSION, matchup_intelligence=matchup_report,
                matchup_intelligence_gate=matchup_report["gate"],
                not_original_sim_v6=True, game=cfg, fav=run["fav"],
                methods={m: run["results"][m].get("seconds") for m in methods},
                players={t: c.players.to_dict("records") for t, c in ctxs.items()},
                history_games={t: c.game_ids for t, c in ctxs.items()},
                probability_calibration_gate=calib_gate,
                **({"experimental_target_budget": {t: p["research_target_budget"] for t,p in run["plans"].items()}}
                   if research_target_budget else {}),
                sportsbook_price_comparison=price_comparison,
                bias_reweighting_mode=("MATCHING_ENGINE_JOINT_PIT" if calib_gate["eligible"]
                                       else "LEGACY_EXPERIMENTAL_JOINT_SENSITIVITY"),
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
                                              for m in methods if "cells" in run["results"][m]})
    MI.attach_sim_projections(matchup_report, unconditional_records, ctxs)
    advanced={}
    for team,ctx in ctxs.items():
        qb_rows=ctx.players[ctx.players.role=="QB"]
        qb_id=str(qb_rows.iloc[0].gsis) if len(qb_rows) else None
        receiver_ids=[str(row.gsis) for row in ctx.players.itertuples(index=False)
                      if row.role!="QB"]
        advanced[team]=AS.team_intelligence(board,team,qb_id,receiver_ids)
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
    if research_target_budget:
        from engines.breakout_proxies import historical_alignment_plans
        ids = {t: [str(r.gsis) for r in c.players.itertuples() if r.role != "QB"] for t, c in ctxs.items()}
        from zoneinfo import ZoneInfo
        cutoff_et = datetime.fromisoformat(cfg["cutoff"]).replace(tzinfo=ZoneInfo("America/New_York"))
        reviews = {
            "historical_alignment_review": lambda: historical_alignment_plans(D.REPO, ids, cutoff_et.isoformat()),
            "historical_target_share_review": lambda: _historical_target_share_review(cfg, cutoff_et),
        }
        for label, build_review in reviews.items():
            try:
                meta[label] = build_review()
            except (OSError, ValueError, KeyError) as e:
                meta[label] = {"status": "UNAVAILABLE", "reason": str(e), "projection_ready": False}
    if target_budget_dir is not None:
        meta["trial_target_budgets"] = _save_target_budgets(
            target_budget_dir, run, cfg, input_hash, seed, batch, meta["provenance"],
            alignment_review=meta.get("historical_alignment_review"),
            target_share_review=meta.get("historical_target_share_review"))
    return dict(meta=meta, records=records, residual_records=residual_records,
                unconditional_records=unconditional_records)


def write(doc: dict, out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    gid = doc["meta"]["game"]["game_id"]
    p = os.path.join(out_dir, f"{gid}.sim_v7.json")
    with open(p, "w") as f:
        json.dump(doc, f, default=float)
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
    return p


def acceptance_receipt(doc: dict, n_required: int = 100_000) -> dict:
    """Sunday-stack receipt: 3 methods x 3 primary scenarios x n_required, residual separate."""
    primary = {}
    residual = {}
    for r in doc.get("records") or []:
        if r.get("market") != "total_points":
            continue
        primary[(r["method"], r["scenario"])] = r
    for r in doc.get("residual_records") or []:
        if r.get("market") != "total_points":
            continue
        residual[(r["method"], r["scenario"])] = r
    cells = []
    ok = True
    for m in E.METHODS:
        for s in E.PRIMARY_SCENARIOS:
            row = primary.get((m, s))
            trials = (row or {}).get("trial_count", 0) or 0
            status = (row or {}).get("execution_status", "MISSING")
            if trials < n_required or status != "OK":
                ok = False
            cells.append(dict(method=m, scenario=s, trial_count=trials, status=status,
                              acceptance_rate=(row or {}).get("scenario_acceptance_rate")))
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
        "input_hash": (doc.get("records") or [{}])[0].get("input_hash"),
        "source_cutoff": SOURCE_CUTOFF,
        "game_id": doc.get("meta", {}).get("game", {}).get("game_id"),
        "runtime_seconds": doc.get("meta", {}).get("runtime_seconds"),
        **({"trial_target_budgets": doc["meta"]["trial_target_budgets"]}
           if doc.get("meta", {}).get("trial_target_budgets") else {}),
    }


def main(argv=None):
    global SOURCE_CUTOFF
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--game", action="append")
    r.add_argument("--slate", help="YYYY-MM-DD: every dashboard board with that date")
    r.add_argument("--n", type=int, default=100_000)
    r.add_argument("--seed", type=int, default=20261129)
    r.add_argument("--out", required=True)
    r.add_argument("--cutoff", help="first date NOT used by any input (default: the pinned SOURCE_CUTOFF)")
    r.add_argument("--as-of", help="UTC/offset timestamp cutoff for personnel evidence (default: execution time)")
    r.add_argument("--qb-scenario-file", help="locked per-configuration QB evidence and conditional selection JSON")
    r.add_argument("--personnel", help="opt-in research scenario JSON {game_id: {label, exclude_add, workload, starter_qbs, evidence}}")
    r.add_argument("--exact-markets", action="store_true", help="retain exact native research counts; does not alter draws")
    r.add_argument("--no-trial-target-budgets", action="store_true", help="disable the new research artifact")
    r.add_argument("--research-target-budget", action="store_true",
                   help="MC only: experimental split before target allocation, no readiness changes")
    r.add_argument("--breakout-proxy-plans", help="experimental per-offense-team proxy JSON")
    s = sp.add_parser("smoke")
    s.add_argument("--game", default="2026_12_NO_CIN")
    s.add_argument("--as-of", help="shared evidence timestamp for both seeded smoke runs")
    a = ap.parse_args(argv)
    if a.cmd == "smoke":
        # The input fingerprint intentionally includes the evidence as-of.
        # Compare simulations using one snapshot, not two wall-clock instants.
        as_of = a.as_of or datetime.now(timezone.utc).isoformat()
        d1 = simulate_game(a.game, n=2000, seed=1, batch=10_000, log=lambda *_: None, as_of=as_of)
        d2 = simulate_game(a.game, n=2000, seed=1, batch=10_000, log=lambda *_: None, as_of=as_of)
        same = json.dumps(d1["records"], default=float) == json.dumps(d2["records"], default=float)
        print(json.dumps(dict(deterministic=same, records=len(d1["records"])), indent=1))
        return 0 if same else 1
    if a.breakout_proxy_plans and not a.research_target_budget:
        ap.error("--breakout-proxy-plans requires --research-target-budget")
    if a.research_target_budget and a.no_trial_target_budgets:
        ap.error("the experiment requires a trial target budget export")
    proxy_plans = json.load(open(a.breakout_proxy_plans)) if a.breakout_proxy_plans else None
    if getattr(a, "cutoff", None):
        SOURCE_CUTOFF = a.cutoff
    games = list(a.game or [])
    if a.slate:
        for f in sorted(glob.glob(os.path.join(D.REPO, "dashboard", "data", "2026_*.json"))):
            try:
                if json.load(open(f))["game"]["date"] == a.slate:
                    games.append(os.path.basename(f)[:-5])
            except Exception:
                pass
    games = list(dict.fromkeys(games))
    if not games:
        print('No games selected', file=sys.stderr)
        return 2
    failed = False
    for gid in games:
        t0 = time.time()
        try:
            if a.exact_markets or not a.no_trial_target_budgets:
                require_fresh_output(a.out, gid)
            pers = json.load(open(a.personnel)) if getattr(a, "personnel", None) else None
            doc = simulate_game(gid, n=a.n, seed=a.seed, log=lambda m: print(m, flush=True),
                                as_of=a.as_of, qb_scenario_file=a.qb_scenario_file, personnel=pers, exact_markets=a.exact_markets,
                                target_budget_dir=None if a.no_trial_target_budgets else a.out,
                                methods=("mc",) if a.research_target_budget else E.METHODS,
                                research_target_budget=a.research_target_budget, breakout_proxy_plans=proxy_plans)
            p = write(doc, a.out)
            print(f"{gid}: {len(doc['records'])} records -> {p} ({time.time()-t0:.1f}s)", flush=True)
        except Exception as ex:
            failed = True
            print(f"{gid}: FAILED {ex!r}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
