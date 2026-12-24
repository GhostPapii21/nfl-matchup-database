"""Free, pre-kickoff evidence bundle for the GHOST6 dual boards (research only).

Builds 12-zone passing maps, 7-lane rushing maps and roster / injury / starting-QB
receipts from archived free sources. Rules:

* only plays from earlier weeks, in games that kicked off before the target game;
* unknown direction or depth stays in UNK, it is disclosed and never spread over zones;
* a run to the "middle" has no gap in the source; that is a real lane, not a missing value;
* routes run and play-level pressure have no free 2026 source, so they are UNAVAILABLE;
* every count reconciles to the official NFL game book, or the bundle says it does not.

Nothing here changes weights, projections or the strict dual-board gate.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from engines.spatial.zones import RUSH_LANES, ZONES, rush_lane_index, zone_index

SCHEMA = "ghost6-free-evidence/1"
ET = ZoneInfo("America/New_York")
NFLVERSE = Path("data/historical/nflverse")
GAMEBOOKS = Path("data/gamebooks/2026")
CALIBRATION = Path(__file__).with_name("dual_board_evidence_calibration.json")
BOOK_ALIAS = {"ARZ": "ARI", "BLT": "BAL", "HST": "HOU", "CLV": "CLE"}
SEVERE = {"out", "doubtful", "ir", "injured reserve", "suspended"}
Z80 = 1.2815515655446004
QB_BUCKETS = ((0, 0, "0"), (1, 49, "1-49"), (50, 149, "50-149"), (150, 10**9, "150+"))
START = re.compile(r"\b(will start|to start|starting quarterback|gets? the start|will get (?:his|the)|\w+ start (?:this|of the) season|named .{0,30}starter)\b", re.I)
CONDITIONAL = re.compile(r"\b(absent that|week to week|if (?:he|healthy)|day-to-day|game-time decision|when he's ready)\b", re.I)
NEGATED = re.compile(r"\b(?:not|never|no longer|\w+n.t)\b[^.]{0,40}\bstart", re.I)
GAPS = {
    "routes_run": "No free 2026 participation file exists (nflverse pbp_participation_2026 returns 404).",
    "play_level_pressure": "FTN charting counts blitzers and rushers. It does not say whether the quarterback was pressured.",
    "conditioned_opportunity": "Needs routes run and play-level pressure by player, and neither is free for 2026.",
    "defender_assignment": "No free source says which defender covered which receiver on a play.",
}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(doc) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def utc(value) -> datetime:
    t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("TIMESTAMP_WITHOUT_TIMEZONE")
    return t.astimezone(timezone.utc)


def person(name) -> str:
    """Comparable name: no punctuation, case or generational suffix."""
    words = re.sub(r"[^a-z ]", "", str(name).lower().replace("-", " ")).split()
    while len(words) > 2 and words[-1] in {"jr", "sr", "ii", "iii", "iv", "v"}:
        words.pop()
    return "".join(words)


def bucket(n: int) -> str:
    return next(label for lo, hi, label in QB_BUCKETS if lo <= n <= hi)


# ---------------------------------------------------------------- snapshots

@lru_cache(maxsize=16)
def _parquet(path: str, sha: str) -> pd.DataFrame:
    if digest(Path(path).read_bytes()) != sha:
        raise ValueError("SNAPSHOT_HASH_MISMATCH:" + Path(path).name)
    return pd.read_parquet(path)


def pick_snapshot(repo, pattern, week, cutoff):
    """Newest archived pull at or before the cutoff that holds every earlier week."""
    found = []
    for side in Path(repo, NFLVERSE).glob(pattern + ".provenance.json"):
        try:
            p = json.loads(side.read_bytes())
            at = utc(p["pulled_utc"])
            if at <= cutoff and set(range(1, week)) <= set(p.get("weeks_present", range(1, week))):
                found.append((at, side.name, p))
        except (KeyError, TypeError, ValueError, OSError):
            continue  # no usable clock: not evidence
    if not found:
        raise ValueError("NO_SNAPSHOT_BEFORE_CUTOFF:" + pattern)
    at, _, p = max(found, key=lambda x: x[:2])
    ref = {"path": p["file"], "sha256": p["sha256"], "url": p["source_url"],
           "publisher": p.get("publisher", "nflverse"), "observed_utc": at.isoformat()}
    return _parquet(str(Path(repo, p["file"])), p["sha256"]), ref


def causal_plays(pbp, season, week, kickoff, game_id):
    """Plays that existed before this game. Returns (plays, rows dropped)."""
    start = pd.to_datetime(pbp.start_time, format="%m/%d/%y, %H:%M:%S", errors="coerce")
    start = start.dt.tz_localize(ET, ambiguous="NaT", nonexistent="NaT")
    keep = pbp.season.eq(season) & pbp.week.lt(week) & start.lt(kickoff) & pbp.game_id.ne(game_id)
    return pbp[keep].copy(), int((~keep).sum())


def attempts(plays, ftn=None):
    """(official pass attempts, official rushes): sacks and two-point tries are not attempts."""
    real = plays.two_point_attempt.ne(1)
    p = plays[plays.pass_attempt.eq(1) & plays.sack.ne(1) & real].copy()
    r = plays[plays.rush_attempt.eq(1) & real].copy()
    p["cell"] = np.asarray(ZONES, object)[zone_index(p.pass_location, p.air_yards)]
    r["cell"] = np.asarray(RUSH_LANES, object)[rush_lane_index(r.run_location, r.run_gap)]
    if ftn is not None:
        cols = ["is_catchable_ball", "is_contested_ball", "is_drop", "is_play_action", "n_blitzers", "n_defense_box"]
        f = ftn[["nflverse_game_id", "nflverse_play_id", *cols]].rename(
            columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
        if f.duplicated(["game_id", "play_id"]).any():
            raise ValueError("DUPLICATE_CHARTING_PLAY")
        p, r = (x.merge(f, on=["game_id", "play_id"], how="left", validate="one_to_one") for x in (p, r))
    return p, r


PASS_COUNTS = {"completions": "complete_pass", "td": "pass_touchdown", "interceptions": "interception"}


def pass_cells(x):
    out = {}
    for z in ZONES:
        c = x[x.cell.eq(z)]
        d = {"attempts": len(c), **{k: int(c[v].eq(1).sum()) for k, v in PASS_COUNTS.items()},
             "yards": int(c.passing_yards.sum()), "epa_sum": round(float(c.epa.sum()), 4),
             "epa_n": int(c.epa.notna().sum())}
        if "n_blitzers" in c:
            d.update(charted=int(c.n_blitzers.notna().sum()), catchable=int(c.is_catchable_ball.eq(True).sum()),
                     contested=int(c.is_contested_ball.eq(True).sum()), drops=int(c.is_drop.eq(True).sum()),
                     blitzed=int(c.n_blitzers.ge(1).sum()), play_action=int(c.is_play_action.eq(True).sum()))
        out[z] = d
    return out


def rush_cells(x):
    out = {}
    for z in RUSH_LANES:
        c = x[x.cell.eq(z)]
        d = {"carries": len(c), "yards": int(c.rushing_yards.sum()), "td": int(c.rush_touchdown.eq(1).sum()),
             "stuffs": int(c.rushing_yards.le(0).sum()), "explosive": int(c.rushing_yards.ge(10).sum()),
             "epa_sum": round(float(c.epa.sum()), 4), "epa_n": int(c.epa.notna().sum())}
        if "n_defense_box" in c:
            d.update(charted=int(c.n_defense_box.notna().sum()), box_sum=int(c.n_defense_box.sum()))
        out[z] = d
    return out


# ---------------------------------------------------------------- estimates

def league_table(x, kind):
    """League mean share and per-play yards (with variance) for each known zone or lane."""
    keys = ZONES[:-1] if kind == "pass" else RUSH_LANES[:-1]
    y = (x.passing_yards if kind == "pass" else x.rushing_yards).fillna(0).astype(float)
    known = x.cell.ne("UNK")
    g = y[known].groupby(x.cell[known]).agg(["size", "mean", "var"]).reindex(keys)
    if g["size"].isna().any() or g["size"].lt(2).any():
        raise ValueError("LEAGUE_ZONE_SAMPLE_TOO_SMALL")
    games = x.loc[known, ["game_id", "posteam"]].drop_duplicates().shape[0]
    return {"keys": keys, "share": (g["size"] / g["size"].sum()).to_numpy(), "mean": g["mean"].to_numpy(),
            "var": g["var"].to_numpy(), "per_game": float(known.sum() / games)}


def estimate(counts, yards, league, k_share, k_eff, widen):
    """Shrunk share and yards per play with 80% ranges for the NEXT game.

    The range is predictive: it covers next-game sampling noise at the league mean number
    of plays plus our own uncertainty about the rate. An empty sample returns the league
    mean with the widest range.
    """
    c, y = np.asarray(counts, float), np.asarray(yards, float)
    n, big = c.sum(), league["per_game"]
    share = (c + k_share * league["share"]) / (n + k_share)
    a = n + k_share
    sd_share = np.sqrt(share * (1 - share) * (big + a) / (big * (1 + a)))
    eff = (y + k_eff * league["mean"]) / (c + k_eff)
    sd_eff = np.sqrt(league["var"] * (1 / np.maximum(big * share, 1) + 1 / (c + k_eff)))
    return {"share": share, "sd_share": sd_share, "eff": eff, "sd_eff": sd_eff,
            "half_share": Z80 * sd_share, "half_eff": Z80 * sd_eff,
            "wide_share": Z80 * sd_share * widen["share"], "wide_eff": Z80 * sd_eff * widen["efficiency"]}


def with_estimates(cells, kind, league, cal, role):
    unit = "attempts" if kind == "pass" else "carries"
    keys = league["keys"]
    n = sum(cells[z][unit] for z in keys)
    size = bucket(n)
    widen = cal["widening"][kind][size]
    k_share, k_eff = cal["shrink"][role], cal["shrink"][kind + "_efficiency"]
    e = estimate([cells[z][unit] for z in keys], [cells[z]["yards"] for z in keys], league, k_share, k_eff, widen)
    r = lambda v: round(float(v), 5)
    for i, z in enumerate(keys):
        cells[z]["estimate"] = {
            "share": r(e["share"][i]), "share_sampling_half_width": r(e["half_share"][i]),
            "share_widened_half_width": r(e["wide_share"][i]), "yards_per_play": r(e["eff"][i]),
            "yards_sampling_half_width": r(e["half_eff"][i]), "yards_widened_half_width": r(e["wide_eff"][i]),
            "low_n": bool(cells[z][unit] < k_eff)}
    return {"cells": cells, "sample": n, "unknown": cells["UNK"][unit], "sample_bucket": size,
            "status": "OBSERVED" if n else "NO_CURRENT_SEASON_SAMPLE",
            "shrink_k": {"share": k_share, "efficiency": k_eff}, "widening": widen}


# ---------------------------------------------------------------- official totals

@lru_cache(maxsize=4)
def _books(root: str):
    out = {}
    for name in ("passing", "rushing"):
        path = Path(root, GAMEBOOKS, "combined", name + ".csv")
        raw = path.read_bytes()
        d = pd.read_csv(path)
        d = d[d.scope.eq("final")].copy()
        d["team_abbr"] = d.team_abbr.replace(BOOK_ALIAS)
        d["is_total"] = d.is_total.astype(str).str.lower().eq("true")
        out[name] = (d, digest(raw))
    m = pd.read_csv(Path(root, GAMEBOOKS, "MANIFEST_ALL.csv"))
    return out, m


def reconcile(repo, passes, rushes, week):
    """Compare every play-by-play game total with the official NFL game book."""
    books, manifest = _books(str(repo))
    failures, yards_off, checked = [], [], 0

    def check(label, ours, book, counts):
        nonlocal checked
        for key, mine in ours.items():
            row = book.get(key)
            checked += 1
            if row is None:
                failures.append([label, *key, "NOT_IN_GAMEBOOK"])
                continue
            for c in counts:
                if mine[c] != row[c]:
                    failures.append([label, *key, c, mine[c], row[c]])
            if mine["yds"] != row["yds"]:
                (yards_off if abs(mine["yds"] - row["yds"]) <= 1 else failures).append(
                    [label, *key, "yds", mine["yds"], row["yds"]])

    def ours(x, by, passing):
        g = x.groupby(by)
        d = {"att": g.size(), "yds": g[("passing" if passing else "rushing") + "_yards"].sum()}
        if passing:
            d["cmp"] = g.complete_pass.sum()
        return {k: {a: int(b) for a, b in v.items()} for k, v in pd.DataFrame(d).to_dict("index").items()}

    def book(name, total, by, cols):
        d = books[name][0]
        d = d[d.is_total.eq(total)]
        return {tuple(r[c] for c in by): {c: int(r[c]) for c in cols} for r in d.to_dict("records")}

    tk, pk = ["game_id", "posteam"], ["game_id", "posteam", "passer_player_name"]
    bt = ["nflverse_game_id", "team_abbr"]
    check("team_pass", ours(passes, tk, True), book("passing", True, bt, ("att", "cmp", "yds")), ("att", "cmp"))
    check("qb_pass", ours(passes, pk, True), book("passing", False, [*bt, "player"], ("att", "cmp", "yds")), ("att", "cmp"))
    check("team_rush", ours(rushes, tk, False), book("rushing", True, bt, ("att", "yds")), ("att",))
    used = manifest[manifest.week.lt(week)]
    return {"source": "official NFL game summaries", "totals_checked": checked, "failures": failures,
            "one_yard_differences": yards_off, "status": "RECONCILED" if checked and not failures else "FAILED",
            "gamebook_last_pull_et": str(used.pulled_at_et.max()),
            "files": {n: {"path": str(GAMEBOOKS / "combined" / (n + ".csv")), "sha256": b[1]} for n, b in books.items()}}


# ---------------------------------------------------------------- receipts

def read_input(inputs, name, repo, cutoff):
    """A supplied file counts only with a matching hash and a clock at or before the cutoff."""
    path = Path(inputs, name)
    side = Path(str(path) + ".provenance.json")
    if not path.is_file():
        return None, None
    p, raw = json.loads(side.read_bytes()), path.read_bytes()
    if digest(raw) != p["sha256"]:
        raise ValueError("INPUT_HASH_MISMATCH:" + name)
    if utc(p["observed_utc"]) > cutoff:
        raise ValueError("INPUT_AFTER_CUTOFF:" + name)
    ref = {k: p[k] for k in ("sha256", "publisher", "observed_utc")} | {"path": name, "url": p["source_url"]}
    return (pd.read_parquet(path) if name.endswith(".parquet") else json.loads(raw)), ref


def roster_receipt(repo, board, season, week, cutoff):
    want = ((board.get("sources") or {}).get("rosters") or {}).get("sha256")
    roster, ref = None, None
    for side in sorted(Path(repo, NFLVERSE).glob(f"roster_weekly_{season}_pulled_*.provenance.json")):
        p = json.loads(side.read_bytes())
        if p.get("sha256") == want and utc(p["pulled_utc"]) <= cutoff:
            roster = _parquet(str(Path(repo, p["file"])), want)
            ref = {"path": p["file"], "sha256": want, "url": p["source_url"], "publisher": "nflverse",
                   "observed_utc": utc(p["pulled_utc"]).isoformat()}
    matched = roster is not None
    if not matched:
        roster, ref = pick_snapshot(repo, f"roster_weekly_{season}_pulled_*", 1, cutoff)
    now = roster[roster.season.eq(season) & roster.week.eq(week)]
    if now.empty:
        raise ValueError("NO_TARGET_WEEK_ROSTER")
    game = board["game"]
    if now[now.team.isin([game["away"], game["home"]])].status.eq("INA").any():  # set only after the game is played
        raise ValueError("POSTGAME_ROSTER_FLAGS")
    return now, ref | {"matches_board": matched}


def injury_receipt(team, week, season, nflverse, nflcom):
    """Presence of THIS week's official report. An older week is never carried forward."""
    rows, sources, disagree = {}, [], []
    if nflverse is not None:
        d = nflverse[nflverse.season.eq(season) & nflverse.week.eq(week) & nflverse.team.eq(team)]
        if len(d):
            sources.append("nflverse_injuries")
        for r in d.to_dict("records"):
            s = lambda v: None if pd.isna(v) else str(v)
            rows[person(r["full_name"])] = {"player": r["full_name"], "player_id": s(r["gsis_id"]),
                "position": s(r["position"]), "practice": s(r["practice_status"]), "game_status": s(r["report_status"])}
    if nflcom is not None and (nflcom["season"], nflcom["week"]) == (season, week) and nflcom["teams"].get(team):
        sources.append("nfl_com_injuries")
        for r in nflcom["teams"][team]:
            key, new = person(r["player"]), {"player": r["player"], "player_id": None, "position": r["position"],
                "practice": r["practice_status"] or None, "game_status": r["game_status"] or None}
            old = rows.get(key)
            if old:
                disagree += [[new["player"], f, old[f], new[f]] for f in ("practice", "game_status")
                             if old[f] and new[f] and old[f] != new[f]]
                new["player_id"] = old["player_id"]
                new = {k: v if v is not None else old.get(k) for k, v in new.items()}
            rows[key] = new  # NFL.com is the primary page and was read later
    return {"status": "OFFICIAL_WEEK_REPORT_PRESENT" if rows else "NOT_YET_PUBLISHED", "sources": sources,
            "game_statuses_published": any(r["game_status"] for r in rows.values()),
            "players": sorted(rows.values(), key=lambda r: r["player"]), "source_disagreements": disagree}


def official_host(url, team):
    from phase15.official_inactives import CLUB_SITES
    link = urlsplit(url)
    allowed = {urlsplit(CLUB_SITES[team][1]).hostname, "www.nfl.com"}
    return link.scheme == "https" and link.hostname in allowed


def valid_announcement(a, team, game_id, kickoff, cutoff, roster):
    if a["team"] != team or a["game_id"] != game_id or not official_host(a["url"], team):
        return False
    pub, seen = utc(a["published_utc"]), utc(a["observed_utc"])
    last = person(a["player"].split()[-1]) if person(a["player"]) else ""
    return (pub <= seen <= cutoff and kickoff - timedelta(days=8) <= pub and last in person(a["quote"])
            and START.search(a["quote"]) is not None
            and not NEGATED.search(a["quote"]) and a["player_id"] in set(roster.gsis_id))


def qb_receipt(team, board, roster, depth, injuries, announcements, kickoff, cutoff):
    """Two sources must agree, or an official announcement must settle it. No tie-breaking by guess."""
    game = board["game"]
    mine = roster[roster.team.eq(team)]
    qbs = mine[mine.position.eq("QB")]
    ids = {person(r["full_name"]): r["gsis_id"] for r in qbs.to_dict("records")}
    listed_name = (game.get("listed_qbs") or {}).get(team)
    listed = ids.get(person(listed_name))
    chart = None
    if depth is not None:
        d = depth[depth.team.eq(team) & depth.pos_abb.eq("QB") & depth.pos_rank.eq(1)]
        chart = d.iloc[0].gsis_id if len(d) == 1 else None
    said = [a for a in (announcements or {}).get("announcements", [])
            if valid_announcement(a, team, game["game_id"], kickoff, cutoff, mine)]
    named = {a["player_id"] for a in said}
    conditional = bool(said) and all(CONDITIONAL.search(a["quote"]) for a in said)
    status, pick, why = "conflict", None, None
    if len(named) > 1:
        why = "official announcements name different quarterbacks"
    elif named:
        pick = named.pop()
        if conditional and pick not in (listed, chart):
            pick, why = None, "conditional announcement without a second source"
        else:
            status = "officially_announced"
    elif listed and listed == chart:
        pick, status = listed, "expected_corroborated"
    else:
        why = "matchup board and depth chart name different quarterbacks" if listed and chart else "a source is missing"
    health = {}
    if pick:
        row = qbs[qbs.gsis_id.eq(pick)].iloc[0]
        report = next((r for r in injuries["players"] if person(r["player"]) == person(row.full_name)), {})
        side = next((s for s in board["sides"].values() if s.get("offense") == team), {})
        espn = next((x.get("espn") for x in side.get("offense_injuries", []) if person(x.get("player")) == person(row.full_name)), None)
        health = {"roster_status": row.status, "practice": report.get("practice"),
                  "game_status": report.get("game_status"), "espn": espn}
        if row.status != "ACT" or {str(health["game_status"]).lower(), str(espn).lower()} & SEVERE:
            status, why = "conflict", "selected quarterback is not available"
    name = qbs[qbs.gsis_id.eq(pick)].full_name.iloc[0] if pick else None
    return {"status": status, "player_id": pick, "player": name, "reason": why, "health": health,
            "votes": {"board_listed": listed, "board_listed_name": listed_name, "depth_chart_qb1": chart,
                      "official": [{k: a[k] for k in ("player_id", "player", "url", "published_utc", "html_sha256", "quote")} for a in said]},
            "conditional_announcement": conditional, "candidates": sorted({x for x in (listed, chart, pick) if x})}


# ---------------------------------------------------------------- bundle

def build_bundle(repo, board_path, cutoff, inputs, calibration=None):
    raw = Path(board_path).read_bytes()
    board = json.loads(raw)
    g = board["game"]
    gid, season, week, teams = g["game_id"], g["season"], g["week"], (g["away"], g["home"])
    kickoff = datetime.fromisoformat(f"{g['date']}T{g['kickoff_et']}").replace(tzinfo=ET).astimezone(timezone.utc)
    at = utc(cutoff)
    if not at < kickoff:
        raise ValueError("POST_KICKOFF_CUTOFF")
    if board.get("result") is not None or utc(board["board_built_utc"]) > at:
        raise ValueError("BOARD_NOT_PREGAME")
    cal = calibration or json.loads(CALIBRATION.read_bytes())

    pbp, pbp_ref = pick_snapshot(repo, f"pbp_{season}_w1_*_pulled_*", week, at)
    ftn, ftn_ref = pick_snapshot(repo, f"ftn_charting_{season}_pulled_*", week, at)
    plays, dropped = causal_plays(pbp, season, week, kickoff, gid)
    have = set(plays.week)
    if have != set(range(1, week)):
        raise ValueError("MISSING_PRIOR_WEEKS")
    passes, rushes = attempts(plays, ftn)
    schedule = pd.read_csv(Path(repo, GAMEBOOKS, "MANIFEST_ALL.csv"))
    absent = sorted(set(schedule[schedule.week.lt(week)].gid) - set(plays.game_id))
    if absent:
        raise ValueError("MISSING_PRIOR_GAMES:" + ",".join(absent))

    roster, roster_ref = roster_receipt(repo, board, season, week, at)
    sources = {"pbp": pbp_ref, "ftn": ftn_ref, "roster": roster_ref}
    loaded = {}
    for name in ("injuries_nflverse.parquet", "injuries_nfl_com.json", "depth_charts_latest.parquet", "qb_announcements.json"):
        loaded[name], ref = read_input(inputs, name, repo, at)
        if ref:
            sources[name] = ref
    depth = loaded["depth_charts_latest.parquet"]
    depth_at = utc(depth.dt.max()) if depth is not None else None
    if depth is not None and not timedelta(0) <= at - depth_at <= timedelta(hours=72):
        depth = None

    league = {"pass": league_table(passes, "pass"), "rush": league_table(rushes, "rush")}
    out = {}
    for team in teams:
        inj = injury_receipt(team, week, season, loaded["injuries_nflverse.parquet"], loaded["injuries_nfl_com.json"])
        qb = qb_receipt(team, board, roster, depth, inj, loaded["qb_announcements.json"], kickoff, at)
        active = roster[roster.team.eq(team) & roster.status.eq("ACT") & roster.position.isin(["QB", "RB", "FB"])]
        carries = rushes[rushes.rusher_player_id.isin(active.gsis_id)]
        maps = {
            "defense_pass": with_estimates(pass_cells(passes[passes.defteam.eq(team)]), "pass", league["pass"], cal, "defense_pass"),
            "offense_rush": with_estimates(rush_cells(rushes[rushes.posteam.eq(team)]), "rush", league["rush"], cal, "offense_rush"),
            "defense_rush": with_estimates(rush_cells(rushes[rushes.defteam.eq(team)]), "rush", league["rush"], cal, "defense_rush"),
            # Every live candidate gets a map, so a conflict never hides behind one name.
            "qb_pass": {q: with_estimates(pass_cells(passes[passes.passer_player_id.eq(q)]), "pass", league["pass"], cal, "qb_pass")
                        for q in qb["candidates"]},
            "rushers": {pid: {"player": active[active.gsis_id.eq(pid)].full_name.iloc[0], "cells": rush_cells(x)}
                        for pid, x in carries.groupby("rusher_player_id")},
        }
        out[team] = {"injury_report": inj, "quarterback": qb, "maps": maps,
                     "source_games": sorted(plays[plays.posteam.eq(team) | plays.defteam.eq(team)].game_id.unique())}
    bundle = {
        "schema": SCHEMA, "game_id": gid, "season": season, "week": week, "cutoff_utc": at.isoformat(),
        "kickoff_utc": kickoff.isoformat(), "board_sha256": digest(raw), "sources": sources,
        "causality": {"rule": "week < target week AND source kickoff < target kickoff", "max_source_week": max(have),
                      "source_games": int(plays.game_id.nunique()), "rows_dropped": dropped},
        "depth_chart": {"status": "PRESENT" if depth is not None else "MISSING_OR_STALE",
                        "as_of_utc": depth_at.isoformat() if depth_at else None},
        "official_totals": reconcile(repo, passes, rushes, week),
        "charting_join": {"pass": round(float(passes.n_blitzers.notna().mean()), 5), "rush": round(float(rushes.n_defense_box.notna().mean()), 5)},
        "league": {k: {"keys": list(v["keys"]), "plays_per_team_game": round(v["per_game"], 4), "share": [round(float(s), 6) for s in v["share"]],
                       "yards_per_play": [round(float(s), 6) for s in v["mean"]]} for k, v in league.items()},
        "calibration_sha256": digest(canonical(cal)),
        "free_data_gaps": {k: {"status": "UNAVAILABLE", "value": None, "blocking": False, "reason": why,
                               "uncertainty_effect": "Ranges use a widening factor measured on past games without this field. "
                               "The factor covers its absence together with every other omission; it does not isolate it."}
                           for k, why in GAPS.items()},
        "teams": out, "research_only": True, "production_weight": 0, "projection_ready": False}
    bundle["content_sha256"] = digest(canonical(bundle))
    return bundle
