"""Invariant and accuracy tests for the spatial engine (synthetic inputs; no data files needed).

    python3 -m pytest -q engines/spatial/tests
"""
import numpy as np
import pytest
from scipy.special import logit

from engines.spatial import fit as F
from engines.spatial.sim import TeamSpec, simulate_team, simulate_game, script_of, summarize
from engines.spatial.zones import NZ, UNK, zone_index, rush_lane_index


def synth(k=4, N=32.0, size=1e6, phi=300.0, role_a=40.0, sigma=0.175, p_cmp=0.65, pool=None, rpool=None,
          slope=0.0, scr=True):
    rng = np.random.default_rng(0)
    P = F._norm(rng.random(NZ) + 0.2)
    share = F._norm(np.r_[rng.random(k - 1) + 0.3, 0.05])
    aff = rng.random((k, NZ)) + 0.1
    aff /= aff.sum(1, keepdims=True)
    joint = share[:, None] * aff
    cond = (joint / joint.sum(0, keepdims=True)).T
    L = np.full((NZ, k), logit(p_cmp))
    pool = pool if pool is not None else np.array([[5.0, 0], [12.0, 0], [25.0, 0], [8.0, 1]])
    ys = {(i, z): (None, pool, 0.0) for i in range(k) for z in range(NZ)}
    rpool = rpool if rpool is not None else np.array([[3.0, 0], [-1.0, 0], [12.0, 0], [2.0, 1]])
    return TeamSpec(team="AAA", opp="BBB", qb="q", players=[f"p{i}" for i in range(k - 1)] + ["OTHER"],
                    pos=["WR"] * k, share=share, cond=cond, P={"neutral": P, "matchup": F.tilt(P, rng.normal(0, .3, NZ), .7)},
                    phi=phi, role_a=role_a, logit={"neutral": L, "matchup": L - 0.2}, sigma_game=sigma, ysamp=ys,
                    yfac={"neutral": np.ones(NZ), "matchup": np.ones(NZ)}, rushers=["r0", "r1", "OTHER"],
                    rpos=["RB"] * 3, rshare=np.array([.6, .3, .1]), rsamp={j: (None, rpool, 0.0) for j in range(3)},
                    rush_a=30.0, scr_samp=np.array([[6.0, 0], [3.0, 0]]) if scr else None,
                    vol={"pass": (lambda m: N * np.exp(slope * np.asarray(m)), size),
                         "rush": (lambda m: 25.0 * np.exp(-slope * np.asarray(m)), size),
                         "scr": (lambda m: 2.0 + 0 * np.asarray(m), size)})


# ------------------------------------------------------------------ zones
def test_zone_taxonomy_and_unknown():
    z = zone_index(np.array(["left", "middle", "right", None, "left", "right"], dtype=object),
                   np.array([-3, 0, 19.9, 5, np.nan, 20]))
    assert z.tolist() == [0, 4, 8, UNK, UNK, 11]
    assert NZ == 13
    assert rush_lane_index(np.array(["left", "middle", "right", None], dtype=object),
                           np.array(["end", None, "end", None], dtype=object)).tolist() == [0, 3, 6, 7]


# ------------------------------------------------------------------ equations
def test_directional_posterior_normalised_and_shrinks():
    P0 = F._norm(np.ones(NZ))
    tilted = F.tilt(P0, np.r_[5.0, np.zeros(NZ - 1)], 1.0)
    assert abs(tilted.sum() - 1) < 1e-12 and tilted[0] > P0[0]
    # extreme offsets are numerically stable
    t2 = F.tilt(P0, np.r_[800.0, -800.0, np.zeros(NZ - 2)], 1.0)
    assert np.isfinite(t2).all() and abs(t2.sum() - 1) < 1e-12


def test_dm_loglik_prefers_true_overdispersion():
    rng = np.random.default_rng(1)
    P = F._norm(rng.random(NZ) + .1)
    rows = []
    for _ in range(400):
        th = rng.dirichlet(50 * P)
        rows.append((rng.multinomial(30, th).astype(float), P))
    phi = F.fit_phi(rows)
    assert 20 < phi < 130, phi


def test_role_concentration_recovers_dirichlet():
    rng = np.random.default_rng(2)
    a_true = 30.0
    O, S, N = [], [], []
    s = np.array([.3, .25, .2, .15, .1])
    for _ in range(3000):
        n = rng.integers(25, 45)
        c = rng.multinomial(n, rng.dirichlet(a_true * s))
        O += c.tolist(); S += s.tolist(); N += [n] * len(s)
    a = F.role_concentration(np.array(O, float), np.array(S), np.array(N, float))
    assert 18 < a < 50, a


def test_allocation_eligibility_redistribution_and_other_bucket():
    import pandas as pd
    rows = []
    for g in range(6):
        for pid, z, n in (("star", 9, 6), ("star", 3, 4), ("wr2", 9, 2), ("wr2", 4, 5), ("te", 4, 6), ("rb", 1, 5)):
            rows += [dict(game_id=f"g{g}", game_date=f"2026-10-{g + 1:02d}", receiver_player_id=pid, zone=z)] * n
    h = pd.DataFrame(rows)
    pos = {"star": "WR", "wr2": "WR", "te": "TE", "rb": "RB"}
    prof = {k: F._norm(np.ones(NZ)) for k in ("WR", "TE", "RB")}
    ap = F.AllocParams()
    pl, share, joint, cond, _ = F.allocation(h, "AAA", "2026-11-01", ["star", "wr2", "te", "rb"], pos, prof, ap)
    assert abs(share.sum() - 1) < 1e-9 and np.allclose(cond.sum(1), 1)
    # star inactive: cannot be drawn, and his deep (z=9) mass flows to the remaining deep receiver, not pro rata
    pl2, share2, joint2, cond2, _ = F.allocation(h, "AAA", "2026-11-01", ["wr2", "te", "rb"], pos, prof, ap)
    assert "star" not in pl2 and abs(share2.sum() - 1) < 1e-9
    i_wr2 = pl2.index("wr2"); i_rb = pl2.index("rb")
    assert cond2[9, i_wr2] > cond2[9, i_rb] * 3
    # OTHER keeps only the floor when every active player is modeled (inactives do not keep mass)
    assert abs(share2[-1] - ap.other_floor) < 1e-9
    # neutral identity: sum_z P(z) P(i|z) with the team zone mixture reproduces share (no double counting)
    Pz = joint.sum(0)
    assert np.allclose(Pz @ cond, share, atol=1e-9)


def test_volume_and_role_formulas_vectorised():
    vm = F.VolumeModel(coef={"pass": [0.0, 0.1, -0.01]}, off={"pass": {"A": 33.0}}, dfa={"pass": {"B": 36.0}},
                       league={"pass": 33.0}, size={"pass": 30.0})
    m = F.volume_mean(vm, "pass", "A", "B", np.array([-14.0, 0.0, 14.0]))
    assert m[0] > m[1] > m[2]


# ------------------------------------------------------------------ simulator invariants (>=100k synthetic trials)
N_SYN = 100_000


@pytest.fixture(scope="module")
def big():
    sp = synth()
    margin = np.random.default_rng(5).normal(0, 13.5, N_SYN)
    return sp, margin, simulate_team(sp, margin, 99, "neutral")


def test_target_carry_conservation_and_reception_bounds(big):
    sp, margin, o = big
    assert (o["targets"].sum(1) == o["N_pass"]).all()
    assert (o["carries"].sum(1) == o["N_rush"]).all()
    assert (o["rec"] <= o["targets"]).all() and (o["rec_td"] <= o["rec"]).all()
    assert (o["rec_expl"] <= o["rec"]).all() and (o["rush_td"] <= o["carries"]).all()


def test_empirical_means_match_analytic(big):
    sp, margin, o = big
    EN = o["N_pass"].mean()
    exp_t = EN * (sp.P["neutral"] @ sp.cond)
    assert np.allclose(o["targets"].mean(0), exp_t, rtol=0.02, atol=0.05)
    # receptions: p=0.65 with a symmetric logit-normal shock -> slightly below .65
    ratio = o["rec"].sum() / o["targets"].sum()
    assert 0.62 < ratio < 0.655
    # yards per reception = pool mean (5+12+25+8)/4 = 12.5
    assert abs(o["rec_yds"].sum() / o["rec"].sum() - 12.5) < 0.1
    assert abs(o["N_pass"].mean() - 32.0) < 0.1


def test_deterministic_seed_and_crn():
    sp = synth()
    m = np.random.default_rng(1).normal(0, 13.5, 20_000)
    a = simulate_team(sp, m, 7, "neutral")
    b = simulate_team(sp, m, 7, "neutral")
    for k in ("targets", "rec", "rec_yds", "carries"):
        assert np.array_equal(a[k], b[k])
    c = simulate_team(sp, m, 7, "matchup")
    # CRN: same volumes, and the paired difference is far less noisy than independent seeds
    assert np.array_equal(a["N_pass"], c["N_pass"])
    d = simulate_team(sp, m, 8, "matchup")
    sd_crn = np.std(c["rec_yds"][:, 0] - a["rec_yds"][:, 0])
    sd_ind = np.std(d["rec_yds"][:, 0] - a["rec_yds"][:, 0])
    assert sd_crn < 0.8 * sd_ind


def test_zero_opportunity_game():
    sp = synth(N=1e-9)
    o = simulate_team(sp, np.zeros(2000), 3, "neutral")
    assert o["targets"].sum() == 0 and o["rec_yds"].sum() == 0


def test_inactive_player_never_targeted():
    sp = synth()
    sp.cond[:, 1] = 0.0
    sp.cond = sp.cond / sp.cond.sum(1, keepdims=True)
    o = simulate_team(sp, np.zeros(20_000), 4, "neutral")
    assert o["targets"][:, 1].sum() == 0


def test_extreme_logits_stable_and_bounded():
    sp = synth()
    sp.logit["neutral"] = np.full((NZ, 4), 60.0)
    o = simulate_team(sp, np.zeros(5000), 2, "neutral")
    assert (o["rec"] == o["targets"]).all()
    sp.logit["neutral"] = np.full((NZ, 4), -60.0)
    o = simulate_team(sp, np.zeros(5000), 2, "neutral")
    assert o["rec"].sum() == 0


def test_touchdown_yardage_consistency_and_explosive():
    pool = np.array([[30.0, 1], [4.0, 0]])
    sp = synth(pool=pool, rpool=np.array([[1.0, 1], [15.0, 0]]))
    o = simulate_team(sp, np.zeros(20_000), 6, "neutral")
    # every TD came from the 30-yard play, every 30-yard play is explosive (>=20), none of the 4-yard plays
    assert (o["rec_td"] == o["rec_expl"]).all()
    assert np.allclose(o["rec_yds"], 30 * o["rec_td"] + 4 * (o["rec"] - o["rec_td"]))
    assert np.allclose(o["rush_yds"], 1 * o["rush_td"] + 15 * (o["carries"] - o["rush_td"]))


def test_game_script_moves_volume_and_scripts_are_disjoint():
    sp = synth(slope=-0.01)
    m = np.random.default_rng(3).normal(0, 13.5, 40_000)
    o = simulate_team(sp, m, 9, "neutral")
    s = script_of(m)
    assert set(np.unique(s)) == {0, 1, 2}
    assert o["N_pass"][s == 0].mean() > o["N_pass"][s == 2].mean()
    assert o["N_rush"][s == 0].mean() < o["N_rush"][s == 2].mean()


def test_shared_qb_latent_creates_teammate_correlation():
    m = np.zeros(40_000)
    base = synth(sigma=0.0, size=1e6)
    hi = synth(sigma=0.6, size=1e6)
    a = simulate_team(base, m, 11, "neutral")
    b = simulate_team(hi, m, 11, "neutral")
    # completion rate of teammates conditional on targets is positively correlated under the shared latent
    def corr(o):
        r = o["rec"][:, :2] / np.maximum(o["targets"][:, :2], 1)
        ok = (o["targets"][:, :2] >= 4).all(1)
        return np.corrcoef(r[ok, 0], r[ok, 1])[0, 1]
    assert corr(b) > corr(a) + 0.05


def test_game_mirror_margin():
    sp_h, sp_a = synth(), synth()
    out = simulate_game(sp_h, sp_a, 3.0, 13.5, 10_000, 5)
    assert abs(out["margin_home"].mean() - 3.0) < 0.5


def test_summarize_quantiles():
    s = summarize(np.arange(101.0), thresholds=(49.5,))
    assert s["p50"] == 50 and s["p05"] == 5 and abs(s["p_over"]["49.5"] - 51 / 101) < 1e-12 and s["sd"] > 0
