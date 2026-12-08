"""Week 13 QB inputs are independent, cutoff-checked, and unweighted."""
import json
from pathlib import Path

import pytest

from engines.sim_v7 import cli


ROOT = Path(__file__).resolve().parents[3]
INPUTS = ROOT / "runs/sunday_qb_scenarios_w13_2026-12-02/inputs"
EXPECTED = {
    "buf_ne_confirmed": ("2026_13_BUF_NE", {"BUF": "00-0034857", "NE": "00-0038476"}),
    "sf_nyg_purdy_conditional": ("2026_13_SF_NYG", {"SF": "00-0037834", "NYG": "00-0039923"}),
    "sf_nyg_mac_conditional": ("2026_13_SF_NYG", {"SF": "00-0036972", "NYG": "00-0039923"}),
    "phi_ari_beck_conditional": ("2026_13_PHI_ARI", {"PHI": "00-0039398", "ARI": "00-0041561"}),
    "phi_ari_slovis_conditional": ("2026_13_PHI_ARI", {"PHI": "00-0039398", "ARI": "00-0039577"}),
}


def _contains_numeric_probability(value):
    if isinstance(value, dict):
        return any((key == "probability" and item is not None) or
                   _contains_numeric_probability(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_contains_numeric_probability(item) for item in value)
    return False


@pytest.mark.parametrize("scenario_id", sorted(EXPECTED))
def test_week13_qb_scenario_resolves_stable_ids_and_keeps_branches_unweighted(monkeypatch, scenario_id):
    game_id, expected_ids = EXPECTED[scenario_id]
    path = INPUTS / f"{scenario_id}.json"
    manifest = json.loads(path.read_text())
    assert manifest["game_id"] == game_id
    assert manifest["source_cutoff"] == "2026-12-06"
    assert set(manifest["team_qbs"]) == set(expected_ids)
    assert not _contains_numeric_probability(manifest)
    monkeypatch.setattr(cli, "SOURCE_CUTOFF", "2026-12-06")
    cfg, board = cli.game_config(game_id, as_of=manifest["as_of"], qb_scenario_file=str(path))
    assert cfg["qb_roster_source"]["sha256"] == manifest["roster_snapshot"]["sha256"]
    assert cli.D.sha256_file(ROOT / cfg["qb_roster_source"]["local_path"]) == manifest["roster_snapshot"]["sha256"]
    assert cfg["starter_qb_ids"] == expected_ids
    assert board["game"]["listed_qbs"] == cfg["starter_qbs"]
    assert board["game"]["listed_qb_ids"] == expected_ids
    assert board["game"]["qb_scenario_id"] == scenario_id
    assert cfg["qb_scenario_id"] == scenario_id
    assert all(pid not in set(cfg["exclude"]) for pid in expected_ids.values())
    for team, qb in manifest["team_qbs"].items():
        receipt = cfg["qb_resolution"][team]
        assert receipt["selected_player_id"] == qb["player_id"]
        assert receipt["selected_mode"] == qb["mode"]
        assert receipt["probability"] is None
        if qb["mode"] == "conditional":
            assert receipt["status"] == "CONDITIONAL_SCENARIOS"
            assert receipt["selected_condition"]


def test_scenario_inputs_preserve_week12_ina_as_historical_not_week13_inactive():
    for scenario_id, qb_id, team in [
        ("sf_nyg_purdy_conditional", "00-0037834", "SF"),
        ("phi_ari_beck_conditional", "00-0041561", "ARI"),
    ]:
        manifest = json.loads((INPUTS / f"{scenario_id}.json").read_text())
        uncertainty = manifest["injury_uncertainty"][team]
        assert uncertainty["player_id"] == qb_id
        assert uncertainty["week12_roster_status"] == "INA"
        assert uncertainty["week13_status"] == "unresolved as of cutoff"
        assert "not a Week 13 inactive" in uncertainty["note"]

def test_scenario_refuses_when_pinned_roster_bytes_do_not_match(monkeypatch):
    path = INPUTS / "buf_ne_confirmed.json"
    manifest = json.loads(path.read_text())
    real = cli.D.sha256_file
    monkeypatch.setattr(cli, "SOURCE_CUTOFF", "2026-12-06")
    monkeypatch.setattr(cli.D, "sha256_file",
                        lambda p: "0" * 64 if str(p).endswith(cli.ROSTER_2026_REFRESH) else real(p))
    with pytest.raises(cli.QBResolutionError, match="local roster bytes") as e:
        cli.game_config(manifest["game_id"], as_of=manifest["as_of"], qb_scenario_file=str(path))
    assert e.value.code == "QB_ROSTER_BYTES_MISMATCH"


def test_same_week_active_does_not_erase_returning_role(monkeypatch):
    monkeypatch.setattr(cli, "SOURCE_CUTOFF", "2026-12-03")
    cfg, _ = cli.game_config("2026_13_KC_LA", as_of="2026-12-02T21:52:00Z")
    assert "00-0038134" in cfg["returning"]  # prior-week INA, current ACT + listed active
    assert "00-0038134" not in cfg["exclude"]
