import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
import pandas as pd

from engines.matchup12.opportunity_explosive import (
    KEY, Z, cached_features, native_features, export_native, unique)


class TestOpportunityExplosive(unittest.TestCase):
    def setUp(self):
        self.card = pd.DataFrame([dict(season=2026, week=15, game_id="g15", team="A", player_id="p",
                                      opp="D", pos="WR", qb_id="q", name="player", exp_targets=6.,
                                      exp_carries=0., qb_epa_rel=.1, opp_blitz_rate=.25)])
        self.hist = pd.DataFrame([dict(season=2026, week=w, game_id=f"g{w}", team="A", player_id="p",
                                     opp="D", pos="WR", targets_game=5, expl_game=1,
                                     rec_yds=50, carries_game=0, rush_yds=0, **{z: 5 if z=="z6" else 0 for z in Z})
                                  for w in range(3,10)])
        self.targets = pd.DataFrame([dict(week=10, zone=6, yds=35 if i % 5 == 0 else 10,
                                          complete_pass=1, posteam="A", defteam="D", passer_player_id="q",
                                          receiver_player_id="p" if i % 2 == 0 else "other", pos="WR")
                                     for i in range(100)])
        self.db = pd.DataFrame([dict(week=10, posteam="A", defteam="D", passer_player_id="q",
                                     receiver_player_id="p" if i % 2 == 0 else "other", n_blitzers=1 if i < 40 else 0,
                                     pass_attempt=1, sack=0) for i in range(100)])
        self.drives = pd.DataFrame([dict(week=10, posteam="A", plays=5)])
        self.rush = pd.DataFrame([dict(week=10, rusher_player_id="r", defteam="D", rushing_yards=8, pos="RB")])

    def native(self, targets=None, db=None, drives=None, rush=None, card=None):
        return native_features(self.card if card is None else card,
                               self.targets if targets is None else targets,
                               self.db if db is None else db,
                               self.drives if drives is None else drives,
                               self.rush if rush is None else rush).iloc[0]

    def test_cached_chronology(self):
        a = cached_features(self.card, self.hist)
        future = self.hist.iloc[:1].assign(week=15, game_id="g15", expl_game=999, rec_yds=9999)
        b = cached_features(self.card, pd.concat([self.hist, future]))
        pd.testing.assert_frame_equal(a, b)

    def test_proxy_distinguishes_missing_30(self):
        a = cached_features(self.card, self.hist).iloc[0]
        self.assertTrue(np.isfinite(a.ox_expected_20))
        self.assertTrue(np.isnan(a.ox_expected_30))
        self.assertEqual(a.ox_source, "cached_prior_game_proxy")

    def test_duplicate_refusal(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            unique(pd.concat([self.card, self.card]))

    def test_native_nested_and_expected_count(self):
        a = self.native()
        self.assertGreater(a.ox_p20_per_target, 0)
        self.assertLessEqual(a.ox_p30_per_target, a.ox_p20_per_target)
        self.assertAlmostEqual(a.ox_expected_20, a.exp_targets * a.ox_p20_per_target)
        self.assertEqual(a.exp_targets, 6.)
        self.assertEqual(a.ox_expected_rush_20, 0)

    def test_native_no_same_week(self):
        a = self.native()
        t = pd.concat([self.targets, self.targets.assign(week=15, yds=1000)])
        db = pd.concat([self.db, self.db.assign(week=15, sack=1)])
        dr = pd.concat([self.drives, self.drives.assign(week=15, plays=999)])
        ru = pd.concat([self.rush, self.rush.assign(week=15, rushing_yards=999)])
        pd.testing.assert_series_equal(a, self.native(t, db, dr, ru))

    def test_unknown_blitz_not_nonblitz(self):
        a = self.native(db=self.db.assign(n_blitzers=np.nan))
        self.assertEqual(a.ox_qb_charted, 0)
        self.assertTrue(np.isnan(a.ox_qb_target_rate))
        self.assertTrue(np.isnan(a.ox_blitz_target_share))

    def test_missing_qb_stays_missing(self):
        a = self.native(card=self.card.assign(qb_id="unseen"))
        self.assertTrue(np.isnan(a.ox_expected_20))
        self.assertTrue(np.isnan(a.ox_qb_target_share))

    def test_no_opponent_history_stays_missing(self):
        a = self.native(card=self.card.assign(opp="UNSEEN"))
        self.assertTrue(np.isnan(a.ox_expected_20))
        self.assertEqual(a.ox_def_target_sample, 0)

    def test_qb_pressure_response_and_target_share(self):
        a = self.native()
        self.assertAlmostEqual(a.ox_qb_target_rate, 1.0)
        self.assertAlmostEqual(a.ox_qb_target_share, .5)
        self.assertAlmostEqual(a.ox_blitz_target_share, .5)
        self.assertEqual(a.ox_qb_blitz_charted, 40)

    def test_rb_rush_and_receive_not_interchanged(self):
        a = self.native(card=self.card.assign(pos="RB", player_id="r", exp_carries=14.))
        # No RB target history; do not invent receiving explosives.
        self.assertTrue(np.isnan(a.ox_expected_20))
        self.assertEqual(a.ox_rush_expected_yards, 14 * 8)

    def test_native_export_is_read_only_and_exclusive(self):
        x = native_features(self.card, self.targets, self.db, self.drives, self.rush)
        with TemporaryDirectory() as d, patch("engines.matchup12.opportunity_explosive.from_repo", return_value=x):
            p = Path(d) / "research.csv"
            export_native(self.card, 2026, p)
            y = pd.read_csv(p)
            self.assertFalse(bool(y.projection_ready.iloc[0]))
            self.assertEqual(y.production_weight.iloc[0], 0)
            with self.assertRaises(FileExistsError):
                export_native(self.card, 2026, p)


if __name__ == "__main__":
    unittest.main()
