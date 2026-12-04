"""Construct a hash-pinnable Radar evidence file from archived free PBP and player IDs."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import pandas as pd

from dashboard.breakout_radar import GAME, pinned, stamp
from engines.breakout_radar_defense import defense_reports

ET = ZoneInfo("America/New_York")
POSITIONS = {"RB", "FB", "WR", "TE"}
PBP_COLS = {"game_id", "play_id", "game_date", "season_type", "posteam", "defteam",
            "receiver_player_id", "air_yards", "receiving_yards",
            "pass_attempt", "sack", "qb_hit", "two_point_attempt", "complete_pass"}


def _bool(x):
    return None if pd.isna(x) or x not in (0, 1) else bool(x)


def _source_path(item, base, cutoff):
    if stamp(item["available_utc"]) > cutoff:
        raise ValueError("source available after analysis cutoff")
    url = urlsplit(item["source_url"])
    if url.scheme != "https" or not url.hostname:
        raise ValueError("source URL must record its HTTPS origin")
    rel = Path(item["path"])
    path = (base / rel).resolve()
    if rel.is_absolute() or not path.is_relative_to(base):
        raise ValueError("source path escapes bundle")
    with path.open("rb") as fd:
        h = hashlib.file_digest(fd, "sha256").hexdigest()
    if h != item["sha256"]:
        raise ValueError("source hash mismatch")
    return path


def _roles(p):
    # Fixed role determined by three earlier team games, no use of the
    # current game's eventual depth chart, workload, or outcome.
    out = {}
    if p.game_id.nunique() >= 3:
        ids = p[["game_id", "game_date"]].drop_duplicates().sort_values(["game_date", "game_id"]).game_id.iloc[-3:]
        x = p[p.game_id.isin(ids)].dropna(subset=["receiver_player_id"])
        for pos in ("WR", "TE"):
            counts = x[x.position == pos].groupby("receiver_player_id").size()
            ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
            if not ranked or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
                continue
            out.update({k:pos + str(i) for i,(k,v) in enumerate(ranked,1) if i <= 3 and v >= 3})
    return out


def build_evidence(game_id, as_of_utc, pbp, positions):
    if not GAME.fullmatch(game_id):
        raise ValueError("invalid lookahead boundary game ID")
    season, _, away, home = game_id.split("_")
    if away == home or not PBP_COLS.issubset(pbp.columns):
        raise ValueError("required PBP fields are missing")
    day = stamp(as_of_utc).astimezone(ET).date().isoformat()
    inferred = pbp.game_id.astype(str).str[:4] == season
    p = pbp.loc[inferred & (pbp.game_date.astype(str).str[:10] < day) & pbp.season_type.eq("REG") &
                pbp.game_id.ne(game_id) & pbp.two_point_attempt.ne(1) &
                (pbp.pass_attempt.eq(1) | pbp.sack.eq(1) |
                 (pbp.qb_scramble.eq(1) if "qb_scramble" in pbp else False))].dropna(
                     subset=["posteam", "defteam", "game_id", "game_date", "play_id"]).copy()
    if p.empty:
        raise ValueError("empty strictly prior PBP")
    p["game_date"] = p.game_date.astype(str).str[:10]
    p["position"] = p.receiver_player_id.map(positions)
    p["air_yards"] = p.air_yards.astype(object).where(p.air_yards.notna(), None)
    p["play_id"] = p.play_id.astype(str)
    p = p.drop_duplicates()
    if p.duplicated(["game_id","play_id"]).any():
        raise ValueError("conflicting prior play IDs")
    p["qb_hit"] = [_bool(x) for x in p.qb_hit]
    p["sack"] = [_bool(x) for x in p.sack]
    p["receiver_player_id"] = p.receiver_player_id.astype(object).where(p.receiver_player_id.notna(),None)
    p["position"] = p.position.astype(object).where(p.position.notna(),None)
    if "pass_location" not in p:
        p["pass_location"] = None
    d = p[["game_id", "play_id", "game_date", "posteam", "defteam", "receiver_player_id", "position",
           "air_yards", "qb_hit", "sack", "pass_location"]].rename(
            columns={"posteam":"offense", "defteam":"defense", "receiver_player_id":"player_id"})
    reports = defense_reports(d.to_dict("records"), as_of_utc=as_of_utc)
    by_player = {}
    for team in (away, home):
        o = p[p.posteam == team]
        rs = _roles(o)
        games = o[["game_id","game_date"]].drop_duplicates().sort_values(["game_date","game_id"])
        recent = o[o.game_id.isin(games.game_id.iloc[-5:])].dropna(subset=["receiver_player_id"])
        rr = {}
        for pid, g in recent.groupby("receiver_player_id"):
            missing_yards = (g.complete_pass.eq(1) & g.receiving_yards.isna()).any()
            row = {"n_prior_games":int(g.game_id.nunique()),"recent_targets":len(g),
                   "recent_receiving_yards":None if missing_yards else float(g.receiving_yards.fillna(0).sum()),
                   "efficiency_basis":"named targets in five prior team games",
                   "prior_targets":None, "participation_status":"route_and_on_field_group_unknown"}
            if pid in rs:
                row["role"] = rs[pid]
            elif set(g.position) == {"RB"} or set(g.position) == {"FB"}:
                row["role"] = str(g.position.iloc[0])
            rr[pid] = row
        by_player[team] = rr
    return {"schema":"nfl-breakout-radar-pbp-evidence/1", "game_id":game_id,
            "as_of_utc":as_of_utc, "latest_pbp_game_date":p.game_date.max(),
            "forecast_changed":False, "projection_ready":False, "prior_dropbacks":len(p),
            "opponent_reports":{team:reports[team] for team in (away,home) if team in reports},
            "player_history":by_player}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game", required=True)
    ap.add_argument("--as-of", required=True, help="explicit frozen evidence cutoff")
    ap.add_argument("--sources", type=Path, required=True, help="JSON with pbp and positions refs")
    ap.add_argument("--sources-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        cutoff = stamp(a.as_of)
        root = a.sources.resolve().parent
        src = pinned(a.sources,a.sources_sha256)
        p = pd.read_parquet(_source_path(src["pbp"],root,cutoff))
        r = pd.read_parquet(_source_path(src["positions"],root,cutoff))
        playercol = "gsis_id"
        poscol = "position_group" if "position_group" in r else "position"
        r = r[[playercol,poscol]].dropna().drop_duplicates().drop_duplicates(playercol,keep=False)
        doc = build_evidence(a.game,a.as_of,p,r.set_index(playercol)[poscol])
        doc["sources"] = {k:{f:src[k][f] for f in ("source_url","sha256","available_utc")} for k in ("pbp","positions")}
        with a.out.open("x") as fp:
            json.dump(doc,fp,indent=2)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        ap.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
