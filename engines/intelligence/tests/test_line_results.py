"""Player lines against results: the right line, the right result, and nothing from the future in a pre_ column."""
import json

import numpy as np
import pandas as pd
import pytest

from engines.intelligence import line_results as L

KO = "2026-10-04T17:00:00Z"


def quote(line, over, under, snap="2026-10-04T16:00:00Z", book="fanduel", player="A Back", market="player_rushing_yards"):
    b = dict(game_id="2026_04_AA_BB", season=2026, week=4, kickoff_utc=KO, book=book, market=market, player=player, line=line, snapshot_utc=snap)
    return [b | {"selection": "over", "american": over}, b | {"selection": "under", "american": under}]


def test_closing_takes_the_last_pregame_line_the_first_book_and_the_even_rung():
    q = pd.DataFrame([*quote(50.5, -110, -110, "2026-10-04T10:00:00Z"), *quote(55.5, -112, -108), *quote(75.5, 300, -400),
                      *quote(99.5, -110, -110, "2026-10-04T17:00:00Z"), *quote(54.5, -110, -110, "2026-10-04T16:30:00Z", "draftkings")])
    d = L.closing(q)
    assert len(d) == 1 and (d.line[0], d.book[0]) == (55.5, "fanduel")          # not the live line, the alternate rung or the other book
    assert L.closing(pd.DataFrame(quote(50.5, -110, -110)[:1])).empty             # one side alone is not a main line


def test_saved_quotes_ignores_a_file_captured_after_kickoff(tmp_path):
    d = tmp_path / "pregame/direct_lines"
    (d / "near_ko").mkdir(parents=True)
    row = {"book": "fanduel", "market": "rushing_yards", "player": "A Back", "line": 50.5, "american": -110}
    doc = lambda t: json.dumps({"retrieved_utc": t, "rows": [row | {"side": "Over"}, row | {"side": "Under"}, row | {"side": "Over", "market": "alt_rushing_yards", "line": 80}]})
    (d / "2026_04_AA_BB.json").write_text(doc("2026-10-04T18:00:00+00:00"))
    assert L.closing(L.saved_quotes({"2026_04_AA_BB": KO}, tmp_path)).empty
    (d / "near_ko/2026_04_AA_BB.json").write_text(doc("2026-10-04T15:00:00+00:00"))
    assert L.closing(L.saved_quotes({"2026_04_AA_BB": KO}, tmp_path)).line.tolist() == [50.5]


def test_saved_lines_are_never_dropped_or_replaced_by_an_older_one():
    a, b = L.closing(pd.DataFrame(quote(55.5, -110, -110))), L.closing(pd.DataFrame(quote(50.5, -110, -110, "2026-10-04T09:00:00Z")))
    assert L.merge_lines(a, b).line.tolist() == [55.5] == L.merge_lines(b, a).line.tolist()
    assert L.merge_lines(a, None).equals(a)


@pytest.mark.parametrize("args,want", [(("UNDER", 2, 2), ""), (("OVER", 1.3, 1), "MORE_VOLUME"), (("OVER", 1, 1.3), "MORE_PER_TOUCH"),
                                       (("OVER", 1.3, 1.3), "BOTH"), (("OVER", .9, 1), "NORMAL_GAME"), (("OVER", np.nan, 1), "NO_HISTORY")])
def test_why(args, want):
    assert L.why(*args) == want


class Hist:
    pos = {"rb": "RB", "idle": "RB", "x": "RB"}

    def __init__(self, last=100.0):
        g = [(w, f"2026_{w:02d}_AA_BB") for w in range(1, 6)]
        yds = [40.0, 50.0, 60.0, 70.0, last]
        zero = dict(targets=0.0, receptions=0.0, rec_yds=0.0, pass_att=0.0, pass_yds=0.0)
        self.players = pd.DataFrame([dict(game_id=i, season=2026, week=w, team="AA", opp="BB", player_id="rb", name="A.Back", pos="RB", carries=10.0 if w < 5 else 20.0, rush_yds=y, rush_rec_yds=y, **zero) for (w, i), y in zip(g, yds)])
        self.teams = pd.DataFrame([dict(game_id=i, season=2026, week=w, team=t, opp=o, home=t == "BB", spread=s * 3.0, total=45.0, margin=s * 7.0, att=30, tgt=28, car=25, wind=0, wet=False) for w, i in g for t, o, s in (("AA", "BB", 1), ("BB", "AA", -1))])
        self.plays = pd.DataFrame([dict(game_id=i, season=2026, posteam=t, score_differential=s) for _, i in g for t, s in (("AA", 1), ("BB", -1))])


def lines(names=("A Back", "Idle Man", "Gone Man", "Nobody")):
    return pd.DataFrame([dict(game_id="2026_05_AA_BB", market="rush_yds", player=n, season=2026, week=5, kickoff_utc=KO, book="fanduel", line=55.5, over=-110, under=-110, snapshot_utc=KO) for n in names])


IDS = {(2026, "AA", "aback"): "rb", (2026, "AA", "idleman"): "idle", (2026, "AA", "goneman"): "x"}
SNAPS = {("2026_05_AA_BB", "AA"): {"rb", "idle"}}


def test_grade_results_and_the_environment():
    r, left = L.grade(lines(), Hist(), IDS, SNAPS)
    r = r.set_index("player")
    assert left == {"lines": 4, "player_not_matched": 1, "did_not_play_or_unknown": 1, "graded": 2}      # a player who sat out is no loss
    a = r.loc["A Back"]
    assert (a.result, a.actual, a.why, a.got_volume) == ("OVER", 100.0, "MORE_VOLUME" if a.got_efficiency_vs_avg < 1.15 else "BOTH", 20.0)
    assert (a.pre_avg_stat, a.pre_avg_volume, a.pre_last3_volume, a.pre_spread, a.pre_team_points, a.got_margin, a.got_share_ahead) == (55.0, 10.0, 10.0, 3.0, 24.0, 7.0, 1.0)
    assert (r.loc["Idle Man", "result"], r.loc["Idle Man", "actual"]) == ("UNDER", 0.0)                  # played, never touched the ball


def test_nothing_known_before_kickoff_moves_when_the_game_itself_changes():
    a, b = (L.grade(lines(("A Back",)), Hist(y), IDS, SNAPS)[0] for y in (100.0, 3.0))
    pre = [c for c in a if c.startswith("pre_")]
    assert len(pre) >= 12 and a[pre].equals(b[pre]) and a.result[0] != b.result[0]


def table(rate, n=2000, seed=0):
    """Lines where a home player beats his line at rate[season], everyone else half the time."""
    g, out = np.random.default_rng(seed), []
    for s in (2024, 2025, 2026):
        home = np.arange(n) % 2 == 0
        y = g.random(n) < np.where(home, rate[s], .5)
        out.append(pd.DataFrame(dict(season=s, week=9, game_id=[f"{s}_{i // 10}" for i in range(n)], market="rush_yds", pos="RB", pre_home=home, result=np.where(y, "OVER", "UNDER"))))
    d = pd.concat(out, ignore_index=True)
    for c in ("pre_total", "pre_defense_rank", "pre_trend", "pre_spread", "pre_line_vs_avg", "pre_team_points", "pre_wind", "pre_teammates_out"):
        d[c] = np.nan
    return d


@pytest.mark.parametrize("rate,want", [({2024: .7, 2025: .7, 2026: .7}, "HELD"), ({2024: .7, 2025: .7, 2026: .35}, "DID_NOT_REPEAT"), ({2024: .5, 2025: .5, 2026: .8}, "NO_PATTERN")])
def test_a_pattern_counts_only_when_the_later_season_agrees(rate, want):
    out = L.learn(table(rate))
    assert out["changes_a_forecast"] is False
    s = {p["pattern"]: p["status"] for p in out["patterns"]}
    assert s["home"] == want and s["high total"] == "TOO_FEW"


def test_patterns_use_only_what_is_known_before_kickoff():
    d = table({2024: .5, 2025: .5, 2026: .5})
    assert not [c for c in d if c.startswith("got_")] and L.conditions(d)       # would raise KeyError on a got_ column
