"""A stored lesson only counts as applied when it changes a simulation input."""
import json
from pathlib import Path

import pytest

from postgame_review import lesson_application as A

ROOT = Path(__file__).resolve().parents[1]
GID, AT, KICK = "2026_16_HOU_PHI", "2026-12-23T12:00:00+00:00", "2026-12-25T01:15:00+00:00"
SIGNAL = "inside_receiving_back_strength_persists"
CLOCK = {"evidence_available_at": "2026-12-02T00:00:00Z", "training_cutoff": "2026-12-01T00:00:00Z", "validation_cutoff": "2026-12-03T00:00:00Z",
         "approved_at": "2026-12-04T00:00:00Z", "activated_at": "2026-12-05T00:00:00Z", "evidence_refs": ["test"]}


@pytest.fixture
def ledger(tmp_path):
    def make(**extra):
        doc = json.loads((ROOT / "research/learning_memory/ledger.json").read_text())
        rows = [x for x in doc["lessons"] if x["signal_id"] == SIGNAL and x["status"] == "active"]
        if not rows:
            pytest.skip("signal not in the tracked ledger")
        doc["lessons"] = [rows[0] | extra]
        p = tmp_path / "ledger.json"
        p.write_text(json.dumps(doc))
        return p
    return make


def test_a_lesson_without_an_activation_record_changes_nothing_and_says_why(ledger):
    t = A.trace(GID, AT, KICK, ledger())
    assert t["changes_the_simulation"] is False
    assert any(k == "held:activation_timeline_unverified" for k in t["recall_dispositions"])
    assert t["if_activation_were_proven"]["HOU"]["lesson_rb_rush_factor"] < 1


def test_a_proven_lesson_reaches_the_factor_the_engine_reads(ledger):
    from engines.learning_memory import SCHEMA
    t = A.trace(GID, AT, KICK, ledger(memory_version=SCHEMA, evidence_as_of="2026-12-01T12:00:00Z", **CLOCK))
    assert t["changes_the_simulation"] is True, t["recall_dispositions"]
    assert t["simulation_input"]["HOU"]["applied"] == [SIGNAL] and 0.97 <= t["simulation_input"]["HOU"]["lesson_rb_rush_factor"] < 1
    early = A.trace(GID, "2026-12-04T12:00:00+00:00", KICK, ledger(memory_version=SCHEMA, evidence_as_of="2026-12-01T12:00:00Z", **CLOCK))
    assert early["changes_the_simulation"] is False, "a lesson activated after the forecast must not be used"


def test_the_listed_consumer_is_what_the_engine_really_reads():
    engine = (ROOT / "engines/sim_v7/engine.py").read_text()
    draw = (ROOT / "engines/sim_v7/lesson_draw.py").read_text()
    assert all(f'"{k}"' in engine for keys in A.SIM_CONSUMER.values() for k in keys)
    assert SIGNAL in draw and "memory_shift" not in engine


def test_every_asked_topic_is_reported_even_when_empty():
    t = A.topics([{"signal_id": "prior_sack_rate_above_league", "status": "active"}])
    assert len(t) == 17 and t["pressure_response"]["active"] == 1 and t["coaching_behavior"]["status"] == "NO_LESSONS"
