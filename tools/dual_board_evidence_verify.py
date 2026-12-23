"""Independent check of a free-evidence bundle.

This file must not import the producer, the certifier or the shared zone code. It reopens
every raw source, bins each play its own way and compares every count. A bundle cannot
vouch for itself.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import pandas as pd

ET = ZoneInfo("America/New_York")
PASS_KEYS = [f"{s}{d}" for d in range(4) for s in "LMR"] + ["UNK"]
RUSH_KEYS = ["L_end", "L_tackle", "L_guard", "M", "R_guard", "R_tackle", "R_end", "UNK"]
BOOK_CODES = {"ARI": "ARZ", "BAL": "BLT", "HOU": "HST", "CLE": "CLV"}
GAP_NAMES = {"routes_run", "play_level_pressure", "conditioned_opportunity", "defender_assignment"}
BANNED_KEY = re.compile(r"route|pressur|tprr|yprr", re.I)
BAD_HEALTH = {"out", "doubtful", "ir", "injured reserve", "suspended"}
ACTIVE_WORDS = r"(?:officially active|is active|will be active|active for|will start|expected to start|will play)"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def when(s):
    t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("no timezone")
    return t.astimezone(timezone.utc)


def squash(name):
    parts = re.sub(r"[^a-z\s]", "", str(name).lower().replace("-", " ")).split()
    if len(parts) > 2 and parts[-1] in ("jr", "sr", "ii", "iii", "iv", "v"):
        parts = parts[:-1]
    return "".join(parts)


def pass_bin(side, air):
    if side not in ("left", "middle", "right") or air != air or air is None:
        return "UNK"
    return side[0].upper() + ("0" if air < 0 else "1" if air < 10 else "2" if air < 20 else "3")


def rush_bin(side, gap):
    if side == "middle":
        return "M"
    if side in ("left", "right") and gap in ("end", "tackle", "guard"):
        return f"{side[0].upper()}_{gap}"
    return "UNK"


def recount(repo, refs, season, week, kickoff, gid):
    """Plain-Python tally straight from the raw files."""
    cols = ["game_id", "play_id", "season", "week", "start_time", "posteam", "defteam", "pass_attempt", "rush_attempt", "sack",
            "two_point_attempt", "pass_location", "air_yards", "run_location", "run_gap", "passer_player_id", "passer_player_name",
            "rusher_player_id", "complete_pass", "passing_yards", "rushing_yards", "pass_touchdown", "rush_touchdown", "interception"]
    chart = {}
    for r in pd.read_parquet(Path(repo, refs["ftn"]["path"]), columns=["nflverse_game_id", "nflverse_play_id", "n_blitzers", "n_defense_box",
                             "is_catchable_ball", "is_contested_ball", "is_drop", "is_play_action"]).itertuples(index=False):
        chart[r[0], int(r[1])] = r
    tally = defaultdict(lambda: defaultdict(int))
    totals, games, weeks, starts = defaultdict(lambda: [0, 0, 0]), set(), set(), {}
    for r in pd.read_parquet(Path(repo, refs["pbp"]["path"]), columns=cols).itertuples(index=False):
        if r.start_time not in starts:
            starts[r.start_time] = datetime.strptime(r.start_time, "%m/%d/%y, %H:%M:%S").replace(tzinfo=ET).astimezone(timezone.utc)
        if r.season != season or r.week >= week or starts[r.start_time] >= kickoff or r.game_id == gid:
            continue
        games.add(r.game_id)
        weeks.add(int(r.week))
        if r.two_point_attempt == 1:
            continue
        f = chart.get((r.game_id, int(r.play_id)))
        if r.pass_attempt == 1 and r.sack != 1:
            z = pass_bin(r.pass_location, r.air_yards)
            y = int(r.passing_yards) if r.passing_yards == r.passing_yards else 0
            for key in (("qb", r.passer_player_id), ("dp", r.defteam)):
                t = tally[key]
                for name, v in (("attempts", 1), ("completions", r.complete_pass == 1), ("yards", y), ("td", r.pass_touchdown == 1),
                                ("interceptions", r.interception == 1)):
                    t[z, name] += int(v)
                if f:
                    for name, v in (("charted", 1), ("catchable", f.is_catchable_ball), ("contested", f.is_contested_ball),
                                    ("drops", f.is_drop), ("blitzed", f.n_blitzers >= 1), ("play_action", f.is_play_action)):
                        t[z, name] += int(bool(v))
            for key in (("team_pass", r.game_id, r.posteam), ("qb_pass", r.game_id, r.posteam, r.passer_player_name)):
                totals[key][0] += 1; totals[key][1] += int(r.complete_pass == 1); totals[key][2] += y
        if r.rush_attempt == 1:
            z = rush_bin(r.run_location, r.run_gap)
            y = r.rushing_yards if r.rushing_yards == r.rushing_yards else None
            for key in (("or", r.posteam), ("dr", r.defteam), ("rb", r.rusher_player_id)):
                t = tally[key]
                t[z, "carries"] += 1
                t[z, "yards"] += int(y or 0)
                t[z, "td"] += int(r.rush_touchdown == 1)
                t[z, "stuffs"] += int(y is not None and y <= 0)
                t[z, "explosive"] += int(y is not None and y >= 10)
                if f:
                    t[z, "charted"] += 1
                    t[z, "box_sum"] += int(f.n_defense_box)
            totals["team_rush", r.game_id, r.posteam][0] += 1
            totals["team_rush", r.game_id, r.posteam][2] += int(y or 0)
    return tally, totals, games, weeks


def cells_match(cells, tally, keys):
    if list(sorted(cells)) != sorted(keys):
        return False
    skip = {"estimate", "epa_sum", "epa_n"}
    return all(v == tally.get((z, k), 0) for z, c in cells.items() for k, v in c.items() if k not in skip)


def ranges_ok(m, unit, prior_mean, k):
    known = {z: c for z, c in m["cells"].items() if z != "UNK"}
    n = sum(c[unit] for c in known.values())
    if m["sample"] != n or m["unknown"] != m["cells"]["UNK"][unit] or m["status"] != ("OBSERVED" if n else "NO_CURRENT_SEASON_SAMPLE"):
        return False
    for i, (z, c) in enumerate(known.items()):
        e = c["estimate"]
        want = (c[unit] + k * prior_mean[z]) / (n + k)
        if abs(e["share"] - want) > 2e-5 or not 0 < e["share_sampling_half_width"] <= e["share_widened_half_width"] \
                or not 0 < e["yards_sampling_half_width"] <= e["yards_widened_half_width"]:
            return False
    return abs(sum(c["estimate"]["share"] for c in known.values()) - 1) < 1e-3


def smuggled(doc, path=""):
    """Any numeric route or pressure field anywhere in the bundle is fabrication."""
    found = []
    if isinstance(doc, dict):
        for k, v in doc.items():
            if BANNED_KEY.search(str(k)) and k not in GAP_NAMES:
                found.append(path + "/" + str(k))
            found += smuggled(v, path + "/" + str(k))
    elif isinstance(doc, list):
        for v in doc:
            found += smuggled(v, path)
    return found


def official_totals_ok(repo, totals, block):
    base = Path(repo, "data/gamebooks/2026/combined")
    book = {}
    for name, cols in (("passing", ("att", "cmp", "yds")), ("rushing", ("att", None, "yds"))):
        raw = (base / f"{name}.csv").read_bytes()
        if sha(raw) != block["files"][name]["sha256"]:
            return False
        for r in csv.DictReader(raw.decode("utf-8-sig").splitlines()):
            if r["scope"] != "final":
                continue
            total = r["is_total"].lower() == "true"
            key = ("team_pass" if name == "passing" else "team_rush", r["nflverse_game_id"], r["team_abbr"])
            if not total:
                if name == "rushing":
                    continue
                key = ("qb_pass", *key[1:], r["player"])
            book[key] = [int(r[c]) if c else 0 for c in cols]
    for (kind, g, team, *who), mine in totals.items():
        theirs = book.get((kind, g, BOOK_CODES.get(team, team), *who))
        if theirs is None or mine[:2] != theirs[:2] or abs(mine[2] - theirs[2]) > 1:
            return False
    return bool(totals) and block["status"] == "RECONCILED" and block["totals_checked"] == len(totals)


def check_quarterback(team, t, board, roster, depth, news, at, kickoff, clubs):
    q, pid = t["quarterback"], t["quarterback"]["player_id"]
    if q["status"] not in ("expected_corroborated", "officially_announced"):
        return pid is None or q["status"] == "conflict"  # an honest conflict is valid evidence; the certifier blocks it
    mine = roster[(roster.team == team) & (roster.gsis_id == pid) & (roster.position == "QB")]
    if len(mine) != 1 or mine.iloc[0].status != "ACT":
        return False
    name = squash(mine.iloc[0].full_name)
    side = next(s for s in board["sides"].values() if s["offense"] == team)
    states = [str(x.get("espn")).lower() for x in side.get("offense_injuries", []) if squash(x.get("player")) == name]
    states += [str(x["game_status"]).lower() for x in t["injury_report"]["players"] if squash(x["player"]) == name]
    if BAD_HEALTH & set(states):
        return False
    listed = squash((board["game"].get("listed_qbs") or {}).get(team)) == name
    chart = depth is not None and list(depth[(depth.team == team) & (depth.pos_abb == "QB") & (depth.pos_rank == 1)].gsis_id) == [pid]
    if q["status"] == "expected_corroborated":
        return listed and chart
    for a in (news or {}).get("announcements", []):
        if (a["team"], a["game_id"], a["player_id"]) != (team, board["game"]["game_id"], pid):
            continue
        host, pub, seen = urlsplit(a["url"]).hostname, when(a["published_utc"]), when(a["observed_utc"])
        firm = not re.search(r"absent that|week to week|day-to-day|when he's ready|game-time", a["quote"], re.I)
        if host in (clubs[team], "www.nfl.com") and pub <= seen <= at and kickoff - pub <= timedelta(days=8) \
                and mine.iloc[0].last_name.lower() in a["quote"].lower() and re.search(r"\bstart", a["quote"], re.I) and (firm or listed or chart):
            return True
    return False


def check_inactives(path, gid, teams, kickoff, at, roster, starters):
    """Reopen the raw club lists. Returns failure codes; an empty list means verified."""
    from phase15.official_inactives import validate_record
    try:
        rec = json.loads(Path(path).read_bytes())
    except (OSError, ValueError, TypeError):
        return ["INACTIVES_UNREADABLE"]
    bad = []
    if validate_record(rec, gid, *teams, kickoff):
        bad.append("INACTIVES_RECORD_INVALID")
    try:
        got = when(rec["retrieved_utc"])
        if not (kickoff - timedelta(minutes=120) <= got <= at < kickoff):
            bad.append("INACTIVES_CLOCK")
    except (KeyError, ValueError):
        return bad + ["INACTIVES_CLOCK"]
    for team in teams:
        entry = (rec.get("teams") or {}).get(team) or {}
        players = entry.get("players") or []
        known = {squash(n) for n in roster[roster.team == team].full_name}
        known |= {squash(f"{a} {b}") for a, b in zip(roster[roster.team == team].football_name, roster[roster.team == team].last_name)}
        if not 2 <= len(players) <= 12:
            bad.append("INACTIVES_COUNT:" + team)
        if "list" not in str(entry.get("parser")):  # names picked out of prose: often wrong in the archive
            bad.append("INACTIVES_NOT_A_PRINTED_LIST:" + team)
        for p in players:
            name = p["name"]
            words = [w for w in re.split(r"\s+", re.sub(r"\b(?:Jr|Sr|II|III|IV)\b\.?", "", name).strip()) if w]
            text = " ".join(str(x) for x in (p.get("evidence"), p.get("note"), entry.get("url", "").replace("-", " ")))
            if words and re.search(re.escape(words[-1]) + r"[\w\s,.'’()/]{0,30}?" + ACTIVE_WORDS, text, re.I):
                bad.append("INACTIVES_CONTRADICTION:" + team + ":" + name)
            if squash(name) not in known:
                bad.append("INACTIVE_NOT_ON_ROSTER:" + team + ":" + name)
            if starters.get(team) and squash(name) == squash(starters[team]):
                bad.append("STARTING_QB_LISTED_INACTIVE:" + team)
    return bad


_CACHE = {}


def verify(repo, board_path, bundle, cutoff, inputs, *, calibration=None, inactives_file=None):
    checks, failures = {}, []

    def note(name, ok, detail=""):
        checks[name] = bool(ok)
        if not ok:
            failures.append(name + (":" + detail if detail else ""))
        return bool(ok)

    try:
        raw = Path(board_path).read_bytes()
        board = json.loads(raw)
        g = board["game"]
        gid, season, week, teams = g["game_id"], g["season"], g["week"], (g["away"], g["home"])
        at, kickoff = when(cutoff), when(bundle["kickoff_utc"])
        note("identity", bundle["schema"] == "ghost6-free-evidence/1" and bundle["game_id"] == gid and set(bundle["teams"]) == set(teams)
             and bundle["board_sha256"] == sha(raw) and when(bundle["cutoff_utc"]) == at)
        body = {k: v for k, v in bundle.items() if k != "content_sha256"}
        note("content_hash", bundle["content_sha256"] == sha(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()))
        official = json.loads(Path(repo, f"data/schedule/nfl_official_schedule_{season}_{week:02d}.json").read_bytes())["games"]
        note("before_kickoff", at < kickoff and when(official[gid]) == kickoff and board.get("result") is None and when(board["board_built_utc"]) <= at)
        note("research_only", bundle["projection_ready"] is False and bundle["production_weight"] == 0 and bundle["research_only"] is True)

        ok = {"pbp", "ftn", "roster"} <= set(bundle["sources"])
        for name, s in bundle["sources"].items():
            path = Path(inputs, name) if name.endswith((".json", ".parquet")) else Path(repo, s["path"])
            side = Path(str(path) + ".provenance.json") if path.parent == Path(inputs) else path.with_suffix(".provenance.json")
            p = json.loads(side.read_bytes())
            clock = when(p.get("observed_utc") or p["pulled_utc"])
            ok &= sha(path.read_bytes()) == s["sha256"] == p["sha256"] and clock == when(s["observed_utc"]) and clock <= at and s["url"].startswith("https://")
        if not note("source_hashes_and_clocks", ok):
            raise ValueError("untrusted sources")

        key = (str(repo), bundle["sources"]["pbp"]["sha256"], bundle["sources"]["ftn"]["sha256"], week, kickoff, gid)
        if key not in _CACHE:
            if len(_CACHE) > 2:
                _CACHE.clear()
            _CACHE[key] = recount(repo, bundle["sources"], season, week, kickoff, gid)
        tally, totals, games, weeks = _CACHE[key]
        with Path(repo, "data/gamebooks/2026/MANIFEST_ALL.csv").open() as f:
            expected = {r["gid"] for r in csv.DictReader(f) if int(r["week"]) < week}
        claimed = {x for t in bundle["teams"].values() for x in t["source_games"]}
        note("prior_weeks_only", weeks == set(range(1, week)) and expected == games and claimed <= games
             and bundle["causality"]["source_games"] == len(games) and bundle["causality"]["max_source_week"] == week - 1)

        cal = calibration or json.loads(Path(__file__).with_name("dual_board_evidence_calibration.json").read_bytes())
        note("calibration", bundle["calibration_sha256"] == sha(json.dumps(cal, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()))
        league = {k: dict(zip(v["keys"], v["share"])) for k, v in bundle["league"].items()}
        for kind, field, code in (("pass", "attempts", "dp"), ("rush", "carries", "or")):
            whole = defaultdict(int)
            for (c, _), t in ((k, v) for k, v in tally.items() if k[0] == code):
                for (z, name), v in t.items():
                    if name == field and z != "UNK":
                        whole[z] += v
            total = sum(whole.values())
            note(f"league_{kind}", all(abs(league[kind][z] - whole[z] / total) < 2e-6 for z in league[kind]) and len(league[kind]) == (12 if kind == "pass" else 7))
        maps_ok = ranges = samples = True
        for team, t in bundle["teams"].items():
            m = t["maps"]
            samples &= m["defense_pass"]["sample"] > 0 and m["offense_rush"]["sample"] > 0 and m["defense_rush"]["sample"] > 0
            for name, code, keys, unit, kind in (("defense_pass", "dp", PASS_KEYS, "attempts", "pass"), ("offense_rush", "or", RUSH_KEYS, "carries", "rush"),
                                                 ("defense_rush", "dr", RUSH_KEYS, "carries", "rush")):
                maps_ok &= cells_match(m[name]["cells"], tally[code, team], keys)
                ranges &= ranges_ok(m[name], unit, league[kind], cal["shrink"][name])
            for pid, q in m["qb_pass"].items():
                maps_ok &= cells_match(q["cells"], tally["qb", pid], PASS_KEYS)
                ranges &= ranges_ok(q, "attempts", league["pass"], cal["shrink"]["qb_pass"])
            maps_ok &= all(cells_match(r["cells"], tally["rb", pid], RUSH_KEYS) for pid, r in m["rushers"].items())
            pick = t["quarterback"]["player_id"]
            samples &= pick is None or pick in m["qb_pass"]
        note("maps_recomputed", maps_ok)
        note("ranges", ranges)
        note("samples", samples)
        note("official_totals", official_totals_ok(repo, totals, bundle["official_totals"]))

        gaps = bundle["free_data_gaps"]
        hidden = smuggled(bundle)
        note("gaps_marked_unavailable", set(gaps) == GAP_NAMES and all(v["status"] == "UNAVAILABLE" and v["value"] is None and v["blocking"] is False and v["reason"] for v in gaps.values()))
        note("no_fabricated_fields", not hidden, ",".join(hidden[:3]))

        roster = pd.read_parquet(Path(repo, bundle["sources"]["roster"]["path"]))
        roster = roster[(roster.season == season) & (roster.week == week)]
        note("roster_is_pregame", len(roster) and not (roster[roster.team.isin(teams)].status == "INA").any())
        supplied = lambda n: Path(inputs, n) if n in bundle["sources"] else None
        nv, nc = supplied("injuries_nflverse.parquet"), supplied("injuries_nfl_com.json")
        nv = pd.read_parquet(nv) if nv else None
        nc = json.loads(nc.read_bytes()) if nc else None
        injuries = True
        for team, t in bundle["teams"].items():
            here = nv is not None and ((nv.season == season) & (nv.week == week) & (nv.team == team)).any()
            here |= nc is not None and (nc["season"], nc["week"]) == (season, week) and bool(nc["teams"].get(team))
            injuries &= (t["injury_report"]["status"] == "OFFICIAL_WEEK_REPORT_PRESENT") == bool(here)
        note("injury_receipts", injuries)
        dc, news = supplied("depth_charts_latest.parquet"), supplied("qb_announcements.json")
        dc = pd.read_parquet(dc) if dc else None
        if dc is not None and not timedelta(0) <= at - when(dc.dt.max()) <= timedelta(hours=72):
            dc = None
        note("depth_receipt", (dc is not None) == (bundle["depth_chart"]["status"] == "PRESENT"))
        from phase15.official_inactives import CLUB_SITES
        clubs = {k: urlsplit(v[1]).hostname for k, v in CLUB_SITES.items()}
        news = json.loads(news.read_bytes()) if news else None
        note("quarterback_receipts", all(check_quarterback(k, t, board, roster, dc, news, at, kickoff, clubs) for k, t in bundle["teams"].items()))

        inactive = None
        if inactives_file is not None:
            starters = {k: t["quarterback"]["player"] for k, t in bundle["teams"].items()}
            inactive = check_inactives(inactives_file, gid, teams, kickoff, at, roster, starters)
    except (KeyError, TypeError, ValueError, OSError, StopIteration, AttributeError) as e:
        failures.append(f"VERIFIER_ERROR:{type(e).__name__}:{e}")
        inactive = ["NOT_CHECKED"] if inactives_file is not None else None
    return {"ok": not failures, "checks": checks, "failures": failures, "inactives_failures": inactive}
