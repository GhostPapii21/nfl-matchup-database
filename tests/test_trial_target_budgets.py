import json
import zipfile

import numpy as np
import pandas as pd
import pytest

from engines.trial_targets import Archive, BUCKETS, partition, lower_primary_tail
from engines.sim_v7.data import pass_budget_flags
from engines.sim_v7.engine import _split_mc_residual


def test_pbp_tags_require_evidence_and_never_treat_missing_receiver_as_throwaway():
    plays = pd.DataFrame(dict(
        receiver_player_id=[None, None, "actual", None, None, None, "target"],
        complete_pass=[0, 0, 0, 0, 0, 1, 0], qb_spike=[0, 1, 0, 0, 0, 0, 1],
        desc=["Q throws the ball away", "Q spikes", "Pass intended for actual: throw away",
              "Pass incomplete", "Intentional Grounding", "Pass complete", "Bad flag"]))
    out = pass_budget_flags(plays)
    assert out.throwaways.tolist() == [1, 0, 0, 0, 0, 0, 0]
    assert out.spikes.tolist() == [0, 1, 0, 0, 0, 0, 0]
    assert out.other_non_targets.tolist() == [0, 0, 0, 0, 1, 0, 0]
    assert out.unclassified_attempts.tolist() == [0, 0, 0, 1, 0, 1, 0]


def test_mc_cannot_reclassify_a_completion_as_a_non_target():
    hist = pd.DataFrame([{**dict.fromkeys(BUCKETS, 0), "throwaways": 10,
                         "unclassified_incomplete": 0, "other_tagged_incomplete": 0}])
    other, split = _split_mc_residual(np.array([4, 3, 0]), np.array([2, 3, 0]),
                                      hist, np.random.default_rng(42))
    assert other.tolist() == [2, 3, 0]
    assert split.tolist() == [[2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]


def test_partition_rejects_invention_or_bad_counts():
    with pytest.raises(ValueError, match="pass-attempt conservation"):
        partition(["p"], [[4]], [1], pass_attempts=[6], non_targets=[0], unclassified_attempts=[0])
    with pytest.raises(ValueError, match="non-target partition"):
        partition(["p"], [[4]], [1], pass_attempts=[6], non_targets=[1],
                  unclassified_attempts=[0], spikes=[2])
    with pytest.raises(ValueError, match="invalid per-trial count"):
        partition(["p"], [[.2]], [1])


def test_archive_preserves_row_order_unavailable_fields_and_immutability(tmp_path):
    ids = ["p", "depth"]
    scores = partition(ids, [[4, 0], [0, 3]], [1, 2])
    with Archive(tmp_path, "2026_13_KC_LA", "sp", cutoff="2026-12-03") as archive:
        archive.add("KC", "matchup", "unconditional", "targets_only", scores)
        archive.add("LA", "matchup", "competitive", "targets_only", unavailable="no accepted trials")
    receipt = archive.receipt()
    path = tmp_path / receipt["path"]
    with zipfile.ZipFile(path) as f:
        cells = json.loads(f.read("manifest.json"))["cells"]
    assert cells[0]["receiver_ids"] == ids
    assert "non_targets" not in cells[0]["columns"]
    assert cells[1]["status"] == "UNAVAILABLE"
    with np.load(path, allow_pickle=False) as z:
        np.testing.assert_array_equal(z[cells[0]["prefix"]+"receiver_targets"], [[4, 0], [0, 3]])
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        Archive(tmp_path, "2026_13_KC_LA", "sp")
    assert path.read_bytes() == before


def test_free_data_identifies_same_trial_association_without_invented_bracket_factor():
    ids, arrays = partition(["primary", "depth"], [[1, 6]] * 20 + [[7, 0]] * 80, [0] * 100)
    out = lower_primary_tail(ids, arrays)
    assert out["primary_targets_at_most"] == 1
    assert out["selected_trials"] == 20
    assert out["secondary"]["depth"] == {
        "p90_targets": 6, "p90_targets_given_low_primary": 6,
        "p90_targets_low_primary_on_matched_budgets": 6,
        "p90_targets_other_trials_on_matched_budgets": 0}
    assert out["matched_low_primary_trials"] == 20
    assert out["mean_team_targets_all"] == out["mean_team_targets_when_primary_low"] == 7
