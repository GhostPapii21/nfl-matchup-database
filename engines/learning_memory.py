"""Permanent, research-only lesson memory.

Lessons, grades, diagnoses, and recall receipts are append-only. A revision is a
new row that names the row it supersedes. Nothing here writes production
weights or can set projection_ready.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from engines.autonomous_learning import digest, grade, stamp

SCHEMA = "learning-memory/1"
ENGINES = (
    "passing_yards",
    "receiving_yards",
    "receptions",
    "rushing_yards",
    "combined_yards",
    "touchdowns",
    "defense",
)
# Lesson writes are limited to pre-registered signals. Quarterback passing and
# touchdowns stay on this track. Rusher, receiver, tight end, defense, and
# weather signals are registered below and still cannot set projection_ready.
REGISTERED_WRITERS = {
    "quarterback": {"passing_yards", "touchdowns"},
    "rusher": {"rushing_yards"},
    "receiver": {"receiving_yards", "receptions"},
    "tight_end": {"receiving_yards", "receptions"},
    "defense": {"defense"},
    "weather": {"passing_yards"},
}
QB_SIGNALS = {
    "prior_sack_rate_above_league": {
        "engine": "passing_yards",
        "role": "quarterback",
        "direction": -1,
        "claim": "A quarterback with an above-league prior sack rate finishes under his own trailing passing-yard mean more often than a coin flip.",
    },
    "prior_td_rate_above_league": {
        "engine": "touchdowns",
        "role": "quarterback",
        "direction": 1,
        "claim": "A quarterback with an above-league prior touchdown rate finishes over his own trailing touchdown mean more often than a coin flip.",
    },
}
TRACK_SIGNALS = {
    "prior_rush_ypc_above_league": {
        "engine": "rushing_yards",
        "role": "rusher",
        "direction": 1,
        "claim": "A rusher with an above-league prior yards per carry finishes over his own trailing rushing-yard mean more often than a coin flip.",
    },
    "prior_rec_ypt_above_league": {
        "engine": "receiving_yards",
        "role": "receiver",
        "direction": 1,
        "claim": "A receiver with an above-league prior yards per target finishes over his own trailing receiving-yard mean more often than a coin flip.",
    },
    "prior_receptions_per_target_above_league": {
        "engine": "receptions",
        "role": "receiver",
        "direction": 1,
        "claim": "A receiver with an above-league prior catch rate finishes over his own trailing reception total more often than a coin flip.",
    },
    "prior_te_ypt_above_league": {
        "engine": "receiving_yards",
        "role": "tight_end",
        "direction": 1,
        "claim": "A tight end with an above-league prior yards per target finishes over his own trailing receiving-yard mean more often than a coin flip.",
    },
    "prior_te_receptions_per_target_above_league": {
        "engine": "receptions",
        "role": "tight_end",
        "direction": 1,
        "claim": "A tight end with an above-league prior catch rate finishes over his own trailing reception total more often than a coin flip.",
    },
    "prior_team_sacks_above_league": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense with an above-league prior sack total finishes over its own trailing sack total more often than a coin flip.",
    },
    "official_book_adverse_weather": {
        "engine": "passing_yards",
        "role": "weather",
        "direction": -1,
        "claim": "When the official game book prints rain, snow, or wind of at least 15 mph, team passing yards finish under that team's trailing mean more often than a coin flip. Printed weather describes the book, not an independent pregame forecast.",
    },
    "named_tackler_on_pass_20_40": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defender named in the official play-by-play as the tackler on an above-league share of 20-to-40-yard completions is the tackler on more of those plays than his own trailing count. The name means he was at the catch, not that the highlight proved blown coverage.",
    },
    "short_gain_tackler_limits_explosives": {
        "engine": "defense",
        "role": "defense",
        "direction": -1,
        "claim": "A defender with an above-league count of tackles on completions of 9 yards or fewer finishes under his own trailing count of 20-to-40-yard tackles. This is a short-gain tackle record, not a coverage-chart grade.",
    },
    "prior_highlight_blown_or_missed_tackle": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defender named in an observed highlight note for blown coverage or a missed or broken tackle is the official tackler on more 20-to-40-yard completions the next week than his trailing count. Notes published after their own kickoff are not used on that same game.",
    },
    "receiver_yards_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more receiver yards per game than the league allows more receiver yards than its own trailing mean.",
    },
    "receiver_yards_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer receiver yards per game than the league allows fewer receiver yards than its own trailing mean. The stored rate is the yards kept off the board, not the raw yards.",
    },
    "tight_end_yards_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more tight-end yards per game than the league allows more tight-end yards than its own trailing mean.",
    },
    "tight_end_yards_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer tight-end yards per game than the league allows fewer tight-end yards than its own trailing mean.",
    },
    "outside_receiver_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more yards to outside receivers than the league allows more of those yards than its own trailing mean. Outside means the receiver's earlier catches were at least 65 percent to the left or right.",
    },
    "outside_receiver_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer yards to outside receivers than the league allows fewer of those yards than its own trailing mean.",
    },
    "number_one_receiver_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more yards to the other team's number-one receiver than the league allows more of those yards than its own trailing mean.",
    },
    "number_one_receiver_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer yards to the other team's number-one receiver than the league allows fewer of those yards than its own trailing mean.",
    },
    "receiving_back_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more yards to backs who catch than the league allows more of those yards than its own trailing mean.",
    },
    "receiving_back_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer yards to backs who catch than the league allows fewer of those yards than its own trailing mean.",
    },
    "rush_yards_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more running-back rush yards per game than the league allows more of those yards than its own trailing mean.",
    },
    "rush_yards_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer running-back rush yards per game than the league allows fewer of those yards than its own trailing mean.",
    },
    "outside_runner_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more yards to outside runners than the league allows more of those yards than its own trailing mean.",
    },
    "outside_runner_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer yards to outside runners than the league allows fewer of those yards than its own trailing mean.",
    },
    "outside_receiving_back_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more rush yards to outside backs who also catch than the league allows more of those yards than its own trailing mean.",
    },
    "outside_receiving_back_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer rush yards to outside backs who also catch than the league allows fewer of those yards than its own trailing mean.",
    },
    "inside_runner_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more yards to inside runners than the league allows more of those yards than its own trailing mean.",
    },
    "inside_runner_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer yards to inside runners than the league allows fewer of those yards than its own trailing mean.",
    },
    "inside_receiving_back_leak_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed more rush yards to inside backs who also catch than the league allows more of those yards than its own trailing mean.",
    },
    "inside_receiving_back_strength_persists": {
        "engine": "defense",
        "role": "defense",
        "direction": 1,
        "claim": "A defense that has already allowed fewer rush yards to inside backs who also catch than the league allows fewer of those yards than its own trailing mean.",
    },
    "pass_left_leak_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed more passing yards to the left than the league allows more left-side passing yards than its own trailing mean."},
    "pass_left_strength_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed fewer passing yards to the left than the league allows fewer left-side passing yards than its own trailing mean."},
    "pass_middle_leak_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed more passing yards to the middle than the league allows more middle passing yards than its own trailing mean."},
    "pass_middle_strength_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed fewer passing yards to the middle than the league allows fewer middle passing yards than its own trailing mean."},
    "pass_right_leak_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed more passing yards to the right than the league allows more right-side passing yards than its own trailing mean."},
    "pass_right_strength_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed fewer passing yards to the right than the league allows fewer right-side passing yards than its own trailing mean."},
    "rush_left_leak_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed more rushing yards to the left than the league allows more left-side rushing yards than its own trailing mean."},
    "rush_left_strength_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed fewer rushing yards to the left than the league allows fewer left-side rushing yards than its own trailing mean."},
    "rush_middle_leak_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed more rushing yards up the middle than the league allows more middle rushing yards than its own trailing mean."},
    "rush_middle_strength_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed fewer rushing yards up the middle than the league allows fewer middle rushing yards than its own trailing mean."},
    "rush_right_leak_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed more rushing yards to the right than the league allows more right-side rushing yards than its own trailing mean."},
    "rush_right_strength_persists": {"engine": "defense", "role": "defense", "direction": 1, "claim": "A defense that has already allowed fewer rushing yards to the right than the league allows fewer right-side rushing yards than its own trailing mean."},
    "soft_defense_receiver_clears_average": {"engine": "receiving_yards", "role": "receiver", "direction": 1, "claim": "A receiver facing a defense that has already allowed more receiver yards than the league clears his own prior yards-per-game average."},
    "soft_defense_tight_end_clears_average": {"engine": "receiving_yards", "role": "tight_end", "direction": 1, "claim": "A tight end facing a defense that has already allowed more tight-end yards than the league clears his own prior yards-per-game average."},
    "soft_defense_back_clears_average": {"engine": "rushing_yards", "role": "rusher", "direction": 1, "claim": "A running back facing a defense that has already allowed more rushing yards to backs than the league clears his own prior rushing average."},
}
ALL_SIGNALS = {**QB_SIGNALS, **TRACK_SIGNALS}


def _reversion_claim(signal_id, spec):
    return (
        "The misses were the lesson on "
        + signal_id.replace("_", " ")
        + ". "
        + spec["claim"]
        + " That call lost. The next result comes back under the trailing mean more often than it repeats."
    )


for _signal_id, _spec in list(ALL_SIGNALS.items()):
    ALL_SIGNALS[_signal_id + "_comes_back"] = {
        "engine": _spec["engine"],
        "role": _spec["role"],
        "direction": -_spec["direction"],
        "claim": _reversion_claim(_signal_id, _spec),
        "corrects": _signal_id,
    }

SHRINK_K = 8.0
MIN_SUPPORT = 8
MIN_WEEKS = 3
MIN_HOLDOUT = 4
MAX_SHIFT = 0.03
HOLDOUT_FRACTION = 0.2


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def execution_target():
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return "github_actions"
    if os.environ.get("RENDER_SERVICE_ID") or os.environ.get("RENDER") == "true":
        return "render"
    return "local"


def empty_ledger():
    return {
        "schema": SCHEMA,
        "projection_ready": False,
        "lessons": [],
        "grades": [],
        "diagnoses": [],
        "recalls": [],
    }


def load(path):
    path = Path(path)
    if not path.exists():
        return empty_ledger()
    doc = json.loads(path.read_text())
    if doc.get("schema") != SCHEMA or doc.get("projection_ready") is not False:
        raise ValueError("refusing unfamiliar or production-flagged lesson ledger")
    _reject_duplicates(doc)
    return doc


def _reject_duplicates(doc):
    for key, field in (("lessons", "lesson_id"), ("grades", "forecast_hash"), ("recalls", "recall_id"), ("diagnoses", "forecast_hash")):
        seen = set()
        for row in doc.get(key, []):
            ident = row[field]
            if ident in seen:
                raise ValueError(f"duplicate {field}")
            seen.add(ident)


def save(path, doc):
    path = Path(path)
    doc["schema"] = SCHEMA
    doc["projection_ready"] = False
    _reject_duplicates(doc)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(path.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists():
            old = json.loads(path.read_text())
            for key, field in (("lessons", "lesson_id"), ("grades", "forecast_hash"),
                               ("recalls", "recall_id"), ("diagnoses", "forecast_hash")):
                previous = {row[field]: row for row in old.get(key, [])}
                current = {row[field]: row for row in doc.get(key, [])}
                if not previous.keys() <= current.keys():
                    raise ValueError(f"append-only {key} history cannot be deleted or truncated")
                for ident, prior in previous.items():
                    if current[ident] != prior:
                        raise ValueError(f"immutable {field} mutation")
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as handle:
            tmp = Path(handle.name)
            try:
                json.dump(doc, handle, indent=2, sort_keys=True, allow_nan=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
                os.replace(tmp, path)
            finally:
                tmp.unlink(missing_ok=True)
    return doc


def current_lessons(doc):
    superseded = {row.get("supersedes") for row in doc["lessons"] if row.get("supersedes")}
    return [row for row in doc["lessons"] if row["lesson_id"] not in superseded]


def memory_hash(doc):
    rows = sorted(current_lessons(doc), key=lambda row: row["lesson_id"])
    return digest(rows)


def assert_writer(role, engine):
    allowed = REGISTERED_WRITERS.get(role)
    if not allowed or engine not in allowed:
        raise PermissionError(f"{role}/{engine} is not a registered intelligence writer")
    if engine not in ENGINES:
        raise ValueError("unknown engine")


def _clamp(value, limit=MAX_SHIFT):
    return max(-limit, min(limit, value))


def authorized_shift(lesson, features):
    spec = ALL_SIGNALS.get(lesson.get("signal_id"))
    if spec is None or lesson.get("engine") != spec["engine"]:
        raise ValueError("unregistered or mismatched signal")
    if features.get("signal_id") != lesson["signal_id"]:
        raise ValueError("feature signal does not match lesson")
    n = features["prior_n"]
    if n < 1:
        raise ValueError("shift without prior games")
    shrink = n / (n + float(lesson["shrink_k"]))
    signal = float(features["prior_rate"]) - float(features["league_rate"])
    return _clamp(shrink * spec["direction"] * signal)


def research_probability(baseline, recall, features):
    if recall is None or recall.get("silent_bypass") is not False:
        raise ValueError("mandatory pregame lesson recall missing")
    applied = [lesson for lesson in recall.get("lessons") or [] if lesson["disposition"] == "applied"]
    specific = [lesson for lesson in applied if lesson["subject_id"] != "LEAGUE"]
    shift = 0.0
    for lesson in specific or applied:
        if lesson["status"] != "active":
            raise ValueError("inactive lesson applied")
        shift += authorized_shift(lesson, features)
    shift = _clamp(shift)
    return min(0.98, max(0.02, float(baseline) + shift)), shift



def activation_refusal(lesson, forecast_at):
    """Explain why a research lesson cannot affect a protected simulation."""
    cutoff = stamp(forecast_at)
    try:
        observed = stamp(lesson["evidence_as_of"])
        available = stamp(lesson["evidence_available_at"])
        training = stamp(lesson["training_cutoff"])
        validation = stamp(lesson["validation_cutoff"])
        approved = stamp(lesson["approved_at"])
        activated = stamp(lesson["activated_at"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return "activation_timeline_unverified"
    refs = lesson.get("evidence_refs")
    if (lesson.get("memory_version") != SCHEMA or not isinstance(refs, list)
            or not refs or any(not isinstance(ref, str) or not ref.strip() for ref in refs)):
        return "activation_provenance_unverified"
    if not observed <= available <= validation or not training < validation < approved <= activated:
        return "activation_timeline_invalid"
    if activated > cutoff:
        return "lesson_not_active_at_lock"
    return None


def recall(doc, *, engine, subject_role, subject_id, situation, forecast_at, kickoff, features,
           require_validated_activation=False):
    if engine not in ENGINES:
        raise ValueError("unknown engine")
    if stamp(forecast_at) >= stamp(kickoff):
        raise ValueError("late forecast")
    chosen = []
    for lesson in current_lessons(doc):
        if lesson["engine"] != engine or lesson["subject_role"] != subject_role:
            continue
        if lesson["subject_id"] not in (subject_id, "LEAGUE"):
            continue
        if situation is not None and lesson["signal_id"] != situation:
            continue
        evidence_at = lesson["evidence_as_of"]
        feature_row = None
        if isinstance(features, dict) and features.get("signal_id"):
            if features.get("signal_id") == lesson["signal_id"]:
                feature_row = features
        elif isinstance(features, dict):
            row = features.get(lesson["signal_id"])
            feature_row = row if isinstance(row, dict) else None
        chronology_refusal = (
            activation_refusal(lesson, forecast_at)
            if require_validated_activation and lesson["status"] == "active" else None
        )
        if stamp(evidence_at) > stamp(forecast_at):
            disposition, reason = "rejected", "evidence_after_lock"
        elif lesson["status"] != "active":
            disposition, reason = "rejected", "not_active"
        elif chronology_refusal:
            disposition, reason = "held", chronology_refusal
        elif lesson.get("pregame_safe") is False:
            disposition, reason = "rejected", "not_pregame_feature"
        elif feature_row is None:
            disposition, reason = "held", "not_applicable"
        elif float(feature_row["prior_rate"]) <= float(feature_row["league_rate"]):
            disposition, reason = "held", "not_applicable"
        else:
            disposition, reason = "applied", "active_and_applicable"
        chosen.append({
            "lesson_id": lesson["lesson_id"],
            "signal_id": lesson["signal_id"],
            "engine": lesson["engine"],
            "status": lesson["status"],
            "subject_id": lesson["subject_id"],
            "source_game_count": len(lesson["source_game_ids"]),
            "evidence_as_of": evidence_at,
            "confidence": lesson["weight"],
            "shrink_k": lesson["shrink_k"],
            "disposition": disposition,
            "reason": reason,
            "production_weight_changed": False,
        })
    body = {
        "engine": engine,
        "subject_role": subject_role,
        "subject_id": subject_id,
        "situation": situation,
        "forecast_at": forecast_at,
        "kickoff": kickoff,
        "memory_hash": memory_hash(doc),
        "lessons": chosen,
        "empty": not chosen,
        "empty_reason": None if chosen else "no_lesson_at_or_before_lock",
        "silent_bypass": False,
        "recalled_at": forecast_at,
        "projection_ready": False,
    }
    body["recall_id"] = digest({k: v for k, v in body.items() if k != "recall_id"})
    for existing in doc.setdefault("recalls", []):
        if existing["recall_id"] == body["recall_id"]:
            return existing
    doc["recalls"].append(body)
    return body


def require_recall(forecast):
    rec = forecast.get("lesson_recall")
    if not rec or rec.get("silent_bypass") is not False or not rec.get("recall_id") or not rec.get("memory_hash"):
        raise ValueError("mandatory pregame lesson recall missing")
    if stamp(rec["recalled_at"]) > stamp(forecast["forecast_at"]):
        raise ValueError("recall after forecast")
    if stamp(forecast["forecast_at"]) >= stamp(forecast["kickoff"]):
        raise ValueError("late forecast")
    return rec


def diagnose(graded):
    y = graded["outcome"] if "outcome" in graded else None
    # grade() stores residual = y - p and brier_delta.
    delta = graded["brier_delta"]
    p = graded["p"]
    outcome = graded["y"]
    if delta < 0:
        kind = "success_pattern"
    elif delta == 0:
        kind = "baseline_tie"
    elif p > 0.5 and outcome == 0:
        kind = "overconfident"
    elif p < 0.5 and outcome == 1:
        kind = "underconfident"
    else:
        kind = "miss"
    return {
        "forecast_hash": graded["forecast_hash"],
        "engine": graded["engine"],
        "subject_id": graded["subject_id"],
        "error_class": kind,
        "brier_delta": delta,
        "projection_ready": False,
    }


def closed_loop(doc, forecast, result):
    from engines.autonomous_learning import freeze
    rec = require_recall(forecast)
    if rec["memory_hash"] != memory_hash(doc):
        raise ValueError("recall is not bound to the current lesson memory")
    features = forecast["features"][0]
    p, shift = research_probability(forecast["baseline_p"], rec, features)
    forecast = dict(forecast)
    forecast["p"] = p
    forecast["research_shift"] = shift
    result = dict(result)
    result["forecast_hash"] = freeze(forecast)
    for existing in doc.get("grades", []):
        if existing["forecast_hash"] == result["forecast_hash"]:
            if existing["outcome"] != result["outcome"]:
                raise ValueError("immutable grade mutation")
            diagnosis = next(item for item in doc["diagnoses"] if item["forecast_hash"] == result["forecast_hash"])
            return {"grade": existing, "diagnosis": diagnosis, "shift": shift, "projection_ready": False}
    graded = grade(forecast, result)
    graded["p"] = p
    graded["y"] = result["outcome"]
    graded["engine"] = forecast["engine"]
    graded["subject_id"] = forecast["subject_id"]
    diagnosis = diagnose(graded)
    doc.setdefault("grades", []).append({
        "forecast_hash": graded["forecast_hash"],
        "recall_id": rec["recall_id"],
        "game_id": forecast["game_id"],
        "engine": forecast["engine"],
        "subject_id": forecast["subject_id"],
        "p": p,
        "baseline_p": forecast["baseline_p"],
        "outcome": result["outcome"],
        "brier_delta": graded["brier_delta"],
        "logloss_delta": graded["logloss_delta"],
        "residual": graded["residual"],
        "shift": shift,
        "projection_ready": False,
    })
    doc.setdefault("diagnoses", []).append(diagnosis)
    return {"grade": graded, "diagnosis": diagnosis, "shift": shift, "projection_ready": False}


def recurring(doc, minimum=3):
    counts = {}
    for row in doc.get("diagnoses", []):
        key = (row["engine"], row["subject_id"], row["error_class"])
        counts[key] = counts.get(key, 0) + 1
    return [
        {"engine": engine, "subject_id": subject, "error_class": kind, "n": n, "projection_ready": False}
        for (engine, subject, kind), n in sorted(counts.items())
        if n >= minimum
    ]


def append_lesson(doc, lesson):
    assert_writer(lesson["subject_role"], lesson["engine"])
    spec = ALL_SIGNALS.get(lesson["signal_id"])
    if spec is None or spec["engine"] != lesson["engine"] or spec.get("role", "quarterback") != lesson["subject_role"]:
        raise ValueError("signal is not pre-registered for this engine")
    if lesson.get("projection_ready") is not False:
        raise ValueError("lesson cannot be projection ready")
    if abs(float(lesson["weight"])) > MAX_SHIFT:
        raise ValueError("lesson weight exceeds cap")
    if lesson["status"] == "active":
        if lesson["support_n"] + lesson["oppose_n"] < MIN_SUPPORT or lesson["week_span"] < MIN_WEEKS:
            raise ValueError("active lesson failed sample gate")
        if not lesson["holdout_improved"]:
            raise ValueError("active lesson failed holdout gate")
    existing = {row["evidence_hash"]: row for row in doc["lessons"]}
    prior = existing.get(lesson["evidence_hash"])
    if prior is not None:
        return prior
    if lesson["lesson_id"] in {row["lesson_id"] for row in doc["lessons"]}:
        raise ValueError("duplicate lesson id")
    doc["lessons"].append(lesson)
    return lesson


def revise(doc, lesson_id, *, status, reason, holdout_improved):
    current = {row["lesson_id"]: row for row in current_lessons(doc)}
    prior = current.get(lesson_id)
    if prior is None:
        raise ValueError("unknown lesson")
    if status == "active":
        raise ValueError("revisions cannot promote; the holdout gate owns promotion")
    body = dict(prior)
    body["status"] = status
    body["holdout_improved"] = holdout_improved
    body["revision_reason"] = reason
    body["supersedes"] = prior["lesson_id"]
    body["created_at"] = now_iso()
    body["lesson_id"] = digest({"supersedes": prior["lesson_id"], "status": status, "reason": reason, "evidence_hash": prior["evidence_hash"]})
    body["evidence_hash"] = digest({"prior": prior["evidence_hash"], "status": status, "reason": reason})
    return append_lesson(doc, body)


def constraint_checklist(doc, meta):
    lessons = doc["lessons"]
    active = [row for row in current_lessons(doc) if row["status"] == "active"]
    evidence_hashes = [row["evidence_hash"] for row in current_lessons(doc)]
    checks = {
        "pre_registered_signals_only": all(row["signal_id"] in ALL_SIGNALS for row in lessons),
        "walk_forward_only": meta.get("used_future_weeks") is False,
        "shrinkage_applied": all(row["shrink_k"] == SHRINK_K for row in lessons),
        "sample_gate": all(row["support_n"] + row["oppose_n"] >= MIN_SUPPORT and row["week_span"] >= MIN_WEEKS for row in active),
        "holdout_gate": all(row["holdout_improved"] is True for row in active),
        "production_weights_locked": meta.get("calibration_unchanged") is True and meta.get("projection_ready") is False,
        "pre_kickoff_only": meta.get("leakage_violations", 1) == 0,
        "recall_not_silent": meta.get("silent_bypass_count", 1) == 0 and meta.get("unrecalled_forecasts", 1) == 0,
        "deduplicated": len(evidence_hashes) == len(set(evidence_hashes)),
        "shift_capped": all(abs(float(row["weight"])) <= MAX_SHIFT for row in lessons),
        "registered_roles_only": all(
            row["subject_role"] in REGISTERED_WRITERS and row["engine"] in REGISTERED_WRITERS[row["subject_role"]]
            for row in lessons
        ),
        "immutable_linkage": len({row["forecast_hash"] for row in doc["grades"]}) == len(doc["grades"]),
    }
    checks["passed"] = all(checks.values())
    checks["projection_ready"] = False
    return checks


def file_sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
