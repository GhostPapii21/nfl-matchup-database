import json

import numpy as np
import pandas as pd
import pytest

from engines.intelligence import reason as R, situations as S


@pytest.mark.parametrize("name,want", [("Marvin Harrison Jr.", "M.Harrison"), ("Jaxon Smith-Njigba", "J.Smith-Njigba"), ("Luther Burden III", "L.Burden"), ("Amon-Ra St. Brown", "A.St. Brown")])
def test_names_match_the_game_book(name, want):
    assert R.short(name) == want


def test_the_game_book_gives_the_box_score():
    b = R.book("2026_16_BUF_DEN")
    assert b["BUF", "J.Cook"]["rush_yds"] == 56 and b["BUF", "J.Cook"]["rush_rec_yds"] == 96 and b["DEN", "P.Bryant"]["targets"] == 11
    assert b["BUF", "D.Knox"]["targets"] == 0                               # a starter with nothing in any table still counts as zero
    assert R.book("2026_16_HOU_PHI")["HOU", "N.Collins"]["rec_yds"] == 8
    assert R.book("2026_16_NOT_YET") is None


def test_a_miss_is_put_down_to_work_or_to_yards():
    row = lambda m, p, lo, hi, y: {"game_id": "2026_16_A_B", "player_id": "1", "player": "X", "market": m, "projection": p, "low": lo, "high": hi, "actual": y, "q50": p, "usual": p, "line": np.nan, "new_qb": 0, "games": 20, "gap": 1, "snap_trend": 0, "spread": 0}
    more = R.explain(pd.DataFrame([row("targets", 5, 2, 9, 12), row("rec_yds", 40, 10, 70, 96)]))
    deep = R.explain(pd.DataFrame([row("targets", 5, 2, 9, 5), row("rec_yds", 40, 10, 70, 96)]))
    assert [m["cause"] for m in more if m["market"] == "rec_yds"] == ["chances"] and [m["cause"] for m in deep] == ["yards per chance"]


def past(effect, n=400):
    rng, out = np.random.default_rng(1), []
    for s in (2025, 2026):
        for i in range(n):
            hot = i % 2 == 0
            q = 40.0
            out.append({"game_id": f"{s}_{i // 4}", "season": s, "market": "rec_yds", "q50": q, "usual": 40.0, "line": 60.0 if hot else 40.0, "actual": q + rng.normal(effect if hot else 0, 10), "new_qb": 0, "games": 20, "gap": 1, "snap_trend": 0.0, "spread": 0})
    return pd.DataFrame(out)


MISS = [{"player": "X", "game_id": "2026_16_A_B", "market": "rec_yds", "side": "more", "known_before": ["the line was 1.2 times our number or more"]}]


@pytest.mark.parametrize("effect,verdict", [(8, "HELD"), (0, "REJECTED")])
def test_an_idea_from_a_miss_must_hold_in_both_seasons(effect, verdict):
    assert [i["verdict"] for i in R.wonder(MISS, past(effect), [], "now")] == [verdict]


def test_an_idea_is_asked_once():
    first = R.wonder(MISS, past(0), [], "now")
    assert R.wonder(MISS, past(8), first, "later") == []


def test_doubt_adds_words_and_never_changes_a_number():
    r = {"game_id": "g", "player_id": "1", "player": "X", "market": "rec_yds", "projection": 40, "usual": 40, "line": 60, "facts": {"new_qb": 0, "games": 20, "gap": 1, "snap_trend": 0, "spread": 0}}
    before = json.loads(json.dumps(r))
    R.doubt([r], [], [{"id": "the line was 1.2 times our number or more|rec_yds|low", "verdict": "HELD"}])
    assert r["doubt"]["level"] == "HIGH" and {k: v for k, v in r.items() if k != "doubt"} == before


def test_only_games_after_a_lesson_count_as_new():
    q = [{"id": "x", "lesson": "", "from": "", "learned_at": "2026-12-26T00:00:00+00:00", "changes": "", "check": "line_far_above_us", "expect": "above"}]
    d = past(8)
    new = d.head(40).assign(kickoff=[pd.Timestamp("2026-12-25", tz="UTC")] * 20 + [pd.Timestamp("2026-12-27", tz="UTC")] * 20)
    r = R.review(d, d, new, q)[0]
    assert r["since"]["forecasts"] == 10 and r["verdict"] == "HOLDS IN BOTH SEASONS"


def test_a_game_never_looks_at_its_own_week_or_later():
    from engines.intelligence import history as H
    z, near, _ = S.similar(S.frame(H.load()))
    assert all(z.k[j].max() < z.k[i] for i, j in list(near.items())[::50])
