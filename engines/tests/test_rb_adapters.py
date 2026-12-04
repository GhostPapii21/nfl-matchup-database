import unittest
from engines.rb_research import build
from engines.rb_research_adapters import normalize,census,enrich,relative_tails

class AdapterTests(unittest.TestCase):
    def play(self,**kw):
        p=dict(game_id='g',play_id=1,game_date='2026-10-01',season_type='REG',posteam='A',defteam='B',play_type='run',rush_attempt=1,qb_scramble=0,qb_kneel=0,rusher_player_id='p',rushing_yards=5)
        p.update(kw);return p
    def test_filters(self):
        rows=[self.play(),self.play(play_id=2,qb_scramble=1),self.play(play_id=3,qb_kneel=1),self.play(play_id=4,game_date='2026-10-02'),self.play(play_id=5,two_point_attempt=1)]
        self.assertEqual(len(normalize(rows,{'g'},'2026-10-02')),1)
    def test_census(self):
        r=dict(season=2026,week=13,position='RB',gsis_id='p',team='A')
        self.assertEqual(census([r],season=2026,week=13)[0]['player_id'],'p')
        with self.assertRaises(ValueError): census([r],season=2026,week=12)
    def test_missing_and_rates(self):
        cards=build(normalize([self.play()],{'g'},'2026-10-02'),[dict(player_id='p',team='A',position='RB')],{},'2026-10-02')
        enrich(cards,{},dict(ypc=4,explosive_run_rate=.1,ypt=5))
        self.assertIsNone(cards[0]['history'][0]['route_share'])
        self.assertEqual(cards[0]['archetype']['ability_tier'],'U')
        self.assertEqual(cards[0]['defense_splits']['unknown']['yards_per_20_carries'],100)
        enrich(cards,{('g','p'):dict(offense_snaps=20,team_offense_snaps=40,routes=10,dropbacks=20)},dict(ypc=4,explosive_run_rate=.1,ypt=5))
        self.assertEqual(cards[0]['history'][0]['snap_share'],.5)
    def test_relative(self):
        self.assertEqual(relative_tails([45,46,55,56],35.5),{'10':.75,'20':.25})
    def test_missing_denominator(self):
        cards=build(normalize([self.play()],{'g'},'2026-10-02'),[dict(player_id='p',team='A',position='RB')],{},'2026-10-02')
        enrich(cards,{('g','p'):dict(routes=5)},dict(ypc=4,explosive_run_rate=.1,ypt=5))
        self.assertIsNone(cards[0]['history'][0]['route_share'])
if __name__=='__main__': unittest.main()
