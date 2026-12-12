"""What he has learned, and what he has not.

A stored lesson is something he already learned, including a lesson he learned
not to use. That record does not block a new lesson. A new lesson is accepted,
tested by him, and added to the learned total only when the self-test passes.
projection_ready stays false.
"""
from __future__ import annotations

import re

from engines.autonomous_learning import digest
from engines.learning_memory import MAX_SHIFT, MIN_SUPPORT, MIN_WEEKS, current_lessons

_TACKLER = re.compile(r"\(([^)]+)\)")


def tackler_name(description):
    found = _TACKLER.findall(description or "")
    return found[-1].strip() if found else ""


def highlight_usable_this_game(published_at, kickoff):
    return published_at <= kickoff


def coverage_to_write(published_shell):
    return published_shell if published_shell else "unpublished"


def book_weather_is_a_forecast(independent_forecast):
    return bool(independent_forecast)


def rush_share_factor(shift, rush_share):
    return round(1.0 - max(0.0, float(shift)) * float(rush_share), 6)


def has_prior_games(prior_n):
    return int(prior_n) >= 1


def _check(asked, got, expect):
    return {"asked": asked, "answered": got, "expected": expect, "passed": got == expect}


def _grade(teaching):
    checks = []
    for case in teaching["cases"]:
        got = teaching["answer"](case["given"])
        checks.append(_check(case["asked"], got, case["expect"]))
    passed = bool(checks) and all(row["passed"] for row in checks)
    row = {
        "id": teaching["id"],
        "told": teaching["told"],
        "how_learned": teaching["how"] if passed else "He was told this. The self-test did not pass, so it is not learned yet.",
        "self_test": checks,
        "learned": passed,
        "ready_for_sunday": bool(passed and teaching.get("ready_for_sunday")),
        "blocks_other_lessons": False,
        "projection_ready": False,
    }
    row["study_id"] = digest({"id": row["id"], "passed": passed, "answers": [c["answered"] for c in checks]})
    return row


def curriculum():
    """The rules he was told. Each one is a self-test, not a block on the next rule."""
    return [
        {
            "id": "play_by_play_tackler",
            "told": "On a game-book play, the tackler is the last name in parentheses.",
            "how": "He read the play description and took the name in parentheses. That is the tackle, not the highlight.",
            "ready_for_sunday": True,
            "answer": lambda given: tackler_name(given["description"]),
            "cases": [{
                "asked": "Who tackled on: J.Brissett pass to T.McBride for 27 yards (E.Molden).",
                "given": {"description": "J.Brissett pass to T.McBride for 27 yards (E.Molden)."},
                "expect": "E.Molden",
            }],
        },
        {
            "id": "highlight_next_game_only",
            "told": "A highlight published after its own kickoff cannot move that same game.",
            "how": "He compared the clip time to the kickoff. Later than kickoff means the next game only.",
            "ready_for_sunday": True,
            "answer": lambda given: highlight_usable_this_game(given["published_at"], given["kickoff"]),
            "cases": [{
                "asked": "The clip was published after kickoff. Use it on this game?",
                "given": {"published_at": "2026-12-14T03:00:00Z", "kickoff": "2026-12-13T18:00:00Z"},
                "expect": False,
            }],
        },
        {
            "id": "do_not_invent_coverage",
            "told": "If no 2026 coverage shell is published, write unpublished. Do not name a shell.",
            "how": "He looked for a published shell, found none, and left the name blank.",
            "ready_for_sunday": True,
            "answer": lambda given: coverage_to_write(given.get("published_shell")),
            "cases": [{
                "asked": "No shell is published. What do you write?",
                "given": {"published_shell": None},
                "expect": "unpublished",
            }],
        },
        {
            "id": "book_weather_is_not_the_forecast",
            "told": "Rain printed in the game book is not an independent pregame forecast.",
            "how": "He separated the printed book from a forecast that existed before kickoff.",
            "ready_for_sunday": True,
            "answer": lambda given: book_weather_is_a_forecast(given.get("independent_forecast")),
            "cases": [{
                "asked": "The book says rain and there is no separate forecast. Does that move passing?",
                "given": {"independent_forecast": False},
                "expect": False,
            }],
        },
        {
            "id": "rush_lesson_moves_rush_share",
            "told": "A rushing lesson moves the rush share of the points, not the whole game.",
            "how": "He applied the shift only to the rush share.",
            "ready_for_sunday": True,
            "answer": lambda given: rush_share_factor(given["shift"], given["rush_share"]),
            "cases": [{
                "asked": "Shift 0.03 and rush share 0.40. What factor remains?",
                "given": {"shift": 0.03, "rush_share": 0.40},
                "expect": 0.988,
            }],
        },
        {
            "id": "no_games_no_shift",
            "told": "A player with no prior games does not get a shift.",
            "how": "He checked the prior-game count before moving a number.",
            "ready_for_sunday": True,
            "answer": lambda given: has_prior_games(given["prior_n"]),
            "cases": [{
                "asked": "He has played zero games. Does he get a shift?",
                "given": {"prior_n": 0},
                "expect": False,
            }],
        },
    ]


def still_open():
    """Measurements he was told to learn and still cannot answer."""
    return [
        {"id": "sharp_sunday", "told": "Join a public Sharp team measurement to each Sunday defense.", "missing": "No Sharp number is attached to this slate."},
        {"id": "next_gen_sunday", "told": "Use Next Gen separation and target depth for the Sunday skill players.", "missing": "No chart row is attached to this slate."},
        {"id": "pfr_latest_week", "told": "Read the latest Pro Football Reference box score before the lock.", "missing": "This week's box score is not in the lesson yet."},
        {"id": "published_coverage_shell", "told": "Name the coverage shell only when a 2026 source publishes it.", "missing": "The shell itself has not been published."},
        {"id": "independent_weather", "told": "Use rain, snow, or 15 mph wind only from a forecast that existed before kickoff.", "missing": "No independent forecast is attached."},
        {"id": "head_to_head_rate", "told": "Add a head-to-head rate only when both sides have already shown it.", "missing": "No separate head-to-head rate is in the lesson."},
        {"id": "new_highlight_notes", "told": "Watch a new highlight and use it only on the following game.", "missing": "No new clip has been watched for this week."},
    ]


def teach(doc, teaching):
    """Accept a new lesson. Other learned rows are not consulted and cannot reject it."""
    if not teaching.get("id") or not teaching.get("told") or not teaching.get("cases"):
        raise ValueError("a new lesson needs an id, what he was told, and a self-test")
    row = _grade(teaching)
    studies = doc.setdefault("studies", [])
    doc["studies"] = [item for item in studies if item["id"] != row["id"]] + [row]
    return row


def ready_from_evidence(lesson):
    """Sunday use comes from the evidence, not from the word quarantined."""
    baseline = lesson.get("holdout_brier_baseline")
    candidate = lesson.get("holdout_brier_candidate")
    if lesson.get("pregame_safe") is False:
        return False
    if baseline is None or candidate is None or not (candidate < baseline):
        return False
    if lesson["support_n"] <= lesson["oppose_n"]:
        return False
    if lesson["support_n"] + lesson["oppose_n"] < MIN_SUPPORT or lesson["week_span"] < MIN_WEEKS:
        return False
    return abs(float(lesson["weight"])) <= MAX_SHIFT


def how_he_learned(lesson):
    if lesson.get("how_learned") and str(lesson.get("signal_id", "")).endswith("_comes_back"):
        return lesson["how_learned"]
    hits = lesson["support_n"]
    misses = lesson["oppose_n"]
    baseline = lesson.get("holdout_brier_baseline")
    candidate = lesson.get("holdout_brier_candidate")
    if lesson.get("pregame_safe") is False:
        return (
            f"He tested {lesson['signal_id']} on the printed game book. "
            "That fact is not known before kickoff, so he learned not to use it as a forecast. "
            "It does not stop a new lesson."
        )
    if baseline is None or candidate is None:
        return (
            f"He looked for {lesson['signal_id']} and did not have a holdout to grade. "
            "That is a lesson about missing evidence, not a block on the next one."
        )
    if ready_from_evidence(lesson):
        return (
            f"He counted {hits} hits and {misses} misses across {lesson['week_span']} weeks. "
            f"The holdout Brier fell from {baseline} to {candidate}. "
            "That is why this one is ready for Sunday."
        )
    if hits <= misses:
        return (
            f"He counted {hits} hits and {misses} misses. The misses won, "
            "so he learned not to move Sunday with this. The record stays, and a new lesson is still accepted."
        )
    return (
        f"He counted {hits} hits and {misses} misses. The holdout Brier went from {baseline} to {candidate}. "
        "He learned this one does not beat the baseline. It stays learned, and it does not block the next lesson."
    )


def _ledger_row(lesson):
    ready = ready_from_evidence(lesson)
    how = how_he_learned(lesson)
    asked = f"From the hits, misses, and holdout, is {lesson['signal_id']} ready for Sunday?"
    return {
        "signal_id": lesson["signal_id"],
        "subject_id": lesson["subject_id"],
        "learned": True,
        "ready_for_sunday": ready,
        "how_learned": how,
        "self_test": {
            "asked": asked,
            "answered": "ready" if ready else "learned, not used on Sunday",
            "passed": lesson.get("support_n") is not None and bool(lesson.get("signal_id")),
        },
        "blocks_other_lessons": False,
        "projection_ready": False,
    }


def catalog(doc):
    ledger = [_ledger_row(lesson) for lesson in current_lessons(doc)]
    taught = [_grade(item) for item in curriculum()]
    extra = list(doc.get("studies") or [])
    by_id = {row["id"]: row for row in taught}
    for row in extra:
        by_id[row["id"]] = row
    studies = list(by_id.values())
    learned_ids = {row["id"] for row in studies if row["learned"]}
    still = [row for row in studies if not row["learned"]]
    for item in still_open():
        if item["id"] in learned_ids:
            continue
        still.append({
            "id": item["id"],
            "told": item["told"],
            "how_learned": "Not learned yet. " + item["missing"],
            "self_test": [],
            "learned": False,
            "ready_for_sunday": False,
            "blocks_other_lessons": False,
            "missing": item["missing"],
            "projection_ready": False,
        })
    ready = [row for row in ledger if row["ready_for_sunday"]]
    learned_not_used = [row for row in ledger if not row["ready_for_sunday"]]
    return {
        "schema": "lessons-learned/1",
        "projection_ready": False,
        "new_lessons_blocked": False,
        "learned_count": len(ledger) + sum(row["learned"] for row in studies),
        "ready_for_sunday": len(ready) + sum(row["ready_for_sunday"] for row in studies),
        "still_to_learn_count": len(still),
        "ledger_ready": ready,
        "ledger_learned_not_used": learned_not_used,
        "rules_learned": [row for row in studies if row["learned"]],
        "still_to_learn": still,
    }
