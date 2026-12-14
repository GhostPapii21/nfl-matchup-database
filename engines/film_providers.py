"""Film for the learning loop: find the official highlight, have a real video model watch it, check it.

Extends the existing frame watcher (engines/film_watch.py, xAI on archived files) with:
1. Discovery: the official NFL YouTube channel (and team channels) via the YouTube Data API v3.
   Needs YOUTUBE_API_KEY. A match must name both teams and be published after kickoff.
2. Primary watcher: Gemini video understanding on the public YouTube URL (audio + frames).
   Needs GEMINI_API_KEY. Model from GEMINI_VIDEO_MODEL. A run counts as WATCHED only when the
   API's own usage report shows VIDEO tokens were processed. Text, title, description or a
   transcript is never counted as film.
3. Fallback watcher: the existing xAI frame watcher (XAI_API_KEY + archived file), then
   "pending" with the exact reason. Statistical grading never waits on film.
4. Verification: every observation must match a real play (quarter, clock within 30 s, a player
   who touched the ball) or it is quarantined. A comprehension exam built from the play-by-play
   (who led in targets, longest play, who scored) is graded against the official log.

Statuses: PENDING_NO_CREDENTIAL, PENDING_NO_VIDEO, FAILED_RETRYING, WATCHED_UNVERIFIED,
WATCHED_VERIFIED. Results are cached by (video id, model, prompt version).

    python -m engines.film_providers status                 # what is configured, nothing is called
    python -m engines.film_providers smoke --game 2026_14_NO_CAR
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILM_DIR = ROOT / "research" / "film_learning"
NFL_CHANNEL = "UCDVYQ4Zhbm3S2dlz7P1GBDg"  # official NFL YouTube channel
YT_SEARCH = "https://www.googleapis.com/youtube/v3/search"
YT_VIDEOS = "https://www.googleapis.com/youtube/v3/videos"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PROMPT_VERSION = "film-v1-2026-12-14"
NICK = {"ARI": "Cardinals", "ATL": "Falcons", "BAL": "Ravens", "BUF": "Bills", "CAR": "Panthers", "CHI": "Bears",
        "CIN": "Bengals", "CLE": "Browns", "DAL": "Cowboys", "DEN": "Broncos", "DET": "Lions", "GB": "Packers",
        "HOU": "Texans", "IND": "Colts", "JAX": "Jaguars", "KC": "Chiefs", "LA": "Rams", "LAC": "Chargers",
        "LV": "Raiders", "MIA": "Dolphins", "MIN": "Vikings", "NE": "Patriots", "NO": "Saints", "NYG": "Giants",
        "NYJ": "Jets", "PHI": "Eagles", "PIT": "Steelers", "SEA": "Seahawks", "SF": "49ers", "TB": "Buccaneers",
        "TEN": "Titans", "WAS": "Commanders"}
REQUIRED = {"discovery": ["YOUTUBE_API_KEY"], "gemini": ["GEMINI_API_KEY"], "xai_frames": ["XAI_API_KEY", "GH_TOKEN"]}
FILM_PROMPT = """You are watching official NFL highlights of {away} at {home}, week {week}.
Only describe what is VISIBLE or AUDIBLE in this video. For each play you can see, return one JSON object:
{{"video_start_s": number, "video_end_s": number, "quarter": 1-5 or null, "game_clock": "MM:SS" or null,
"down_distance": string or null, "offense": team code, "formation": string or null, "motion": true/false/null,
"ball_carrier_or_target": name or null, "qb_decision": string or null, "coverage_shell": string or null,
"pressure_source": string or null, "result": string, "yards": number or null,
"visible": [what you actually saw], "inferred": [what you are guessing], "visibility_limits": string,
"confidence": 0-1}}
If the scorebug, a name or a number is not readable, use null. Never invent a play, a player, a clock or a score.
Return {{"observations": [...], "answers": {{...}}}} where answers responds to these questions with play
timestamps as evidence: {questions}"""


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def configured():
    """Which film paths can run right now. Never prints a value."""
    return {name: {"ready": all(os.environ.get(k) for k in keys), "missing": [k for k in keys if not os.environ.get(k)]}
            for name, keys in REQUIRED.items()}


def _get_json(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "nfl-learning-film/1"}), timeout=timeout) as r:
        return json.loads(r.read())


def _post_json(url, body, headers, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def with_retries(fn, attempts=4, base=2.0, retry_on=(urllib.error.URLError, TimeoutError, ConnectionError)):
    """Exponential backoff for provider calls. 4xx other than 429 is not retried."""
    last = None
    for i in range(attempts):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except retry_on as e:  # noqa: PERF203
            last = e
        time.sleep(base ** i)
    raise last


def match_title(title, away, home, week=None):
    t = title.lower()
    ok = NICK[away].lower() in t and NICK[home].lower() in t
    if week is not None and re.search(r"week\s*\d+", t):
        ok = ok and re.search(rf"week\s*{int(week)}\b", t) is not None
    return ok


def discover_youtube(game, key=None, channels=(NFL_CHANNEL,)):
    """Official highlight for one game from the YouTube Data API. Returns a manifest row (no film claimed)."""
    for mf in sorted(FILM_DIR.glob("video_manifest_*.json")):
        row = json.loads(mf.read_text()).get("videos", {}).get(game["game_id"])
        if row and match_title(row.get("title", ""), game["away"], game["home"], game.get("week")):
            return {"game_id": game["game_id"], "provider": f"manifest:{mf.name}", "retrieved_at": _now(), "status": "DISCOVERED",
                    "video_id": row["video_id"], "url": row["url"], "title": row["title"], "channel_title": row.get("channel"),
                    "verified_by": row.get("verification")}
    key = key or os.environ.get("YOUTUBE_API_KEY")
    base = {"game_id": game["game_id"], "provider": "youtube_data_api_v3", "retrieved_at": _now()}
    if not key:
        return {**base, "status": "PENDING_NO_CREDENTIAL", "missing": ["YOUTUBE_API_KEY"]}
    q = f"{NICK[game['away']]} vs. {NICK[game['home']]} highlights Week {game['week']}"
    for ch in channels:
        params = {"part": "snippet", "channelId": ch, "q": q, "type": "video", "maxResults": 10, "key": key,
                  "publishedAfter": game["kickoff"], "order": "relevance"}
        res = with_retries(lambda: _get_json(YT_SEARCH + "?" + urllib.parse.urlencode(params)))
        for it in res.get("items", []):
            sn = it["snippet"]
            if match_title(sn["title"], game["away"], game["home"], game["week"]):
                vid = it["id"]["videoId"]
                det = with_retries(lambda: _get_json(YT_VIDEOS + "?" + urllib.parse.urlencode({"part": "contentDetails", "id": vid, "key": key})))
                dur = (det.get("items") or [{}])[0].get("contentDetails", {}).get("duration")
                return {**base, "status": "DISCOVERED", "video_id": vid, "url": f"https://www.youtube.com/watch?v={vid}",
                        "channel_id": ch, "channel_title": sn.get("channelTitle"), "title": sn["title"],
                        "published_at": sn["publishedAt"], "duration_iso": dur, "verified_by": "title names both teams (+week if stated), published after kickoff"}
    return {**base, "status": "PENDING_NO_VIDEO", "query": q}


def _cache_key(video_id, model):
    return hashlib.sha256(f"{video_id}|{model}|{PROMPT_VERSION}".encode()).hexdigest()[:20]


def video_tokens(usage):
    """VIDEO tokens the API says it processed. This is the proof a model saw frames."""
    for d in (usage or {}).get("promptTokensDetails", []) or []:
        if str(d.get("modality", "")).upper() == "VIDEO":
            return int(d.get("tokenCount", 0))
    return 0


def watch_gemini(game, video, questions, key=None, model=None, fps=None, start_s=None, end_s=None, cache_dir=FILM_DIR / "cache"):
    key = key or os.environ.get("GEMINI_API_KEY")
    model = model or os.environ.get("GEMINI_VIDEO_MODEL", "gemini-2.5-flash")
    base = {"game_id": game["game_id"], "provider": "gemini", "model": model, "prompt_version": PROMPT_VERSION,
            "video_id": video.get("video_id"), "started_at": _now()}
    if not key:
        return {**base, "status": "PENDING_NO_CREDENTIAL", "missing": ["GEMINI_API_KEY"]}
    if not video.get("url"):
        return {**base, "status": "PENDING_NO_VIDEO"}
    cache = Path(cache_dir) / f"{_cache_key(video['video_id'], model)}.json"
    if cache.exists() and start_s is None:
        return json.loads(cache.read_text())
    part = {"file_data": {"file_uri": video["url"], "mime_type": "video/*"}}
    meta = {}
    if fps:
        meta["fps"] = fps
    if start_s is not None:
        meta["start_offset"] = f"{int(start_s)}s"
    if end_s is not None:
        meta["end_offset"] = f"{int(end_s)}s"
    if meta:
        part["video_metadata"] = meta
    body = {"contents": [{"parts": [part, {"text": FILM_PROMPT.format(away=game["away"], home=game["home"], week=game["week"],
                                                                     questions=json.dumps(questions))}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    try:
        res = with_retries(lambda: _post_json(GEMINI_URL.format(model=model), body, {"x-goog-api-key": key}))
    except urllib.error.HTTPError as e:
        return {**base, "status": "FAILED_RETRYING", "error": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {**base, "status": "FAILED_RETRYING", "error": type(e).__name__}
    usage = res.get("usageMetadata", {})
    vt = video_tokens(usage)
    text = "".join(p.get("text", "") for c in res.get("candidates", []) for p in c.get("content", {}).get("parts", []))
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = {"observations": [], "answers": {}, "unparsed": text[:2000]}
    out = {**base, "finished_at": _now(), "video_tokens": vt, "usage": usage,
           "visual_input_processed": vt > 0, "status": "WATCHED_UNVERIFIED" if vt > 0 else "FAILED_NO_VISUAL_TOKENS",
           "observations": parsed.get("observations", []), "answers": parsed.get("answers", {})}
    if vt > 0 and start_s is None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(out, indent=1))
    return out


def _clock_s(clock):
    try:
        m, s = str(clock).split(":")
        return int(m) * 60 + int(s)
    except (ValueError, AttributeError):
        return None


def _last(name):
    parts = [w for w in str(name or "").replace(".", " ").split() if w.lower() not in ("jr", "sr", "ii", "iii", "iv")]
    return parts[-1].lower() if parts else ""


def verify_observations(obs, plays, duration_s=None):
    """Match each observation to a real play; quarantine what cannot be matched.
    A match needs the quarter, the clock within 30 s, and the named player on THAT play."""
    cols = [c for c in ("receiver_player_name", "rusher_player_name", "passer_player_name") if c in plays]
    names = {_last(n) for c in cols for n in plays[c].dropna()}
    matched, quarantined = [], []
    for o in obs:
        reason = None
        if duration_s and (o.get("video_end_s") or 0) > duration_s + 1:
            reason = "timestamp past the end of the video"
        who = _last(o.get("ball_carrier_or_target"))
        if not reason and who and who not in names:
            reason = f"player '{o.get('ball_carrier_or_target')}' did not touch the ball in the play-by-play"
        play_id = None
        if not reason and o.get("quarter") and o.get("game_clock"):
            cs = _clock_s(o["game_clock"])
            q = plays[plays.qtr == int(o["quarter"])]
            if cs is not None and "time" in q:
                q = q.assign(_d=(q.time.map(_clock_s) - cs).abs())
                q = q[q._d <= 30]
                if who:
                    q = q[q[cols].apply(lambda r: who in {_last(v) for v in r if isinstance(v, str)}, axis=1)] if len(q) else q
                if len(q):
                    play_id = int(q.sort_values("_d").play_id.iloc[0])
        if reason is None and play_id is None:
            reason = "no play with that player matched on quarter + clock within 30 s"
        (quarantined if reason else matched).append({**o, "play_id": play_id, **({"quarantine_reason": reason} if reason else {})})
    return {"matched": matched, "quarantined": quarantined,
            "match_rate": round(len(matched) / len(obs), 2) if obs else None}


def comprehension_exam(plays):
    """Questions with answers taken from the official play-by-play (the model never sees the key)."""
    p = plays[plays.play_type.isin(["pass", "run"])]
    tgt = p.groupby(["posteam", "receiver_player_name"]).size().reset_index(name="n")
    key = {}
    for team, x in tgt.groupby("posteam"):
        key[f"Who was {team}'s most targeted receiver?"] = x.sort_values("n").iloc[-1].receiver_player_name
    yds = p.yards_gained.fillna(0)
    if len(p):
        lp = p.loc[yds.idxmax()]
        key["Which player made the longest play from scrimmage?"] = lp.receiver_player_name if lp.play_type == "pass" else lp.rusher_player_name
    td = p[p.touchdown == 1].td_player_name.dropna().unique().tolist()
    key["Which players scored touchdowns?"] = sorted(td)
    return key


def grade_exam(answers, key):
    """Last-name match against the official key. A list answer must name every scorer and no one else."""
    def norm(x):
        return {_last(v) for v in (x if isinstance(x, list) else [x]) if v}
    rows = []
    loose = {str(k).strip().rstrip("?").lower(): v for k, v in (answers or {}).items()}
    for q, truth in key.items():
        got = answers.get(q, loose.get(q.strip().rstrip("?").lower()))
        ok = got is not None and norm(got) == norm(truth)
        rows.append({"question": q, "expected": truth, "answer": got, "correct": bool(ok)})
    n_ok = sum(r["correct"] for r in rows)
    return {"rows": rows, "correct": n_ok, "of": len(rows), "passed": bool(rows) and n_ok / len(rows) >= 0.8}


def film_cycle(game, plays, store=FILM_DIR):
    """One game: discover -> watch (Gemini, else pending) -> verify -> exam. Honest status every time."""
    store = Path(store)
    store.mkdir(parents=True, exist_ok=True)
    rec = {"game_id": game["game_id"], "checked_at": _now(), "configured": configured()}
    vid = discover_youtube(game)
    rec["video"] = vid
    key = comprehension_exam(plays)
    if vid["status"] != "DISCOVERED":
        rec["status"] = vid["status"]
        rec["film_complete"] = False
    else:
        w = watch_gemini(game, vid, list(key))
        rec["watch"] = {k: v for k, v in w.items() if k not in ("observations", "answers")}
        if w.get("visual_input_processed"):
            v = verify_observations(w["observations"], plays)
            ex = grade_exam(w.get("answers", {}), key)
            rec["verification"] = {"match_rate": v["match_rate"], "matched": len(v["matched"]), "quarantined": len(v["quarantined"])}
            rec["exam"] = ex
            rec["status"] = "WATCHED_VERIFIED" if ex["passed"] and (v["match_rate"] or 0) >= 0.6 else "WATCHED_UNVERIFIED"
            (store / f"{game['game_id']}.observations.json").write_text(json.dumps(v, indent=1, default=str))
        else:
            rec["status"] = w["status"]
        rec["film_complete"] = rec["status"] == "WATCHED_VERIFIED"
    (store / f"{game['game_id']}.film.json").write_text(json.dumps(rec, indent=1, default=str))
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    s = sub.add_parser("smoke")
    s.add_argument("--game", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "status":
        print(json.dumps(configured(), indent=1))
        return 0
    from postgame_review.pbp_log import load_season, games as sched
    season, week, away, home = a.game.split("_")[0], int(a.game.split("_")[1]), a.game.split("_")[2], a.game.split("_")[3]
    g = sched(season=int(season))
    row = g[g.game_id == a.game].iloc[0]
    kickoff = f"{row.gameday}T00:00:00Z"
    plays = load_season(int(season))
    rec = film_cycle({"game_id": a.game, "away": away, "home": home, "week": week, "kickoff": kickoff}, plays[plays.game_id == a.game])
    print(json.dumps({k: rec[k] for k in ("game_id", "status", "film_complete")} | {"missing": {k: v["missing"] for k, v in rec["configured"].items() if v["missing"]}}, indent=1))
    return 0 if rec["film_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
