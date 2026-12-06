"""Offline tests for the receiver layers research code (no network, no data fetch)."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.receiver_layers import ngs_pull as N
from analysis.receiver_layers import regrade_oos as O
from analysis.receiver_layers import run as R


def _snap(d: Path, pulled_iso: str, rows):
    stem = f"ngs_receiving_{pulled_iso[:10]}_{pulled_iso[11:13]}{pulled_iso[14:16]}ET"
    df = pd.DataFrame(rows)
    df.to_parquet(d / f"{stem}.parquet", index=False)
    (d / f"{stem}.manifest.json").write_text(json.dumps({"file": str((d / f"{stem}.parquet").relative_to(N.ROOT)) if str(d).startswith(str(N.ROOT)) else str(d / f"{stem}.parquet"),
                                                         "pulled_at_iso": pulled_iso, "pulled_at_et": pulled_iso, "sha256_download": stem}))


class NgsLoader(unittest.TestCase):
    def test_walk_forward_drops_week0_and_future(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            rows = [dict(season=2026, season_type="REG", week=w, player_gsis_id="p", player_display_name="P", player_position="WR",
                         team_abbr="X", avg_separation=3.0, avg_cushion=6.0, avg_intended_air_yards=9.0,
                         percent_share_of_intended_air_yards=20.0, avg_yac_above_expectation=0.5, targets=5, receptions=3, yards=40)
                    for w in (0, 1, 2, 3, 4)]
            _snap(d, "2026-12-05T10:00:00-05:00", rows)
            # manifest 'file' must resolve: patch ROOT for the test
            old = N.ROOT
            N.ROOT = Path("/")
            try:
                m = json.loads(next(d.glob("*.manifest.json")).read_text())
                m["file"] = str(next(d.glob("*.parquet"))).lstrip("/")
                next(d.glob("*.manifest.json")).write_text(json.dumps(m))
                df = N.load_walk_forward(2026, 3, snap_dir=d)
                self.assertEqual(sorted(df.week), [1, 2])
                self.assertEqual(N.player_profile(df, "p", min_targets=10)["ngs_targets"], 10)
                self.assertEqual(N.player_profile(df, "p", min_targets=11), {})   # unknown, not zero
                cutoff = datetime.fromisoformat("2026-12-05T09:00:00-05:00")
                self.assertTrue(N.load_walk_forward(2026, 3, cutoff_et=cutoff, snap_dir=d).empty)
            finally:
                N.ROOT = old


class Grading(unittest.TestCase):
    def test_wilson_and_empty(self):
        lo, hi = R.wilson(35, 100)
        self.assertTrue(0.26 < lo < 0.27 and 0.44 < hi < 0.45)
        self.assertTrue(np.isnan(R.wilson(0, 0)[0]))

    def test_grade_hit_definition(self):
        df = pd.DataFrame({"actual": [30.0, 10.0, 25.0], "rec_yds_line": [20.0, 20.0, 20.0], "p": [31.0, 31.0, 5.0]})
        g = R.grade(df, "p")
        self.assertEqual((g["hi_alt_n"], g["hi_alt_hits"]), (2, 1))   # actual >= line+10 -> 30 hits, 10 does not
        self.assertAlmostEqual(g["roi_hi_alt_+160"], (1 * 1.6 - 1) / 2)


class FrozenTier(unittest.TestCase):
    def test_tier_math_small(self):
        rows = []
        for w, y in enumerate([60, 80, 100], start=1):
            rows.append(dict(player_id="a", week=w, team="AA", opponent_team="BB", position="WR", receiving_yards=y, target_share=0.3))
            rows.append(dict(player_id="b", week=w, team="BB", opponent_team="AA", position="WR", receiving_yards=20, target_share=0.1))
        st = pd.DataFrame(rows)
        fz = O.Frozen(st, {})
        x = fz.row("a", 4, "BB", "WR")
        self.assertEqual(x["n_prior"], 3)
        self.assertEqual(x["proj_median"], 80.0)
        self.assertEqual(x["tier"], "A")
        self.assertIsNone(fz.row("a", 2, "BB", "WR").get("proj_tier"))   # < 2 prior games -> no projection


if __name__ == "__main__":
    unittest.main()
