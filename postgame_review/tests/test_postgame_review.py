"""Unit tests that need no data files: math, leakage guards, decision EV."""
import numpy as np
import pandas as pd

from postgame_review import decide as DC
from postgame_review import features as FE
from postgame_review import grade as GR
from postgame_review import learn as L


def test_p_ge_and_quantiles():
    q = np.linspace(0, 100, 605)
    assert abs(GR.q_at(q, .5) - 50) < 1e-9
    assert abs(GR.p_ge(q, 49.5) - 0.505) < 0.01
    assert GR.p_ge(q, 200) == 0.0


def test_sum_grid_mean_adds():
    a, b = np.linspace(0, 10, 605), np.linspace(0, 20, 605)
    s = GR._sum_grid(a, b)
    assert abs(s.mean() - 15) < 0.3


def test_shrunk_prior_never_sees_same_or_later_week():
    df = pd.DataFrame({"player_id": ["a"] * 4, "market": ["m"] * 4, "ord": [1, 2, 2, 3], "y": [1.0, 100.0, 100.0, 5.0]})
    out = FE._shrunk_prior(df, ["player_id", "market"], "y", 0.0)
    v = dict(zip(df.ord, out.v))
    assert np.isnan(v[1]) or v[1] == 0           # nothing before week 1
    assert v[2] == 1.0                            # week 2 sees only week 1, not its own rows
    assert abs(v[3] - 67.0) < 1e-9                # week 3 sees weeks 1-2


def _toy(n_weeks=6, per=80, seed=0):
    r = np.random.default_rng(seed)
    rows = []
    for w in range(1, n_weeks + 1):
        for i in range(per):
            x = r.normal()
            rows.append(dict(market="rec_yds", ord=w, y=0.3 * x + r.normal(0, .1), **{c: 0.0 for c in L.feature_cols()}))
            rows[-1]["f_line_gap"] = x
    return pd.DataFrame(rows)


def test_walk_forward_ignores_future_rows():
    F = _toy()
    a, _ = L.walk_forward(F, markets=["rec_yds"])
    G = F.copy()
    G.loc[G.ord == 6, "y"] = 999.0                # corrupt the last week's outcomes
    b, _ = L.walk_forward(G, markets=["rec_yds"])
    m = F.ord <= 6
    assert np.allclose(a.adj[m], b.adj[m])        # no week's prediction used its own or later outcomes
    assert (a.adj[F.ord <= 2] == 0).all()         # not enough history yet -> no correction


def test_walk_forward_learns_signal():
    F = _toy()
    a, _ = L.walk_forward(F, markets=["rec_yds"])
    late = a[a.ord == 6]
    assert np.corrcoef(late.adj, late.f_line_gap)[0, 1] > .9


def test_decide_ev_math_and_pass():
    W = pd.DataFrame([dict(season=2026, week=10, game_id="g", player_id="p", team="T", opp="O", market="rec_yds",
                           line=49.5, over_price=-110, under_price=-110, proj_med=50.0, adj=0.0, actual=60.0)])
    Q = {0: np.linspace(0, 100, 605)}
    lad = pd.DataFrame([dict(game_id="g", player_id="p", mk="rec_yds", line=69.5, american=200)])
    d = DC.decide(W, Q, lad, ev_min=0.05)
    # P(>=70) ~ 0.3 -> EV = 0.3*3-1 < 0; main sides ~ coin flips at -110 -> negative EV -> PASS
    assert d.action.iloc[0] == "PASS"
    lad2 = lad.assign(american=400)  # EV = 0.3*5-1 = +0.5
    d2 = DC.decide(W, Q, lad2, ev_min=0.05)
    assert d2.action.iloc[0] == "STEP_UP" and d2.win.iloc[0] == 0.0
    assert abs(DC.dec(-110) - 1.909) < 1e-3
