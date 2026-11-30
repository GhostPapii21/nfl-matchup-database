import numpy as np

from engines.spatial.fit import SCRIPT_FORM, SCRIPT_K, _script_cols, script_slopes, volume_mean, VolumeModel
import pandas as pd


def test_hinge_columns_only_bend_beyond_one_score():
    m = np.array([-21.0, -7.0, 0.0, 7.0, 21.0])
    lin, lead, trail = _script_cols(m, "hinge")
    assert np.allclose(lin, m)
    assert np.allclose(lead, [0, 0, 0, 0, 14])
    assert np.allclose(trail, [-14, 0, 0, 0, 0])
    assert len(_script_cols(m, "linear")) == 1


def test_defaults_are_the_backtested_choice():
    assert SCRIPT_FORM == "hinge"
    assert SCRIPT_K == {}          # team slopes tested, no out-of-sample gain


def test_volume_mean_uses_form_and_team_slope():
    vm = VolumeModel(form="hinge")
    vm.coef["pass"] = [0.0, 0.0, -0.01, -0.02, 0.0]
    vm.off["pass"], vm.dfa["pass"], vm.league["pass"] = {"A": 30.0}, {"B": 30.0}, 30.0
    base = volume_mean(vm, "pass", "A", "B", np.array([0.0, 7.0, 14.0]))
    assert np.isclose(base[0], 30.0)
    assert np.isclose(base[1], 30.0 * np.exp(-0.07))
    assert np.isclose(base[2], 30.0 * np.exp(-0.14 - 0.14))     # extra bend past +7
    vm.slope["pass"] = {"A": -0.01}
    tilted = volume_mean(vm, "pass", "A", "B", np.array([14.0]))
    assert tilted[0] < base[2]


def test_script_slopes_recover_a_run_when_ahead_team():
    rng = np.random.default_rng(0)
    n = 400
    x = pd.DataFrame({"posteam": rng.choice(["A", "B"], n), "margin": rng.normal(0, 13, n),
                      "game_date": pd.Timestamp("2026-10-01").strftime("%Y-%m-%d")})
    resid = np.where(x.posteam == "A", -0.01, 0.0) * x.margin + rng.normal(0, 0.05, n)
    u = script_slopes(x, resid.values, "2026-11-01", k=100.0)
    assert u["A"] < -0.008 and abs(u["B"]) < 0.002
