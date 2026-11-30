import numpy as np

from engines.spatial.edges import CEILING_RULE, ceiling_leans, held_in_check_sim, receptions_given_targets


def _fake(n=20000, seed=0):
    rng = np.random.default_rng(seed)
    N = rng.poisson(32, n)
    sh = rng.dirichlet([20, 10, 8, 2], n)
    T = np.array([rng.multinomial(k, p) for k, p in zip(N, sh)])
    R = rng.binomial(T, 0.65)
    Y = (R * rng.gamma(4, 3, R.shape)).astype(np.float32)
    return {"targets": T, "rec": R, "rec_yds": Y, "N_pass": N}, ["A", "B", "C", "OTHER"]


def test_receptions_given_targets_is_a_distribution_and_le_targets():
    o, pl = _fake()
    out = receptions_given_targets(o, pl, {})
    for p in out:
        for t, v in p["by_targets"].items():
            assert max(p_ for p_ in map(int, v["p_rec"])) <= t
            assert abs(sum(v["p_rec"].values()) - 1) < 0.03   # tiny-probability cells are dropped


def test_ceiling_rule_flags_only_moderate_medians_with_fat_tails():
    o, pl = _fake()
    rows = ceiling_leans(o, pl[:-1] + ["OTHER"], ["WR"] * 4, {}, "X")
    for r in rows:
        assert r["ceiling_lean"] == (r["median"] <= CEILING_RULE["median_max"] and r["p_ge_90"] > CEILING_RULE["p90plus_min"])


def test_held_in_check_conditions_on_share_and_teammates_gain_share():
    o, pl = _fake()
    h = held_in_check_sim(o, pl, {})
    assert h["lead"] == "A"
    assert abs(h["share_of_sims"] - 0.2) < 0.03
    gains = [r["d_share"] for r in h["teammates"]]
    assert all(g > 0 for g in gains)          # shares sum to 1, so held lead share must go somewhere
    assert abs(h["team_targets_when_lead_held"] - h["team_targets_all"]) < 1.5   # same team volume
