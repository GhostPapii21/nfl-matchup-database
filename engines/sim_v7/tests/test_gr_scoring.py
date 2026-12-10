from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engines.sim_v7 import engine as E, gr_scoring


def _book():
    # NE kicks off to MIN, MIN scores; a DEF TD and PAT under the flipped
    # posteam still belong to the original offense's single replay drive.
    rows = [
        (1, 1, "NE", "kickoff", 0, 0, 0),
        (1, 1, "MIN", "pass", 0, 0, 6),
        (1, 1, "MIN", "extra_point", 0, 0, 7),
        (2, 2, "MIN", "pass", 0, 6, 7),
        (2, 2, "NE", "extra_point", 0, 7, 7),
        (3, 3, "NE", "field_goal", 0, 10, 7),
        (4, 4, "MIN", "run", 0, 10, 13),
        (4, 4, "MIN", "pass", 1, 10, 15),
        (5, 4, "NE", "run", 0, 16, 15),
        (5, 4, "NE", "pass", 1, 16, 15),
        (6, 4, "MIN", "pass", 0, 18, 15),  # safety
        (7, 5, "MIN", "field_goal", 0, 18, 18),
    ]
    # Synthetic overtime row verifies regulation isolation; the game mechanics
    # preceding it are intentionally not used as an overtime schedule test.
    g = pd.DataFrame(rows, columns=["fixed_drive", "qtr", "posteam", "play_type",
                                    "two_point_attempt", "total_home_score", "total_away_score"])
    return g.assign(game_id="sample", home_team="NE", away_team="MIN", home_score=18, away_score=18, pass_attempt=0, sack=0, pass_touchdown=0)


def test_scoring_ledger_keeps_exact_touchdown_try_safety_and_overtime_exclusion():
    assert gr_scoring.score_ledger(_book(), "sample") == {
        1: ("MIN", 7, 0), 2: ("MIN", 0, 7), 3: ("NE", 3, 0),
        4: ("MIN", 8, 0), 5: ("NE", 6, 0), 6: ("MIN", 0, 2),
    }


@pytest.mark.parametrize("mutation, reason", [
    ({"home_score": 99}, "reconcile"),
    ({"total_away_score": 18}, "unsupported"),
])
def test_bad_source_refused(mutation, reason):
    with pytest.raises(ValueError, match=reason):
        gr_scoring.score_ledger(_book().assign(**mutation), "sample")


def test_gr_replay_preserves_integer_state_and_pushes(monkeypatch):
    book = _book()
    monkeypatch.setattr(E.D, "load_pbp", lambda: book)
    monkeypatch.setattr(E, "stat_keys", lambda c: ((c.team + "_QB", "passtd"), (c.team + "_WR", "rectd"), (c.team + "_WR", "tgt"), (c.team + "_WR", "rec")))
    # Each owner must include every one of its scoring drives. Repeat each
    # synthetic game once via a second game ID to make the fallback pool large.
    scoring_pass = ((book.fixed_drive == 1) & (book.play_type == "pass"))
    book.loc[scoring_pass, ["pass_attempt", "pass_touchdown"]] = (1, 1)
    book = pd.concat([book.assign(game_id=str(x)) for x in range(12)], ignore_index=True)
    def ctx(team, owned):
        drives = pd.DataFrame([(str(g), d, 170.0, 0.0, 1 if d < 3 else 2, 7., 0.)
                               for d in owned for g in range(12)],
                              columns=["game_id","fixed_drive","dur","state","half","off_pts","def_pts"])
        drives[team + "_QB|passtd"] = (drives.fixed_drive == 1).astype(int)
        drives[team + "_WR|rectd"] = 0  # touchdown scorer is not modeled
        drives[team + "_WR|tgt"] = 1
        drives[team + "_WR|rec"] = 1
        return SimpleNamespace(team=team, drives=drives, games=pd.DataFrame(), game_ids=[str(g) for g in range(12)])
    contexts = {"MIN": ctx("MIN", [1, 2, 4, 6]), "NE": ctx("NE", [3, 5])}
    profiles = {"MIN": {"opponent_defense": {"pressure_rate": .5}}}
    def run(exact, factor):
        return E.gr_batch(contexts, 500, np.random.default_rng(17), defenses=profiles,
                          lesson_points={"MIN": factor}, exact_scores=exact)
    out = run(True, .97)
    repeat = run(True, 1.08)
    for t in contexts:
        for k in ("pts", "q1", "q2", "q3", "q4"):
            assert out[f"{t}|{k}"].dtype.kind == "i"
            np.testing.assert_array_equal(out[f"{t}|{k}"], repeat[f"{t}|{k}"])
        np.testing.assert_array_equal(out[f"{t}|pts"], sum(out[f"{t}|q{i}"] for i in range(1, 5)))
    for team in contexts:
        assert np.all(out[f"{team}_WR|rec"] <= out[f"{team}_WR|tgt"])
        assert (out[f"{team}_WR|rec"] % 1 == 0).all()
        np.testing.assert_array_equal(out[f"{team}|gr_source_pass_td"],
                                      out[f"{team}_QB|passtd"] + out[f"{team}|gr_unrepresented_passtd"])
        np.testing.assert_array_equal(out[f"{team}|gr_source_pass_td"],
                                      out[f"{team}_WR|rectd"] + out[f"{team}|gr_unrepresented_rectd"])
    assert out["MIN|gr_unrepresented_rectd"].sum() > 0
    assert (run(False, .97)["MIN|pts"] % 1 != 0).any()
    total = out["MIN|pts"] + out["NE|pts"]
    spread = out["NE|pts"] - out["MIN|pts"]
    for v in (total, spread):
        line = int(np.bincount(v - v.min()).argmax() + v.min())
        result = E.line_probs(v, [{"line": line, "book": "test"}])[0]
        assert result["p_push"] == pytest.approx((v == line).mean(), abs=1e-5)
        assert result["p_push"] > 0
    H = out["NE|q1"] + out["NE|q2"] - out["MIN|q1"] - out["MIN|q2"]
    masks = E.classify(H, spread, include_residual=True)
    assert np.all(np.sum(list(masks.values()), axis=0) == 1)
