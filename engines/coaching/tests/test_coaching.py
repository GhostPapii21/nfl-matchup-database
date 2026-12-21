import numpy as np
import pandas as pd

from engines.coaching.profiles import fit_rates, predict


def _rows(n_coach_plays, rate, coach="A", date="2026-10-01"):
    rng = np.random.default_rng(0)
    return pd.DataFrame({"game_id": "g", "game_date": date, "season": 2026, "week": 5, "coach": coach,
                         "posteam": "X", "bucket": "1", "y": (rng.random(n_coach_plays) < rate).astype(float),
                         "team_season": "X_2026"})


def test_effect_shrinks_with_small_samples_and_uses_only_past():
    league = _rows(5000, 0.5, coach="L")
    small = _rows(10, 0.9, coach="A")
    big = _rows(2000, 0.9, coach="B")
    future = _rows(2000, 0.0, coach="A", date="2026-12-01")
    rows = pd.concat([league, small, big, future], ignore_index=True)
    lg, gr, eff = fit_rates(rows, "2026-11-01", prior_w=60)
    assert 0 < eff.effect["A"] < eff.effect["B"]           # small sample shrunk harder
    assert eff.loc["A", "n"] == 10                          # the future rows were not used
    p = predict(pd.DataFrame({"bucket": ["1"], "coach": ["B"]}), lg, gr, eff)
    assert 0.8 < p[0] < 0.95


def test_profile_never_claims_intent():
    from engines.coaching import profiles
    src = open(profiles.__file__).read()
    assert '"speculative_intent": []' in src
