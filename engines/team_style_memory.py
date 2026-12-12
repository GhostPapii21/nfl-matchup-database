"""Descriptive Week 1-13 team and matchup memory from archived nflverse PBP.

This is evidence and explanation only. It does not alter simulation weights,
lesson status, forecasts, or projection readiness. Fields absent from the
source (notably play-action, blitz calls, routes, alignments and assignments)
are explicitly reported as unavailable rather than inferred.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd

SCHEMA = "team-style-memory/1"
UNAVAILABLE = {
    "play_action_rate": "not present in this Week 1-13 play-by-play file",
    "blitz_rate": "not present in this Week 1-13 play-by-play file",
    "true_pressure_rate": "requires charted pressure; sacks and QB hits are event proxies only",
    "route_participation": "not present in this Week 1-13 play-by-play file",
    "slot_outside_alignment": "not present in this Week 1-13 play-by-play file",
    "individual_coverage_assignment": "not present; tacklers are not treated as coverage assignments",
    "coverage_shell": "not present in this Week 1-13 play-by-play file",
    "first_read_share": "not present in this Week 1-13 play-by-play file",
    "route_type_and_participation": "not present in this Week 1-13 play-by-play file",
}


def _num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _rate(n: float, d: float) -> float | None:
    return round(float(n) / float(d), 4) if n is not None and pd.notna(n) and d and pd.notna(d) else None


def _mean(series: pd.Series, digits: int = 3) -> float | None:
    values = _num(series).dropna()
    return round(float(values.mean()), digits) if len(values) else None


def _sum(series: pd.Series) -> float | None:
    value = _num(series).sum(min_count=1)
    return float(value) if pd.notna(value) else None


def _rounded_sum(series: pd.Series) -> float | None:
    value = _sum(series)
    return round(value, 1) if value is not None else None


def _count_one(series: pd.Series) -> int | None:
    values = _num(series)
    return int(values.eq(1).sum()) if values.notna().any() else None


def _event_rate(series: pd.Series) -> float | None:
    values = _num(series).dropna()
    return _rate(values.eq(1).sum(), len(values)) if len(values) else None


def _games(frame: pd.DataFrame) -> int:
    return int(frame.game_id.nunique()) if "game_id" in frame else 0


def _run_splits(frame: pd.DataFrame, yards_col: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for dimension in ("run_location", "run_gap"):
        if dimension not in frame:
            continue
        for value, group in frame[frame[dimension].notna()].groupby(dimension):
            result.setdefault(str(value), {})[dimension] = {
                "attempts": int(len(group)), "yards": _rounded_sum(group[yards_col]),
                "yards_per_attempt": _mean(group[yards_col]),
                "yardage_observed_attempts": int(group[yards_col].notna().sum()),
                "explosive_10plus_count": int(_num(group[yards_col]).ge(10).sum()),
                "games": _games(group),
            }
    return result


def _hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if pd.isna(value) if not isinstance(value, (dict, list, tuple, str, bytes)) else False:
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def _player_table(pbp: pd.DataFrame, roster: pd.DataFrame | None) -> pd.DataFrame:
    if roster is None or roster.empty:
        return pd.DataFrame(columns=["gsis_id", "week", "position", "team", "full_name"])
    r = roster.copy()
    r["week"] = _num(r.week).astype("Int64")
    # Keep one roster row per player-week; ambiguous duplicates are excluded.
    counts = r.groupby(["gsis_id", "week"]).size()
    ambiguous = set(counts[counts > 1].index)
    r = r[~r.set_index(["gsis_id", "week"]).index.isin(ambiguous)]
    return r[["gsis_id", "week", "position", "team", "full_name"]].dropna(subset=["gsis_id"])


def _team_offense(team: str, all_plays: pd.DataFrame) -> dict[str, Any]:
    f = all_plays[(all_plays.posteam == team) & (all_plays.play_type.isin(["pass", "run"]))].copy()
    # Exclude null and deleted records from denominators; retain valid negative yards.
    unknown_deleted = int(f.play_deleted.isna().sum())
    f = f[f.play_deleted.eq(0)]
    pass_plays = f[f.play_type.eq("pass")]
    runs = f[f.play_type.eq("run")]
    dropbacks = f[f.qb_dropback.fillna(0).eq(1)]
    valid = f[f.yards_gained.notna()]
    neutral = f[f.score_differential.abs().le(8)]
    script = {}
    for label, mask in (("leading", f.score_differential.gt(0)), ("tied", f.score_differential.eq(0)), ("trailing", f.score_differential.lt(0))):
        s = f[mask]
        script[label] = {"plays": int(len(s)), "pass_rate": _rate(s.play_type.eq("pass").sum(), len(s)), "run_rate": _rate(s.play_type.eq("run").sum(), len(s)), "games": _games(s)}
    shot_observed = dropbacks.shotgun.dropna()
    shot = shot_observed.eq(1)
    loc = pass_plays[pass_plays.pass_location.notna()]
    loc_counts = loc.pass_location.value_counts()
    length = pass_plays[pass_plays.pass_length.notna()].pass_length.value_counts()
    explosive_pass = pass_plays[pass_plays.yards_gained.ge(20)]
    explosive_rush = runs[runs.yards_gained.ge(10)]
    return {
        "games": _games(f), "plays": int(len(f)),
        "pass_plays": int(len(pass_plays)), "pass_attempts": int(pass_plays.pass_attempt.eq(1).sum()),
        "rush_plays": int(len(runs)), "rushing_attempts": int(runs.rush_attempt.eq(1).sum()),
        "unknown_play_deleted_status_excluded": unknown_deleted,
        "dropbacks": int(len(dropbacks)), "neutral_script_plays": int(len(neutral)),
        "pass_rate": _rate(len(pass_plays), len(f)), "neutral_pass_rate": _rate(neutral.play_type.eq("pass").sum(), len(neutral)),
        "shotgun_dropback_rate": _rate(shot.sum(), len(shot_observed)),
        "under_center_dropback_rate": _rate((~shot).sum(), len(shot_observed)) if len(shot_observed) else None,
        "dropback_shotgun_observed": int(dropbacks.shotgun.notna().sum()),
        "yards_per_play": _mean(valid.yards_gained), "yards_observed_plays": int(valid.yards_gained.notna().sum()),
        "epa_per_play": _mean(valid.epa), "epa_observed_plays": int(valid.epa.notna().sum()),
        "success_rate": _event_rate(valid.success), "success_observed_plays": int(valid.success.notna().sum()),
        "third_down_attempts": int(f.down.eq(3).sum()), "third_down_conversion_rate": _event_rate(f.loc[f.down.eq(3), "third_down_converted"]),
        "third_down_outcomes_observed": int(f.loc[f.down.eq(3), "third_down_converted"].notna().sum()),
        "sacks_taken": _count_one(f.sack) if "sack" in f else None, "sacks_observed_plays": int(f.sack.notna().sum()) if "sack" in f else 0,
        "qb_hits_suffered": _count_one(f.qb_hit) if "qb_hit" in f else None, "qb_hits_observed_plays": int(f.qb_hit.notna().sum()) if "qb_hit" in f else 0,
        "sack_per_dropback": _event_rate(dropbacks.sack) if "sack" in dropbacks else None,
        "qb_hit_per_dropback": _event_rate(dropbacks.qb_hit) if "qb_hit" in dropbacks else None,
        "qb_scrambles": _count_one(dropbacks.qb_scramble) if "qb_scramble" in dropbacks else None,
        "scramble_per_dropback": _event_rate(dropbacks.qb_scramble) if "qb_scramble" in dropbacks else None,
        "air_yards_per_attempt": _mean(pass_plays.air_yards), "air_yards_observed_attempts": int(pass_plays.air_yards.notna().sum()),
        "yac_per_completion": _mean(pass_plays.loc[pass_plays.complete_pass.eq(1) & pass_plays.yards_after_catch.notna(), "yards_after_catch"]),
        "pass_location_attempt_share": {str(k): _rate(v, len(loc)) for k, v in loc_counts.items()},
        "pass_location_attempt_counts": {str(k): int(v) for k, v in loc_counts.items()},
        "pass_location_observed_attempts": int(pass_plays.pass_location.notna().sum()),
        "pass_location_unknown_attempts": int(pass_plays.pass_location.isna().sum()),
        "pass_depth_attempt_share": {str(k): _rate(v, pass_plays.pass_length.notna().sum()) for k, v in length.items()},
        "pass_depth_observed_attempts": int(pass_plays.pass_length.notna().sum()),
        "pass_depth_unknown_attempts": int(pass_plays.pass_length.isna().sum()),
        "explosive_pass_20plus": {"count": int(len(explosive_pass)), "yards_observed_plays": int(pass_plays.yards_gained.notna().sum()), "per_pass_play": _rate(len(explosive_pass), pass_plays.yards_gained.notna().sum()), "games": _games(explosive_pass)},
        "explosive_rush_10plus": {"count": int(len(explosive_rush)), "yards_observed_plays": int(runs.yards_gained.notna().sum()), "per_rush_play": _rate(len(explosive_rush), runs.yards_gained.notna().sum()), "games": _games(explosive_rush)},
        "script": script,
        "run_location_gap_profile": _run_splits(runs, "rushing_yards"),
        "not_measured": {"play_action": UNAVAILABLE["play_action_rate"], "route_participation": UNAVAILABLE["route_participation"], "slot_outside_alignment": UNAVAILABLE["slot_outside_alignment"]},
    }


def _quarterbacks(team: str, plays: pd.DataFrame, player_map: pd.DataFrame | None) -> list[dict[str, Any]]:
    f = plays[(plays.posteam == team) & plays.passer_player_id.notna() & plays.qb_dropback.fillna(0).eq(1)].copy()
    if f.empty:
        return []
    names = f.groupby("passer_player_id").passer_player_name.first().to_dict()
    targets = plays[(plays.posteam == team) & plays.passer_player_id.notna() & plays.receiver_player_id.notna() & plays.pass_attempt.fillna(0).eq(1)].copy()
    targets["week"] = _num(targets.week).astype("Int64")
    target_map = player_map if player_map is not None else pd.DataFrame(columns=["gsis_id", "week", "position", "team", "full_name"])
    targets = targets.merge(target_map, left_on=["receiver_player_id", "week"], right_on=["gsis_id", "week"], how="left", validate="many_to_one")
    out = []
    for pid, qb in f.groupby("passer_player_id", sort=True):
        throws = qb[qb.pass_attempt.fillna(0).eq(1)]
        completions = throws[throws.complete_pass.fillna(0).eq(1)]
        def shares(col):
            c = throws[col].value_counts(dropna=True)
            d = int(throws[col].notna().sum())
            return {str(k): _rate(v, d) for k, v in c.items()}
        third = qb[qb.down.eq(3)]
        qt = targets[targets.passer_player_id.eq(pid)]
        by_pos = qt.position.fillna("unknown").value_counts()
        pos_n = int(qt.position.notna().sum())
        short_rb_targets = qt.position.eq("RB") & qt.pass_length.eq("short")
        target_leaders = []
        for receiver_id, rt in qt.groupby("receiver_player_id", sort=True):
            target_leaders.append({
                "player_id": str(receiver_id),
                "name": rt.receiver_player_name.dropna().iloc[0] if rt.receiver_player_name.notna().any() else None,
                "position": rt.position.dropna().mode().iloc[0] if rt.position.notna().any() else "unknown",
                "target_records": int(len(rt)), "receptions": _count_one(rt.complete_pass),
                "receiving_yards": _rounded_sum(rt.receiving_yards),
            })
        target_leaders.sort(key=lambda row: (-row["target_records"], row["player_id"]))
        out.append({
            "player_id": str(pid), "name": names.get(pid), "games": _games(qb), "dropbacks": int(len(qb)), "pass_attempts": int(len(throws)),
            "completion_rate": _event_rate(throws.complete_pass), "completion_outcomes_observed": int(throws.complete_pass.notna().sum()), "air_yards_per_attempt": _mean(throws.air_yards),
            "left_middle_right_share": shares("pass_location"), "short_deep_share": shares("pass_length"),
            "target_records_by_roster_position": {str(k): int(v) for k, v in by_pos.items()},
            "target_share_by_roster_position": {str(k): _rate(v, pos_n) for k, v in by_pos.items()} if pos_n else {},
            "leading_targeted_receivers": target_leaders[:8],
            "short_depth_RB_target_records": int(short_rb_targets.sum()),
            "short_depth_RB_target_note": "depth/position proxy only; not labeled as a checkdown",
            "third_down_attempts": int(len(third)), "third_down_conversion_rate": _event_rate(third.third_down_converted),
            "scrambles": _count_one(qb.qb_scramble), "scrambles_per_dropback": _event_rate(qb.qb_scramble),
            "sacks": _count_one(qb.sack), "qb_hits": _count_one(qb.qb_hit),
        })
    return sorted(out, key=lambda row: (-row["dropbacks"], row["player_id"]))


def _receivers(team: str, plays: pd.DataFrame, player_map: pd.DataFrame | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    f = plays[(plays.posteam == team) & plays.receiver_player_id.notna() & plays.pass_attempt.fillna(0).eq(1)].copy()
    if f.empty:
        return [], []
    f["week"] = _num(f.week).astype("Int64")
    mapping = player_map if player_map is not None else pd.DataFrame(columns=["gsis_id", "week", "position", "team", "full_name"])
    f = f.merge(mapping, left_on=["receiver_player_id", "week"], right_on=["gsis_id", "week"], how="left", validate="many_to_one")
    players = []
    for pid, p in f.groupby("receiver_player_id", sort=True):
        # Receiver player IDs in nflverse are target identifiers, including incomplete targets when available.
        players.append({
            "player_id": str(pid), "name": p.receiver_player_name.dropna().iloc[0] if p.receiver_player_name.notna().any() else None,
            "position": p.position.dropna().mode().iloc[0] if p.position.notna().any() else "unknown",
            "team_from_weekly_roster": p.team.dropna().mode().iloc[0] if p.team.notna().any() else None,
            "games_with_target_record": _games(p), "target_records": int(len(p)), "receptions": _count_one(p.complete_pass),
            "completion_outcomes_observed": int(p.complete_pass.notna().sum()),
            "receiving_yards": _rounded_sum(p.receiving_yards), "yards_per_target_record": _mean(p.receiving_yards),
            "air_yards_mean": _mean(p.air_yards), "yac": _rounded_sum(p.yards_after_catch),
            "left_middle_right_target_share": {str(k): _rate(v, p.pass_location.notna().sum()) for k, v in p.pass_location.value_counts(dropna=True).items()},
            "deep_target_records": int(p.pass_length.eq("deep").sum()),
            "red_zone_target_records": int(p.yardline_100.le(20).fillna(False).sum()),
        })
    players.sort(key=lambda x: (-x["target_records"], x["player_id"]))
    # Duo summary includes zero target for a player only when roster evidence says active that week.
    # This source cannot safely identify active zero-target games, so it reports shared target games only.
    game_rec = f.groupby(["game_id", "receiver_player_id"], as_index=False).agg(targets=("receiver_player_id", "size"), rec_yards=("receiving_yards", lambda values: values.sum(min_count=1)), position=("position", "first"))
    ids = sorted(game_rec.receiver_player_id.unique())
    target_sets = {pid: set(game_rec.loc[game_rec.receiver_player_id.eq(pid), "game_id"]) for pid in ids}
    name_by_id = f.groupby("receiver_player_id").receiver_player_name.first().to_dict()
    duos = []
    for a, b in combinations(ids, 2):
        shared = sorted(target_sets[a] & target_sets[b])
        if not shared:
            continue
        sub = game_rec[game_rec.game_id.isin(shared) & game_rec.receiver_player_id.isin([a, b])]
        pa = sub[sub.receiver_player_id.eq(a)].rec_yards
        pb = sub[sub.receiver_player_id.eq(b)].rec_yards
        duos.append({"player_ids": [str(a), str(b)], "players": [name_by_id.get(a), name_by_id.get(b)], "shared_target_games": len(shared), "shared_game_ids": shared,
                     "a_mean_yards_in_shared_target_games": _mean(pa), "b_mean_yards_in_shared_target_games": _mean(pb),
                     "zero_target_claim": "not evaluated; inactive status and active zero-target games are not established by this summary"})
    duos.sort(key=lambda x: (-x["shared_target_games"], x["player_ids"]))
    return players, duos[:100]


def _defense(team: str, plays: pd.DataFrame, player_map: pd.DataFrame | None, blitz_frame: pd.DataFrame | None = None) -> dict[str, Any]:
    f = plays[(plays.defteam == team) & plays.play_type.isin(["pass", "run"])].copy()
    f = f[f.play_deleted.eq(0)]
    passes = f[f.play_type.eq("pass")]
    runs = f[f.play_type.eq("run")]
    # Classify receiving production only when player-week roster identity resolves uniquely.
    rec = f[f.receiver_player_id.notna() & f.pass_attempt.fillna(0).eq(1)].copy()
    rec["week"] = _num(rec.week).astype("Int64")
    mapping = player_map if player_map is not None else pd.DataFrame(columns=["gsis_id", "week", "position", "team", "full_name"])
    rec = rec.merge(mapping, left_on=["receiver_player_id", "week"], right_on=["gsis_id", "week"], how="left", validate="many_to_one")
    target_rows_all = int(plays[(plays.defteam == team) & plays.receiver_player_id.notna() & plays.pass_attempt.fillna(0).eq(1)].shape[0])
    pos = {}
    for position in ("WR", "TE", "RB"):
        p = rec[rec.position.eq(position)]
        pos[position] = {"roster_matched_target_records": int(len(p)), "games": _games(f), "receptions": _count_one(p.complete_pass), "completion_outcomes_observed": int(p.complete_pass.notna().sum()), "receiving_yards": _rounded_sum(p.receiving_yards),
                         "yards_per_target_record": _mean(p.receiving_yards), "targets_per_defensive_game": _rate(len(p), _games(f))}
    blitz = None
    if blitz_frame is not None and not blitz_frame.empty:
        found = blitz_frame[(blitz_frame.defteam.astype(str) == team) & (blitz_frame.season.astype(str) == "2026")]
        if len(found) == 1:
            r = found.iloc[0]
            blitz = {"status": "stale_early_season", "season": 2026, "weeks_available": "Weeks 1-4 only", "games": int(_num(pd.Series([r.get("games")])).fillna(0).iloc[0]),
                     "dropbacks": int(_num(pd.Series([r.get("dropbacks")])).fillna(0).iloc[0]), "blitz_rate": _clean(r.get("blitz_rate")),
                     "source_note": str(r.get("note") or ""), "use": "context only; not the current Week 1-13 rate"}
    return {
        "games": _games(f), "scrimmage_plays_faced": int(len(f)), "pass_plays_faced": int(len(passes)), "rush_plays_faced": int(len(runs)),
        "pass_yards_allowed_per_game": _rate(_sum(passes.passing_yards), _games(f)), "pass_yardage_observed_plays": int(passes.passing_yards.notna().sum()),
        "rush_yards_allowed_per_game": _rate(_sum(runs.rushing_yards), _games(f)), "rush_yardage_observed_plays": int(runs.rushing_yards.notna().sum()),
        "pass_location_profile_allowed": {str(k): {
            "target_records": int(len(g)), "receptions": _count_one(g.complete_pass),
            "receiving_yards": _rounded_sum(g.receiving_yards),
            "yards_per_target_record": _mean(g.receiving_yards),
        } for k, g in rec[rec.pass_location.notna()].groupby("pass_location")},
        "pass_location_yards_allowed": {str(k): _rounded_sum(g.receiving_yards) for k, g in rec[rec.pass_location.notna()].groupby("pass_location")},
        "pass_location_target_record_share": {str(k): _rate(v, rec.pass_location.notna().sum()) for k, v in rec.pass_location.value_counts(dropna=True).items()},
        "run_lane_yards_allowed": {str(k): _rounded_sum(g.rushing_yards) for k, g in runs[runs.run_location.notna()].groupby("run_location")},
        "run_gap_yards_allowed": {str(k): _rounded_sum(g.rushing_yards) for k, g in runs[runs.run_gap.notna()].groupby("run_gap")},
        "run_location_gap_profile_allowed": _run_splits(runs, "rushing_yards"),
        "explosive_pass_20plus": {"count": int(passes.yards_gained.ge(20).sum()), "yards_observed_plays": int(passes.yards_gained.notna().sum()), "per_pass_play": _rate(passes.yards_gained.ge(20).sum(), passes.yards_gained.notna().sum())},
        "explosive_rush_10plus": {"count": int(runs.yards_gained.ge(10).sum()), "yards_observed_plays": int(runs.yards_gained.notna().sum()), "per_rush_play": _rate(runs.yards_gained.ge(10).sum(), runs.yards_gained.notna().sum())},
        "sacks_recorded": _count_one(f.sack), "qb_hits_recorded": _count_one(f.qb_hit), "sacks_per_dropback_faced": _event_rate(f.loc[f.qb_dropback.eq(1), "sack"]),
        "positional_receiving_allowed": pos,
        "receiving_target_identity_coverage": {
            "target_records": target_rows_all,
            "position_matched_target_records": int(rec.position.notna().sum()),
            "position_unknown_target_records": int(rec.position.isna().sum()),
            "note": "position joined by GSIS ID and same-week roster; unknowns remain unclassified",
        },
        "blitz_rate": None, "blitz_rate_note": UNAVAILABLE["blitz_rate"],
        "early_season_ftn_blitz_context": blitz,
        "true_pressure_rate": None, "pressure_note": UNAVAILABLE["true_pressure_rate"],
        "coverage_shell": None, "coverage_note": UNAVAILABLE["coverage_shell"],
    }


def build_memory(pbp: pd.DataFrame, roster: pd.DataFrame | None = None, *, source_path: str = "unknown", roster_path: str = "unknown", pulled_at: str = "unknown", as_of: str, blitz_frame: pd.DataFrame | None = None, blitz_path: str = "unknown", teams: list[str] | None = None) -> dict[str, Any]:
    required = {"game_id", "game_date", "week", "season", "posteam", "defteam", "play_type", "yards_gained"}
    missing = sorted(required - set(pbp.columns))
    if missing:
        raise ValueError(f"PBP schema missing required columns: {missing}")
    cutoff_day = pd.Timestamp(as_of).date()
    rows = pbp[pbp.season.eq(2026) & pbp.week.between(1, 13)].copy()
    # game_date is date-only in this source; exclude same-day games to avoid
    # admitting a result when the exact kickoff ordering is unknowable.
    rows["_game_day"] = pd.to_datetime(rows.game_date, errors="coerce").dt.date
    rows = rows[rows._game_day.notna() & (rows._game_day < cutoff_day)].copy()
    if "season_type" in rows:
        rows = rows[rows.season_type.eq("REG")].copy()
    if rows.empty:
        raise ValueError("no Week 1-13 2026 PBP rows")
    if "play_id" in rows and rows.duplicated(["game_id", "play_id"]).any():
        raise ValueError("duplicate game_id/play_id rows in source PBP; refusing to double-count")
    teams = sorted(set(teams or []) | set(rows.posteam.dropna().unique()) | set(rows.defteam.dropna().unique()))
    player_map = _player_table(rows, roster).drop_duplicates(["gsis_id", "week"])
    result = {}
    for team in teams:
        offense = rows[rows.posteam.eq(team)]
        defense = rows[rows.defteam.eq(team)]
        players, duos = _receivers(team, rows, player_map)
        result[team] = {
            "team": team, "sample_weeks": sorted(int(x) for x in offense.week.dropna().unique()),
            "offense": _team_offense(team, rows), "quarterbacks": _quarterbacks(team, rows, player_map),
            "receivers": players[:30], "receiver_duos": duos,
            "running_backs": _running_backs(team, rows), "defense": _defense(team, rows, player_map, blitz_frame),
        }
    # Relative league context is descriptive, not a calibrated opponent adjustment.
    metric_paths = [
        ("offense", "yards_per_play", True), ("offense", "epa_per_play", True),
        ("offense", "success_rate", True), ("offense", "explosive_pass_20plus", True),
        ("offense", "explosive_rush_10plus", True),
        ("defense", "pass_yards_allowed_per_game", False), ("defense", "rush_yards_allowed_per_game", False),
        ("defense", "explosive_pass_20plus", False), ("defense", "explosive_rush_10plus", False),
    ]
    for section, key, high_is_good in metric_paths:
        values = {}
        for team, card in result.items():
            value = card[section].get(key)
            if isinstance(value, dict):
                value = value.get("per_pass_play" if "pass" in key else "per_rush_play")
            if value is not None:
                values[team] = float(value)
        ordered = sorted(values, key=lambda t: ((-values[t]) if high_is_good else values[t], t))
        n = len(ordered)
        for rank, team in enumerate(ordered, 1):
            card = result[team][section]
            card.setdefault("league_context", {})[key] = {
                "rank": rank, "teams_with_data": n,
                "direction": "higher_is_better" if high_is_good else "lower_is_better",
                "value": values[team], "warning": "descriptive 2026 W1-13 ordinal; not opponent-adjusted or a causal effect",
            }
    for card in result.values():
        for values in card["defense"]["positional_receiving_allowed"].values():
            values["receiving_yards_allowed_per_game"] = _rate(values["receiving_yards"], values["games"])
    for team, card in result.items():
        for position, values in card["defense"]["positional_receiving_allowed"].items():
            league = {t: c["defense"]["positional_receiving_allowed"].get(position, {}).get("receiving_yards_allowed_per_game") for t, c in result.items()}
            league = {t: v for t, v in league.items() if v is not None}
            order = sorted(league, key=lambda t: (league[t], t))
            values["league_context"] = {"yards_allowed_rank_low_to_high": order.index(team) + 1, "teams_with_data": len(order), "warning": "descriptive positional yards allowed; player availability and opponent quality are not adjusted"} if team in league else None
    source = Path(source_path)
    digest = _hash(source) if source.is_file() else None
    return {
        "schema": SCHEMA, "season": 2026, "week_start": 1, "week_end": 13,
        "pulled_at": pulled_at, "forecast_as_of": as_of, "source": source_path, "source_sha256": digest,
        "roster_source": roster_path, "roster_source_sha256": _hash(Path(roster_path)) if roster_path != "unknown" and Path(roster_path).is_file() else None,
        "blitz_context_source": blitz_path, "blitz_context_source_sha256": _hash(Path(blitz_path)) if blitz_path != "unknown" and Path(blitz_path).is_file() else None,
        "roster_available_weeks": sorted(int(x) for x in roster.week.dropna().unique()) if roster is not None and "week" in roster else [],
        "source_game_count": int(rows.game_id.nunique()), "source_play_rows": int(len(rows)),
        "games_by_week": {str(int(week)): int(group.game_id.nunique()) for week, group in rows.groupby("week")},
        "duplicate_game_play_keys": 0,
        "season_type_values": sorted(str(x) for x in rows.season_type.dropna().unique()) if "season_type" in rows else [],
        "purpose": "descriptive research and matchup explanation only; not production weights or validated lessons",
        "projection_ready": False, "measured_fields": ["play mix", "shotgun dropback rate", "pass direction/depth", "targets/receptions/yards", "run location/gap", "score-state play mix", "sacks and QB hits as event counts", "explosive plays using stated thresholds"],
        "unavailable_fields": UNAVAILABLE, "teams": result,
    }


def _running_backs(team: str, rows: pd.DataFrame) -> list[dict[str, Any]]:
    f = rows[(rows.posteam == team) & rows.rusher_player_id.notna() & rows.rush_attempt.fillna(0).eq(1)].copy()
    if f.empty:
        return []
    out = []
    for pid, p in f.groupby("rusher_player_id", sort=True):
        out.append({"player_id": str(pid), "name": p.rusher_player_name.dropna().iloc[0] if p.rusher_player_name.notna().any() else None,
                    "games_with_carry": _games(p), "carries": int(len(p)), "yards": _rounded_sum(p.rushing_yards), "yards_per_carry": _mean(p.rushing_yards),
                    "explosive_carries_10plus": int(p.rushing_yards.ge(10).sum()), "rush_yardage_observed_carries": int(p.rushing_yards.notna().sum()), "explosive_carry_rate_10plus": _rate(p.rushing_yards.ge(10).sum(), p.rushing_yards.notna().sum()),
                    "left_middle_right_yards": {str(k): _rounded_sum(g.rushing_yards) for k, g in p[p.run_location.notna()].groupby("run_location")},
                    "run_location_gap_profile": _run_splits(p, "rushing_yards"),
                    "yards_by_run_gap": {str(k): _rounded_sum(g.rushing_yards) for k, g in p[p.run_gap.notna()].groupby("run_gap")},
                    "script": {label: {"carries": int(len(q)), "yards_per_carry": _mean(q.rushing_yards)} for label, mask in (("leading", p.score_differential.gt(0)), ("tied", p.score_differential.eq(0)), ("trailing", p.score_differential.lt(0))) for q in [p[mask]]}})
    return sorted(out, key=lambda x: (-x["carries"], x["player_id"]))[:15]


def build_matchup_cards(memory: dict[str, Any], matchups: list[tuple[str, str, str]]) -> dict[str, Any]:
    games = []
    for game_id, away, home in matchups:
        a, h = memory[away], memory[home]
        games.append({"game_id": game_id, "away": away, "home": home,
                      "away_style": a, "home_style": h,
                      "observed_matchup_notes": [
                          f"{away} offense and {home} defense are summarized from the same W1-13 PBP window; compare sample sizes before interpreting rates.",
                          "Team passing location can be compared to opponent location allowed; it does not identify coverage responsibility or slot/outside matchups.",
                          "Receiver duo statistics count games with target records for both players; they do not establish active zero-target games.",
                      ], "projection_ready": False})
    return {"schema": "team-style-matchups/1", "window": "2026 Weeks 1-13", "purpose": "research explanation only", "projection_ready": False, "games": games}


def render_matchup_report(cards: dict[str, Any]) -> str:
    """Render measured comparisons; keep all caveats visible in the report."""
    lines = ["# Week 14 Sunday team-style review", "", "Window: 2026 regular-season Weeks 1-13. Descriptive evidence only; no projection weights or lesson status changed.", ""]
    for game in cards.get("games", []):
        lines += [f"## {game['away']} at {game['home']} ({game['game_id']})", ""]
        for offense, defense in ((game["away"], game["home"]), (game["home"], game["away"])):
            off = game[f"{ 'away' if offense == game['away'] else 'home' }_style"]
            attack, defend = off["offense"], game[f"{ 'home' if defense == game['home'] else 'away' }_style"]["defense"]
            if off["team"] != offense:
                # Defensive style object is the same team record; the indexing above is intentionally explicit.
                off = game["away_style"] if offense == game["away"] else game["home_style"]
            rank = attack.get("league_context", {}).get("epa_per_play", {})
            defense_rank = defend.get("league_context", {}).get("pass_yards_allowed_per_game", {})
            lines.append(f"- **{offense} offense vs {defense} defense** ({attack.get('games')} offense games / {defend.get('games')} defense games): "
                         f"pass rate {attack.get('pass_rate')}, neutral pass rate {attack.get('neutral_pass_rate')}, shotgun dropback rate {attack.get('shotgun_dropback_rate')}, "
                         f"EPA/play {attack.get('epa_per_play')} (league ordinal {rank.get('rank')}/{rank.get('teams_with_data')}), "
                         f"explosive pass ≥20 yd {attack.get('explosive_pass_20plus', {}).get('per_pass_play')}, rush ≥10 yd {attack.get('explosive_rush_10plus', {}).get('per_rush_play')}; "
                         f"defense pass yards allowed/game {defend.get('pass_yards_allowed_per_game')} (lower-to-higher ordinal {defense_rank.get('rank')}/{defense_rank.get('teams_with_data')}).")
            lines.append(f"  - Pass-location attempt shares: {attack.get('pass_location_attempt_share')}; depth shares: {attack.get('pass_depth_attempt_share')}; script mix: {attack.get('script')}.")
            qbs = attack.get("quarterbacks", [])[:2]
            if qbs:
                lines.append("  - QB evidence: " + "; ".join(f"{q.get('name')} ({q.get('dropbacks')} dropbacks/{q.get('games')} games; location {q.get('left_middle_right_share')}; 3rd-down conversion {q.get('third_down_conversion_rate')}; scramble/dropback {q.get('scrambles_per_dropback')})" for q in qbs) + ".")
                for qb in qbs[:1]:
                    qb_targets = qb.get("leading_targeted_receivers", [])[:4]
                    if qb_targets:
                        lines.append("  - " + qb.get("name", "QB") + " target leaders: " + "; ".join(f"{r.get('name')} [{r.get('position')}], {r.get('target_records')} targets, {r.get('receiving_yards')} yd" for r in qb_targets) + ".")
            rbs = attack.get("running_backs", [])[:2]
            if rbs:
                lines.append("  - Carry leaders: " + "; ".join(f"{r.get('name')} {r.get('carries')} carries, {r.get('yards_per_carry')} y/c, {r.get('explosive_carries_10plus')} 10+ carries" for r in rbs) + ".")
                for rb in rbs[:1]:
                    lines.append("  - " + rb.get("name", "RB") + " run location/gap volume and efficiency: " + str(rb.get("run_location_gap_profile")) + ".")
            receivers = attack.get("receivers", [])[:4]
            if receivers:
                lines.append("  - Target leaders: " + "; ".join(f"{r.get('name')} [{r.get('position')}] {r.get('target_records')} target records, {r.get('receiving_yards')} receiving yards, {r.get('left_middle_right_target_share')} location share" for r in receivers) + ".")
            duos = attack.get("receiver_duos", [])[:3]
            if duos:
                lines.append("  - Receiver pair overlap (games where both had target records): " + "; ".join(f"{pair.get('players')} in {pair.get('shared_target_games')} games; mean yards {pair.get('a_mean_yards_in_shared_target_games')}/{pair.get('b_mean_yards_in_shared_target_games')}" for pair in duos) + ".")
            pos = defend.get("positional_receiving_allowed", {})
            lines.append("  - Receiving allowed by roster position (yards/game; low-to-high league rank): " + "; ".join(f"{p} {x.get('receiving_yards_allowed_per_game')} yd/game, rank {((x.get('league_context') or {}).get('yards_allowed_rank_low_to_high'))}/{((x.get('league_context') or {}).get('teams_with_data'))}; {x.get('roster_matched_target_records')} roster-matched targets" for p, x in pos.items()) + ".")
            lines.append(f"  - Defense pass target-location shares: {defend.get('pass_location_target_record_share')}; pass-zone counts/yards: {defend.get('pass_location_profile_allowed')}; run-lane/gap attempts, yards/carry and explosive counts: {defend.get('run_location_gap_profile_allowed')}.")
            lines.append(f"  - Blitz context (explicitly stale): {defend.get('early_season_ftn_blitz_context')}; current W1-13 blitz calls are not in the PBP source.")
        lines.append("")
    lines += ["## Evidence limits", "", "- `play_action_rate`, blitz calls, true charted pressure, route participation, slot/outside alignment, coverage shells, and individual coverage assignments are unavailable in this PBP extract and are not inferred.", "- Sack and QB-hit counts are events, not a pressure attribution model.", "- Target leaders and receiver-pair overlap describe recorded target games. Zero targets do not imply a player was active; no inactive status is inferred.", "- Team rates are descriptive and not opponent-adjusted. Small samples and player availability may explain rankings. This report does not change projections or produce betting recommendations.", ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbp", required=True)
    parser.add_argument("--roster")
    parser.add_argument("--ftn-blitz", help="Optional historical table; 2026 slice is known to cover Weeks 1-4 only")
    parser.add_argument("--out", required=True)
    parser.add_argument("--pulled-at", default="unknown")
    parser.add_argument("--as-of", required=True, help="Timezone-aware point-in-time cutoff; same-day games are excluded")
    parser.add_argument("--matchups-json", help="JSON array of [game_id, away_team, home_team] rows")
    parser.add_argument("--cards-out", help="Optional research-only matchup-card JSON output")
    parser.add_argument("--report-out", help="Optional human-readable matchup report output")
    args = parser.parse_args(argv)
    pbp = pd.read_parquet(args.pbp)
    roster = pd.read_parquet(args.roster) if args.roster else None
    blitz = pd.read_csv(args.ftn_blitz) if args.ftn_blitz else None
    doc = build_memory(pbp, roster, source_path=args.pbp, roster_path=args.roster or "unknown", pulled_at=args.pulled_at, as_of=args.as_of, blitz_frame=blitz, blitz_path=args.ftn_blitz or "unknown")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(_clean(doc), indent=2, sort_keys=True) + "\n")
    if args.matchups_json and args.cards_out:
        matchups = json.loads(Path(args.matchups_json).read_text())
        cards = build_matchup_cards(doc["teams"], [tuple(row) for row in matchups])
        Path(args.cards_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.cards_out).write_text(json.dumps(_clean(cards), indent=2, sort_keys=True) + "\n")
        if args.report_out:
            Path(args.report_out).write_text(render_matchup_report(cards))
    print(json.dumps({"teams": len(doc["teams"]), "games": doc["source_game_count"], "rows": doc["source_play_rows"], "sha256": doc["source_sha256"], "projection_ready": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
