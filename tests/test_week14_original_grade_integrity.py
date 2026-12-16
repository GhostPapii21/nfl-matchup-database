from copy import deepcopy
import pytest
from research.week14_p2_native_grading.reconcile_ledger import validate_merge, require_pregame

def test_rejects_damaged_replay_metadata_with_unchanged_content_hash():
    row = {"grade_id":"g", "forecast_at":"2026-12-11T01:09:54Z", "content_hash":"unchanged"}
    altered = deepcopy(row)
    altered["forecast_at"] = "2026-12-11T02:09:54Z"
    with pytest.raises(ValueError, match="immutable"):
        validate_merge([altered], [row])

def test_duplicate_conflicts_and_duplicate_persisted_ids_fail_closed():
    row = {"grade_id":"g", "actual":1}
    with pytest.raises(ValueError, match="conflicting"):
        validate_merge([], [row, dict(row, actual=2)])
    with pytest.raises(ValueError, match="duplicate existing"):
        validate_merge([row,row], [])
    assert validate_merge([], [row,row]) == ([row], 1, 0)

@pytest.mark.parametrize("push", ["2026-12-11T01:15:00+00:00", "2026-12-11T01:10:00-01:00", "2026-12-11T01:10:00", None])
def test_publication_refuses_late_equal_naive_and_missing(push):
    with pytest.raises(ValueError):
        require_pregame("2026-12-11T00:09:54Z", push, "2026-12-11T01:15:00Z")

def test_saved_snapshot_probabilities_keep_value_and_settlement():
    from research.week14_p2_native_grading.reconcile_ledger import records
    rows = records()
    probabilities = [x for x in rows if x["kind"] == "research_team_probability"]
    assert len(probabilities) == 5
    assert all(isinstance(x["forecast"], float) and x["actual"] in (0, 1) for x in probabilities)
    assert all(x["snapshot_publication"]["original_blob"] for x in probabilities)
    assert sum(bool(x.get("execution_marker_only")) for x in rows) == 5
