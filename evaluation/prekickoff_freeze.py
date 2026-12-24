"""Freeze SIM V7 and packet forecasts 60 to 90 minutes before kickoff, after the official inactives. Research only.

  python -m evaluation.prekickoff_freeze plan   --season 2026 --week 16     # freeze windows, UTC and ET
  python -m evaluation.prekickoff_freeze freeze-due                         # what a scheduler runs every 5 minutes
  python -m evaluation.prekickoff_freeze freeze --game 2026_16_HOU_PHI
  python -m evaluation.prekickoff_freeze verify [SNAPSHOT_DIR ...]          # default: every stored snapshot

A snapshot is evaluation/frozen_forecasts/<game_id>/<YYYYMMDDTHHMMSSffffffZ>/ with byte copies of the inputs
(gzip, fixed header) and MANIFEST.json. The manifest records the freeze instant and kickoff in UTC and ET, the lead
time, the window class, the git commit, the engine source hash and the SHA-256 of every payload and of itself.

Rules
  * The freeze time is always this machine's clock. There is no option to supply one.
  * Kickoff comes from data/schedule and must equal the kickoff in the simulation and in the packet.
  * Nothing is frozen at or after kickoff. Outside 60 to 90 minutes a freeze needs --allow-outside-window, is labelled
    EARLY or LATE, and earns no readiness credit.
  * A snapshot is never overwritten. A second snapshot is refused once a game has one that is gate-eligible.
  * A local clock and local hashes can both be forged by whoever writes the files. The readiness gate therefore also
    requires the snapshot to have been committed to git before kickoff, unchanged since (git_history).
This module never runs a simulation, calls the network, or changes a readiness flag.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
STORE = "evaluation/frozen_forecasts"
SCHEMA = "simv7-prekickoff-freeze/1"
ET = ZoneInfo("America/New_York")
WINDOW_OPEN_MIN, WINDOW_CLOSE_MIN = 90, 60
REQUIRED_TRIALS = 100_000
SCRIPTS = ("favorite_controls", "competitive", "underdog_chases")
GAME = re.compile(r"(\d{4})_(\d{2})_([A-Z]{2,3})_([A-Z]{2,3})")
CODE_PATHS = ("engines", "evaluation", "pregame", "phase15")
ROLES = {"sim_v7": True, "packet": True, "bundle_manifest": False, "quotes": False, "inactives": False}


class FreezeRefused(ValueError):
    """The freeze would not be honest evidence, so nothing was written."""


# ------------------------------------------------------------------------------------------------ time and hashes
def utc(value):
    """Timezone-aware UTC datetime, or None. A time without an offset is never guessed."""
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return d.astimezone(timezone.utc) if d.tzinfo else None


def et_wall_clock(date, hhmm):
    """Eastern wall clock to UTC with the real daylight-saving rules, or None."""
    try:
        return datetime.strptime(f"{date} {hhmm}", "%Y-%m-%d %H:%M").replace(tzinfo=ET).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def window_class(frozen, kickoff):
    lead = kickoff - frozen
    if lead <= timedelta(0):
        return "POST_KICKOFF"
    if lead > timedelta(minutes=WINDOW_OPEN_MIN):
        return "EARLY"
    return "LATE" if lead < timedelta(minutes=WINDOW_CLOSE_MIN) else "IN_WINDOW"


def timing(frozen, kickoff):
    return {"frozen_at_utc": frozen.isoformat(), "frozen_at_et": frozen.astimezone(ET).isoformat(),
            "kickoff_utc": kickoff.isoformat(), "kickoff_et": kickoff.astimezone(ET).isoformat(),
            "lead_minutes": round((kickoff - frozen).total_seconds() / 60, 3), "window": window_class(frozen, kickoff)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def manifest_digest(manifest):
    body = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    return sha(json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def _plain(raw):
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw


def _json(raw):
    d = json.loads(raw)
    if not isinstance(d, dict):
        raise ValueError("expected a JSON object")
    return d


# ------------------------------------------------------------------------------------------------ inputs
def official_kickoff(root, game_id, at):
    """(kickoff, file, as_of) from the newest official schedule known at that time; flexed games get a newer file."""
    best = None
    for p in sorted((Path(root) / "data/schedule").glob("nfl_official_schedule*.json")):
        try:
            d = _json(p.read_bytes())
        except (OSError, ValueError):
            continue
        as_of, games = utc(d.get("as_of")), d.get("games")
        kick = utc(games.get(game_id)) if isinstance(games, dict) else None
        if kick and as_of and as_of <= at and (best is None or as_of > best[2]):
            best = kick, p.relative_to(root).as_posix(), as_of
    return best


def newest_run(root, game_id, at):
    """Newest pregame bundle of the game holding a SIM V7 file that matches the bundle's own hash."""
    season, week = GAME.fullmatch(game_id).group(1, 2)
    base = Path(root) / "game_artifacts" / season / f"week_{week}" / game_id / "runs"
    for run in sorted(base.glob("*-pregame-*"), key=lambda p: p.name, reverse=True):
        rel = f"simulations/{game_id}.sim_v7.json.gz"
        try:
            m = _json((run / "manifest.json").read_bytes())
            made, want = utc(m.get("created_at")), (m.get("files") or {}).get(rel, {}).get("sha256")
            if not (run / rel).is_file() or not made or made > at:
                continue
            if m.get("game_id") != game_id or m.get("stage") != "pregame" or want != sha((run / rel).read_bytes()):
                raise FreezeRefused(f"BUNDLE_DOES_NOT_MATCH_ITS_MANIFEST: {run.name}")
        except FreezeRefused:
            raise
        except (OSError, ValueError, AttributeError):
            continue
        return run / rel, run / "manifest.json"
    raise FreezeRefused("NO_PREGAME_SIM_V7_RUN: a packet baseline alone is not a SIM V7 forecast")


def newest_inactives(root, game_id, at):
    found = []
    for p in (Path(root) / "phase15/inactives" / game_id).glob("inactives_*.json"):
        try:
            when = utc(_json(p.read_bytes()).get("retrieved_utc"))
        except (OSError, ValueError):
            continue
        if when and when <= at:
            found.append((when, p.name, p))
    return max(found)[2] if found else None


def forecast_problems(game_id, kickoff, frozen, docs):
    """Why these payloads are not a pre-kickoff SIM V7 forecast for this game. Used by freeze and again by verify."""
    bad = []
    sim, packet = docs.get("sim_v7") or {}, docs.get("packet") or {}
    meta = sim.get("meta") if isinstance(sim.get("meta"), dict) else {}
    inputs = meta.get("input_manifest") if isinstance(meta.get("input_manifest"), dict) else {}
    records = [r for k in ("unconditional_records", "ensemble_records") for r in sim.get(k) or []]
    if not str(meta.get("engine")).startswith("sim_v7."):
        bad.append("NOT_A_SIM_V7_ARTIFACT")
    if not records or any(r.get("game_id") != game_id for r in records) or (meta.get("game") or {}).get("game_id") != game_id:
        bad.append("SIM_GAME_ID_MISMATCH")
    if inputs.get("mode") != "CURRENT_WEEK" or inputs.get("game_id") != game_id:
        bad.append("SIM_IS_NOT_A_CURRENT_WEEK_RUN")
    as_of = utc(inputs.get("as_of"))
    if not as_of or as_of > frozen:
        bad.append("SIM_AS_OF_MISSING_OR_AFTER_FREEZE")
    if utc(inputs.get("kickoff_utc")) != kickoff:
        bad.append("KICKOFF_CONFLICT: simulation")
    season = inputs.get("inputs") if isinstance(inputs.get("inputs"), dict) else {}
    last = (season.get(f"pbp_{game_id[:4]}") or {}).get("max_game_date_used")
    if not isinstance(last, str) or not last < kickoff.astimezone(ET).strftime("%Y-%m-%d"):
        bad.append("SIM_HISTORY_UNKNOWN_OR_REACHES_GAME_DAY")
    game = packet.get("game") or {}
    if game.get("game_id") != game_id:
        bad.append("PACKET_GAME_ID_MISMATCH")
    if et_wall_clock(game.get("date"), game.get("kickoff_et")) != kickoff:
        bad.append("KICKOFF_CONFLICT: packet")
    made = utc(packet.get("generated_utc"))
    if not made or made > frozen:
        bad.append("PACKET_GENERATED_MISSING_OR_AFTER_FREEZE")
    for role in ("quotes", "inactives"):
        d = docs.get(role)
        if d is not None:
            when = utc(d.get("retrieved_utc"))
            if d.get("game_id") != game_id or not when or when > frozen:
                bad.append(f"{role.upper()}_WRONG_GAME_OR_AFTER_FREEZE")
    if "inactives" in docs and utc(docs["inactives"].get("kickoff_utc")) != kickoff:
        bad.append("KICKOFF_CONFLICT: inactives")
    return bad


def credit_problems(manifest, docs):
    """Why an intact snapshot still earns no readiness credit. Everything here was knowable before kickoff."""
    bad = []
    if manifest["timing"]["window"] != "IN_WINDOW":
        bad.append("OUTSIDE_60_TO_90_MINUTE_WINDOW")
    if not re.fullmatch("[0-9a-f]{40}", str(manifest["provenance"].get("git_commit"))):
        bad.append("GIT_COMMIT_UNKNOWN")
    if manifest["provenance"].get("code_dirty") is not False:
        bad.append("CODE_DIRTY_OR_UNKNOWN")
    if "bundle_manifest" not in docs:
        bad.append("SIM_NOT_FROM_A_PREGAME_BUNDLE")     # a hand-picked file can be one of several what-if scenarios
    sim = docs["sim_v7"]
    # Counted per script, as the game bundle does. The weighted mixture can round to 99,999 in a complete run.
    trials = {(r.get("method"), r.get("scenario")): r.get("trial_count") for r in sim.get("records") or [] if r.get("execution_status") == "OK"}
    counts = [trials.get((m, s)) for m in ("mc", "gr") for s in SCRIPTS]
    if any(type(t) is not int or t < REQUIRED_TRIALS for t in counts):
        bad.append("FEWER_THAN_100000_TRIALS")
    teams = ((sim.get("meta") or {}).get("personnel_receipts") or {}).get("teams") or {}
    away, home = manifest["game_id"].split("_")[2:]
    actives = [((teams.get(t) or {}).get("actives") or {}) for t in (away, home)]
    if any(a.get("status") != "CONFIRMED" for a in actives):
        bad.append("SIM_RAN_WITHOUT_BOTH_OFFICIAL_INACTIVES")
    elif "inactives" not in docs or any(a.get("file_sha256") not in manifest["inactives_sha256_seen"] for a in actives):
        bad.append("SIM_INACTIVES_FILE_NOT_ON_RECORD")
    return bad


def _git(root, *args):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                       env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    return p.stdout if p.returncode == 0 else None


def provenance(root, docs):
    head, dirty = _git(root, "rev-parse", "HEAD"), _git(root, "status", "--porcelain", "--", *CODE_PATHS)
    if dirty is not None:      # new data files are expected on a game day; changed or new program code is not
        dirty = any(ln[3:].strip('"').startswith("engines/") or ln.rstrip('"').endswith((".py", ".sh")) for ln in dirty.splitlines())
    engine = hashlib.sha256()
    for p in sorted((Path(root) / "engines/sim_v7").glob("*.py")):
        engine.update(p.name.encode() + b"\0" + sha(p.read_bytes()).encode() + b"\n")
    meta = docs["sim_v7"].get("meta") or {}
    inputs = meta.get("input_manifest") or {}
    return {"git_commit": head.strip() if head else None, "code_dirty": dirty,
            "engine": meta.get("engine"), "engine_source_sha256_at_freeze": engine.hexdigest(),
            "sim_tested_commit": (docs.get("bundle_manifest") or {}).get("tested_commit"),
            "sim_run_id": (docs.get("bundle_manifest") or {}).get("run_id"),
            "sim_as_of_utc": inputs.get("as_of"), "sim_board_sha256": inputs.get("board_sha256"),
            "sim_input_sha256": {k: v.get("sha256") for k, v in sorted((inputs.get("inputs") or {}).items()) if isinstance(v, dict)},
            "packet_generated_utc": docs["packet"].get("generated_utc")}


# ------------------------------------------------------------------------------------------------ freeze
def _now():
    return datetime.now(timezone.utc)


def freeze(game_id, root=ROOT, *, sim=None, packet=None, allow_outside_window=False):
    """Write one immutable snapshot and return its directory."""
    root = Path(root)
    if not GAME.fullmatch(game_id or ""):
        raise FreezeRefused("game id must look like 2026_16_HOU_PHI")
    start = _now()
    known = official_kickoff(root, game_id, start)
    if known is None:
        raise FreezeRefused("KICKOFF_UNKNOWN: no official schedule file lists this game")
    kickoff, schedule_file, schedule_as_of = known
    window = window_class(start, kickoff)
    if window == "POST_KICKOFF":
        raise FreezeRefused("POST_KICKOFF: a forecast cannot be frozen at or after kickoff")
    if window != "IN_WINDOW" and not allow_outside_window:
        raise FreezeRefused(f"{window}: {timing(start, kickoff)['lead_minutes']} minutes to kickoff, outside 60 to 90")
    for old in snapshots(root, game_id):
        if not verify(old, root) and not credit_problems(*load(old)):
            raise FreezeRefused(f"ALREADY_FROZEN: {old.relative_to(root)}")

    paths = {}
    if sim is None:
        paths["sim_v7"], paths["bundle_manifest"] = newest_run(root, game_id, start)
    else:
        paths["sim_v7"] = Path(sim)
    paths["packet"] = Path(packet) if packet else root / "pregame/packets" / game_id / "packet.json"
    quotes = root / "pregame/direct_lines" / f"{game_id}.json"
    if quotes.is_file():
        paths["quotes"] = quotes
    inactives = newest_inactives(root, game_id, start)
    if inactives:
        paths["inactives"] = inactives
    try:
        raws = {k: p.read_bytes() for k, p in paths.items()}
        plain = {k: _plain(v) for k, v in raws.items()}
        docs = {k: _json(v) for k, v in plain.items()}
    except (OSError, ValueError, EOFError) as exc:
        raise FreezeRefused(f"INPUT_UNREADABLE: {type(exc).__name__}: {exc}") from exc
    seen = sorted(sha(p.read_bytes()) for p in (root / "phase15/inactives" / game_id).glob("inactives_*.json"))

    frozen = _now()                                            # stamped only after every byte is in memory
    bad = forecast_problems(game_id, kickoff, frozen, docs)
    if bad:
        raise FreezeRefused("; ".join(bad))
    t = timing(frozen, kickoff)
    if t["window"] == "POST_KICKOFF" or (t["window"] != "IN_WINDOW" and not allow_outside_window):
        raise FreezeRefused(f"{t['window']}: the window closed while the inputs were read")

    def source(p):
        p = p.resolve()
        return p.relative_to(root.resolve()).as_posix() if p.is_relative_to(root.resolve()) else p.name
    files, stored = {}, {}
    for role, raw in plain.items():
        stored[role] = gzip.compress(raw, 9, mtime=0)
        files[role] = {"file": f"{role}.json.gz", "sha256": sha(stored[role]), "content_sha256": sha(raw),
                       "source": source(paths[role]), "source_sha256": sha(raws[role]), "bytes": len(stored[role])}
    manifest = {"schema": SCHEMA, "game_id": game_id, "season": int(game_id[:4]), "week": int(game_id[5:7]),
                "timing": t,
                "kickoff_source": {"file": schedule_file, "as_of": schedule_as_of.isoformat()},
                "files": files, "missing_optional": sorted(k for k, need in ROLES.items() if not need and k not in files),
                "inactives_sha256_seen": seen, "provenance": provenance(root, docs),
                "research_only": True, "projection_ready": False}
    manifest["credit_problems_at_freeze"] = credit_problems(manifest, docs)
    manifest["manifest_sha256"] = manifest_digest(manifest)

    home = root / STORE / game_id
    home.mkdir(parents=True, exist_ok=True)
    final = home / frozen.strftime("%Y%m%dT%H%M%S%fZ")
    tmp = Path(tempfile.mkdtemp(prefix=".partial-", dir=home))
    try:
        for role, raw in stored.items():
            (tmp / files[role]["file"]).write_bytes(raw)
        (tmp / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True, allow_nan=False) + "\n")
        for p in tmp.iterdir():
            p.chmod(0o444)
        tmp.chmod(0o755)
        if _now() >= kickoff:
            raise FreezeRefused("POST_KICKOFF: kickoff passed while the snapshot was written")
        if final.exists():
            raise FreezeRefused(f"IMMUTABLE: {final.relative_to(root)} exists")
        os.rename(tmp, final)                                  # one step: readers see all of it or none of it
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = verify(final, root)
    if bad:
        raise RuntimeError(f"snapshot failed its own verification: {bad}")
    return final


# ------------------------------------------------------------------------------------------------ read and verify
def snapshots(root=ROOT, game_id="*"):
    base = Path(root) / STORE
    return sorted(p for p in base.glob(f"{game_id}/*") if not p.name.startswith(".partial-")) if base.is_dir() else []


def load(snapshot):
    """(manifest, {role: document}). Call verify first."""
    m = _json((Path(snapshot) / "MANIFEST.json").read_bytes())
    return m, {role: _json(_plain((Path(snapshot) / f["file"]).read_bytes())) for role, f in m["files"].items()}


def verify(snapshot, root=ROOT):
    """Problems with a stored snapshot. An empty list means intact, pre-kickoff and internally consistent."""
    d = Path(snapshot)
    try:
        if d.is_symlink() or not d.is_dir():
            return ["NOT_A_SNAPSHOT_DIRECTORY"]
        m = _json((d / "MANIFEST.json").read_bytes())
        bad = []
        if m.get("schema") != SCHEMA:
            return ["UNKNOWN_SCHEMA"]
        if m.get("manifest_sha256") != manifest_digest(m):
            bad.append("MANIFEST_HASH_MISMATCH")
        files = m["files"]
        if not {k for k, need in ROLES.items() if need} <= set(files) <= set(ROLES):
            return bad + ["REQUIRED_PAYLOAD_MISSING_OR_UNKNOWN_ROLE"]
        if any(f["file"] != f"{role}.json.gz" for role, f in files.items()):
            return bad + ["PAYLOAD_NAME_MISMATCH"]
        here = {p.name for p in d.iterdir()}
        want = {f["file"] for f in files.values()} | {"MANIFEST.json"}
        bad += [f"FILE_MISSING: {x}" for x in sorted(want - here)] + [f"FILE_NOT_IN_MANIFEST: {x}" for x in sorted(here - want)]
        docs = {}
        for role, f in sorted(files.items()):
            p = d / f["file"]
            if p.name not in here:
                continue
            if p.is_symlink():
                bad.append(f"SYMLINK: {role}")
                continue
            raw = p.read_bytes()
            if sha(raw) != f["sha256"]:
                bad.append(f"PAYLOAD_HASH_MISMATCH: {role}")
                continue
            plain = _plain(raw)
            if sha(plain) != f["content_sha256"]:
                bad.append(f"CONTENT_HASH_MISMATCH: {role}")
            docs[role] = _json(plain)
        t = m["timing"]
        frozen, kickoff = utc(t.get("frozen_at_utc")), utc(t.get("kickoff_utc"))
        if not frozen or not kickoff:
            return bad + ["TIMESTAMP_INVALID"]
        if t != timing(frozen, kickoff):
            bad.append("TIMING_FIELDS_DISAGREE")
        if frozen >= kickoff:
            bad.append("FROZEN_AT_OR_AFTER_KICKOFF")
        if d.name != frozen.strftime("%Y%m%dT%H%M%S%fZ") or d.parent.name != m["game_id"] or not GAME.fullmatch(m["game_id"]):
            bad.append("IDENTITY_DOES_NOT_MATCH_ITS_FOLDER")
        elif (m["season"], m["week"]) != (int(m["game_id"][:4]), int(m["game_id"][5:7])):
            bad.append("SEASON_OR_WEEK_MISMATCH")
        if m.get("projection_ready") is not False or m.get("research_only") is not True:
            bad.append("CLAIMS_READINESS")
        latest = official_kickoff(root, m["game_id"], datetime.max.replace(tzinfo=timezone.utc))
        if latest and latest[0] <= frozen:
            bad.append("FROZEN_AFTER_THE_LATEST_OFFICIAL_KICKOFF")
        if set(docs) == set(files):
            bad += forecast_problems(m["game_id"], kickoff, frozen, docs)
            b = docs.get("bundle_manifest")
            if b is not None:
                entry = (b.get("files") or {}).get(f"simulations/{m['game_id']}.sim_v7.json.gz") or {}
                if (b.get("game_id"), b.get("stage")) != (m["game_id"], "pregame") or entry.get("sha256") != files["sim_v7"]["source_sha256"]:
                    bad.append("SIM_DOES_NOT_MATCH_ITS_BUNDLE")
        return bad
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError) as exc:
        return [f"UNREADABLE: {type(exc).__name__}: {exc}"]


def _blob(path):
    raw = path.read_bytes() if path.is_file() else None
    return None if raw is None else hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def git_history(root=ROOT):
    """({path: (first commit time, blob id)}, paths once committed that are now gone or different).

    A commit time is only believed when it is not earlier than its parents' times: main gets commits all day, so a
    commit made after the game and dated before it lands on parents from after the game. A push held back until the
    result is known cannot be seen here; the gate lists every scheduled game that has no counted snapshot instead.
    A shallow clone has no usable commit times, so nothing in it counts.
    """
    root, out = Path(root), _git(root, "log", "--full-history", "--no-renames", "--diff-merges=separate", "--raw", "--no-abbrev",
                                 "--format=@%cI %P", "--", STORE)
    if not out or (_git(root, "rev-parse", "--is-shallow-repository") or "").strip() != "false":
        return {}, set()
    times = dict(line.split() for line in (_git(root, "log", "--format=%H %cI") or "").splitlines())
    added, when = {}, None
    for line in out.splitlines():
        if line.startswith("@"):
            stamp, *parents = line[1:].split()
            when = utc(stamp)
            if any(p not in times or utc(times[p]) > when + timedelta(minutes=5) for p in parents):
                when = None
        elif line.startswith(":"):
            head, path = line.split("\t", 1)
            *_, blob, status = head.split()
            if status == "A" and (path not in added or (when and (added[path][0] is None or when < added[path][0]))):
                added[path] = when, blob
    return added, {p for p, (_, blob) in added.items() if _blob(root / p) != blob}


def anchored(snapshot, root, added):
    """True when every file was committed before kickoff with exactly today's bytes."""
    d = Path(snapshot)
    kickoff = utc(_json((d / "MANIFEST.json").read_bytes())["timing"]["kickoff_utc"])
    first = [(added.get(p.relative_to(root).as_posix(), (None, None)), _blob(p)) for p in d.iterdir()]
    return all(when and when < kickoff and blob == now for (when, blob), now in first)


# ------------------------------------------------------------------------------------------------ schedule
def scheduled(root, at):
    ids = set()
    for p in (Path(root) / "data/schedule").glob("nfl_official_schedule*.json"):
        try:
            games = _json(p.read_bytes()).get("games")
        except (OSError, ValueError):
            continue
        ids |= {g for g in games if GAME.fullmatch(g)} if isinstance(games, dict) else set()
    return {g: k[0] for g in sorted(ids) if (k := official_kickoff(root, g, at))}


def freeze_due(root=ROOT):
    at = _now()
    out = []
    for gid, kick in scheduled(root, at).items():
        if window_class(at, kick) != "IN_WINDOW":
            continue
        try:
            d = freeze(gid, root)
            problems = load(d)[0]["credit_problems_at_freeze"]
            out.append({"game_id": gid, "status": "FROZEN" if not problems else "FROZEN_NO_CREDIT",
                        "snapshot": d.relative_to(root).as_posix(), "credit_problems": problems})
        except FreezeRefused as exc:
            out.append({"game_id": gid, "status": "ALREADY_FROZEN" if str(exc).startswith("ALREADY_FROZEN") else "REFUSED",
                        "reason": str(exc)})
        except Exception as exc:                               # one broken input must not cost the other games their window
            out.append({"game_id": gid, "status": "REFUSED", "reason": f"{type(exc).__name__}: {exc}"})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pre-kickoff SIM V7 freeze (research only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan"); a.add_argument("--season", type=int, required=True); a.add_argument("--week", type=int, required=True)
    sub.add_parser("freeze-due")
    a = sub.add_parser("freeze"); a.add_argument("--game", required=True)
    a.add_argument("--sim", type=Path, help="a specific SIM V7 file; stored, but earns no readiness credit")
    a.add_argument("--packet", type=Path); a.add_argument("--allow-outside-window", action="store_true")
    a = sub.add_parser("verify"); a.add_argument("snapshots", nargs="*", type=Path)
    x = ap.parse_args(argv)
    if x.cmd == "plan":
        for gid, k in scheduled(ROOT, _now()).items():
            if gid.startswith(f"{x.season}_{x.week:02d}_"):
                opens, closes = (k - timedelta(minutes=n) for n in (WINDOW_OPEN_MIN, WINDOW_CLOSE_MIN))
                print(json.dumps({"game_id": gid, "kickoff_utc": k.isoformat(), "kickoff_et": k.astimezone(ET).isoformat(),
                                  "opens_utc": opens.isoformat(), "opens_et": opens.astimezone(ET).isoformat(),
                                  "closes_utc": closes.isoformat(), "closes_et": closes.astimezone(ET).isoformat()}))
        return 0
    if x.cmd == "freeze-due":
        rows = freeze_due()
        print(json.dumps({"due": len(rows), "games": rows}, indent=1))
        return 4 if any(r["status"] in ("REFUSED", "FROZEN_NO_CREDIT") for r in rows) else 0
    if x.cmd == "freeze":
        try:
            d = freeze(x.game, sim=x.sim, packet=x.packet, allow_outside_window=x.allow_outside_window)
        except FreezeRefused as exc:
            print(f"REFUSED: {exc}", file=sys.stderr)
            return 2
        m = load(d)[0]
        print(json.dumps({"snapshot": d.relative_to(ROOT).as_posix(), **m["timing"], "manifest_sha256": m["manifest_sha256"],
                          "credit_problems": m["credit_problems_at_freeze"],
                          "next": f"commit and push {d.relative_to(ROOT).as_posix()} before kickoff; without that it earns no credit"}, indent=1))
        return 0
    failed, (added, altered) = 0, git_history(ROOT)
    every = [p.resolve() for p in x.snapshots] or snapshots()
    for d in every:
        bad = verify(d)
        failed += bool(bad)
        inside = not bad and d.is_relative_to(ROOT)
        print(json.dumps({"snapshot": str(d), "problems": bad, "committed_before_kickoff": anchored(d, ROOT, added) if inside else None}))
    if altered:
        failed += 1
        print(json.dumps({"changed_or_deleted_in_git": sorted(altered)}))
    print(json.dumps({"snapshots": len(every), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
