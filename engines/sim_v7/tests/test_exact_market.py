import json
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from engines import exact_market as xm
from engines.dooe.slate import player_series
from engines.sim_v7 import cli, engine as e
from engines.spatial.slate import player_markets


@pytest.mark.parametrize("draws", [
    np.array([-1., -0.51, -0.5, -0.49, -0.01, 0., 0.49, 0.5, 0.51, 1., 1.01, 2.]),
    np.arange(-19, 20),
    np.random.default_rng(1234).normal(10, 30, 10000),
])
def test_native_half_grid_counts_match_direct_comparisons(draws):
    h = json.loads(json.dumps(xm.encode(draws)))
    for line in np.arange(-23, 24) / 2:
        assert xm.count_at(h, line) == dict(over=int((draws > line).sum()), under=int((draws < line).sum()),
            push=int((draws == line).sum()), n=len(draws))


def test_payout_applies_to_wins_not_pushes_and_allows_three_way_tie():
    h = xm.encode([3, 3, 3, 4, -10])
    p = xm.price(h, 3, side="over", american=-110)
    assert p["probabilities"] == {"win": .2, "loss": .2, "push": .6}
    assert p["ev_per_unit"] == pytest.approx((1 * 100 / 110 - 1) / 5)
    p = xm.price(h, 3, side="under", american=150, tie_rule="loss")
    assert p["ev_per_unit"] == pytest.approx((1.5 - 4) / 5)
    p = xm.price(h, 3, side="equal", american=150)
    assert p["ev_per_unit"] == pytest.approx((3 * 1.5 - 2) / 5)


def test_rejects_non_native_inputs_and_corrupt_counts_and_skips_empty():
    assert xm.encode([]) is None
    assert xm.retained(False, [np.nan]) == {}
    with pytest.raises(ValueError, match="finite"):
        xm.encode([1, np.nan])
    for line in (float("nan"), float("inf"), "23.75", True):
        with pytest.raises(ValueError):
            xm.count_at(xm.encode([1]), line)
    bad = xm.encode([1, 2])
    bad["n"] = 3
    with pytest.raises(ValueError, match="population"):
        xm.count_at(bad, 1.5)


def test_joint_mc_gr_values_remain_paired_and_off_by_default():
    X = {f"p|{s}": np.zeros(2) for s in e.SK_STATS}
    X.update({"p|recyds": np.array([100, 0]), "p|rushyds": np.array([0, 100]),
              "p|rectd": np.array([1, 0]), "p|rushtd": np.array([1, 0])})
    ctx = SimpleNamespace(players=SimpleNamespace(gsis=["p"], role=["SKILL"]))
    old = cli._player_series(X, ctx)
    new = cli._player_series(X, ctx, exact_markets=True)
    assert ("p", "touchdowns") not in old
    assert new[("p", "touchdowns")].tolist() == [2, 0]
    assert xm.count_at(xm.encode(new[("p", "rush_rec_yds")]), 100) == dict(over=0, under=0, push=2, n=2)


def test_spatial_and_dooe_native_components_are_same_trial():
    a, b, f, t = (np.array(x).reshape(-1,1) for x in ([5,0], [0,5], [2,0], [0,1]))
    o = dict(rec_yds=a, rush_yds=b, rec_td=f, rush_td=t, targets=a, rec=b, rec_expl=a, carries=b, rush_expl=a)
    sp = player_markets(o, 0, 0)
    assert sp["rush_rec_yds"].tolist() == [5, 5]
    assert sp["touchdowns"].tolist() == [2, 1]
    d = player_series(dict(p_targets=a, p_rec=b, p_rec_yds=a, p_rec_td=f, p_carries=b,
                            p_rush_yds=b, p_rush_td=t), 0, 0, False)
    assert (d["rec_yds"] + d["rush_yds"]).tolist() == [5, 5]
    assert (d["rec_td"] + d["rush_td"]).tolist() == [2, 1]


def test_cli_unknown_missing_and_known_pricing(tmp_path):
    artifact = tmp_path / "artifact.json"
    artifact.write_text(json.dumps({"records": [{"market": "home_margin", "method": "V4_full",
        "scenario": "unconditional", "player_id": None, "exact_market_counts": xm.encode([-4, 0, 3, 3, 10])}]}))
    base = [sys.executable, "-m", "engines.exact_market", str(artifact), "--line", "3",
            "--side", "over", "--american", "-110", "--method", "V4_full", "--market"]
    good = subprocess.run([*base, "home_margin"], check=True, capture_output=True, text=True)
    p = json.loads(good.stdout)
    assert p["status"] == "EXACT_NATIVE_MODEL_ONLY" and p["projection_ready"] is False
    assert p["probabilities"] == {"win": .2, "loss": .4, "push": .4}
    ml = [base[0], "-m", "engines.exact_market", str(artifact), "--line", "0",
          "--side", "over", "--american", "-110", "--method", "V4_full", "--market", "home_margin"]
    unspecified = subprocess.run(ml, capture_output=True, text=True)
    assert unspecified.returncode == 2 and "--tie-rule is required" in unspecified.stderr
    explicit = subprocess.run([*ml, "--tie-rule", "push"], check=True, capture_output=True, text=True)
    assert json.loads(explicit.stdout)["probabilities"]["push"] == .2
    miss = subprocess.run([*base, "total_points"], capture_output=True, text=True)
    assert miss.returncode == 2 and json.loads(miss.stdout)["status"] == "UNAVAILABLE"


def test_opt_in_refuses_reusing_game_output(tmp_path):
    xm.require_fresh_output(tmp_path, "2026_13_KC_LA")
    (tmp_path / "2026_13_KC_LA.sp_receipt.json").touch()
    with pytest.raises(FileExistsError, match="choose a new output directory"):
        xm.require_fresh_output(tmp_path, "2026_13_KC_LA")
    xm.require_fresh_output(tmp_path, "2026_13_PHI_ARI")
