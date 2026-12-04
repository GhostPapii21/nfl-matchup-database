import unittest
from engines.rb_research import build, projection

class RBResearchTest(unittest.TestCase):
    def test_window_zero_and_future(self):
        plays=[dict(game_id=str(i),play_id="1",game_date=f"2026-10-{i:02}",team="A",opponent="B",kind="carry",player_id="x",yards=4,final=True) for i in range(1,16)]
        census=[dict(player_id=p,team="A",position="RB") for p in ("x","y")]
        cards=build(plays,census,{("14","y"):"played"},"2026-10-15")
        self.assertEqual(len(cards),2)
        self.assertEqual(len(cards[0]["history"]),12)
        self.assertEqual(cards[0]["summary"]["carries"],12)
        self.assertEqual(cards[1]["summary"]["played"],1)
        self.assertEqual(cards[1]["summary"]["carries"],0)
        self.assertEqual(cards[1]["summary"]["unknown"],11)
        self.assertEqual(cards[1]["summary"]["ypc"],None)
    def test_duplicate(self):
        p=dict(game_id="1",play_id="1",game_date="2026-10-01",team="A",opponent="B",kind="carry",player_id="x",yards=4,final=True)
        with self.assertRaises(ValueError):
            build([p,dict(p,yards=5)],[],{},"2026-10-02")
    def test_projection_joint(self):
        d=dict(carries=[20,5],targets=[2,8],receptions=[2,6],rush_yards=[100,10],rec_yards=[10,90],rush_td=[1,0],rec_td=[0,1],explosive_runs=[1,0])
        r=projection(d)["markets"]
        self.assertEqual(r["combined_yards"]["gte"]["100"],1)
        self.assertEqual(r["rush_yards"]["gte"]["100"],.5)
        self.assertEqual(r["any_td"]["gte"]["1"],1)
        d["receptions"]=[3,6]
        with self.assertRaises(ValueError): projection(d)
