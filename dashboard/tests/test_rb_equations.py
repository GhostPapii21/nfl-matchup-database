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
if __name__=="__main__": unittest.main()
