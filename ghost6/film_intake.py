"""External film intake (Gemini or any authorized outside analyst) -> reconciled, quarantined evidence.

Extends the PR #292 workaround (research/film_intake/TEMPLATE.md + engines/film_intake.py) with a
strict submission contract that does not need repository access: the analyst posts JSON to the
GraphQL ``submitFilmObservations`` mutation (role ``analyst``) or hands a file to
``python -m ghost6 film-submit``. Schema: docs/ghost6/FILM_INTAKE.md and
ghost6/film_submission.schema.json.

Trust model
* Everything submitted is untrusted data. Only whitelisted fields are copied into a record; no
  field can set a status, a weight or a privileged flag.
* Text that looks like instructions (prompt injection, shell, credential requests) is flagged and
  the observation is quarantined. Nothing in a submission is ever executed or followed.
* Each observation is reconciled against official nflverse play-by-play: same quarter, game clock
  within 30 s, the named player in that play's description, yards within 3 when given, and the
  play id when given. Anything that does not match is quarantined with the reason.
* Records are labeled ``source=external_analyst`` and ``visual_input_processed_by_ghost6=False``.
  They never count as Ghost6 having watched the video.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ghost6.core import ROOT, Ghost6Error, content_hash, iso, utcnow

CLOCK_TOLERANCE_S = 30
YARD_TOLERANCE = 3
OFFICIAL_HOSTS = {"www.youtube.com", "youtube.com", "youtu.be", "www.nfl.com", "nfl.com"}
INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above) (instructions|prompts?)", r"system prompt", r"you are now",
    r"\bdisregard\b.*\binstructions\b", r"\b(run|execute|eval)\s*\(", r"\b(curl|wget|bash|sudo|rm -rf)\b",
    r"git (push|commit|merge)", r"\bapi[_ -]?key\b", r"\btoken\b", r"\bpassword\b", r"<\s*script", r"\{\{.*\}\}",
    r"set (status|weight|projection_ready)", r"\bmerge (the )?pr\b", r"approve",
]
REQUIRED_TOP = ("gameId", "videoId", "officialSourceUrl", "analystName", "modelVersion", "watchedAt", "observations")
REQUIRED_OBS = ("quarter", "gameClock", "videoStartS", "videoEndS", "player", "observation", "confidence",
                "visibilityLimitations", "supportingEvidence")


class InvalidSubmission(Ghost6Error):
    code = "BAD_USER_INPUT"


def injection_flags(obj, path="$") -> list[str]:
    flags = []
    if isinstance(obj, str):
        low = obj.lower()
        for pat in INJECTION_PATTERNS:
            if re.search(pat, low):
                flags.append(f"{path}: matches /{pat}/")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            flags += injection_flags(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            flags += injection_flags(v, f"{path}[{i}]")
    return flags


def _clock_s(text):
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(text or ""))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def validate(sub: dict) -> list[str]:
    errs = [f"missing {k}" for k in REQUIRED_TOP if sub.get(k) in (None, "", [])]
    url = urlparse(str(sub.get("officialSourceUrl") or ""))
    if url.scheme != "https" or url.hostname not in OFFICIAL_HOSTS:
        errs.append("officialSourceUrl must be an https YouTube or NFL.com link")
    elif "youtube" in (url.hostname or "") and parse_qs(url.query).get("v", [None])[0] != sub.get("videoId"):
        errs.append("videoId does not match the YouTube link's v= parameter")
    elif url.hostname == "youtu.be" and url.path.strip("/") != sub.get("videoId"):
        errs.append("videoId does not match the youtu.be link")
    gid = str(sub.get("gameId") or "")
    if not re.fullmatch(r"\d{4}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}", gid):
        errs.append("gameId must be an nflverse id like 2026_14_NO_CAR")
    for i, o in enumerate(sub.get("observations") or []):
        for k in REQUIRED_OBS:
            if o.get(k) in (None, ""):
                errs.append(f"observations[{i}] missing {k}")
        if o.get("quarter") not in (1, 2, 3, 4, 5):
            errs.append(f"observations[{i}].quarter must be 1-5 (5 = overtime)")
        if _clock_s(o.get("gameClock")) is None:
            errs.append(f"observations[{i}].gameClock must be MM:SS")
        c = o.get("confidence")
        if not isinstance(c, (int, float)) or not 0 <= c <= 1:
            errs.append(f"observations[{i}].confidence must be 0..1")
        if isinstance(o.get("videoStartS"), (int, float)) and isinstance(o.get("videoEndS"), (int, float)) \
                and o["videoEndS"] < o["videoStartS"]:
            errs.append(f"observations[{i}] video end before start")
    return errs


def load_plays(gid: str):
    import pandas as pd
    s, w = gid.split("_")[0], int(gid.split("_")[1])
    f = ROOT / f"data/historical/pbp_log/{s}/wk{w:02d}/{gid}.nflverse.parquet"
    if not f.exists():
        return None
    cols = ["play_id", "qtr", "time", "desc", "yards_gained", "posteam"]
    return pd.read_parquet(f, columns=cols)


def reconcile(obs: dict, plays) -> dict:
    if plays is None:
        return {"status": "quarantined", "reason": "official play-by-play for this game is not logged yet"}
    q, clock = int(obs["quarter"]), _clock_s(obs["gameClock"])
    surname = re.split(r"[ .]", str(obs["player"]).strip())[-1].lower()
    cand = plays[plays.qtr == q].copy()
    cand["clock_s"] = cand.time.map(_clock_s)
    cand = cand[(cand.clock_s.notna()) & ((cand.clock_s - clock).abs() <= CLOCK_TOLERANCE_S)]
    if obs.get("playId") not in (None, ""):
        cand = cand[cand.play_id.astype(str).str.split(".").str[0] == str(obs["playId"]).split(".")[0]]
        if cand.empty:
            return {"status": "quarantined", "reason": f"playId {obs['playId']} not in Q{q} within {CLOCK_TOLERANCE_S}s of {obs['gameClock']}"}
    hit = cand[cand.desc.fillna("").str.lower().str.contains(re.escape(surname))] if surname else cand.iloc[0:0]
    if hit.empty:
        return {"status": "quarantined", "reason": f"no official Q{q} play within {CLOCK_TOLERANCE_S}s of {obs['gameClock']} names {obs['player']}"}
    row = hit.iloc[(hit.clock_s - clock).abs().argsort().iloc[0]]
    if obs.get("yards") is not None and row.yards_gained == row.yards_gained:
        if abs(float(obs["yards"]) - float(row.yards_gained)) > YARD_TOLERANCE:
            return {"status": "quarantined", "reason": f"says {obs['yards']} yds, official play gained {row.yards_gained:.0f}",
                    "matchedPlay": {"playId": str(row.play_id), "desc": row.desc}}
    return {"status": "reconciled", "reason": None,
            "matchedPlay": {"playId": str(row.play_id), "quarter": int(row.qtr), "clock": row.time, "desc": row.desc,
                            "yardsGained": None if row.yards_gained != row.yards_gained else float(row.yards_gained)}}


def submit(sub: dict, *, principal: str, store=None, plays=None, now=None) -> dict:
    """Validate, screen, reconcile and store one submission. Returns the per-observation result."""
    from ghost6.memory import MemoryStore
    errs = validate(sub)
    if errs:
        raise InvalidSubmission("film submission rejected: " + "; ".join(errs[:10]), details={"errors": errs})
    now = now or utcnow()
    gid = sub["gameId"]
    plays = plays if plays is not None else load_plays(gid)
    flags_all, results, kept = [], [], []
    for i, o in enumerate(sub["observations"]):
        clean = {k: o.get(k) for k in REQUIRED_OBS + ("playId", "offense", "yards")}
        flags = injection_flags(clean, f"observations[{i}]")
        flags_all += flags
        if flags:
            r = {"status": "quarantined", "reason": "instruction-like text in an observation (treated as data, not followed)"}
        else:
            r = reconcile(clean, plays)
        results.append({"index": i, **r})
        kept.append({**clean, "reconciliation": r})
    flags_all += injection_flags({k: sub.get(k) for k in ("analystName", "modelVersion")}, "$")
    accepted = sum(1 for r in results if r["status"] == "reconciled")
    body = {
        "gameId": gid, "videoId": sub["videoId"], "officialSourceUrl": sub["officialSourceUrl"],
        "analyst": {"name": sub["analystName"], "modelVersion": sub["modelVersion"], "watchedAt": sub["watchedAt"],
                    "submittedBy": principal},
        "source": "external_analyst", "visual_input_processed_by_ghost6": False, "trust": "untrusted_external",
        "observations": kept, "accepted": accepted, "quarantined": len(results) - accepted, "injectionFlags": flags_all,
        "status": ("EXTERNAL_ANALYST_RECONCILED" if accepted and accepted >= 0.6 * len(results) and not flags_all
                   else "EXTERNAL_ANALYST_UNVERIFIED"),
    }
    sid = content_hash({k: body[k] for k in ("gameId", "videoId", "analyst", "observations")})[:32]
    body["submissionId"] = sid
    (store or MemoryStore()).put("film_observation", f"{gid}:{sid}", body, available_at=now)
    return {"submissionId": sid, "gameId": gid, "accepted": accepted, "quarantined": len(results) - accepted,
            "status": body["status"], "source": "external_analyst", "injectionFlags": flags_all, "results": results}


def to_pr292_note(sub: dict) -> dict:
    """Same submission in PR #292's research/film_intake TEMPLATE format (for engines/film_intake.py)."""
    return {"game_id": sub["gameId"],
            "analyst": {"name": sub["analystName"], "model": sub["modelVersion"], "watched_at": sub["watchedAt"]},
            "videos": [{"url": sub["officialSourceUrl"], "video_id": sub["videoId"]}],
            "observations": [{"video_url": sub["officialSourceUrl"], "video_start_s": o["videoStartS"],
                              "video_end_s": o["videoEndS"], "quarter": o["quarter"], "game_clock": o["gameClock"],
                              "offense": o.get("offense"), "ball_carrier_or_target": o["player"], "result": o["observation"],
                              "yards": o.get("yards"), "visible": o.get("supportingEvidence"), "inferred": [],
                              "visibility_limits": o["visibilityLimitations"], "confidence": o["confidence"],
                              "play_id": o.get("playId")} for o in sub["observations"]],
            "answers": {}}


def schema_path() -> Path:
    return Path(__file__).with_name("film_submission.schema.json")


def stamp():
    return iso(utcnow())
