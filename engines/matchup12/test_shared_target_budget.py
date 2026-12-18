import copy
import unittest
import pandas as pd
from .shared_target_budget import allocate_team, add_budget_features

class SharedBudgetTests(unittest.TestCase):
    def setUp(self):
        self.key = dict(season=2026, week=16, game_id="fixture", team="SF")
        self.rows = [dict(self.key, player_id=p, exp_targets=t, ox_p20_per_target=.2,
                          ox_p30_per_target=.1, ox_zone_ypt=8)
                     for p,t in [("WR",8),("TE",6),("RB",6)]]
        self.manifest = dict(self.key, forecast_at_utc="2026-12-20T17:00:00Z",
            kickoff_utc="2026-12-20T18:00:00Z", budget_asof_utc="2026-12-20T16:00:00Z",
            budget_source="fixture", feature_source="fixture",
            feature_asof_utc="2026-12-20T16:00:00Z", team_target_budget=25,
            players=[dict(player_id=p, active_verified=True, allocation_factor=1,
                allocation_source="fixture", asof_utc="2026-12-20T16:00:00Z")
                for p in ["WR","TE","RB"]])
    def run_alloc(self):
        return allocate_team(self.rows, self.manifest)
    def test_baseline_preserves_residual(self):
        a=self.run_alloc()
        self.assertEqual([x["ox_budget_targets"] for x in a],[8,6,6])
        self.assertEqual(a[0]["ox_budget_unallocated_targets"],5)
    def test_competing_boosts_suppress_te(self):
        self.manifest["players"][0]["allocation_factor"]=2
        self.manifest["players"][2]["allocation_factor"]=2
        a=self.run_alloc()
        self.assertGreater(a[0]["ox_budget_targets"],8)
        self.assertGreater(a[2]["ox_budget_targets"],6)
        self.assertLess(a[1]["ox_budget_targets"],6)
        self.assertAlmostEqual(sum(x["ox_budget_targets"] for x in a)+a[0]["ox_budget_unallocated_targets"],25)
    def test_over_budget_capped(self):
        self.manifest["team_target_budget"]=10
        self.assertAlmostEqual(sum(x["ox_budget_targets"] for x in self.run_alloc()),10)
    def test_missing_role_refused(self):
        self.manifest["players"].pop()
        with self.assertRaises(ValueError): self.run_alloc()
    def test_late_evidence_refused(self):
        self.manifest["players"][1]["asof_utc"]="2026-12-20T17:00:01Z"
        with self.assertRaises(ValueError): self.run_alloc()
    def test_at_kickoff_refused(self):
        self.manifest["forecast_at_utc"]=self.manifest["kickoff_utc"]
        with self.assertRaises(ValueError): self.run_alloc()
    def test_missing_efficiency_stays_null(self):
        self.rows[0]["ox_p20_per_target"]=None
        self.rows[0]["ox_zone_ypt"]=None
        a=self.run_alloc()[0]
        self.assertIsNone(a["ox_budget_expected_20"])
        self.assertIsNone(a["ox_budget_expected_yds"])
    def test_efficiency_separate_and_nested(self):
        a=self.run_alloc()[0]
        self.assertAlmostEqual(a["ox_budget_expected_20"],1.6)
        self.assertAlmostEqual(a["ox_budget_expected_yds"],64)
        self.rows[0]["ox_p30_per_target"]=.4
        with self.assertRaises(ValueError): self.run_alloc()
    def test_unverified_role_refused(self):
        self.manifest["players"][0]["active_verified"]=False
        with self.assertRaises(ValueError): self.run_alloc()
    def test_dataframe_alignment_and_input_unchanged(self):
        df=pd.DataFrame(self.rows,index=[9,3,7])
        result=add_budget_features(df,[copy.deepcopy(self.manifest)])
        self.assertEqual(result["ox_budget_targets"].tolist(),[8,6,6])
        self.assertNotIn("ox_budget_targets",df)
        with self.assertRaises(ValueError): add_budget_features(df,[])
    def test_duplicate_rejected(self):
        self.manifest["players"].append(copy.deepcopy(self.manifest["players"][0]))
        with self.assertRaises(ValueError): self.run_alloc()
    def test_zero_budget(self):
        self.manifest["team_target_budget"]=0
        self.assertEqual(sum(x["ox_budget_targets"] for x in self.run_alloc()),0)
    def test_native_export_opt_in_and_readiness_unchanged(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from .opportunity_explosive import export_native
        df = pd.DataFrame(self.rows).assign(name="fixture", pos="WR", exp_carries=0)
        with TemporaryDirectory() as tmp, patch("engines.matchup12.opportunity_explosive.from_repo", return_value=df.copy()):
            path=Path(tmp)/"research.csv"
            x=export_native(df, 2026, path, budget_manifests=[self.manifest])
            self.assertIn("ox_budget_targets", x)
            self.assertTrue(x.research_only.all())
            self.assertFalse(x.projection_ready.any())
            self.assertTrue(x.production_weight.eq(0).all())
            with self.assertRaises(FileExistsError):
                export_native(df, 2026, path, budget_manifests=[self.manifest])
            baseline=export_native(df, 2026, Path(tmp)/"baseline.csv")
            self.assertNotIn("ox_budget_targets", baseline)
