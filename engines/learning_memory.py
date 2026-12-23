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
from engines.lesson_ledger_union import (
    is_canonical as is_canonical_ledger,
    is_disabled as lesson_is_disabled,
    merge_snapshot as merge_learning_state_lessons,
)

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
MIN_REVIEW_GAMES = 10
MIN_REVIEW_REGIMES = 2
REVIEW_HARM_P = 0.05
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
        "lesson_reviews": [],
    }


def load(path):
    path = Path(path)
    if not path.exists():
        return empty_ledger()
    doc = json.loads(path.read_text())
    if doc.get("schema") != SCHEMA or doc.get("projection_ready") is not False:
        raise ValueError("refusing unfamiliar or production-flagged lesson ledger")
    _reject_duplicates(doc)
    if is_canonical_ledger(path):
        # One ledger for recall: add the lessons that live only on data/learning-state.
        merge_learning_state_lessons(doc)
    return doc


def _reject_duplicates(doc):
    for key, field in (("lessons", "lesson_id"), ("grades", "forecast_hash"), ("recalls", "recall_id"), ("diagnoses", "forecast_hash"), ("lesson_reviews", "review_id")):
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
                               ("recalls", "recall_id"), ("diagnoses", "forecast_hash"),
                               ("lesson_reviews", "review_id")):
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


IDENTITY_SCHEMA = "learning-identity/1"


def forecast_identity(*, engine, subject_role, subject_id, situation, forecast_at, kickoff):
    """Stable identity of one pregame forecast.

    It names WHAT was forecast and WHEN it was locked. It leaves out the lesson
    memory, the recall receipt and the research probability, because those
    change whenever another lesson is written. Hashing them (the old
    ``forecast_hash``) gave the same forecast a new identity after every memory
    change, and a restarted cycle graded it again (PR #280: 7,116 duplicate
    grades, diagnoses and recalls).
    """
    return digest({
        "identity": IDENTITY_SCHEMA,
        "engine": engine,
        "subject_role": subject_role,
        "subject_id": subject_id,
        "situation": situation,
        "forecast_at": forecast_at,
        "kickoff": kickoff,
    })


def recall_identity(row):
    return forecast_identity(
        engine=row["engine"], subject_role=row["subject_role"], subject_id=row["subject_id"],
        situation=row["situation"], forecast_at=row["forecast_at"], kickoff=row["kickoff"],
    )


def lesson_identity(row):
    """A lesson's identity is its evidence. Same evidence, same lesson.

    append_lesson already returns the stored row for a repeated evidence_hash,
    and its lesson_id is derived from that evidence, so a restart cannot copy it.
    """
    return row["evidence_hash"]


def lesson_claim(row):
    """One claim about one subject as of one date (informational, not an identity)."""
    return (row["signal_id"], row["engine"], row["subject_role"], row["subject_id"],
            row["evidence_as_of"], row.get("supersedes"))


# Graded-forecast index per in-memory ledger. Rows are append-only, so the
# index only has to read rows added since the last call. Keyed by id(doc) with
# an identity check on the stored object.
_GRADED_INDEX = {}


def _graded_index(doc):
    grades = doc.setdefault("grades", [])
    recalls = doc.setdefault("recalls", [])
    diagnoses = doc.setdefault("diagnoses", [])
    entry = _GRADED_INDEX.get(id(doc))
    if entry is None or entry["doc"] is not doc or entry["grades_n"] > len(grades):
        if len(_GRADED_INDEX) > 16:
            _GRADED_INDEX.clear()
        entry = {"doc": doc, "grades_n": 0, "recalls_n": 0, "diagnoses_n": 0,
                 "recalls": {}, "diagnoses": {}, "by_identity": {}}
        _GRADED_INDEX[id(doc)] = entry
    for row in recalls[entry["recalls_n"]:]:
        entry["recalls"].setdefault(row["recall_id"], row)
    entry["recalls_n"] = len(recalls)
    for row in diagnoses[entry["diagnoses_n"]:]:
        entry["diagnoses"].setdefault(row["forecast_hash"], row)
    entry["diagnoses_n"] = len(diagnoses)
    for row in grades[entry["grades_n"]:]:
        rec = entry["recalls"].get(row.get("recall_id"))
        if rec is None:
            continue
        entry["by_identity"].setdefault(recall_identity(rec), row)
    entry["grades_n"] = len(grades)
    return entry


def graded_index(doc):
    """Read-only view of the graded-forecast index (by_identity, recalls)."""
    return _graded_index(doc)


def graded_forecast(doc, identity):
    """Return (grade, diagnosis, recall) already stored for this forecast identity, or None."""
    entry = _graded_index(doc)
    row = entry["by_identity"].get(identity)
    if row is None:
        return None
    return row, entry["diagnoses"].get(row["forecast_hash"]), entry["recalls"].get(row["recall_id"])


def duplicate_report(doc):
    """Count logical duplicates: the same forecast, lesson or recall stored more than once."""
    def extra(keys):
        seen, dup = set(), 0
        for key in keys:
            dup += key in seen
            seen.add(key)
        return dup
    recalls = {row["recall_id"]: row for row in doc.get("recalls", [])}
    graded_ids = [recall_identity(recalls[g["recall_id"]]) for g in doc.get("grades", []) if g.get("recall_id") in recalls]
    report = {
        "grades": extra(graded_ids),
        "grades_without_recall": sum(1 for g in doc.get("grades", []) if g.get("recall_id") not in recalls),
        "diagnoses": extra(row["forecast_hash"] for row in doc.get("diagnoses", [])),
        "diagnoses_without_grade": len({row["forecast_hash"] for row in doc.get("diagnoses", [])}
                                       - {row["forecast_hash"] for row in doc.get("grades", [])}),
        "graded_recalls": extra(recall_identity(recalls[g["recall_id"]]) for g in doc.get("grades", []) if g.get("recall_id") in recalls),
        "orphan_recalls_for_graded_forecasts": 0,
        "lessons": extra(lesson_identity(row) for row in doc.get("lessons", [])),
        "lesson_ids": extra(row["lesson_id"] for row in doc.get("lessons", [])),
    }
    linked = {g["recall_id"] for g in doc.get("grades", [])}
    graded = set(graded_ids)
    report["orphan_recalls_for_graded_forecasts"] = sum(
        1 for rid, row in recalls.items() if rid not in linked and recall_identity(row) in graded)
    report["total"] = sum(report.values())
    # Not counted in total: two current lessons making the same claim as of the
    # same date from different evidence (different samples). Both are kept as
    # history; neither is a copy of the other.
    current = current_lessons(doc) if doc.get("lessons") else []
    report["same_claim_different_evidence"] = extra(lesson_claim(row) for row in current)
    return report


def recall(doc, *, engine, subject_role, subject_id, situation, forecast_at, kickoff, features,
           require_validated_activation=False, reuse_graded=False):
    """Pregame lesson recall.

    reuse_graded=True is for replays of already-settled forecasts (the learning
    cycle). If this exact forecast identity is already graded, the recall that
    was frozen with that grade is returned and nothing new is written, so a
    later memory snapshot cannot re-open a settled forecast. Live pregame
    callers keep the default and always see the current memory.
    """
    if reuse_graded:
        found = graded_forecast(doc, forecast_identity(
            engine=engine, subject_role=subject_role, subject_id=subject_id,
            situation=situation, forecast_at=forecast_at, kickoff=kickoff))
        if found is not None and found[2] is not None:
            return found[2]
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
        elif lesson_is_disabled(lesson):
            disposition, reason = "rejected", "sign_flipped_disabled"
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
    identity = forecast_identity(
        engine=forecast["engine"], subject_role=rec.get("subject_role", forecast.get("subject_role")),
        subject_id=rec.get("subject_id", forecast["subject_id"]), situation=rec.get("situation"),
        forecast_at=forecast["forecast_at"], kickoff=forecast["kickoff"],
    )
    found = graded_forecast(doc, identity)
    if found is not None:
        # Already settled under an earlier memory snapshot. Idempotent: no new
        # grade, diagnosis or recall. A different outcome is a data conflict.
        existing, diagnosis, _ = found
        if existing["outcome"] != result["outcome"]:
            raise ValueError("immutable grade mutation")
        # A caller that recalled without reuse_graded just appended a fresh
        # receipt for this settled forecast. It is unsaved and unlinked, so
        # drop it instead of leaving a duplicate recall behind.
        recalls = doc.get("recalls", [])
        if (recalls and recalls[-1] is rec and rec["recall_id"] != existing["recall_id"]
                and not any(g["recall_id"] == rec["recall_id"] for g in doc.get("grades", []))):
            recalls.pop()
            entry = _GRADED_INDEX.get(id(doc))
            if entry is not None and entry["doc"] is doc and entry["recalls_n"] > len(recalls):
                entry["recalls_n"] = len(recalls)
                entry["recalls"].pop(rec["recall_id"], None)
        return {"grade": existing, "diagnosis": diagnosis, "shift": existing.get("shift", 0.0),
                "projection_ready": False, "already_graded": True}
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
    # Preserve game-level provenance for future lesson reviews. Legacy rows with
    # no result source hash can still be graded but cannot drive a status change.
    doc["grades"][-1].update({
        "forecast_at": forecast["forecast_at"],
        "kickoff": forecast["kickoff"],
        "outcome_observed_at": result["observed_at"],
        "outcome_source_hash": result.get("source_hash"),
        "lesson_ids_applied": sorted({
            item["lesson_id"] for item in rec.get("lessons", [])
            if item.get("disposition") == "applied"
        }),
        "regime": forecast.get("regime", "unknown"),
    })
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


def _binomial_upper_tail(successes, trials):
    if trials <= 0:
        return 1.0
    return sum(__import__("math").comb(trials, k) for k in range(successes, trials + 1)) / (2 ** trials)


def review_lesson(doc, lesson_id, *, as_of=None):
    """Review paired lesson effects on unique games; one game never changes status."""
    current = {row["lesson_id"]: row for row in current_lessons(doc)}
    lesson = current.get(lesson_id) or next((row for row in doc.get("lessons", []) if row["lesson_id"] == lesson_id), None)
    if lesson is None:
        raise ValueError("lesson is not current")
    recalls = {row["recall_id"]: row for row in doc.get("recalls", [])}
    by_game = {}
    for grade_row in doc.get("grades", []):
        if lesson_id not in grade_row.get("lesson_ids_applied", []) or not grade_row.get("outcome_source_hash"):
            continue
        recall_row = recalls.get(grade_row.get("recall_id"))
        if recall_row is None:
            continue
        try:
            forecast_at = stamp(grade_row["forecast_at"])
            kickoff = stamp(grade_row["kickoff"])
            observed_at = stamp(grade_row["outcome_observed_at"])
            review_at = stamp(as_of or now_iso())
        except (KeyError, TypeError, ValueError):
            continue
        if not forecast_at < kickoff < observed_at <= review_at:
            continue
        if recall_row.get("memory_hash") is None or stamp(recall_row["forecast_at"]) != forecast_at:
            continue
        game_id = grade_row.get("game_id")
        if game_id:
            by_game.setdefault(game_id, []).append(grade_row)
    games = []
    for game_id, rows in sorted(by_game.items()):
        games.append({
            "game_id": game_id,
            "brier_delta": sum(float(r["brier_delta"]) for r in rows) / len(rows),
            "logloss_delta": sum(float(r["logloss_delta"]) for r in rows) / len(rows),
            "regimes": sorted({r.get("regime", "unknown") for r in rows}),
            "forecast_hashes": sorted(r["forecast_hash"] for r in rows),
            "outcome_source_hashes": sorted({r["outcome_source_hash"] for r in rows}),
        })
    n = len(games)
    adverse = sum(row["brier_delta"] > 0 for row in games)
    non_ties = sum(row["brier_delta"] != 0 for row in games)
    p_value = _binomial_upper_tail(adverse, non_ties)
    mean_brier = sum(row["brier_delta"] for row in games) / n if n else None
    mean_logloss = sum(row["logloss_delta"] for row in games) / n if n else None
    regimes = {regime for row in games for regime in row["regimes"] if regime != "unknown"}
    if n < MIN_REVIEW_GAMES:
        recommendation = "collect_more_games"
    elif len(regimes) < MIN_REVIEW_REGIMES:
        recommendation = "collect_more_regimes"
    elif mean_brier > 0 and mean_logloss > 0 and p_value <= REVIEW_HARM_P:
        recommendation = "quarantine"
    else:
        recommendation = "retain_and_continue_review"
    body = {
        "lesson_id": lesson_id, "as_of": as_of or now_iso(),
        "unique_game_count": n, "adverse_game_count": adverse,
        "non_tied_game_count": non_ties, "mean_brier_delta": mean_brier,
        "mean_logloss_delta": mean_logloss, "adverse_sign_test_p": p_value,
        "minimum_games": MIN_REVIEW_GAMES, "minimum_observed_regimes": MIN_REVIEW_REGIMES,
        "observed_regime_count": len(regimes), "quarantine_p_threshold": REVIEW_HARM_P,
        "games": games, "recommendation": recommendation, "projection_ready": False,
    }
    body["review_id"] = digest({key: value for key, value in body.items() if key != "as_of"})
    reviews = doc.setdefault("lesson_reviews", [])
    prior = next((row for row in reviews if row["review_id"] == body["review_id"]), None)
    if prior is None:
        reviews.append(body)
    if recommendation == "quarantine" and lesson_id in current and lesson.get("status") != "quarantined":
        revise(doc, lesson_id, status="quarantined",
               reason="ten_game_walk_forward_review_consistent_harm",
               holdout_improved=False, review_id=body["review_id"])
    return prior or body


def revise(doc, lesson_id, *, status, reason, holdout_improved, review_id=None):
    current = {row["lesson_id"]: row for row in current_lessons(doc)}
    prior = current.get(lesson_id)
    if prior is None:
        raise ValueError("unknown lesson")
    if status not in {"shadow", "quarantined", "retired"}:
        raise ValueError("unsupported lesson lifecycle transition")
    if status == "active":
        raise ValueError("revisions cannot promote; the holdout gate owns promotion")
    if status in {"quarantined", "retired"}:
        review = next((row for row in doc.get("lesson_reviews", []) if row.get("review_id") == review_id), None)
        if review is None or review.get("lesson_id") != lesson_id:
            raise ValueError("lifecycle downgrade requires an immutable lesson review")
        review_body = {key: value for key, value in review.items() if key not in {"review_id", "as_of"}}
        if digest(review_body) != review_id:
            raise ValueError("lesson review receipt hash mismatch")
        game_rows = review.get("games", [])
        if len({row.get("game_id") for row in game_rows}) != len(game_rows):
            raise ValueError("lesson review must use unique games")
        grades = {row["forecast_hash"]: row for row in doc.get("grades", [])}
        reviewed = set()
        for game in game_rows:
            if not game.get("forecast_hashes"):
                raise ValueError("lesson review game has no grade linkage")
            linked = []
            for forecast_hash in game["forecast_hashes"]:
                if forecast_hash in reviewed:
                    raise ValueError("lesson review repeats a graded forecast")
                reviewed.add(forecast_hash)
                row = grades.get(forecast_hash)
                if (row is None or row.get("game_id") != game.get("game_id")
                        or lesson_id not in row.get("lesson_ids_applied", [])
                        or not row.get("outcome_source_hash")):
                    raise ValueError("lesson review references unsupported grade evidence")
                linked.append(row)
            if (game.get("brier_delta") != sum(float(r["brier_delta"]) for r in linked) / len(linked)
                    or game.get("logloss_delta") != sum(float(r["logloss_delta"]) for r in linked) / len(linked)
                    or game.get("regimes") != sorted({r.get("regime", "unknown") for r in linked})
                    or game.get("outcome_source_hashes") != sorted({r["outcome_source_hash"] for r in linked})):
                raise ValueError("lesson review metrics or provenance do not match linked grades")
        if review.get("unique_game_count") != len(game_rows) or len(game_rows) < MIN_REVIEW_GAMES:
            raise ValueError("lesson review requires ten unique games")
        adverse = sum(row["brier_delta"] > 0 for row in game_rows)
        non_ties = sum(row["brier_delta"] != 0 for row in game_rows)
        mean_brier = sum(row["brier_delta"] for row in game_rows) / len(game_rows)
        mean_logloss = sum(row["logloss_delta"] for row in game_rows) / len(game_rows)
        regime_count = len({regime for row in game_rows for regime in row["regimes"] if regime != "unknown"})
        if (review.get("adverse_game_count") != adverse or review.get("non_tied_game_count") != non_ties
                or review.get("adverse_sign_test_p") != _binomial_upper_tail(adverse, non_ties)
                or review.get("mean_brier_delta") != mean_brier or review.get("mean_logloss_delta") != mean_logloss
                or review.get("observed_regime_count") != regime_count):
            raise ValueError("lesson review summary does not match linked games")
        expected = ("collect_more_regimes" if regime_count < MIN_REVIEW_REGIMES else
                    "quarantine" if mean_brier > 0 and mean_logloss > 0 and _binomial_upper_tail(adverse, non_ties) <= REVIEW_HARM_P else
                    "retain_and_continue_review")
        if review.get("recommendation") != expected:
            raise ValueError("lesson review decision does not match its evidence")
        if review.get("recommendation") != "quarantine":
            raise ValueError("quarantine requires a repeated out-of-sample harm pattern")
    body = dict(prior)
    body["status"] = status
    body["holdout_improved"] = holdout_improved
    body["revision_reason"] = reason
    body["review_id"] = review_id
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
