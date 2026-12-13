"""Walk-forward read path for the shadow lesson store (refs NFL-98, NFL-105).

API (stable; the Sunday-breakdown worker depends on it):
    load_lessons(as_of_date, lane, *, statuses=None, store_path=None) -> list[dict]
    shadow_overlay(baseline, as_of_date, *, features=None, store_path=None) -> dict
    slip_pair(leg_a, leg_b, as_of_date, *, store_path=None) -> dict | None
    latest_slip_lessons(as_of_date, *, source_kind=None, store_path=None) -> dict[key, lesson]

Store resolution: store_path arg > $NFL_LESSONS_STORE > /workspace/nfl-learning/lessons_store/lessons_shadow.json
(box, durable) > learning/lessons_store/lessons_shadow.json (repo copy).

Guarantees: the baseline is never modified; only shadow_eligible/approved projection lessons
can move the shadow number; weather lessons are flags only; slip_construction lessons are
never used by shadow_overlay; projection_ready is always False.
"""
from __future__ import annotations

import copy
import json
import math
import os
from datetime import date, datetime
from pathlib import Path

BOX_STORE = Path("/workspace/nfl-learning/lessons_store/lessons_shadow.json")
REPO_STORE = Path(__file__).resolve().parent / "lessons_store" / "lessons_shadow.json"
LANES = ("projection", "slip_construction")
USABLE = ("shadow_eligible", "approved")
MAX_SHIFT = 0.03
VALUE_CAP_LOG = 0.03  # total lesson shift on a median, log units (kept at 0.03; SHADOW_PREREG.md allows 0.15/lesson)


def _pick_fit(fit: dict, as_of_date):
    """Latest fit whose training data ends strictly before as_of_date (walk-forward)."""
    cut = _day(as_of_date)
    best = None
    for ordk, f in sorted((fit.get("by_target_ord") or {}).items()):
        ftd = f.get("fit_through_date")
        if ftd and ftd != "unknown" and _day(ftd) < cut:
            best = f
    return best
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
    """baseline: {market, engine?, subject_role, subject_id, team, opponent, p?, value?, line?, inj_out_car?}.
    value moves only via fitted registry lessons (cap +-0.03 log); p moves only via ledger lessons (cap +-0.03).
    features: {signal_id: {signal_id, prior_n, prior_rate, league_rate}} for ledger lessons.
    Returns the untouched baseline, the shadow projection, fired lessons with why, and flags."""
    base = copy.deepcopy(baseline)
    fired, flags, shift, vshift = [], [], 0.0, 0.0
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
        elif (x.get("fit") or {}).get("form"):
            fit = _pick_fit(x["fit"], as_of_date)
            form = x["fit"]["form"]
            if fit is None:
                flags.append(dict(why, kind="not_applicable", reason="no walk-forward fit dated before as_of_date"))
                continue
            if form == "gap":
                if base.get("value") is None or not isinstance(base.get("line"), (int, float)):
                    flags.append(dict(why, kind="not_applicable", reason="needs baseline value and numeric book line"))
                    continue
                xval = math.log((max(float(base["line"]), 0) + 1) / (max(float(base["value"]), 0) + 1))
            else:
                v = (features or {}).get(form, base.get(form))
                if base.get("value") is None or not isinstance(v, (int, float)):
                    flags.append(dict(why, kind="not_applicable", reason="needs baseline value and feature " + form))
                    continue
                xval = float(v)
            d = fit["b"] * xval
            vshift += d
            fired.append(dict(why, delta_log=round(d, 6), b=fit["b"], x=round(xval, 6), fit_n=fit["n"],
                              fit_through_date=fit["fit_through_date"], pulls_toward=x["fit"].get("pulls_toward"),
                              reason=f"{form} fit b={fit['b']} (n={fit['n']}, data through {fit['fit_through_date']})"))
        else:
            reason = (x.get("fit") or {}).get("reported_only") or "eligible registry lesson matches market; no per-player fit"
            flags.append(dict(why, kind="reported_only", reason=reason))
    shift = max(-MAX_SHIFT, min(MAX_SHIFT, shift))
    shadow = copy.deepcopy(base)
    if base.get("p") is not None:
        shadow["p"] = min(0.98, max(0.02, float(base["p"]) + shift))
    shadow["shift_p"] = round(shift, 6)
    vshift = max(-VALUE_CAP_LOG, min(VALUE_CAP_LOG, vshift))
    if base.get("value") is not None:
        shadow["value"] = round((max(float(base["value"]), 0) + 1) * math.exp(vshift) - 1, 3)
    shadow["shift_log_value"] = round(vshift, 6)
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


def latest_slip_lessons(as_of_date, *, source_kind=None, store_path=None) -> dict:
    """slip_construction lane only (refs NFL-105): for each lesson key, the newest version whose evidence is strictly
    before as_of_date (walk-forward series). Read-only; never feeds shadow_overlay or any projection weight."""
    best = {}
    for x in load_lessons(as_of_date, "slip_construction", store_path=store_path):
        if source_kind and x.get("source_kind") != source_kind:
            continue
        k = (x.get("condition") or {}).get("key") or x["id"]
        if k not in best or x["evidence"]["as_of_date"] > best[k]["evidence"]["as_of_date"]:
            best[k] = x
    return best
