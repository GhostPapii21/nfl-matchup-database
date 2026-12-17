import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd

from engines.matchup12.advanced_breakout_challengers import (
    RESIDUAL, GROUPS, TREE_EXTRA, METHODS, RESEARCH, prior_residuals,
    approach_a, approach_b, approach_c, evaluate_one, walkforward_baseline,
    logit,
)


def fixture(n=150):
    rng = np.random.default_rng(42)
    cols = list(dict.fromkeys(RESIDUAL + [c for _, g in GROUPS for c in g] + TREE_EXTRA))
    x = pd.DataFrame({c: rng.normal(size=n) for c in cols})
    x['pos']='WR'; x['week']=8; x['season']=2026
    x['game_id']='g8'; x['team']='A'; x['player_id']=[str(i) for i in range(n)]
    x['name']=x.player_id; x['breakout']=(x[RESIDUAL[0]]>0).astype(int)
    x['ppr']=10+4*x.breakout; x['frozen_p']=.3; x['frozen_mean']=10.
    return x


class TestAdvanced(unittest.TestCase):
    def test_residuals_are_strictly_previous_week(self):
        d=pd.DataFrame([dict(season=2026,week=i,game_id=str(i),team='A',
              player_id='p',targets_game=8,carries_game=0,exp_targets=5.,
              exp_carries=0.,exp_opps=5.,ppr=20.,exp_eff=2.) for i in range(3,9)])
        a=prior_residuals(d)
        d.loc[d.week>=7,['targets_game','ppr']]=999
        b=prior_residuals(d)
        pd.testing.assert_frame_equal(a.loc[a.week==7,RESIDUAL],b.loc[b.week==7,RESIDUAL])
        self.assertTrue(a.loc[a.week==3,RESIDUAL].isna().all().all())
        self.assertGreater(a.loc[a.week==7,RESIDUAL[0]].iloc[0],0)

    def test_protected_offset_cap_fallback_and_mean(self):
        tr=fixture(); te=tr.iloc[:3].copy()
        te.loc[te.index[0],RESIDUAL]=np.nan
        te.loc[te.index[1],RESIDUAL[0]]=1e6
        p,m,meta=approach_a(tr,te)
        self.assertEqual(p[0],te.frozen_p.iloc[0])
        np.testing.assert_array_equal(m,te.frozen_mean)
        self.assertLessEqual(meta['max_absolute_logit_change'],.35)
        self.assertLessEqual(np.max(abs(logit(p)-logit(te.frozen_p))),.35+1e-9)
        self.assertTrue(np.allclose(approach_a(tr.iloc[:4],te)[0],te.frozen_p))

    def test_analog_fallback_when_missing_or_undersampled(self):
        tr=fixture(); te=tr.iloc[:2].copy()
        te.loc[te.index[0],[c for _,g in GROUPS for c in g]]=np.nan
        p,m,diag=approach_b(tr,te)
        self.assertEqual(p[0],.3); self.assertEqual(m[0],10.)
        self.assertEqual(diag['analog_covered'],1)
        self.assertTrue(0<=p[1]<=1)
        self.assertGreater(p[1],0)
        self.assertTrue(np.allclose(approach_b(tr.iloc[:5],te)[0],.3))

    def test_analog_probability_uses_observed_joint_label(self):
        tr=fixture(); tr['breakout']=1; tr['ppr']=20
        p,m,diag=approach_b(tr,tr.iloc[:2])
        np.testing.assert_allclose(p,1); np.testing.assert_allclose(m,20)
        self.assertEqual(diag['analog_covered'],2)

    def test_tree_no_current_outcome_dependency(self):
        tr=fixture(); te=tr.iloc[:10].copy()
        p,m,_=approach_c(tr,te,[RESIDUAL[0]])
        te[['breakout','ppr']]=999
        b,n,_=approach_c(tr,te,[RESIDUAL[0]])
        np.testing.assert_array_equal(p,b); np.testing.assert_array_equal(m,n)

    def test_evaluation_passes_only_prior_rows_to_each_method(self):
        earlier=fixture(); test=fixture(12).assign(week=9,game_id='g9')
        future=fixture(12).assign(week=10,game_id='g10',breakout=1,ppr=999)
        d=pd.concat([earlier,test,future])
        def scorer(tr,te,*args):
            self.assertTrue(tr.week.lt(te.week.min()).all())
            self.assertEqual(set(tr.week),{8})
            return te.frozen_p.to_numpy(),te.frozen_mean.to_numpy(),{}
        for method,fn in zip(METHODS,['approach_a','approach_b','approach_c']):
            with patch('engines.matchup12.advanced_breakout_challengers.'+fn,side_effect=scorer):
                r=evaluate_one(d,[RESIDUAL[0]],[9],method)
                self.assertEqual(r['calls'],10)
                self.assertTrue(all(p['week']==9 for p in r['picks']))

    def test_baseline_oof_training_strict(self):
        d=pd.concat([fixture(),fixture().assign(week=9,game_id='g9')])
        def scorer(tr,te,cols):
            self.assertTrue(tr.week.lt(te.week.min()).all())
            return np.full(len(te),.3),np.full(len(te),10.)
        with patch('engines.matchup12.advanced_breakout_challengers.predict',side_effect=scorer):
            r=walkforward_baseline(d,[RESIDUAL[0]])
            self.assertEqual(set(r.week),{9})
            self.assertEqual(len(r),150)

    def test_research_only(self):
        self.assertTrue(RESEARCH['research_only'])
        self.assertFalse(RESEARCH['projection_ready'])
        self.assertEqual(RESEARCH['production_weight'],0.)


if __name__=='__main__':
    unittest.main()
