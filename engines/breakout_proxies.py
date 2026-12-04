"""Opt-in descriptive proxies, never player alignment, shell-causal evidence or a boost."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
from math import isfinite
import re

PERSONNEL = ("11", "12", "13")
ROLES = ("WR1", "TE1")


def _utc(x):
    try:
        t = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return t if t.utcoffset() is not None else None
    except (AttributeError, TypeError, ValueError):
        return None


def _num(x):
    return type(x) in (float, int) and isfinite(x)


def _cutoff(as_of_utc):
    t = _utc(as_of_utc)
    if t is None:
        raise ValueError("as_of_utc must include an offset")
    return t


def _known(row, cutoff, source_kind):
    event, available = _utc(row.get("event_utc")), _utc(row.get("available_utc"))
    return (row.get("source_kind") == source_kind and event is not None and available is not None
            and event <= available < cutoff and isinstance(row.get("source_id"), str)
            and bool(row["source_id"].strip()) and isinstance(row.get("source_sha256"), str)
            and re.fullmatch("[a-f0-9]{64}", row["source_sha256"]) is not None)


def _unique(rows, fields):
    out, conflicted = {}, set()
    for row in rows:
        key = tuple(row.get(k) for k in fields)
        if not all(isinstance(k, str) and k for k in key) or key in conflicted:
            continue
        if key in out and out[key] != row:
            del out[key]
            conflicted.add(key)
        else:
            out[key] = row
    return [v for _, v in sorted(out.items())], len(conflicted)


def personnel_group(value):
    """Normalize actual charted packages, never infer 11 from an empty label."""
    if not isinstance(value, str):
        return None
    if value in PERSONNEL:
        return value
    pairs = [re.fullmatch(r"\s*(\d+)\s+([A-Z]+)\s*", x) for x in value.split(",")]
    if not all(pairs):
        return None
    counts = Counter()
    for pair in pairs:
        counts[pair[2]] += int(pair[1])
    if (sum(counts.values()) != 11 or counts["QB"] != 1 or counts["RB"] != 1 or counts["FB"]
            or counts["TE"] + counts["WR"] != 4
            or set(counts) - {"C", "G", "T", "OL", "QB", "RB", "TE", "WR"}):
        return None
    code = "1" + str(counts["TE"])
    return code if code in PERSONNEL else None


def _label(position, personnel, adot):
    # Heuristic label only: no claim about any specific snap or a posterior.
    underneath = 0 <= adot < 8.5
    if position == "RB" and underneath:
        return "outlet_proxy"
    if position == "TE" and underneath:
        return "inline_proxy" if personnel in ("12", "13") else "slot_proxy"
    if position == "WR":
        if personnel == "11" and underneath:
            return "slot_proxy"
        if adot >= 12:
            return "wide_proxy"
    return None


def _alignment_cells(rows, min_targets):
    groups = defaultdict(list)
    for r in rows:
        p = personnel_group(r.get("personnel"))
        if p and r.get("position") in ("WR", "TE", "RB") and _num(r.get("air_yards")):
            groups[p].append(r)
    result = {}
    for p in PERSONNEL:
        rs = groups[p]
        n = len(rs)
        adot = sum(r["air_yards"] for r in rs) / n if n else None
        positions = {r["position"] for r in rs}
        label = _label(next(iter(positions)), p, adot) if n >= min_targets and len(positions) == 1 else None
        result[p] = {"historical_targets": n, "historical_adot": adot,
                     "deterministic_alignment_proxy": label, "observed_alignment": None}
    return result, len(rows) - sum(map(len, groups.values()))


def alignment_proxy(rows, *, player_id, as_of_utc, min_targets=5):
    """Group actual personnel-labelled historical targets and classify aDOT archetypes.

    Row: player_id, position WR/TE/RB, personnel '11'/'12'/'13', game_id,
    play_id, air_yards, event_utc, available_utc, source_id, source_sha256,
    source_kind='historical_personnel_target_join'. Never join team-wide
    personnel rates to individual targets or coerce ambiguous personnel.
    """
    cutoff = _cutoff(as_of_utc)
    if type(min_targets) is not int or min_targets < 1:
        raise ValueError("min_targets must be positive integer")
    validated = [r for r in rows if r.get("player_id") == player_id and
                 _known(r, cutoff, "historical_personnel_target_join")]
    distinct, conflicts = _unique(validated, ("game_id", "play_id", "player_id"))
    result, incomplete = _alignment_cells(distinct, min_targets)
    return {"status": "research_proxy" if any(v["deterministic_alignment_proxy"] for v in result.values()) else "unknown",
            "player_id": player_id, "as_of_utc": as_of_utc, "by_personnel": result,
            "eligible_source_ids": sorted({r["source_id"] for r in distinct}), "conflicting_keys": conflicts,
            "incomplete_personnel_depth_rows": incomplete,
            "available_at_utc": max(_utc(r["available_utc"]) for r in distinct).isoformat() if distinct else None,
            "observed_alignment": None, "projection_ready": False}


def target_share_suppression_proxy(rows, shells, *, defense, role, as_of_utc, min_games=3):
    """Shell-weighted below-peer target-share delta, not a causal multiplier.

    Rows: one audited full postgame offense-game target ledger per role:
    game_id, offense, defense, role, player_id, targets, eligible_team_targets,
    role_frozen_utc (before real kickoff), actual_kickoff_utc, event_utc,
    available_utc, source_id/hash and source_kind='pregame_role_target_ledger'.
    Shells: team, snapshot_id, pre_snap_two_high_rate, explicit window end as
    event_utc, published availability, source_id/hash, scope='team_aggregate',
    source_kind='dated_pre_snap_two_high'. MOFO / NGS split-safety post-snap /
    windows with unknown dates are ineligible. No matching by outcome.
    """
    cutoff = _cutoff(as_of_utc)
    if role not in ROLES or type(min_games) is not int or min_games < 1:
        raise ValueError("role must be WR1 or TE1 and min_games positive")
    valid = []
    for r in rows:
        if r.get("role") != role or not _known(r, cutoff, "pregame_role_target_ledger"):
            continue
        frozen, kickoff, final = map(_utc, (r.get("role_frozen_utc"), r.get("actual_kickoff_utc"), r.get("event_utc")))
        n, d = r.get("targets"), r.get("eligible_team_targets")
        if (frozen is None or kickoff is None or not frozen < kickoff <= final
                or not isinstance(r.get("offense"), str) or not isinstance(r.get("defense"), str)
                or not isinstance(r.get("player_id"), str) or not r["player_id"]
                or type(n) is not int or type(d) is not int or not 0 <= n <= d or d < 1):
            continue
        valid.append(r)
    valid, conflicts = _unique(valid, ("game_id", "offense", "role"))
    matched = [r for r in valid if r["defense"] == defense]
    peers = [r for r in valid if r["defense"] != defense]
    def stats(rs):
        observations = len(rs)
        numer = sum(r["targets"] for r in rs)
        denom = sum(r["eligible_team_targets"] for r in rs)
        return {"games": observations, "role_targets": numer, "team_targets": denom,
                "target_share": numer / denom if observations >= min_games else None}
    observed, comparison = stats(matched), stats(peers)
    srows, shell_conflicts = _unique([s for s in shells if s.get("team") == defense and
        _known(s, cutoff, "dated_pre_snap_two_high") and s.get("scope") == "team_aggregate" and
        _num(s.get("pre_snap_two_high_rate")) and 0 <= s["pre_snap_two_high_rate"] <= 1],
        ("team", "snapshot_id"))
    latest = max((_utc(s["event_utc"]), _utc(s["available_utc"])) for s in srows) if srows else None
    choices = [s for s in srows if (_utc(s["event_utc"]), _utc(s["available_utc"])) == latest]
    shell = choices[0] if len(choices) == 1 else None
    delta = (comparison["target_share"] - observed["target_share"]
             if observed["target_share"] is not None and comparison["target_share"] is not None else None)
    effect = shell["pre_snap_two_high_rate"] * delta if delta is not None and shell else None
    return {"defense": defense, "role": role, "as_of_utc": as_of_utc, "opponents_facing_defense": observed,
            "league_excluding_defense": comparison, "league_minus_defense_share": delta,
            "shell_evidence": shell, "shell_weighted_suppression_proxy": effect,
            "status": "research_proxy" if effect is not None else "unknown",
            "conflicting_game_roles": conflicts, "conflicting_shell_snapshots": shell_conflicts,
            "available_at_utc": max(_utc(r["available_utc"]) for r in [*valid, shell]).isoformat() if shell else None,
            "causal_suppression": None, "applied_multiplier": None, "projection_ready": False}


def build_candidate_plan(alignment_results, suppression_results, *, as_of_utc, max_suppression=.15):
    """Prepare an explicitly opted-in, noncausal research candidate; never execute it.

    Both maps are keyed by canonical eligible player ID. Caller must associate
    the suppression result with the player's frozen WR1/TE1 role for this game,
    keep the opponent/role match, and use only named eligible recipients.
    """
    cutoff = _utc(as_of_utc)
    if not cutoff or not _num(max_suppression) or not 0 <= max_suppression <= .25:
        raise ValueError("valid cutoff and suppression cap in [0, .25] required")
    alignment, multipliers, available = {}, {}, []
    for pid, r in alignment_results.items():
        when = _utc(r.get("available_at_utc"))
        if (r.get("player_id") == pid and r.get("as_of_utc") == as_of_utc and when is not None and when < cutoff
                and r.get("status") == "research_proxy"):
            labels = {p: v.get("deterministic_alignment_proxy") for p, v in r["by_personnel"].items()
                      if p in PERSONNEL and v.get("deterministic_alignment_proxy") in ("inline_proxy", "slot_proxy", "wide_proxy", "outlet_proxy")}
            if labels:
                alignment[pid] = labels
                available.append(when)
    for pid, r in suppression_results.items():
        when = _utc(r.get("available_at_utc"))
        val = r.get("shell_weighted_suppression_proxy")
        if (r.get("as_of_utc") == as_of_utc and when is not None and when < cutoff and r.get("status") == "research_proxy"
                and _num(val) and val > 0 and max_suppression > 0):
            multipliers[pid] = 1 - min(max_suppression, val)
            available.append(when)
    return {"target_multipliers": multipliers, "scheme_alignment": alignment,
            "available_at_utc": max(available).isoformat() if available else None,
            "evidence_tier": "deterministic_noncausal_research_proxy", "projection_ready": False}

_ALIGNMENT_2025_SOURCES = {
    "pbp": ("fixtures/week8/phase_walk/src/pbp25.parquet",
            "c6ecedd6d678cc37ed316b23ef84ee1ec6abb69c514bb11868a7ebd5a367df29", None),
    "participation": ("data/historical/nflverse/charting/participation_2025.parquet",
                      "3b26b9487267f011fdbafbce133800ce964c963fdb8b27725abf65663cc46e0f", "2026-12-02T10:47:00Z"),
    "roster": ("data/historical/nflverse/ros_2025.parquet",
               "902904a0500f066f02ef23f7857e3db35060517e50ffcfe36cc1bc5c6d230f70", None),
}


def historical_alignment_plans(repo, team_player_ids, as_of_utc):
    """Run the immutable 2025 retrospective adapter; not a pregame timestamp proof.

    team_player_ids maps current scenario team to canonical eligible player IDs.
    Only strict prior NFL calendar dates and 2025 REG targets are included.
    The participation file alone has attested retrieval. The joined snapshot
    deliberately has no available_at_utc and is not an executable tilt plan.
    """
    import pandas as pd

    cutoff = _cutoff(as_of_utc).astimezone(ZoneInfo("America/New_York")).date().isoformat()
    repo = Path(repo)
    sources = {}
    for key, (rel, expected, acquired) in _ALIGNMENT_2025_SOURCES.items():
        with (repo / rel).open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        if digest != expected:
            raise ValueError(f"immutable alignment fixture mismatch: {rel}")
        sources[key] = {"path": rel, "sha256": digest, "attested_retrieved_utc": acquired}
    def read(key, columns):
        return pd.read_parquet(repo / sources[key]["path"], columns=columns)

    plays = read("pbp", ["game_id", "play_id", "game_date", "receiver_player_id", "air_yards", "season_type",
                         "pass_attempt", "play_type"]).dropna()
    plays = plays[(plays["season_type"] == "REG") & (plays["pass_attempt"] == 1) &
                  (plays["play_type"] == "pass") & (plays["game_date"].astype(str).str[:10] < cutoff)]
    charted = read("participation", ["nflverse_game_id", "play_id", "offense_personnel"]).dropna()
    charted = charted.rename(columns={"nflverse_game_id": "game_id"})
    joined = plays.merge(charted, on=["game_id", "play_id"], validate="one_to_one")
    roster = read("roster", ["gsis_id", "position"]).dropna().drop_duplicates()
    positions = {pid: set(g["position"]) for pid, g in roster.groupby("gsis_id")}
    ids = {pid for team_ids in team_player_ids.values() for pid in team_ids}
    samples = defaultdict(list)
    latest = {}
    for row in joined.loc[joined["receiver_player_id"].isin(ids)].itertuples(index=False):
        pid = row.receiver_player_id
        pos = positions.get(pid, set())
        samples[pid].append({"position": next(iter(pos)) if len(pos) == 1 else None,
                             "personnel": row.offense_personnel, "air_yards": float(row.air_yards)})
        day = str(row.game_date)[:10]
        latest[pid] = max(latest.get(pid, day), day)
    teams = {}
    for team, team_ids in sorted(team_player_ids.items()):
        entries, labels = {}, {}
        for pid in sorted(set(team_ids)):
            cells, incomplete = _alignment_cells(samples[pid], 5)
            entries[pid] = {"by_personnel": cells, "joined_targets": len(samples[pid]),
                            "latest_joined_game_date": latest.get(pid), "incomplete_personnel_depth_rows": incomplete}
            rules = {p: r["deterministic_alignment_proxy"] for p, r in cells.items()
                     if r["deterministic_alignment_proxy"]}
            if rules:
                labels[pid] = rules
        teams[team] = {"players": entries, "scheme_alignment": labels, "target_multipliers": {},
                       "available_at_utc": None, "evidence_tier": "retrospective_deterministic_proxy",
                       "projection_ready": False}
    date_count = joined["game_date"].astype(str).str[:10]
    return {"schema": "breakout-historical-alignment-receipt/1", "as_of_utc": as_of_utc,
            "data_calendar_day_exclusive_eastern": cutoff, "latest_joined_game_date": date_count.max() if len(date_count) else None,
            "joined_league_targets": len(joined), "available_at_utc": None, "sources": sources,
            "point_in_time_verified": False, "observed_player_alignment": None,
            "teams": teams, "projection_ready": False}


def pbp_target_share_fallback(rows, *, defense, as_of_utc, min_games=3):
    """Retrospective league-versus-team role share on caller-attested complete PBP targets.

    One row per eligible scored target: game_id, play_id, game_date (NFL date),
    offense, defense, player_id and position (WR/TE/other/unknown).
    Team opportunities are all supplied targets, including unknown position.
    Rank WR/TE by targets over the three strictly earlier team games: stable
    player-ID tie break. A historical leader not targeted counts zero under
    this fixed-slot definition, not proof that he was active or ran a route.
    """
    cutoff = _cutoff(as_of_utc).astimezone(ZoneInfo("America/New_York")).date()
    if not isinstance(defense, str) or not defense or type(min_games) is not int or min_games < 1:
        raise ValueError("defense and positive min_games required")
    by_game = defaultdict(dict)
    conflicted = set()
    for row in rows:
        game, play, off, deff, pid = (row.get(k) for k in ("game_id","play_id","offense","defense","player_id"))
        if not all(isinstance(v, str) and v for v in (game,play,off,deff,pid)) or off == deff:
            continue
        try:
            day = datetime.strptime(row.get("game_date"), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            continue
        if day >= cutoff:
            continue
        key = (game, off)
        value = (day, deff, pid, row.get("position"))
        if play in by_game[key] and by_game[key][play] != value:
            conflicted.add(key)
        by_game[key][play] = value
    days = defaultdict(list)
    for key, plays in by_game.items():
        contexts = {(day, deff) for day, deff, _, _ in plays.values()}
        if len(contexts) != 1 or key in conflicted:
            continue
        day, deff = next(iter(contexts))
        days[day].append((key, deff, list(plays.values())))
    past, ledger = defaultdict(list), defaultdict(list)
    for day, games in sorted(days.items()):
        team_daily = Counter(off for (_,off), _, _ in games)
        daily_updates = {}
        for (_,off), deff, plays in sorted(games):
            # An ambiguous same-team double header must not choose a recursive role.
            if team_daily[off] != 1:
                continue
            by_role = {pos: Counter() for pos in ("WR","TE")}
            for _, _, pid, pos in plays:
                if pos in by_role:
                    by_role[pos][pid] += 1
            daily_updates[off] = by_role
            all_targets = Counter(pid for _, _, pid, _ in plays)
            if len(past[off]) < 3:
                continue
            for role, pos in (("WR1","WR"), ("TE1","TE")):
                candidates = sum((prev[pos] for prev in past[off][-3:]), Counter())
                if candidates:
                    leader = min(candidates, key=lambda pid: (-candidates[pid], pid))
                    ledger[role].append((deff, all_targets[leader], len(plays)))
        for off, observations in daily_updates.items():
            past[off].append(observations)
    def summary(data):
        games, num, denom = len(data), sum(n for _,n,_ in data), sum(d for _,_,d in data)
        return {"games": games, "role_targets": num, "all_targets": denom,
                "target_share": num / denom if games >= min_games and denom else None}
    out = {}
    for role in ROLES:
        own = summary([r for r in ledger[role] if r[0] == defense])
        peers = summary([r for r in ledger[role] if r[0] != defense])
        x, y = own["target_share"], peers["target_share"]
        out[role] = {"opponents_facing_defense": own, "league_excluding_defense": peers,
                     "league_minus_defense_share": y - x if x is not None and y is not None else None}
    return {"defense": defense, "as_of_utc": as_of_utc, "date_exclusive_eastern": cutoff.isoformat(),
            "status":"retrospective_unweighted_research", "roles": out, "conflicting_games": len(conflicted),
            "game_days_max": max(days).isoformat() if days else None,
            "shell_weighted_suppression_proxy": None, "applied_multiplier": None, "projection_ready": False}
