"""Offline, fail-closed official-inactives to canonical scenario bridge."""
from dataclasses import replace
from datetime import timedelta
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from phase15.official_inactives import validate_record
from .ledger import Conflict, Evidence, PersonnelError, PersonnelPlayer, _timestamp, build_snapshot
from .scenario_adapter import scenario_from_snapshot


def _name(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if c.isascii() and c.isalnum())


def _read(path, expected):
    raw = Path(path).read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected:
        raise PersonnelError(f"{path}: trusted input SHA-256 mismatch")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise PersonnelError(f"{path}: expected a JSON object")
    return document


def build(*, game, as_of, kickoff, roster_path, roster_sha256, official_path, official_sha256):
    if not re.fullmatch(r"\d{4}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}", game):
        raise PersonnelError("invalid game identifier")
    away, home = game.split("_")[2:]
    teams = {away, home}
    at, ko = _timestamp(as_of, "as_of"), _timestamp(kickoff, "kickoff")
    if at >= ko:
        raise PersonnelError("not pregame")
    record = _read(official_path, official_sha256)
    bound = _read(roster_path, roster_sha256)
    if (record.get("schema") != "official-inactives/1" or
        bound.get("schema") != "nfl-same-game-roster/1" or bound.get("game_id") != game):
        raise PersonnelError("wrong official or roster schema/game")
    why = validate_record(record, game, away, home, ko)
    if why:
        raise PersonnelError("official inactives rejected: " + "; ".join(why))
    for key in ("teams", "inactives"):
        if set(record[key]) != teams:
            raise PersonnelError("official evidence must contain exactly both clubs")
    fetched = _timestamp(record["retrieved_utc"], "official retrieval")
    if fetched > at:
        raise PersonnelError("official retrieval after run cutoff")
    if _timestamp(bound["kickoff_utc"], "roster kickoff") != ko:
        raise PersonnelError("roster kickoff mismatch")
    base = bound["snapshot"]
    scenario_from_snapshot(base, {}, teams, at, ko)
    roster_time = _timestamp(base["as_of"], "roster as_of")
    if not at - timedelta(hours=24) <= roster_time <= at:
        raise PersonnelError("stale or future roster")
    if {p["team_id"] for p in base["players"]} != teams or len(teams) != 2:
        raise PersonnelError("roster must cover exactly both scheduled clubs")
    if any(not re.fullmatch(r"00-\d{7}", p["player_id"]) for p in base["players"]):
        raise PersonnelError("stable GSIS IDs required")
    updates = {}
    for team in sorted(teams):
        team_rows = [p for p in base["players"] if p["team_id"] == team]
        source = record["teams"][team]
        published = _timestamp(source["published_utc"], "official publication")
        if published > fetched:
            raise PersonnelError("official publication after retrieval")
        for name in record["inactives"][team]:
            norm = _name(name)
            matches = [p for p in team_rows if norm and _name(p["display_name"]) == norm]
            if len(matches) != 1:
                raise PersonnelError(f"{team}: missing or ambiguous GSIS identity for {name}")
            row = matches[0]
            pid = row["player_id"]
            if pid in updates:
                raise PersonnelError(f"{team}: duplicate official inactive {pid}")
            if (row["roster_status"] != "active" or row["game_day_inactive"] is False or
                row["game_designation"] == "active" or
                any(c["resolution"] == "unresolved" for c in row["conflicts"])):
                raise PersonnelError(f"{team}/{pid}: unresolved roster/status conflict")
            if row["position"] == "QB":
                starters = [p for p in team_rows if p["position"] == "QB" and
                            p["official_starter_confirmed"] is True and p["roster_status"] == "active"]
                if (len(starters) != 1 or row["expected_starter"] is True or
                    _name(starters[0]["display_name"]) in {_name(n) for n in record["inactives"][team]} or
                    starters[0]["game_day_inactive"] is True or starters[0]["game_designation"] == "out" or
                    any(c["resolution"] == "unresolved" for c in starters[0]["conflicts"])):
                    raise PersonnelError(f"{team}: inactive QB requires independently confirmed active starter; no override")
            updates[pid] = source
    players = []
    for row in base["players"]:
        data = dict(row)
        data["evidence"] = tuple(Evidence(**e) for e in data["evidence"])
        data["conflicts"] = tuple(Conflict(**c) for c in data["conflicts"])
        p = PersonnelPlayer(**data)
        src = updates.get(p.player_id)
        if src is None:
            if p.game_day_inactive is True:
                raise PersonnelError(f"{p.player_id}: roster inactive absent from current official list")
        else:
            extra = tuple(Evidence(
                evidence_id=f"{official_sha256}:{p.player_id}:{field}", field=field, value=value,
                source_url=src["url"], source_kind="official_club_game_day_inactives",
                published_at=src["published_utc"], retrieved_at=record["retrieved_utc"],
                effective_at=src["published_utc"], confidence="high", source_sha256=official_sha256,
                detail=f"Fixture for {game}; official record checksum.",
            ) for field, value in (("game_day_inactive", True), ("availability", "inactive")))
            p = replace(p, game_day_inactive=True, availability="inactive", evidence=p.evidence + extra)
        players.append(p)
    snapshot = build_snapshot(players, as_of=at).to_dict()
    scenario = {"label": "official_inactives_only", "ledger_snapshot": snapshot,
                "evidence": [{"game_id": game, "official_record_sha256": official_sha256,
                              "bound_roster_sha256": roster_sha256}]}
    adapted = scenario_from_snapshot(snapshot, scenario, teams, at, ko)
    if not set(updates).issubset(adapted["exclude_add"]) or adapted.get("workload"):
        raise PersonnelError("canonical scenario did not preserve explicit exclusions")
    return {game: scenario}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("game", "as-of", "kickoff", "roster-path", "roster-sha256", "official-path", "official-sha256"):
        parser.add_argument("--" + arg, required=True)
    print(json.dumps(build(**vars(parser.parse_args())), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
