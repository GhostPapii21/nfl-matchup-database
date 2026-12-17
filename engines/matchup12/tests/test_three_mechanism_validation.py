import unittest

import numpy as np
import pandas as pd

from engines.matchup12.three_mechanism_validation import (
    A, B, C, ARCH, build_features, conditioned_delta, profile_map,
)


def data():
    rows = []
    # Two low-volume games under q and two normal games. A future QB switch and
    # future stat increases must never affect the current research features.
    for w, nt in ((5, 20), (6, 20), (7, 32), (8, 32), (9, 40), (10, 99)):
        for pid, target in (("p", 8), ("other", nt-8)):
            rows.append(dict(season=2026, week=w, game_id=f"g{w}", team="A", opp="D",
                             player_id=pid, pos="WR", qb_id="q" if w < 9 else "future_q",
                             targets_game=target, expl_game=1 if pid == "p" else 0,
                             rec_yds=target*7, exp_targets=6., opp_blitz_rate=.36 if w < 7 else .2))
    return pd.DataFrame(rows)


def profiles(d):
    p = d[["season", "week", "team", "player_id", "pos"]].rename(columns={"week":"asof_week"})
    p = p.assign(last_week_played=p.asof_week-1, projection_ready=False, production_weight=0.,
                 tgt=30, catchable_rate=.75)
    for name in set(sum(ARCH.values(), [])):
        p["A_" + name] = .2
        p["A_" + name + "_status"] = "non_member"
    p["A_deep_threat"] = .7
    p["A_deep_threat_status"] = "member"
    return p


class TestThreeMechanisms(unittest.TestCase):
    def test_conditioned_delta_shrinks(self):
        pair = pd.DataFrame(dict(game_id=["a","b","c","d"], targets=[20,20,30,30]))
        player = pd.DataFrame(dict(game_id=["a","b","c","d"], targets_game=[10,10,5,5]))
        delta, n = conditioned_delta(pair, player, lambda x: x.targets <= 25)
        self.assertEqual(n, 2)
        self.assertAlmostEqual(delta, (20 + 40*.3)/80 - .3)

    def test_no_games_or_samples_remain_missing(self):
        pair = pd.DataFrame(dict(game_id=["a"], targets=[20]))
        player = pd.DataFrame(dict(game_id=["a"], targets_game=[5]))
        v,n = conditioned_delta(pair, player, lambda x: x.targets <= 25)
        self.assertTrue(np.isnan(v))

    def test_same_week_outcomes_and_qb_not_used(self):
        d = data()
        p = profiles(d)
        a = build_features(d, p).query("week == 9").reset_index(drop=True)
        changed = d.copy()
        changed.loc[changed.week >= 9, ["targets_game","expl_game","rec_yds"]] = 999
        changed.loc[changed.week >= 9,"qb_id"] = "different_future"
        b = build_features(changed,p).query("week == 9").reset_index(drop=True)
        pd.testing.assert_frame_equal(a[A+B+C],b[A+B+C])
        self.assertEqual(a.ox_qb_proxy_expected_starter.unique().tolist(), ["q"])

    def test_archetype_fit_and_catchable(self):
        d=data()
        row=build_features(d,profiles(d)).query("week == 9 and player_id == 'p'").iloc[0]
        self.assertEqual(row.ox_arch_type,"deep_threat")
        self.assertGreaterEqual(row.ox_arch_opp_target_sample,50)
        self.assertAlmostEqual(row.ox_expected_catchable,4.5)
        self.assertTrue(pd.isna(row.ox_p30_per_target))
        self.assertFalse(row.ox_pressure_measured)
        self.assertFalse(row.ox_alignment_measured)

    def test_profile_validation_rejects_same_week_and_duplicate(self):
        d=data(); p=profiles(d)
        p.loc[0,"last_week_played"]=p.loc[0,"asof_week"]
        with self.assertRaisesRegex(ValueError,"same/future"):
            profile_map(p)
        p=profiles(d)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            profile_map(pd.concat([p,p.iloc[:1]]))

    def test_ambiguous_qb_raises(self):
        d=data(); d.loc[0,"qb_id"]="ambiguous"
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            build_features(d)

    def test_no_profile_not_imputed_as_measured(self):
        x=build_features(data())
        self.assertTrue(x[B+["ox_expected_catchable"]].isna().all().all())

if __name__ == "__main__":
    unittest.main()
