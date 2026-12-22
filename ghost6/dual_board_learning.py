"""Append-only, research-only dual-board grading through the native Ghost6 journal.

Callers must independently attest the exact published pregame and official final
JSON digests and publication clocks. This module validates those pins, but does
not scrape or certify the external publisher. No forecast is reconstructed from
historical averages or final statistics. No numerical model weights change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from ghost6.core import Ghost6Error, content_hash, iso, parse_ts, utcnow

SCHEMA = "ghost6-dual-board-data/1"
ACTUAL_SCHEMA = "ghost6-dual-board-actuals/1"
SOURCE_TYPE = "dual_board_postgame_v1"
VERSIONS = {"tactical": "ghost6_tactical_intelligence_v5", "rushing": "ghost6_rushing_intelligence_v4"}
METRICS = {
    "attempts", "completions", "pass_yds", "pass_tds", "interceptions", "sacks",
    "carries", "rush_yds", "rush_ypc", "rush_tds", "targets", "receptions",
    "receiving_yds", "receiving_tds", "combined_yds", "routes", "route_participation",
    "red_zone_targets", "red_zone_carries", "goal_line_carries", "touchdowns",
    "rush_lane_le", "rush_lane_lt", "rush_lane_lg", "rush_lane_mid", "rush_lane_rg", "rush_lane_rt", "rush_lane_re", "rush_lane_unknown",
}
GSIS = re.compile(r"00-\d{7}\Z")
GAME = re.compile(r"(\d{4})_(\d{2})_([A-Z]{2,3})_([A-Z]{2,3})\Z")


def fail(msg):
    raise Ghost6Error(msg, code="DUAL_BOARD_LEARNING_INVALID")


def clock(value):
    if not isinstance(value, str) or "T" not in value:
        fail("explicit zoned timestamp required")
    try:
        return parse_ts(value)
    except (TypeError, ValueError):
        fail("invalid timestamp")


def pinned(raw, digest):
    if not isinstance(raw, bytes) or hashlib.sha256(raw).hexdigest() != digest:
        fail("reviewed source byte digest mismatch")
    try:
        d = json.loads(raw, parse_constant=lambda value: fail("nonfinite JSON"))
    except (ValueError, UnicodeError):
        fail("invalid source JSON")
    if not isinstance(d, dict):
        fail("source must be object")
    return d


def identity(doc):
    m = GAME.fullmatch(doc.get("game_id", ""))
    if not m:
        fail("invalid game identity")
    year, week, away, home = m.groups()
    if (doc.get("season"), doc.get("week"), doc.get("away"), doc.get("home")) != (int(year), int(week), away, home):
        fail("game identity mismatch")
    if home == away:
        fail("same team twice")
    return {home, away}, clock(doc.get("kickoff_utc"))


def players(values, teams, *, prediction=False):
    if not isinstance(values, dict):
        fail("players must be keyed by stable GSIS ID")
    for pid, row in values.items():
        if not GSIS.fullmatch(pid) or not isinstance(row, dict) or row.get("team") not in teams:
            fail("invalid player identity")
        metrics = row.get("metrics", {})
        if not isinstance(metrics, dict):
            fail("invalid metrics")
        for name, v in metrics.items():
            if name not in METRICS:
                fail("unsupported metric: " + str(name))
            if v is not None and (type(v) not in (float, int) or not math.isfinite(v)):
                fail("nonfinite or invalid metric")
            if not prediction and v is not None and name not in {"rush_yds", "receiving_yds", "pass_yds", "rush_ypc", "combined_yds", "route_participation"} and (v < 0 or int(v) != v):
                fail("actual count not nonnegative integer")
        lane_keys = ["rush_lane_" + lane for lane in ("le", "lt", "lg", "mid", "rg", "rt", "re", "unknown")]
        if metrics.get("carries") is not None and all(metrics.get(k) is not None for k in lane_keys) and not math.isclose(sum(metrics[k] for k in lane_keys), metrics["carries"], abs_tol=1e-7):
            fail("rush lanes do not reconcile")
        if all(metrics.get(k) is not None for k in ("rush_yds", "receiving_yds", "combined_yds")) and not math.isclose(metrics["rush_yds"] + metrics["receiving_yds"], metrics["combined_yds"], abs_tol=1e-7):
            fail("combined yards do not reconcile")
        if all(metrics.get(k) is not None for k in ("targets", "receptions")) and metrics["receptions"] > metrics["targets"]:
            fail("receptions exceed targets")
        if all(metrics.get(k) is not None for k in ("attempts", "completions")) and metrics["completions"] > metrics["attempts"]:
            fail("completions exceed attempts")
    return values


def freeze_checked(raw, digest, published_at):
    pre = pinned(raw, digest)
    teams, kick = identity(pre)
    published = clock(published_at)
    cutoff = clock(pre.get("evidence_cutoff_utc"))
    if pre.get("schema") != SCHEMA or not cutoff <= published < kick:
        fail("not a pre-kickoff dual-board publication")
    if pre.get("postgame_actuals"):
        fail("postgame data in pregame publication")
    if pre.get("renderer_versions") != VERSIONS:
        fail("canonical renderer versions not attested")
    forecasts = players(pre.get("forecasts", {}), teams, prediction=True)
    return pre, forecasts, teams, kick, published


def freeze_pregame(store, raw, digest, published_at):
    pre, _, _, _, published = freeze_checked(raw, digest, published_at)
    if published > utcnow():
        fail("future publication")
    return store.put("dual_board_pregame", pre["game_id"] + ":" + digest,
                     {"source_sha256": digest, "payload": pre}, available_at=iso(published))


def ingest_postgame(store, *, pregame_bytes, pregame_sha256, pregame_published_at,
                    actual_bytes, actual_sha256, actual_published_at, source_ref):
    pre, forecasts, teams, kick, published = freeze_checked(pregame_bytes, pregame_sha256, pregame_published_at)
    actual = pinned(actual_bytes, actual_sha256)
    actual_teams, actual_kick = identity(actual)
    available = clock(actual_published_at)
    if (actual.get("schema") != ACTUAL_SCHEMA or actual.get("game_id") != pre["game_id"]
            or actual_teams != teams or actual_kick != kick
            or actual.get("status") != "final" or not kick < available <= utcnow()
            or not isinstance(source_ref, str) or not source_ref.startswith("https://")):
        fail("invalid or unverified-final publication boundary")
    observed = players(actual.get("players"), teams)
    if not observed:
        fail("final player data absent")
    for pid in forecasts.keys() & observed.keys():
        if forecasts[pid]["team"] != observed[pid]["team"]:
            fail("cross-team player mismatch")
    records, gaps = [], []
    for pid, f in sorted(forecasts.items()):
        row = observed.get(pid)
        if row is None:
            gaps.append({"player_id": pid, "reason": "no verified final player row"})
            continue
        comparisons = {}
        for name, expected in sorted(f.get("metrics", {}).items()):
            outcome = row.get("metrics", {}).get(name)
            if expected is not None and outcome is not None:
                comparisons[name] = {"expected": expected, "actual": outcome, "error": outcome - expected}
        if not comparisons:
            gaps.append({"player_id": pid, "reason": "no paired verified metrics"})
            continue
        records.append({"player_id": pid, "team": f["team"], "comparisons": comparisons})
    if not forecasts:
        gaps.append({"reason": "no immutable original player forecast; no forecast grades"})
    gid = pre["game_id"]
    pair_id = content_hash([gid, pregame_sha256, actual_sha256])
    key = gid + ":" + pair_id
    frozen = {"source_sha256": pregame_sha256, "payload": pre}
    body = {
        "game_id": gid, "teams": sorted(teams), "forecast_sha256": pregame_sha256,
        "actual_sha256": actual_sha256, "final_source": source_ref,
        "renderer_versions": VERSIONS, "comparisons": records, "evidence_gaps": gaps,
        "learning_status": "research_only", "numerical_weight": 0,
    }
    items = [
        ("dual_board_pregame", gid + ":" + pregame_sha256, frozen, iso(published)),
        ("dual_board_actuals", gid + ":" + actual_sha256,
         {"source_sha256": actual_sha256, "source_ref": source_ref, "payload": actual}, iso(available)),
        ("dual_board_comparison", key, body, iso(available)),
    ]
    for team in sorted(teams):
        subset = [r for r in records if r["team"] == team]
        if not subset:
            continue
        lid = "dual-board:" + content_hash([pair_id, team])
        lesson = {
            "lesson_id": lid, "source_type": SOURCE_TYPE, "teams": [team],
            "scope": {"team": team, "source_game_id": gid},
            "mechanism": "Prior-game forecast versus measured outcome; investigate opportunity and efficiency before reuse.",
            "supporting_evidence": subset,
            "caveats": ["One game does not establish repeatability or calibrated breakout probability."],
            "confidence": "descriptive_only", "evidence_class": "paired_final_stats",
            "validation_status": "unvalidated_recall_only", "activation_status": "quarantined",
            "numeric_weight": 0, "mandatory_recall": False,
            "source_ref": source_ref, "content_hash": pair_id,
        }
        items.append(("external_lesson", lid, lesson, iso(available)))
    written = store.put_many(items)
    return {"game_id": gid, "comparison_key": key, "paired_players": len(records),
            "evidence_gaps": gaps, "created": sum(r["created"] for r in written),
            "records": [r["rid"] for r in written], "projection_ready": False}


def main():
    from ghost6.memory import MemoryStore
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("pregame", "pregame-sha256", "pregame-published-at", "actual", "actual-sha256", "actual-published-at", "source-ref"):
        p.add_argument("--" + k, required=True)
    p.add_argument("--state-dir")
    a = p.parse_args()
    store = MemoryStore(a.state_dir)
    try:
        print(json.dumps(ingest_postgame(store, pregame_bytes=Path(a.pregame).read_bytes(),
            pregame_sha256=a.pregame_sha256, pregame_published_at=a.pregame_published_at,
            actual_bytes=Path(a.actual).read_bytes(), actual_sha256=a.actual_sha256,
            actual_published_at=a.actual_published_at, source_ref=a.source_ref), sort_keys=True))
    finally:
        store.close()


if __name__ == "__main__":
    main()
