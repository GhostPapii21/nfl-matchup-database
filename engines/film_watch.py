"""Watch archived highlights by sending sampled frames to a vision model.

This is postgame and shadow-only. The model sees frames, not a forecast.
Audio is not heard. A failed call is not stored as a watch. Nothing here
changes a weight, a lesson, or projection_ready.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from engines.film_archive import MANIFEST, learning_access, load_assets

ROOT = Path(__file__).resolve().parents[1]
WATCHED = ROOT / "research" / "film_archive" / "watched"
API_URL = "https://api.x.ai/v1/chat/completions"
MODEL = os.environ.get("FILM_WATCH_MODEL", "grok-4.6")
REPO = "GhostPapii21/nfl-film-archive"

PROMPT = (
    "These frames are from one NFL highlight, in time order. "
    "Each frame is labeled with its timestamp in seconds. "
    "Say only what is visible: the teams and score when the scorebug is readable, "
    "and the play when the action is clear. If a name, number, or score is not readable, "
    "say not readable. Do not invent yards, players, or a final score that is not on a frame. "
    "Do not predict the next game."
)


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(8 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _week(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def highlight_queue(manifest_path=None, start=1, end=12):
    """One highlight per game, the shortest file when a game has several."""
    chosen = {}
    for asset in load_assets(manifest_path):
        if asset.get("sport") != "nfl" or str(asset.get("season")) != "2026" or asset.get("type") != "highlight":
            continue
        week = _week(asset.get("week"))
        game_id = asset.get("game_id")
        if week is None or week < start or week > end or game_id in (None, "", "unknown"):
            continue
        current = chosen.get(game_id)
        if current is None or float(asset.get("duration_sec") or 1e12) < float(current.get("duration_sec") or 1e12):
            chosen[game_id] = asset
    return [chosen[key] for key in sorted(chosen)]


def observation_path(game_id, directory=None):
    return Path(directory or WATCHED) / f"{game_id}.json"


def already_watched(asset, directory=None):
    path = observation_path(asset["game_id"], directory)
    if not path.exists():
        return False
    row = json.loads(path.read_text())
    return row.get("watched") is True and row.get("sha256") == asset.get("sha256") and row.get("lesson_written") is False


def extract_frames(video, duration, dest, n=8):
    dest.mkdir(parents=True, exist_ok=True)
    frames = []
    span = float(duration)
    for index in range(n):
        timestamp = round(span * (index + 1) / (n + 1), 2)
        path = dest / f"frame_{index:02d}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", str(timestamp), "-i", str(video), "-frames:v", "1",
             "-vf", "scale=640:-2", "-q:v", "6", "-update", "1", str(path)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if not path.exists() or path.stat().st_size < 1000:
            raise RuntimeError(f"frame missing at {timestamp}")
        frames.append({"t": timestamp, "path": path, "sha256": _sha256(path)})
    return frames


def ask_model(frames, asset, poster=None):
    content = [{"type": "text", "text": PROMPT + f" Game file: {asset['game_id']} {asset.get('teams')} week {asset.get('week')}."}]
    for frame in frames:
        content.append({"type": "text", "text": f"Frame at {frame['t']} seconds."})
        encoded = base64.b64encode(Path(frame["path"]).read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + encoded}})
    if poster is not None:
        return poster(content)
    key = os.environ.get("XAI_API_KEY")
    if not key:
        raise RuntimeError("XAI_API_KEY is not set")
    body = json.dumps({"model": MODEL, "temperature": 0, "messages": [{"role": "user", "content": content}]}).encode()
    request = urllib.request.Request(API_URL, data=body, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:400].decode("utf-8", "replace")
        raise RuntimeError(f"vision HTTP {exc.code}: {detail}") from exc
    text = payload["choices"][0]["message"]["content"].strip()
    if not text:
        raise RuntimeError("vision returned an empty watch")
    return text


def download(asset, cache_dir):
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / asset["asset_name"]
    if not (dest.exists() and _sha256(dest) == asset["sha256"]):
        subprocess.run(
            ["gh", "release", "download", "-R", REPO, asset["release_tag"], "-p", asset["asset_name"], "-D", str(cache), "--clobber"],
            check=True,
        )
    if _sha256(dest) != asset["sha256"]:
        raise RuntimeError("downloaded film does not match the archive checksum")
    return dest


def watch_asset(asset, cache_dir, out_dir, frames=8, poster=None, keep_video=False):
    video = download(asset, cache_dir)
    frame_dir = Path(cache_dir) / (asset["game_id"] + "_frames")
    extracted = extract_frames(video, asset["duration_sec"], frame_dir, frames)
    text = ask_model(extracted, asset, poster=poster)
    if not keep_video and video.exists():
        video.unlink()
    row = {
        "game_id": asset["game_id"],
        "week": _week(asset.get("week")),
        "teams": asset.get("teams"),
        "asset_name": asset["asset_name"],
        "sha256": asset["sha256"],
        "duration_sec": asset.get("duration_sec"),
        "frames": [{"t": frame["t"], "sha256": frame["sha256"]} for frame in extracted],
        "model": MODEL,
        "watched_at": _now(),
        "watched": True,
        "audio_heard": False,
        "observation": text,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "lesson_written": False,
        "weights_changed": False,
    }
    out = observation_path(asset["game_id"], out_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
    temporary.replace(out)
    return row


def watch_pending(limit=None, manifest_path=None, cache_dir=None, out_dir=None, poster=None):
    cache_dir = cache_dir or os.environ.get("FILM_CACHE_DIR", "/tmp/nfl-film-cache")
    out_dir = Path(out_dir or WATCHED)
    queue = [asset for asset in highlight_queue(manifest_path) if not already_watched(asset, out_dir)]
    if limit is not None:
        queue = queue[:limit]
    done = []
    errors = []
    for asset in queue:
        print(f"watching {asset['game_id']} {asset.get('teams')}", flush=True)
        try:
            done.append(watch_asset(asset, cache_dir, out_dir, poster=poster))
        except Exception as exc:
            errors.append({"game_id": asset["game_id"], "error": str(exc), "watched": False})
    status = watch_status(manifest_path, out_dir)
    status["ran"] = len(done)
    status["errors"] = errors
    return status


def watch_status(manifest_path=None, out_dir=None):
    out_dir = Path(out_dir or WATCHED)
    access = learning_access(manifest_path)
    watched = []
    if out_dir.exists():
        for path in sorted(out_dir.glob("*.json")):
            row = json.loads(path.read_text())
            if row.get("watched") is True and row.get("lesson_written") is False and row.get("projection_ready") is False:
                watched.append(row["game_id"])
    have = set(access["highlight_game_ids"])
    watched_ids = sorted(set(watched) & have)
    return {
        "status": "SHADOW_ONLY",
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "audio_heard": False,
        "lesson_written": False,
        "weights_changed": False,
        "highlight_games": access["highlight_games"],
        "watched_games": len(watched_ids),
        "watched_game_ids": watched_ids,
        "unwatched_game_ids": sorted(have - set(watched_ids)),
        "weeks_with_no_highlight": access["weeks_with_no_highlight"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args(argv)
    if args.status:
        print(json.dumps(watch_status(), sort_keys=True))
        return 0
    print(json.dumps(watch_pending(args.limit), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
