"""Recover official postgame ESPN box scores for scored locks whose saved ESPN capture is missing or pregame.

    python -m grading.recover_finals                    # list the scored locks with no usable final capture
    python -m grading.recover_finals --write            # fetch them and append to RECOVERY_MANIFEST.json

Why: grading/results/sources/espn_summary_*.json for most Week 11-12 games was captured before kickoff
(STATUS_SCHEDULED, no player rows), so evaluation.market_evidence cannot reproduce a graded prop from it.

Files go to grading/results/sources/market_evidence_final/ under the manifest that market_evidence already verifies.
Existing captures, locks, scores, packets and grades are never edited, and a game already in the manifest is never
fetched again. A game is refused (nothing written for it) unless the response is STATUS_FINAL, was retrieved after
kickoff, has player rows for both teams, and matches the lock's event id, teams, kickoff and SCORE.json final score.
Free public endpoint, no key, no paid call. Never touches projection_ready.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from . import espn as E
from .core import parse_utc

ROOT = Path(__file__).resolve().parents[1]
SOURCES = Path("grading/results/sources")
FINAL_DIR = SOURCES / "market_evidence_final"
MANIFEST = "RECOVERY_MANIFEST.json"
SCHEMA = "nfl-market-final-actuals-recovery/1"


class Refused(ValueError):
    pass


def _expected(lock: dict, score: dict) -> dict:
    final = score.get("final") or {}
    # Week 10 SCORE.json files carry no kickoff_espn_utc; the LOCK's own kickoff is the fallback.
    kickoff = parse_utc(final.get("kickoff_espn_utc")) or parse_utc(lock.get("kickoff_utc"))
    if (lock.get("game_id") != score.get("game_id") or final.get("status") != "STATUS_FINAL"
            or not str(final.get("espn_event") or "").isdigit() or kickoff is None):
        raise Refused("lock/score pair has no usable final event")
    return {"game_id": lock["game_id"], "event": str(final["espn_event"]), "kickoff": kickoff,
            "score": (final.get("home_score"), final.get("away_score"))}


def check(rec: dict, want: dict) -> E.ESPNActuals:
    """The saved record as ESPNActuals, or Refused with the reason."""
    if rec.get("game_id") != want["game_id"] or str(rec.get("event")) != want["event"]:
        raise Refused("event does not match the lock")
    got = parse_utc(rec.get("retrieved_utc"))
    if got is None or got <= want["kickoff"]:
        raise Refused("captured before kickoff")
    a = E.ESPNActuals(want["game_id"], rec, "")
    if not a.final():
        raise Refused(f"not final: {a.status.get('name')}")
    _, _, away, home = want["game_id"].split("_")
    if (a.away, a.home) != (away, home):
        raise Refused(f"teams are {a.away}@{a.home}")
    if a.kickoff != want["kickoff"]:
        raise Refused(f"kickoff is {a.kickoff}, not {want['kickoff']}")
    if (a.score(home), a.score(away)) != want["score"]:
        raise Refused("score does not match SCORE.json")
    if {p["team"] for p in a.players.values()} != {home, away}:
        raise Refused("no player rows for both teams")
    return a


def needed(root: Path, elected) -> list[dict]:
    """Scored locks without a usable final capture in either source folder."""
    out = []
    for entry in sorted(elected, key=lambda e: e["game_id"]):
        if entry.get("status") != "SCORED":
            continue
        loc = root / entry["lock"]
        want = _expected(*(json.loads((loc / n).read_text()) for n in ("LOCK.json", "SCORE.json")))
        name = f"espn_summary_{want['game_id']}_{want['event']}.json"
        for folder in (FINAL_DIR, SOURCES):
            p = root / folder / name
            try:
                check(json.loads(p.read_text()), want)
                break
            except (OSError, ValueError):
                continue
        else:
            out.append(want)
    return out


def recover(root: Path, wanted: list[dict], fetch=E._get) -> tuple[list[str], dict[str, str]]:
    folder = root / FINAL_DIR
    manifest = json.loads((folder / MANIFEST).read_text())
    if manifest.get("schema") != SCHEMA:
        raise Refused(f"unexpected manifest schema {manifest.get('schema')}")
    listed = {e["game_id"] for e in manifest["events"]}
    done, refused = [], {}
    for want in wanted:
        gid = want["game_id"]
        if gid in listed:
            refused[gid] = "already in the manifest; not replaced"
            continue
        try:
            rec = E.fetch_summary(gid, want["event"], fetch=fetch, save=False)
            check(rec, want)
        except (OSError, ValueError) as exc:
            refused[gid] = str(exc)
            continue
        name = f"espn_summary_{gid}_{want['event']}.json"
        raw = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
        (folder / name).write_bytes(raw)
        manifest["events"].append({
            "game_id": gid, "event": want["event"], "url": rec["url"], "retrieved_utc": rec["retrieved_utc"],
            "sha256_full_response": rec["sha256_full_response"], "bytes_full_response": rec["bytes_full_response"],
            "file": name, "sha256_saved_header_boxscore": hashlib.sha256(raw).hexdigest()})
        (folder / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")
        done.append(gid)
    return done, refused


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    from evaluation.readiness import evidence_boundary
    wanted = needed(ROOT, evidence_boundary(ROOT)["elected_scored_locks"])
    print(f"scored locks with no usable final capture: {len(wanted)} {[w['game_id'] for w in wanted]}")
    if not a.write:
        return 0
    done, refused = recover(ROOT, wanted)
    print(f"recovered {len(done)}: {done}")
    for gid, why in refused.items():
        print(f"REFUSED {gid}: {why}")
    return 1 if refused else 0


if __name__ == "__main__":
    raise SystemExit(main())
