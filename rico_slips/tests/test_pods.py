import numpy as np
import pandas as pd

from rico_slips import pods as PD


def _trials(n=20000, seed=0):
    r = np.random.default_rng(seed)
    x = r.normal(size=n)
    return {("a", "rec_yds"): x, ("b", "rec_yds"): x + 0.0 * r.normal(size=n),       # same as a
            ("c", "rec_yds"): -x, ("d", "rec_yds"): r.normal(size=n)}               # opposite / independent


def _legs(keys, ps):
    return pd.DataFrame(dict(key=keys, stat="rec_yds", p=ps))


def test_joint_uses_shared_trials_not_independence():
    t = _trials()
    same, ind, ok = PD.joint_p(t, _legs(["a", "b"], [0.7, 0.6]))
    assert ok and abs(same - 0.6) < 0.01 and abs(ind - 0.42) < 1e-9       # perfectly correlated: min(p)
    opp, _, _ = PD.joint_p(t, _legs(["a", "c"], [0.7, 0.6]))
    assert abs(opp - 0.3) < 0.01                                          # opposite: p1 + p2 - 1
    free, _, _ = PD.joint_p(t, _legs(["a", "d"], [0.7, 0.6]))
    assert abs(free - 0.42) < 0.015                                       # independent: product


def test_missing_player_falls_back_to_independence():
    p, ind, ok = PD.joint_p(_trials(), _legs(["a", "zz"], [0.7, 0.5]))
    assert not ok and abs(p - 0.35) < 0.01


def _cands(game):
    rows = []
    for pl, key in (("A", "a"), ("B", "b"), ("C", "c"), ("D", "d")):
        for am, p in ((-200, 0.66), (-120, 0.55)):
            rows.append(dict(game=game, player=pl, key=key, stat="rec_yds", label="x", american=am, p=p, action="AGREE"))
    return pd.DataFrame(rows)


def test_best_pod_prefers_correlated_pair_and_assemble_is_disjoint():
    t = _trials()
    pod = PD.best_pod(_cands("2026_01_X_Y"), t, 2, 2.0, 0.55)
    assert set(pod["legs"].player) == {"A", "B"}            # perfectly correlated pair has the best joint chance
    pods = {f"2026_01_G{i}_H": {"2": PD.best_pod(_cands(f"2026_01_G{i}_H"), t, 2, 2.0, 0.55),
                                "1": PD.best_pod(_cands(f"2026_01_G{i}_H"), t, 1, 1.4, 0.55)} for i in range(7)}
    s222 = PD.assemble(pods, "pods_222")
    assert len(s222) == 2 and all(len(s["legs"]) == 6 for s in s222)
    assert not set(s222[0]["games"]) & set(s222[1]["games"])
    s221 = PD.assemble(pods, "pods_221")
    assert all(len(s["legs"]) == 5 and len(set(s["games"])) == 3 for s in s221)
