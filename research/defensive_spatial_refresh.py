#!/usr/bin/env python3
"""Refresh evidence-bounded NFL defensive and spatial profiles from public PBP.

Pure-standard-library runner suitable for Render. It uses nflverse play-by-play
for target outcomes and ESPN's public scoreboard for official final status.
Route-chart images are linked as evidence only; pixels are never treated as
route labels or defender assignments.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

NFL_TEAMS = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LAC": "Los Angeles Chargers", "LAR": "Los Angeles Rams",
    "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}
TEAM_IDS = {v: k for k, v in NFL_TEAMS.items()}
ESPN_TEAM_IDS = {"ARI":"22","ATL":"1","BAL":"33","BUF":"2","CAR":"29","CHI":"3",
 "CIN":"4","CLE":"5","DAL":"6","DEN":"7","DET":"8","GB":"9","HOU":"34",
 "IND":"11","JAX":"30","KC":"12","LAC":"24","LAR":"14","LV":"13","MIA":"15",
 "MIN":"16","NE":"17","NO":"18","NYG":"19","NYJ":"20","PHI":"21","PIT":"23",
 "SEA":"26","SF":"25","TB":"27","TEN":"10","WAS":"28"}
SIDES = ("left", "middle", "right")
DEPTHS = ("behind_los", "air_0_9", "air_10_19", "air_20_plus")
POSITIONS = ("WR", "TE", "RB")
PBP_URL = "https://github.com/nflverse/nflverse-data/releases/download/data/play_by_play_{season}.csv.gz"
SCHEDULE_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"
ESPN_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={season}&seasontype=2&week={week}"
NGS_ROUTE_URL = "https://nextgenstats.nfl.com/charts/single/route/all/{season}/{week}/{slug}/{esb_id}"
EXPLOSIVE_PASS_YARDS = 20
EXPLOSIVE_RUSH_YARDS = 10


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download(url: str, dest: Path, retries: int = 2) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "defensive-spatial-research/1.0"})
            with urllib.request.urlopen(req, timeout=90) as response, dest.open("wb") as out:
                headers={"last_modified":response.headers.get("Last-Modified"),"etag":response.headers.get("ETag")}
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    out.write(block)
            sidecar={"source_url":url,"retrieved_at_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
                     "source_last_modified":headers.get("last_modified"),"etag":headers.get("etag")}
            dest.with_suffix(dest.suffix+".source.json").write_text(json.dumps(sidecar,indent=2)+"\n")
            return dest
        except (OSError, urllib.error.URLError) as exc:
            last = exc
            if attempt < retries:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"download failed for {url}: {last}")


def fetch_final_game_keys(season: int, cache: Path, refresh: bool) -> tuple[set[tuple[int, str, str, str]], dict]:
    """Return (week, away, home, date) keys from ESPN events marked completed."""
    cache_file = cache / f"espn_finals_{season}.json"
    if cache_file.exists() and not refresh:
        doc = json.loads(cache_file.read_text())
        return {tuple(x) for x in doc["final_games"]}, doc["source"]
    rows, source_urls = set(), []
    for week in range(1, 19):
        url = ESPN_URL.format(season=season, week=week)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
        except Exception as exc:
            raise RuntimeError(f"official final-status fetch failed week={week}: {exc}") from exc
        source_urls.append(url)
        for event in payload.get("events", []):
            comp = (event.get("competitions") or [{}])[0]
            status = comp.get("status", {}).get("type", {})
            if status.get("name") != "STATUS_FINAL" and not status.get("completed"):
                continue
            teams = {x.get("homeAway"): x.get("team", {}).get("abbreviation") for x in comp.get("competitors", [])}
            away, home = teams.get("away"), teams.get("home")
            if away in NFL_TEAMS and home in NFL_TEAMS:
                rows.add((week, away, home, event.get("date", "")[:10]))
    doc = {"season": season, "final_games": sorted(rows), "source": {
        "source_id": "espn_scoreboard", "source_urls": source_urls,
        "retrieved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status_rule": "ESPN event competition status name STATUS_FINAL or completed=true",
    }}
    cache.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(doc, indent=2) + "\n")
    return rows, doc["source"]


def readonly_sqlite(path: Path, cache: Path) -> Path:
    """Return a read-only SQLite path, expanding a checked-in gzip snapshot to cache."""
    if not str(path).endswith(".gz"):
        return path
    expanded=cache/(path.name[:-3])
    if not expanded.exists() or expanded.stat().st_size==0:
        expanded.parent.mkdir(parents=True,exist_ok=True)
        with gzip.open(path,"rb") as source, expanded.open("wb") as dest:
            shutil.copyfileobj(source,dest,1024*1024)
    return expanded


def extract_existing_research(source_sqlite: Path, cache: Path, season: int) -> tuple[Path|None,Path|None,dict]:
    """Extract existing NGS chart references and FTN rows without mutating source DB."""
    if not source_sqlite.exists(): return None,None,{"status":"NO_SOURCE_SQLITE"}
    dbpath=readonly_sqlite(source_sqlite,cache)
    con=sqlite3.connect(f"file:{dbpath.resolve()}?mode=ro",uri=True)
    ngs_path=cache/f"ngs_route_manifest_{season}.json"
    ftn_path=cache/f"ftn_charting_{season}.csv"
    ngs=[]; ftn_count=0; ftn_fields=set(); ngs_weeks=set(); ftn_weeks=set(); ftn_pulled=[]; ngs_retrieved=[]
    table_names={r[0] for r in con.execute("select name from sqlite_master where type='table'")}
    if "ngs_route_charts" in table_names:
        for r in con.execute("select season,week,ngs_esb_id,game_id,team_id,espn_player_id,source_url,image_path,data from ngs_route_charts where season=?",(season,)):
            payload=json.loads(r[8] or "{}")
            ngs_weeks.add(int(r[1])); ngs_retrieved.append(payload.get("retrieved_at"))
            ngs.append({"season":r[0],"week":r[1],"ngs_esb_id":r[2],"game_id":r[3],"team_id":r[4],
                        "espn_player_id":r[5],"source_url":r[6],"image_path":r[7],**payload})
        ngs_path.write_text(json.dumps({"charts":ngs},indent=2)+"\n")
    if "supplemental_records" in table_names:
        records=[]
        for dataset,data in con.execute("select dataset,data from supplemental_records where dataset like 'ftn_charting_%' order by dataset"):
            item=json.loads(data or "{}")
            if int(item.get("season") or 0)==season:
                item["_source_dataset"]=dataset; records.append(item); ftn_fields.update(item)
                if item.get("week"): ftn_weeks.add(int(item["week"]))
                if item.get("date_pulled"): ftn_pulled.append(item["date_pulled"])
        if records:
            with ftn_path.open("w",newline="",encoding="utf-8") as f:
                writer=csv.DictWriter(f,fieldnames=sorted(ftn_fields));writer.writeheader();writer.writerows(records)
            ftn_count=len(records)
    con.close()
    return (ngs_path if ngs else None),(ftn_path if ftn_count else None),{
        "status":"READ_ONLY_SQLITE_USED","path":str(source_sqlite),"expanded_path":str(dbpath),
        "sha256":sha256_file(source_sqlite),"ngs_chart_rows":len(ngs),"ngs_weeks":sorted(ngs_weeks),
        "ngs_latest_retrieved_at":max((x for x in ngs_retrieved if x),default=None),
        "ftn_rows":ftn_count,"ftn_weeks":sorted(ftn_weeks),"ftn_latest_date_pulled":max(ftn_pulled,default=None)}


def _int_or_none(value):
    try:
        result=int(float(value))
        return result
    except (TypeError,ValueError):
        return None


def build_existing_boxscore_profiles(source_sqlite: Path, output: Path, season: int, cache: Path) -> dict:
    """Build coarse position receiving history from existing official boxscore rows.

    This is a partial baseline: it does not claim spatial zones or count explosive
    receptions from the boxscore's single longest-play field.
    """
    if not source_sqlite.exists():
        raise FileNotFoundError(source_sqlite)
    dbpath=readonly_sqlite(source_sqlite,cache)
    con=sqlite3.connect(f"file:{dbpath.resolve()}?mode=ro",uri=True); con.row_factory=sqlite3.Row
    game_rows=[]
    for r in con.execute("select game_id,date,status,data from games order by date,game_id"):
        if "FINAL" not in (r["status"] or ""): continue
        event=json.loads(r["data"] or "{}")
        if int(event.get("season",{}).get("year") or 0)!=season: continue
        comp=(event.get("competitions") or [{}])[0]
        teams={x.get("homeAway"):x.get("team",{}) for x in comp.get("competitors",[])}
        home,away=teams.get("home",{}),teams.get("away",{})
        ht=normalize_team(home.get("abbreviation")); at=normalize_team(away.get("abbreviation"))
        if ht not in NFL_TEAMS or at not in NFL_TEAMS: continue
        home_id=str(home.get("id") or ""); away_id=str(away.get("id") or "")
        game_rows.append({"game_id":r["game_id"],"date":r["date"],"week":int(event.get("week",{}).get("number") or 0),
                         "home":ht,"away":at,"home_id":home_id,"away_id":away_id})
    game_by_id={g["game_id"]:g for g in game_rows}
    positions={(r[0],r[1]):(r[2] or "unknown").upper() for r in con.execute("select team_id,player_id,position from external_rosters")}
    by_game=defaultdict(lambda:defaultdict(lambda:defaultdict(float)))
    for r in con.execute("select game_id,team,player_id,data from player_stats where category='receiving'"):
        game=game_by_id.get(r["game_id"])
        if game is None: continue
        team=str(r["team"]); pid=str(r["player_id"]); data=json.loads(r["data"] or "{}")
        pos=positions.get((team,pid),"unknown")
        if pos not in POSITIONS: pos="unknown"
        # Defense is derived by matching numeric team IDs in this exact game's boxscore.
        if team==game["home_id"]: offense=game["home"]; defense=game["away"]
        elif team==game["away_id"]: offense=game["away"]; defense=game["home"]
        else: continue
        agg=by_game[(defense,r["game_id"])][pos]
        agg["players_with_receiving_rows"]+=1
        for key,outkey in (("receivingTargets","targets"),("receptions","receptions"),
                           ("receivingYards","receiving_yards"),("receivingTouchdowns","receiving_touchdowns")):
            value=_int_or_none(data.get(key))
            if value is None: agg[outkey+"_missing"]+=1
            else: agg[outkey]+=value
        longest=_int_or_none(data.get("longReception"))
        if longest is None: agg["long_reception_missing"]+=1
        else: agg["max_player_long_reception"]=max(agg["max_player_long_reception"],longest)
    con.close()
    by_team=defaultdict(list)
    for game in game_rows:
        for team in (game["home"],game["away"]): by_team[team].append(game)
    rows=[]
    for team in sorted(NFL_TEAMS):
        tg=by_team.get(team,[])
        for split,cohort in (("season",tg),("last_10",tg[-10:]),("last_5",tg[-5:])):
            for pos in POSITIONS+ ("unknown",):
                totals=defaultdict(float); observed_games=0; eligible_games=len(cohort)
                for game in cohort:
                    vals=by_game.get((team,game["game_id"]),{}).get(pos)
                    if vals:
                        observed_games+=1
                        for k,v in vals.items(): totals[k]+=v
                row={"team":team,"position":pos,"split":split,"games_in_sample":eligible_games,
                    "games_with_boxscore_rows":observed_games,"players_with_receiving_rows":int(totals["players_with_receiving_rows"]),
                    "targets":int(totals["targets"]) if observed_games and not totals["targets_missing"] else None,
                    "receptions":int(totals["receptions"]) if observed_games and not totals["receptions_missing"] else None,
                    "receiving_yards":int(totals["receiving_yards"]) if observed_games and not totals["receiving_yards_missing"] else None,
                    "receiving_touchdowns":int(totals["receiving_touchdowns"]) if observed_games and not totals["receiving_touchdowns_missing"] else None,
                    "max_player_long_reception":int(totals["max_player_long_reception"]) if observed_games and not totals["long_reception_missing"] else None,
                    "explosive_reception_count":None,"zone_metrics":None,
                    "position_source":"ESPN external_rosters joined by team_id+player_id; missing/mismatched IDs are unknown",
                    "source_update_at":None,"sample_source":"official-final games/player_stats in supplied SQLite"}
                row["catch_rate"]=round(row["receptions"]/row["targets"],4) if row["targets"] else None
                row["yards_per_target"]=round(row["receiving_yards"]/row["targets"],3) if row["targets"] else None
                rows.append(row)
    output.mkdir(parents=True,exist_ok=True)
    manifest={"source_sqlite":str(source_sqlite),"source_sha256":sha256_file(source_sqlite),
      "season":season,"games_processed":len(game_rows),"data_through_date":max((g["date"] for g in game_rows),default=None),
      "teams_with_games":len(by_team),"teams_expected":32,"scope":"coarse position receiving boxscore baseline",
      "limits":["No 12-zone target location or air-yard buckets in boxscore rows.",
        "longReception is a maximum; exact count of 20+ plays is unavailable.",
        "Omitted player boxscore rows are not treated as zero targets.",
        "Position joins use existing team/player roster keys and unmatched players remain unknown."]}
    (output/"boxscore_position_profiles.json").write_text(json.dumps({"coverage":manifest,"rows":rows},indent=2)+"\n")
    _write_csv(output/"boxscore_position_profiles.csv",rows)
    (output/"boxscore_coverage_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest


def _num(row: dict, key: str):
    try:
        x = float(row.get(key, ""))
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _truth(row: dict, key: str) -> bool:
    return str(row.get(key, "")).strip().lower() in ("1", "true", "yes")


def spatial_zone(location: str, air_yards) -> tuple[str, str]:
    side = location.strip().lower() if location else "unknown"
    if side not in SIDES:
        side = "unknown"
    if air_yards is None:
        depth = "unknown"
    elif air_yards < 0:
        depth = "behind_los"
    elif air_yards < 10:
        depth = "air_0_9"
    elif air_yards < 20:
        depth = "air_10_19"
    else:
        depth = "air_20_plus"
    return side, depth


def normalize_team(value: str) -> str:
    code=(value or "").upper()
    return {"WSH":"WAS"}.get(code,code)


def blank_game(game_id: str, week: int, season: int) -> dict:
    return {"game_id": game_id, "season": season, "week": week, "sides": {},
            }


def blank_side(game_id: str, week: int, season: int, offense: str, defense: str) -> dict:
    return {"game_id": game_id, "season": season, "week": week, "offense": offense,
            "defense": defense, "targets": defaultdict(lambda: defaultdict(float)),
            "def_plays": defaultdict(float), "qbs": defaultdict(lambda: defaultdict(float)),
            "rushing": defaultdict(lambda: defaultdict(float)),
            "rushing_lanes": defaultdict(lambda: defaultdict(float)), "ngs": {},
            "ftn": defaultdict(float)}


def ingest_play(game: dict, row: dict, ftn_row: dict | None = None) -> None:
    """Update one final-game play. Never infer charted pressure/OL responsibility."""
    offense, defense = (row.get("posteam") or "").upper(), (row.get("defteam") or "").upper()
    if offense not in NFL_TEAMS or defense not in NFL_TEAMS:
        return
    typ = (row.get("play_type") or "").lower()
    sack = _truth(row,"sack")
    dropback = _truth(row,"qb_dropback") or typ=="pass" or sack or _truth(row,"qb_scramble")
    game.setdefault("sides", {})
    side = game["sides"].setdefault(defense, blank_side(game["game_id"], game["week"], game["season"], offense, defense))
    if ftn_row:
        side["ftn"]["matched_charted_plays"] += 1
        if dropback:
            side["ftn"]["charted_dropbacks"] += 1
            for field in ("n_pass_rushers","n_blitzers","n_defense_box","n_offense_backfield"):
                value=_num(ftn_row,field)
                if value is not None:
                    side["ftn"][field+"_sum"] += value
                    side["ftn"][field+"_n"] += 1
        side["ftn"]["qb_fault_sacks"] += int(sack and str(ftn_row.get("is_qb_fault_sack","")).lower()=="true")
    qb = row.get("passer_player_id") or "unknown"
    q = side["qbs"][qb]
    if dropback:
        q["dropbacks"] += 1
        side["def_plays"]["dropbacks"] += 1
    sack = _truth(row, "sack")
    hit = _truth(row, "qb_hit")
    scramble = _truth(row, "qb_scramble")
    if sack:
        q["sacks"] += 1
        side["def_plays"]["sacks"] += 1
    if hit:
        q["qb_hit_proxy"] += 1
        side["def_plays"]["qb_hit_proxy"] += 1
    if hit or sack:
        side["def_plays"]["qb_hit_or_sack_proxy"] += 1
    if scramble:
        q["scrambles"] += 1
        side["def_plays"]["scrambles"] += 1
    if typ in ("run", "qb kneel", "qb sneak") or _truth(row, "rush_attempt"):
        yards = _num(row, "rushing_yards")
        rpos = (row.get("rusher_player_position") or ("QB" if scramble else "unknown")).upper()
        rush = side["rushing"][rpos]
        rush["rushes"] += 1
        if yards is not None:
            rush["yards"] += yards
            rush["explosive"] += int(yards >= EXPLOSIVE_RUSH_YARDS)
            rush["touchdowns"] += int(_truth(row, "rush_touchdown"))
        lane_key=(rpos,(row.get("run_location") or "unknown").lower(),(row.get("run_gap") or "unknown").lower())
        lane=side["rushing_lanes"][lane_key]; lane["carries"]+=1
        if yards is not None:
            lane["yards"]+=yards; lane["explosive_10_plus"]+=int(yards>=EXPLOSIVE_RUSH_YARDS)

    target_id = row.get("receiver_player_id")
    if typ != "pass" or not target_id or sack:
        return
    pos = (row.get("receiver_player_position") or "unknown").upper()
    pos = pos if pos in POSITIONS else "unknown"
    side_name, depth = spatial_zone(row.get("pass_location", ""), _num(row, "air_yards"))
    z = side["targets"][(pos, side_name, depth)]
    z["targets"] += 1
    caught = _truth(row, "complete_pass")
    z["receptions"] += int(caught)
    receiving_yards = _num(row, "receiving_yards")
    if receiving_yards is None and caught:
        receiving_yards = _num(row, "yards_gained")
    if receiving_yards is None and not caught:
        receiving_yards = 0.0
    if receiving_yards is not None:
        z["receiving_yards"] += receiving_yards
        z["receiving_yards_sq"] += receiving_yards * receiving_yards
        z["yardage_observations"] += 1
        z["explosive_20_plus"] += int(caught and receiving_yards >= EXPLOSIVE_PASS_YARDS)
    z["receiving_touchdowns"] += int(_truth(row, "pass_touchdown"))
    yac = _num(row, "yards_after_catch")
    if yac is not None:
        z["yac"] += yac
        z["yac_observations"] += 1
    z["epa_sum"] += _num(row, "epa") or 0.0
    z["epa_observations"] += int(_num(row, "epa") is not None)
    q["pass_targets"] += 1
    q.setdefault("targets_by_location", defaultdict(float))[side_name] += 1
    q["completions"] += int(caught)


def _json_game(g: dict) -> list[dict]:
    result=[]
    for side in g["sides"].values():
        result.append({
        "game_id": side["game_id"], "season": side["season"], "week": side["week"],
        "offense": side["offense"], "defense": side["defense"],
        "targets": {"|".join(k): dict(v) for k, v in side["targets"].items()},
        "def_plays": dict(side["def_plays"]), "qbs": {k: dict(v) for k, v in side["qbs"].items()},
        "rushing": {k:dict(v) for k,v in side["rushing"].items()}, "ngs": side["ngs"], "ftn":dict(side["ftn"]),
        "rushing_lanes":{"|".join(k):dict(v) for k,v in side["rushing_lanes"].items()},
        })
    return result


def _aggregate_games(games: list[dict]) -> dict:
    out = defaultdict(lambda: defaultdict(float))
    for g in games:
        for key, vals in g["targets"].items():
            for m, v in vals.items(): out[key][m] += v
        for m, v in g["def_plays"].items(): out["defense"][m] += v
        for qb, vals in g["qbs"].items():
            q = out["qb:" + qb]
            for m, v in vals.items():
                if m == "targets_by_location":
                    for side, n in v.items(): q["target_location:" + side] += n
                else: q[m] += v
        for pos, vals in g["rushing"].items():
            for m, v in vals.items(): out["rush:"+pos][m] += v
        for lane_key,vals in g["rushing_lanes"].items():
            for m,v in vals.items(): out["lane:"+lane_key][m]+=v
    return out


def _metric_row(team: str, pos: str, side: str, depth: str, games: list[dict], split: str) -> dict:
    key = f"{pos}|{side}|{depth}"
    sums = defaultdict(float)
    pos_targets = 0
    for g in games:
        for m, v in g["targets"].get(key, {}).items(): sums[m] += v
        for target_key, vals in g["targets"].items():
            if target_key.split("|", 1)[0] == pos: pos_targets += vals.get("targets", 0)
    t, rec = sums["targets"], sums["receptions"]
    p = rec/t if t else None
    if p is None:
        ci_low=ci_high=None
    else:
        z=1.96; den=1+z*z/t; center=(p+z*z/(2*t))/den
        margin=z*math.sqrt((p*(1-p)+z*z/(4*t))/t)/den
        ci_low=max(0.0,center-margin); ci_high=min(1.0,center+margin)
    ypt=sums["receiving_yards"]/t if t and sums["yardage_observations"]==t else None
    ypt_se=math.sqrt(max(0.0,sums["receiving_yards_sq"]/t-ypt*ypt)/t) if ypt is not None and t>1 else None
    return {"team": team, "position": pos, "side": side, "depth": depth, "split": split,
        "games": len(games), "targets": int(t), "position_target_denominator":int(pos_targets),
        "target_share_within_position":round(t/pos_targets,5) if pos_targets else None,
        "receptions": int(rec),
        "receiving_yards": round(sums["receiving_yards"], 2),
        "catch_rate": round(p, 5) if p is not None else None,
        "catch_rate_wilson_95_low":round(ci_low,5) if ci_low is not None else None,
        "catch_rate_wilson_95_high":round(ci_high,5) if ci_high is not None else None,
        "yards_per_target":round(ypt,3) if ypt is not None else None,
        "yards_per_target_standard_error":round(ypt_se,3) if ypt_se is not None else None,
        "explosive_20_plus": int(sums["explosive_20_plus"]),
        "receiving_touchdowns": int(sums["receiving_touchdowns"]),
        "yards_after_catch":round(sums["yac"],2),
        "yac_observations":int(sums["yac_observations"]),
        "yac_per_reception":round(sums["yac"]/rec,3) if rec and sums["yac_observations"]==rec else None,
        "epa_per_target": round(sums["epa_sum"] / sums["epa_observations"], 4) if sums["epa_observations"] else None,
        "target_denominator_complete": True,
        "route_participation": None,
        "route_participation_status": "UNAVAILABLE unless verified NGS player-week route count joined",
    }


def _write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for row in rows for k in row.keys()))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def _svg_heatmap(path: Path, rows: list[dict], team: str) -> None:
    """Generate a clearly labeled descriptive heatmap (not an assignment chart)."""
    cells = {(r["position"], r["side"], r["depth"]): r for r in rows if r["team"] == team and r["split"] == "season"}
    width, cellw, cellh = 800, 145, 58
    colors = ("#e8f3ff", "#b7d9f4", "#6ea9d8", "#2166ac")
    def color(rate):
        if rate is None: return "#eeeeee"
        return colors[min(3, max(0, int(rate / 20)))]
    chunks=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="700" viewBox="0 0 {width} 700">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="20" y="28" font-size="18" font-family="sans-serif">{team} targets allowed by position and zone</text>',
        '<text x="20" y="50" font-size="12" font-family="sans-serif">Fill encodes receptions per 100 targets; gray means no verified target data. Not coverage responsibility.</text>']
    for pi,pos in enumerate(POSITIONS):
        y=90+pi*190
        chunks.append(f'<text x="20" y="{y-10}" font-size="14" font-family="sans-serif">{pos}</text>')
        for si,side in enumerate(SIDES):
            for di,depth in enumerate(DEPTHS):
                r=cells.get((pos,side,depth),{})
                cr=r.get("catch_rate")
                x=20+si*250+di*58; yy=y+di*cellh
                # Small multiples: each direction column and depth row.
                x=20+si*250; yy=y+di*cellh
                chunks.append(f'<rect x="{x}" y="{yy}" width="225" height="50" fill="{color(None if cr is None else cr*100)}" stroke="#555"/>')
                val=f'{r.get("receptions",0)}/{r.get("targets",0)} rec/targets'
                chunks.append(f'<text x="{x+6}" y="{yy+18}" font-size="11" font-family="sans-serif">{side} | {depth}</text>')
                chunks.append(f'<text x="{x+6}" y="{yy+37}" font-size="11" font-family="sans-serif">{val}</text>')
    chunks.append('</svg>')
    path.write_text("\n".join(chunks), encoding="utf-8")


def run(pbp: Path, output: Path, season: int, final_keys: set[tuple], source_meta: dict,
        checkpoint_every_games: int = 20, ngs_manifest: Path | None = None,
        pbp_meta: dict | None = None, ftn_csv: Path | None = None,
        existing_research_meta: dict | None = None) -> dict:
    if checkpoint_every_games < 1: raise ValueError("checkpoint_every_games must be positive")
    digest = sha256_file(pbp)
    output.mkdir(parents=True, exist_ok=True)
    state_path = output / "checkpoint.json"
    if state_path.exists():
        state=json.loads(state_path.read_text())
        if state.get("input_sha256") != digest or state.get("season") != season:
            raise RuntimeError("checkpoint input hash/season mismatch; move checkpoint aside to start a new run")
    else:
        state={"season":season,"input_sha256":digest,"completed_game_ids":[],"game_summaries":[]}
    done=set(state["completed_game_ids"])
    finals={(int(w),a,h,date) for w,a,h,date in final_keys}
    final_map={(w,a,h):date for w,a,h,date in finals}
    ngs_by_game=defaultdict(list)
    ftn_by_play={}
    ftn_hash=None
    if ftn_csv and ftn_csv.exists():
        ftn_hash=sha256_file(ftn_csv)
        with ftn_csv.open("r",encoding="utf-8-sig",newline="") as f:
            for item in csv.DictReader(f):
                if item.get("nflverse_game_id") and item.get("nflverse_play_id"):
                    ftn_by_play[(str(item["nflverse_game_id"]),str(item["nflverse_play_id"]))]=item
    team_game_lookup={}
    for week,away,home,date in finals:
        gid=f"{season}_{week:02d}_{away}_{home}"
        team_game_lookup[(week,away)]=gid; team_game_lookup[(week,home)]=gid
    if ngs_manifest and ngs_manifest.exists():
        manifest=json.loads(ngs_manifest.read_text())
        for x in (manifest.get("charts",[]) if isinstance(manifest,dict) else manifest):
            if int(x.get("season",season)) != season:
                continue
            week=int(x.get("week") or 0)
            team=next((t for t,espn_id in ESPN_TEAM_IDS.items() if espn_id==str(x.get("team_id"))),None)
            gid=team_game_lookup.get((week,team)) if team else None
            if gid:
                ngs_by_game[gid].append({**x,"team_abbr":team,
                    "join_method":"ESPN team ID + week mapped to unique official-final matchup"})
    current=None; current_summary=None; emitted=0

    def commit_game(gid, summary):
        nonlocal emitted
        if not gid or summary is None or gid in done: return
        sides=_json_game(summary)
        for item in sides:
            chart_refs=[x for x in ngs_by_game.get(gid,[]) if x.get("team_abbr")==item["offense"]]
            item["ngs"]={"published_targeted_route_chart_count":len(chart_refs),"chart_refs":chart_refs}
            state["game_summaries"].append(item)
        state["completed_game_ids"].append(gid)
        done.add(gid); emitted += 1
        if emitted % checkpoint_every_games == 0:
            state_path.write_text(json.dumps(state,separators=(",",":"))+"\n")
            print(f"checkpoint games={len(done)}",flush=True)

    opener=gzip.open if str(pbp).endswith(".gz") else open
    with opener(pbp,"rt",encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        required={"game_id","week","posteam","defteam","play_type"}
        missing=required-set(reader.fieldnames or [])
        if missing: raise ValueError(f"PBP missing required columns: {sorted(missing)}")
        for row in reader:
            gid=row.get("game_id") or ""
            if gid != current:
                commit_game(current,current_summary)
                current=gid; current_summary=None
                if gid in done: continue
                week=int(row.get("week") or 0)
                home=(row.get("home_team") or "").upper(); away=(row.get("away_team") or "").upper()
                if week not in range(1,19) or (week,away,home) not in final_map:
                    continue
                off=(row.get("posteam") or "").upper(); de=(row.get("defteam") or "").upper()
                if off not in NFL_TEAMS or de not in NFL_TEAMS: continue
                current_summary=blank_game(gid,week,season)
            if current_summary is not None:
                ingest_play(current_summary,row,ftn_by_play.get((gid,str(row.get("play_id","")))))
    commit_game(current,current_summary)
    state_path.write_text(json.dumps(state,separators=(",",":"))+"\n")
    summaries=state["game_summaries"]
    by_def=defaultdict(list); by_off=defaultdict(list)
    for g in summaries:
        by_def[g["defense"]].append(g); by_off[g["offense"]].append(g)
    for v in by_def.values(): v.sort(key=lambda g:(g["season"],g["week"],g["game_id"]))
    for v in by_off.values(): v.sort(key=lambda g:(g["season"],g["week"],g["game_id"]))
    rows=[]; pressure=[]; qbrows=[]; rushrows=[]; lanelines=[]
    for team_index, team in enumerate(sorted(NFL_TEAMS),1):
        print(f"team aggregation {team_index}/32",flush=True)
        gs=by_def.get(team,[])
        for pos in POSITIONS+ ("unknown",):
            for side in SIDES+ ("unknown",):
                for depth in DEPTHS+ ("unknown",):
                    for split, cohort in (("season",gs),("last_10",gs[-10:]),("last_5",gs[-5:])):
                        rows.append(_metric_row(team,pos,side,depth,cohort,split))
        for split,cohort in (("season",gs),("last_10",gs[-10:]),("last_5",gs[-5:])):
            agg=_aggregate_games(cohort); d=agg["defense"]
            drop=d["dropbacks"]; sacks=d["sacks"]; hits=d["qb_hit_proxy"]
            pressure.append({"team":team,"split":split,"games":len(cohort),"opponent_dropbacks":int(drop),
              "sacks":int(sacks),"sack_rate":round(sacks/drop,5) if drop else None,
              "qb_hit_or_sack_proxy_count":int(d["qb_hit_or_sack_proxy"]),"qb_hit_or_sack_proxy_rate":round(d["qb_hit_or_sack_proxy"]/drop,5) if drop else None,
              "scrambles_allowed":int(d["scrambles"]),"true_pressure_rate":None,
              "pressure_origin":"unknown","blocker_loss":"unknown",
              "source_status":"NFLverse PBP proxies; charted pressure and OL attribution unavailable here"})
            ftn_n=sum(g.get("ftn",{}).get("matched_charted_plays",0) for g in cohort)
            ftn={field:sum(g.get("ftn",{}).get(field+"_sum",0) for g in cohort) /
                   max(1,sum(g.get("ftn",{}).get(field+"_n",0) for g in cohort))
                 for field in ("n_pass_rushers","n_blitzers","n_defense_box","n_offense_backfield")}
            pressure[-1].update({"ftn_matched_charted_plays":int(ftn_n),
                "ftn_mean_pass_rushers":round(ftn["n_pass_rushers"],3) if any(g.get("ftn",{}).get("n_pass_rushers_n",0) for g in cohort) else None,
                "ftn_mean_blitzers":round(ftn["n_blitzers"],3) if any(g.get("ftn",{}).get("n_blitzers_n",0) for g in cohort) else None,
                "ftn_qb_fault_sacks":int(sum(g.get("ftn",{}).get("qb_fault_sacks",0) for g in cohort)),
                "ftn_individual_blocker_loss":"not charted in this feed"})
            for position in ("RB","QB","WR","TE","FB","unknown"):
                rush=agg["rush:"+position]
                rushrows.append({"team":team,"rusher_position":position,"split":split,"games":len(cohort),
                  "carries":int(rush["rushes"]),"rushing_yards":round(rush["yards"],2),
                  "explosive_runs_10_plus":int(rush["explosive"]),"rushing_touchdowns":int(rush["touchdowns"]),
                  "yards_per_carry":round(rush["yards"]/rush["rushes"],3) if rush["rushes"] else None,
                  "source_status":"PBP rusher positions; unknown retained"})
            lane_totals={}
            for g in cohort:
                for lane_key,values in g.get("rushing_lanes",{}).items():
                    target=lane_totals.setdefault(lane_key,defaultdict(float))
                    for metric,value in values.items(): target[metric]+=value
            for lane_key,values in lane_totals.items():
                parts=lane_key.split("|",2)
                lanelines.append({"team":team,"rusher_position":parts[0],"run_location":parts[1],"run_gap":parts[2],
                    "split":split,"games":len(cohort),"carries":int(values["carries"]),"rushing_yards":round(values["yards"],2),
                    "explosive_runs_10_plus":int(values["explosive_10_plus"]),
                    "yards_per_carry":round(values["yards"]/values["carries"],3) if values["carries"] else None,
                    "source":"NFLverse run_location/run_gap; missing labels retained as unknown"})
        offgames=by_off.get(team,[])
        for split,cohort in (("season",offgames),("last_10",offgames[-10:]),("last_5",offgames[-5:])):
            qsum=defaultdict(lambda:defaultdict(float))
            for g in cohort:
                for q,vals in g["qbs"].items():
                    for metric,val in vals.items():
                        if metric=="targets_by_location":
                            for side,n in val.items(): qsum[q]["target_location:"+side]+=n
                        else: qsum[q][metric]+=val
            for q,v in qsum.items():
                total=v["pass_targets"]
                known_total=sum(v["target_location:"+side] for side in SIDES)
                qbrows.append({"team":team,"qb_id":q,"season":season,"split":split,"games":len(cohort),
                   "dropbacks":int(v["dropbacks"]),"sacks_taken":int(v["sacks"]),"qb_hit_proxy":int(v["qb_hit_proxy"]),
                   "scrambles":int(v["scrambles"]),"targets":int(total),"known_direction_targets":int(known_total),
                   **{f"target_share_{s}":round(v["target_location:"+s]/known_total,5) if known_total else None for s in SIDES},
                   "pressure_conditioned_target_location":None,
                   "pressure_conditioned_status":"UNAVAILABLE without charted pressure linked to the play before release",
                   "location_basis":"NFLverse pass_location at target endpoint; unknown excluded from directional denominator"})

    # Opponent residuals for each window, using that offense's other games to
    # avoid comparing the defense to its own observed game.
    opp_rows=[]
    for team, gs in by_def.items():
        for pos in POSITIONS:
            for side in SIDES:
                for depth in DEPTHS:
                    key=f"{pos}|{side}|{depth}"
                    for split,cohort in (("season",gs),("last_10",gs[-10:]),("last_5",gs[-5:])):
                        residuals=[]
                        for g in cohort:
                            target_data=g["targets"].get(key,{})
                            n=target_data.get("targets",0)
                            if not n: continue
                            allowed=target_data.get("receiving_yards",0)/n
                            own=[x for x in by_off.get(g["offense"],[]) if x["game_id"]!=g["game_id"]]
                            total_t=total_y=0.0
                            for x in own:
                                z=x["targets"].get(key,{})
                                total_t+=z.get("targets",0); total_y+=z.get("receiving_yards",0)
                            if total_t: residuals.append((allowed-total_y/total_t,n))
                        n=sum(weight for _,weight in residuals)
                        opp_rows.append({"team":team,"position":pos,"side":side,"depth":depth,"split":split,
                          "games_with_baseline":len(residuals),"targets":n,
                          "opponent_adjusted_ypct_residual":round(sum(value*weight for value,weight in residuals)/n,4) if n else None,
                          "game_residual_standard_error":round((math.sqrt(sum((v-sum(x*w for x,w in residuals)/len(residuals))**2 for v,w in residuals)/(len(residuals)-1))/math.sqrt(len(residuals))),4) if len(residuals)>1 else None,
                          "method":"target-weighted observed opponent YPT minus that offense's other-game same-position-zone YPT",
                          "scope":"available final PBP window only; descriptive leave-one-game-out adjustment"})

    # Fill missing teams and explain evidence gaps in every artifact.
    known={g["defense"] for g in summaries}
    coverage={"season":season,"teams_expected":32,"teams_with_verified_final_pbp":len(known),
      "teams_missing":sorted(set(NFL_TEAMS)-known),"games_processed":len({g["game_id"] for g in summaries}),
      "last_final_week_seen":max((g["week"] for g in summaries),default=None),
      "input_pbp_sha256":digest,"input_pbp_path":str(pbp),"play_by_play_source":pbp_meta or {
        "source_url":None,"source_update_at":None,"retrieved_at":None,
        "status":"UNKNOWN; local PBP file supplied without provenance sidecar"},
      "official_final_status_source":source_meta,
      "ftn_charting":{"path":str(ftn_csv) if ftn_csv else None,"sha256":ftn_hash,
        "matched_play_rows":sum(g.get("ftn",{}).get("matched_charted_plays",0) for g in summaries),
        "metric_fields_used":["n_pass_rushers","n_blitzers","n_defense_box","n_offense_backfield","is_qb_fault_sack"],
        "pressure_origin":"not available","individual_blocker_loss":"not available"},
      "existing_research_source":existing_research_meta or {"status":"NOT_PROVIDED"},
      "data_through_date":max((x[3] for x in final_keys if x[3]),default=None),
      "zones": [{"side":s,"depth":d} for s in SIDES for d in DEPTHS],
      "metrics_available_from_pbp":["targets","receptions","receiving_yards","explosive_pass_20+","receiving_touchdowns","QB sacks","QB hit-or-sack proxy","QB scrambles","QB target direction","opponent-adjusted YPT residual"],
      "metrics_not_inferred":["true_pressure_origins","coverage_assignments","blocker_loss","unblocked rushers","all-route participation","NGS pixel-derived route labels"],
      "ngs_route_overlay":"manifest links only; chart images are selected/published targeted route visualizations, not exhaustive route participation",
      "position":"WR/TE/RB groups use receiver_player_position; unknown is retained separately",
      "freshness_note":"Freshness is the retrieval time and source scope recorded below; it is not substituted for data-through date."}
    (output/"coverage_manifest.json").write_text(json.dumps(coverage,indent=2)+"\n")
    (output/"defensive_profiles.json").write_text(json.dumps({"coverage":coverage,"rows":rows,"opponent_adjusted":opp_rows},indent=2)+"\n")
    (output/"pressure_ol_profiles.json").write_text(json.dumps({"coverage":coverage,"rows":pressure},indent=2)+"\n")
    (output/"qb_direction_profiles.json").write_text(json.dumps({"coverage":coverage,"rows":qbrows},indent=2)+"\n")
    (output/"rush_profiles.json").write_text(json.dumps({"coverage":coverage,"rows":rushrows},indent=2)+"\n")
    (output/"rush_lane_profiles.json").write_text(json.dumps({"coverage":coverage,"rows":lanelines},indent=2)+"\n")
    _write_csv(output/"defensive_profiles.csv",rows)
    _write_csv(output/"opponent_adjusted_profiles.csv",opp_rows)
    _write_csv(output/"pressure_ol_profiles.csv",pressure)
    _write_csv(output/"qb_direction_profiles.csv",qbrows)
    _write_csv(output/"rush_profiles.csv",rushrows)
    _write_csv(output/"rush_lane_profiles.csv",lanelines)
    overlay=[]
    for g in summaries:
        if g.get("ngs",{}).get("chart_refs"):
            for chart in g["ngs"]["chart_refs"]:
                overlay.append({"game_id":g["game_id"],"team":g["offense"],"opponent":g["defense"],
                    "week":g["week"],"player_id":chart.get("espn_player_id"),"ngs_player_id":chart.get("ngs_esb_id"),
                    "chart_url":chart.get("source_url"),"image_path":chart.get("image_path"),
                    "scope":"published targeted route-chart visualization","route_labels_inferred":False,
                    "route_participation_complete":False})
    (output/"ngs_route_overlay.json").write_text(json.dumps({"coverage":coverage,"charts":overlay},indent=2)+"\n")
    _write_csv(output/"ngs_route_overlay.csv",overlay)
    for team in sorted(NFL_TEAMS): _svg_heatmap(output/(team.lower()+"_heatmap.svg"),rows,team)
    return coverage


def main(argv=None) -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--season",type=int,default=2026)
    ap.add_argument("--pbp",type=Path,help="Existing nflverse play_by_play CSV/CSV.GZ. Existing data is preferred.")
    ap.add_argument("--cache",type=Path,default=Path("data/defensive_spatial/cache"))
    ap.add_argument("--output",type=Path,default=Path("data/defensive_spatial"))
    ap.add_argument("--refresh",action="store_true",help="Refresh cached PBP and official ESPN final status.")
    ap.add_argument("--finals-json",type=Path,help="Verified cached ESPN final-game key list, offline mode.")
    ap.add_argument("--ngs-manifest",type=Path,help="Optional manifest of published targeted route-chart links.")
    ap.add_argument("--ftn-csv",type=Path,help="Optional verified nflverse/FTN charting CSV with nflverse game/play IDs.")
    ap.add_argument("--source-sqlite",type=Path,default=Path("nfl_matchups.sqlite.gz"),
                    help="Existing project SQLite (or gzip snapshot) for NGS route chart refs and FTN play charting.")
    ap.add_argument("--boxscore-only",action="store_true",help="Write the coarse existing ESPN boxscore position baseline without downloading PBP.")
    ap.add_argument("--checkpoint-every-games",type=int,default=20)
    a=ap.parse_args(argv)
    a.cache.mkdir(parents=True,exist_ok=True)
    derived_ngs,derived_ftn,existing_meta=extract_existing_research(a.source_sqlite,a.cache,a.season)
    (a.output/"existing_source_inventory.json").parent.mkdir(parents=True,exist_ok=True)
    (a.output/"existing_source_inventory.json").write_text(json.dumps(existing_meta,indent=2)+"\n")
    boxscore_manifest=None
    if a.source_sqlite.exists():
        boxscore_manifest=build_existing_boxscore_profiles(a.source_sqlite,a.output,a.season,a.cache)
        print("existing boxscore baseline: "+json.dumps(boxscore_manifest,sort_keys=True),flush=True)
    if a.boxscore_only:
        if boxscore_manifest is None: ap.error("--boxscore-only requires an existing --source-sqlite")
        return 0
    pbp=a.pbp or a.cache/f"play_by_play_{a.season}.csv.gz"
    if a.refresh:
        download(PBP_URL.format(season=a.season),pbp)
    if not pbp.exists():
        if not a.refresh:
            ap.error(f"no existing PBP at {pbp}; pass --refresh to retrieve authorized nflverse data")
        download(PBP_URL.format(season=a.season),pbp)
    if a.finals_json:
        doc=json.loads(a.finals_json.read_text()); final_keys={tuple(x) for x in doc["final_games"]}; meta=doc["source"]
    else:
        final_keys,meta=fetch_final_game_keys(a.season,a.cache,a.refresh)
    source_file=pbp.with_suffix(pbp.suffix+".source.json")
    pbp_meta=json.loads(source_file.read_text()) if source_file.exists() else {
        "source_url":None,"source_update_at":None,"retrieved_at":None,
        "status":"UNKNOWN; local PBP file supplied without provenance sidecar"}
    ngs_manifest=a.ngs_manifest or derived_ngs
    ftn_csv=a.ftn_csv or derived_ftn
    coverage=run(pbp,a.output,a.season,final_keys,meta,a.checkpoint_every_games,ngs_manifest,pbp_meta,ftn_csv,existing_meta)
    print(json.dumps(coverage,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
