"""Tests for evidence adapter; no network or filesystem fixture mutation."""
import json
import unittest
from unittest.mock import patch
from tools.dual_board_data import build_payload, LANES, ZONES

def fixture():
    g=dict(game_id="2026_16_HOU_PHI",season=2026,week=16,home="PHI",away="HOU",date="2026-12-24",kickoff_et="20:15",listed_qbs={"HOU":"A QB","PHI":"B QB"})
    def side(t,o,num):
        pid=f"00-{num:07}"
        return dict(offense=t,defense=o,qb={"player":g["listed_qbs"][t]},quarterbacks=[],roles={"receivers":[dict(player_id=pid,player="Test",pos="RB",targets=12,receptions=12,yards=12,games=7)],"rushers":[dict(player_id=pid,player="Test",pos="RB",rush_attempts_official=7,rushing_yards_official=7,games=7)]},visual={"receivers":{pid:{"targets":{"cells":[dict(depth=d,lane=l,targets=1,catches=1,yards=1) for d,l in sorted(ZONES)]}}},"rushers":{pid:{"runs":{"cells":[dict(direction=l,carries=1,yards=1) for l in LANES]}}}})
    return dict(game=g,board_built_utc="2026-12-22T20:00:00Z",result=None,sources={"pbp":{"retrieved_utc":"2026-12-22T19:00:00Z"}},teams={"HOU":{},"PHI":{}},sides={"HOU_vs_PHI":side("HOU","PHI",1),"PHI_vs_HOU":side("PHI","HOU",2)})
def run(d,cutoff=None):
    with patch("pathlib.Path.read_bytes",return_value=json.dumps(d).encode()):
        return build_payload("fixture.json",cutoff)
class ContractTests(unittest.TestCase):
    def test_two_directions(self):
        p=run(fixture())
        self.assertEqual(set(p["teams"]),{"HOU","PHI"})
        self.assertEqual(len(p["players"]),2)
        self.assertEqual(p["teams"]["PHI"]["defense"]["offense"],"HOU")
        self.assertEqual(p["players"]["00-0000001"]["receiving_zones"]["status"],"reconciled_dashboard")
        self.assertEqual(p["players"]["00-0000001"]["rushing_lanes"]["status"],"reconciled_dashboard")
        self.assertTrue(p["research_only"]);self.assertFalse(p["projection_ready"])
    def test_missing_not_zero(self):
        d=fixture();d["sides"]["HOU_vs_PHI"]["visual"]["rushers"]={}
        self.assertIsNone(run(d)["players"]["00-0000001"]["rushing_lanes"]["cells"])
    def test_unreconciled(self):
        d=fixture();d["sides"]["HOU_vs_PHI"]["roles"]["receivers"][0]["yards"]=15
        self.assertIsNone(run(d)["players"]["00-0000001"]["receiving_zones"]["cells"])
    def test_future_source(self):
        d=fixture();d["sources"]["pbp"]["retrieved_utc"]="2026-12-23T00:00:00Z"
        with self.assertRaises(ValueError):run(d)
    def test_postgame(self):
        d=fixture();d["result"]={"home":20}
        with self.assertRaises(ValueError):run(d)
    def test_after_kickoff(self):
        with self.assertRaises(ValueError):run(fixture(),"2026-12-25T01:15:00Z")
    def test_wrong_game(self):
        d=fixture();d["game"]["game_id"]="2026_16_PHI_HOU"
        with self.assertRaises(ValueError):run(d)
    def test_old_board(self):
        p=run(fixture(),"2026-12-24T20:00:00Z")
        self.assertTrue(any(x["field"]=="freshness" and x["required"] for x in p["missing_data"]))
    def test_qb_conflict(self):
        d=fixture();d["sides"]["PHI_vs_HOU"]["quarterbacks"]=[{"player":"B.QB","player_id":"00-0000003"},{"player":"C.QB","player_id":"00-0000004"}]
        d["sides"]["PHI_vs_HOU"]["offense_injuries"]=[{"player":"B QB","position":"QB","espn":"Doubtful","next_up":"C QB"}]
        p=run(d)
        self.assertEqual(p["qb_decisions"]["PHI"]["status"],"conflict")
        self.assertEqual(p["qb_decisions"]["PHI"]["candidate_id"],"00-0000004")
if __name__=="__main__":unittest.main()

