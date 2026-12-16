from types import SimpleNamespace

import numpy as np
import pandas as pd

from engines.sim_v7.gr_workload import reallocate_replay


def test_removed_targets_reallocate_without_creating_opportunities():
    ctx = SimpleNamespace(
        team="SF",
        players=pd.DataFrame({"gsis": ["qb", "a", "b"], "role": ["QB", "SKILL", "SKILL"]}),
        pgame=pd.DataFrame({"gsis": ["qb", "a", "b"], "tgt": [0, 30, 20], "car": [5, 0, 0]}),
        games=pd.DataFrame({"pa": [100], "ra": [20]}),
        rec_yards={"a": np.array([8.]), "b": np.array([10.])},
    )
    n = 20000
    out = {"qb|att": np.full(n, 100), "qb|cmp": np.full(n, 70), "qb|passtd": np.full(n, 5)}
    reallocate_replay(out, ctx, np.full(n, 20), {}, np.random.default_rng(1), removed={"target": 30})
    a, b, other = out["a|tgt"], out["b|tgt"], out["SF|other_targets"]
    assert np.all(a + b + other == 100)
    assert np.all(out["a|rec"] <= a)
    assert np.all(out["b|rec"] <= b)
    assert abs(a.mean() - 100 * 30 / 70) < 0.2
    assert abs(b.mean() - 100 * 20 / 70) < 0.2
    assert np.all(out["a|rectd"] <= out["a|rec"])
