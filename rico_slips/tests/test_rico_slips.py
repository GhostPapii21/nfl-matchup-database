import math

import pandas as pd
import pytest

from rico_slips.boxscore import norm_name, player_stats
from rico_slips.common import action, dec, gap_rel, p_read, to_american
from rico_slips.generate import best_block, slip_summary
from rico_slips.td_model import probs
from rico_slips.analyze import settle


def test_norm_name():
    assert norm_name("Ollie Gordon II") == norm_name("Ollie Gordon") == "olliegordon"
    assert norm_name("Michael Pittman Jr.") == "michaelpittman"


def test_odds_roundtrip():
    assert dec(-200) == pytest.approx(1.5)
    assert dec(150) == pytest.approx(2.5)
    assert to_american(2.5) == 150 and to_american(1.5) == -200


def test_action_thresholds():
    assert action(gap_rel(69, 57.5)) == "STEP_UP"   # +11.5 / 57.5 = +20%
    assert action(gap_rel(60, 57.5)) == "AGREE"
    assert action(0.15) == "STEP_UP" and action(-0.15) == "FADE" and action(None) == "NO_READ"


def test_p_read_monotone_in_gap():
    assert p_read(0.6, 0.3) > p_read(0.6, 0.0) > p_read(0.6, -0.3)
    # with no gap the read shades the FanDuel break-even down (alt rungs overpriced)
    assert p_read(0.6, None) < 0.6


def test_td_probs_consistent():
    p = probs(0.7, 0.47, cal=(0.0, 1.0))
    assert p["p_anytime"] == pytest.approx(1 - math.exp(-0.7))
    assert p["p_2plus"] < p["p_anytime"] and p["p_1h"] < p["p_anytime"]


def test_player_stats_and_1h_td():
    summ = {"boxscore": {"players": [{"team": {"abbreviation": "TB"}, "statistics": [
        {"name": "rushing", "keys": ["rushingAttempts", "rushingYards", "yardsPerRushAttempt", "rushingTouchdowns", "longRushing"],
         "athletes": [{"athlete": {"displayName": "Bucky Irving"}, "stats": ["20", "85", "4.2", "0", "15"]}]},
        {"name": "receiving", "keys": ["receptions", "receivingYards", "yardsPerReception", "receivingTouchdowns", "longReception", "receivingTargets"],
         "athletes": [{"athlete": {"displayName": "Bucky Irving"}, "stats": ["3", "20", "6.7", "1", "16", "4"]}]}]}]},
        "scoringPlays": [{"scoringType": {"abbreviation": "TD"}, "period": {"number": 2},
                          "text": "Bucky Irving 16 Yd pass from Baker Mayfield (Kick)"}]}
    s = player_stats(summ)["buckyirving"]
    assert s["rush_rec_yds"] == 105 and s["td"] == 1 and s["td_1h"] == 1 and s["receptions"] == 3


def _leg(**kw):
    base = dict(screen_status="pending", market="rush_yds", player="A B", line=60.0, side="over")
    base.update(kw)
    return pd.Series(base)


def test_settle_rules():
    st = {"ab": {"rush_yds": 59, "td": 0, "receptions": 1}}
    assert settle(_leg(), st, True) == ("miss", 59)
    assert settle(_leg(), st, False) == ("pending", 59)
    assert settle(_leg(market="receptions", line=3.5, side="under"), st, True) == ("hit", 1)
    assert settle(_leg(screen_status="void_injury"), st, True)[0] == "void_injury"


def test_best_block_hits_target_and_one_leg_per_player():
    rows = []
    for pl, ps in (("P1", [(-500, .82), (-150, .58), (150, .38)]), ("P2", [(-400, .78), (-120, .52)]),
                   ("P3", [(-300, .74), (110, .45)]), ("P4", [(-600, .85), (-200, .65)]), ("P5", [(-250, .70)])):
        for am, p in ps:
            rows.append(dict(player=pl, american=am, p=p, action="AGREE", validated=True, rung_vs_line=0))
    c = pd.DataFrame(rows)
    b = best_block(c, 4, 250, 0.4, set())
    assert len(b) == 4 and b.player.nunique() == 4
    assert slip_summary(b)["price_if_independent"] >= 240   # bucket rounding tolerance
    # FADE legs are never used
    c.loc[c.player == "P4", "action"] = "FADE"
    assert "P4" not in set(best_block(c, 4, 250, 0.4, set()).player)
