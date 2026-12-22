"""Read-only kickoff gate for one bounded post-inactive research smoke.

The caller must independently verify the official inactive source and pin the
locally produced attestation digest. This gate does not authenticate a source
claim, start a process, or certify production readiness.
"""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def utc(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("aware timestamp required")
    return result


def check(game_id, kickoff, now, evidence, pin, runtime_seconds):
    if not re.fullmatch(r"20\d{2}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}", game_id):
        raise ValueError("single canonical game ID required")
    if not 1 <= runtime_seconds <= 900:
        raise ValueError("runtime must be 1–900 seconds")
    start = utc(kickoff)
    at = utc(now)
    if not timedelta(minutes=15) < start - at <= timedelta(minutes=95):
        raise ValueError("outside post-inactive cutoff window")
    if timedelta(seconds=runtime_seconds + 120) >= start - at:
        raise ValueError("insufficient pre-kickoff time for workload and reserve")
    actual = sha256(evidence).hexdigest()
    if actual != pin:
        raise ValueError("inactive attestation does not match independently pinned SHA-256")
    document = json.loads(evidence)
    if (document["schema"] != "nfl-official-inactives-attestation/1"
            or document["game_id"] != game_id
            or utc(document["kickoff_utc"]) != start
            or document["status"] != "official_final"):
        raise ValueError("evidence is not the final attestation for this kickoff")
    if not start - timedelta(minutes=95) <= utc(document["published_at"]) <= utc(document["retrieved_at"]) <= at < start:
        raise ValueError("inactive attestation has invalid chronology")
    away, home = game_id.split("_")[-2:]
    clubs = document["club_inactives"]
    if away == home or set(clubs) != {away, home}:
        raise ValueError("both club lists must be explicit")
    for players in clubs.values():
        if not isinstance(players, list) or any(not isinstance(name, str) or not name.strip() for name in players):
            raise ValueError("malformed club list")
        if len({name.strip().casefold() for name in players}) != len(players):
            raise ValueError("duplicate inactive")
    link = urlsplit(document["source"])
    if link.scheme != "https" or link.hostname not in {"www.nfl.com", "nfl.com"} or link.username or link.password:
        raise ValueError("official NFL source required")
    return {"status": "ELIGIBLE_READ_ONLY", "game_id": game_id, "inactive_sha256": actual,
            "max_games": 1, "max_runtime_seconds": runtime_seconds,
            "projection_ready": False, "dispatch_performed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-id", required=True)
    parser.add_argument("--kickoff", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--runtime-seconds", type=int, required=True)
    a = parser.parse_args()
    try:
        with a.evidence.open("rb") as handle:
            evidence = handle.read(65537)
        if len(evidence) > 65536:
            raise ValueError("inactive evidence exceeds 64 KiB")
        out = check(a.game_id, a.kickoff, datetime.now(timezone.utc).isoformat(),
                    evidence, a.sha256, a.runtime_seconds)
    except (KeyError, TypeError, ValueError, AttributeError, OSError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc), "dispatch_performed": False}))
        return 2
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
