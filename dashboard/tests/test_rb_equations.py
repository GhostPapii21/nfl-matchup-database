import unittest
from dashboard.rb_equations import (shrink, lane_weights, directional, contact_adjustment,
    explosive_expectation, workload, early_response, combined_trials)

class RBEquationTests(unittest.TestCase):
    def test_lane_conservation(self):
        for beta in (0,.25,1,10):
            w=lane_weights([10,20,5],[1,-1,0],beta)
            self.assertAlmostEqual(sum(w),1)
            self.assertTrue(all(x>=0 for x in w))
    def test_uniform_defense(self):
        r=directional(20,[10,20],[40,80],[20,30],[80,120],1)
        self.assertAlmostEqual(r["yards_adjustment"],0)
    def test_contact_missing(self):
        self.assertIsNone(contact_adjustment(20,None,3,2,1))
    def test_explosive_mixture(self):
        self.assertEqual(explosive_expectation(20,.1,3,20),94)
    def test_workload(self):
        self.assertAlmostEqual(workload([10,20],[.5,.75],[.8,.6]),13)
    def test_early(self):
        self.assertAlmostEqual(early_response(20,.5,0,1),10)
    def test_combined(self):
        self.assertEqual(combined_trials({1:20,2:80},{1:80,2:20}),{1:100,2:100})
        with self.assertRaises(ValueError):
            combined_trials({1:20},{2:20})


class RevisedContracts(unittest.TestCase):
    def test_appearance_cutoff(self):
        from dashboard.rb_equations import appearance_window
        rows=[dict(player_id="p",game_id=str(i),appeared=True,game_end_utc=f"2025-10-{i:02d}T00:00:00Z",available_utc=f"2025-10-{i:02d}T01:00:00Z") for i in range(1,16)]
        rows.append(dict(rows[-1],game_id="dnp",appeared=False))
        self.assertEqual(len(appearance_window(rows,"p","2025-10-15T00:00:00Z")),13)
    def test_contact_sign(self):
        from dashboard.rb_equations import contact_yac
        self.assertLess(contact_yac(1,1,2,2,2,1,1,1),2)
        self.assertGreater(contact_yac(3,3,2,2,2,1,1,1),2)
        self.assertIsNone(contact_yac(None,3,2,2,2,1,1,1))
    def test_buckets(self):
        from dashboard.rb_equations import explosive_buckets
        self.assertAlmostEqual(sum(explosive_buckets([.3,.2,.1,.01])),1)
        with self.assertRaises(ValueError): explosive_buckets([.1,.2,.1,.01])
    def test_budget(self):
        import numpy as np
        from dashboard.rb_equations import allocate_rb_budget
        rng=np.random.default_rng(42)
        for _ in range(1000):
            a=allocate_rb_budget(rng,24,[.6,.3,.1],[True,False,True],10)
            self.assertEqual(sum(a),24)
            self.assertEqual(a[1],0)
    def test_trigger(self):
        from dashboard.rb_equations import triggered_response
        with self.assertRaises(ValueError):
            triggered_response(.5,50,20,10,.1,mode="pregame",origin="observed",active=True)
        with self.assertRaises(ValueError):
            triggered_response(.5,50,20,10,.1,mode="live",origin="observed",active=True,observed_utc="2026-12-06T19:00:00Z",trigger_utc="2026-12-06T18:00:00Z")
        self.assertGreater(triggered_response(.5,50,20,10,.1,mode="pregame",origin="simulated",active=True),.5)
    def test_joint_identity(self):
        from dashboard.rb_equations import joint_yards
        a=("p","g","s","mc","run1",1)
        b=("p","g","s","mc","run2",1)
        self.assertEqual(joint_yards({a:40},{a:30}),{a:70})
        with self.assertRaises(ValueError): joint_yards({a:40},{b:30})
    def test_static_shift(self):
        from dashboard.rb_equations import coaching_shift
        w=[1/7]*7
        x=coaching_shift(20,w,[1,0,0,0,0,0,0],[4]*7,0,static_already_applied=True)
        self.assertAlmostEqual(x["yards_delta"],0)
        self.assertAlmostEqual(sum(x["weights"]),1)
if __name__=="__main__": unittest.main()
