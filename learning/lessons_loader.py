"""Walk-forward read path for the shadow lesson store (refs NFL-98, NFL-105).

API (stable; the Sunday-breakdown worker depends on it):
    load_lessons(as_of_date, lane, *, statuses=None, store_path=None) -> list[dict]
    shadow_overlay(baseline, as_of_date, *, features=None, store_path=None) -> dict
    slip_pair(leg_a, leg_b, as_of_date, *, store_path=None) -> dict | None

Store resolution: store_path arg > $NFL_LESSONS_STORE > /workspace/nfl-learning/lessons_store/lessons_shadow.json
(box, durable) > learning/lessons_store/lessons_shadow.json (repo copy).

Guarantees: the baseline is never modified; only shadow_eligible/approved projection lessons
can move the shadow number; weather lessons are flags only; slip_construction lessons are
never used by shadow_overlay; projection_ready is always False.
"""
from __future__ import annotations

import copy
import json
import os
from datetime import date, datetime
from pathlib import Path

BOX_STORE = Path("/workspace/nfl-learning/lessons_store/lessons_shadow.json")
REPO_STORE = Path(__file__).resolve().parent / "lessons_store" / "lessons_shadow.json"
LANES = ("projection", "slip_construction")
USABLE = ("shadow_eligible", "approved")
MAX_SHIFT = 0.03
_CACHE: dict = {}


def store_path(path=None) -> Path:
    for p in (path, os.environ.get("NFL_LESSONS_STORE"), BOX_STORE, REPO_STORE):
        if p and Path(p).exists():
            return Path(p)
    raise FileNotFoundError("lesson store not found (run python3 -m learning.build_lessons_store)")


def _store(path=None) -> dict:
    p = store_path(path)
    key = (str(p), p.stat().st_mtime_ns)
    if key not in _CACHE:
        _CACHE.clear()
        _CACHE[key] = json.loads(p.read_text())
    return _CACHE[key]


def _day(d) -> date:
    if isinstance(d, datetime):
        return d.date()
    if isinstance(d, date):
        return d
    return date.fromisoformat(str(d)[:10])


def load_lessons(as_of_date, lane, *, statuses=None, store_path=None) -> list[dict]:
    """Lessons of one lane whose evidence date is strictly before as_of_date (the game date).
    Lessons with no evidence date are excluded (unknown is not 'before')."""
    if lane not in LANES:
        raise ValueError(f"lane must be one of {LANES}")
    cut = _day(as_of_date)
    out = []
    for x in _store(store_path)["lessons"]:
        if x["lane"] != lane:
            continue
        if statuses is not None and x["status"] not in statuses:
            continue
        ev = (x.get("evidence") or {}).get("as_of_date")
        if not ev or _day(ev) >= cut:
            continue
        out.append(copy.deepcopy(x))
    return out


def _matches(lesson, base) -> bool:
    s = lesson.get("scope") or {}
    if s.get("market") and base.get("market") and s["market"] != base["market"]:
        return False
    if s.get("engine") and base.get("engine") and s["engine"] != base["engine"]:
        return False
    role = s.get("subject_role")
    if role not in (None, "any", "team") and base.get("subject_role") and role != base["subject_role"]:
        return False
    sid = s.get("subject_id")
    if role == "team":
        return sid in (base.get("team"), base.get("opponent"))
    return sid in (None, "LEAGUE", base.get("subject_id"), base.get("team"), base.get("opponent"))


def _ledger_shift(lesson, feat) -> float:
    from engines.learning_memory import authorized_shift  # existing, unchanged formula
    row = {"signal_id": lesson["condition"]["signal_id"], "engine": lesson["scope"]["engine"],
           "shrink_k": lesson.get("shrink_k", 8.0)}
    return float(authorized_shift(row, feat))


def shadow_overlay(baseline: dict, as_of_date, *, features=None, store_path=None) -> dict:
    """baseline: {market, engine?, subject_role, subject_id, team, opponent, p?, value?}.
    features: {signal_id: {signal_id, prior_n, prior_rate, league_rate}} for ledger lessons.
    Returns the untouched baseline, the shadow projection, fired lessons with why, and flags."""
    base = copy.deepcopy(baseline)
    fired, flags, shift = [], [], 0.0
    for x in load_lessons(as_of_date, "projection", store_path=store_path):
        if not _matches(x, base):
            continue
        why = {"id": x["id"], "status": x["status"], "topic": x["topic"], "source": x["source"],
               "evidence_as_of": x["evidence"]["as_of_date"]}
        unit = str(x["effect"].get("unit", ""))
        if x["status"] not in USABLE:
            flags.append(dict(why, kind="watch_only", reason="quarantined: not past the pre-registered gate"))
            continue
        if x["topic"] == "weather" or unit.startswith("flag_only"):
            flags.append(dict(why, kind="flag", reason="weather/film lessons are flags only; numbers unchanged"))
            continue
        if x.get("source_kind") == "ledger":
            sig = x["condition"]["signal_id"]
            feat = (features or {}).get(sig)
            if base.get("p") is None or not feat:
                flags.append(dict(why, kind="not_applicable", reason="needs baseline p and features[" + sig + "]"))
                continue
            if float(feat["prior_rate"]) <= float(feat["league_rate"]):
                flags.append(dict(why, kind="held", reason="prior_rate not above league_rate"))
                continue
            d = _ledger_shift(x, feat)
            shift += d
            fired.append(dict(why, delta_p=round(d, 6), reason=f"{sig}: prior {feat['prior_rate']} > league {feat['league_rate']} (n={feat['prior_n']})"))
        else:
            fired.append(dict(why, delta_p=None, reason="eligible registry lesson matches market; per-player magnitude unknown without shadow_applier learner fit",
                              registry_effect=x["effect"]))
    shift = max(-MAX_SHIFT, min(MAX_SHIFT, shift))
    shadow = copy.deepcopy(base)
    if base.get("p") is not None:
        shadow["p"] = min(0.98, max(0.02, float(base["p"]) + shift))
    shadow["shift_p"] = round(shift, 6)
    return {"baseline": base, "shadow": shadow, "fired": fired, "flags": flags,
            "as_of_date": str(_day(as_of_date)), "lane": "projection", "projection_ready": False,
            "weights_touched": False}


def slip_pair(leg_a: str, leg_b: str, as_of_date, *, store_path=None):
    """Conservative SGP pair entry (slip lane only). None = unknown pair: treat as independent and flag."""
    for x in load_lessons(as_of_date, "slip_construction", store_path=store_path):
        if x.get("source_kind") == "sgp_pair" and set(x["scope"]["legs"]) == {leg_a, leg_b}:
            return {"id": x["id"], "credit_lift": x["effect"]["magnitude"] if x["effect"]["direction"] == 1 else 1.0,
                    "exclude": x["effect"]["direction"] == -1, "rule": x["condition"]["generator_rule"],
                    "evidence": x["evidence"], "status": x["status"]}
    return None
