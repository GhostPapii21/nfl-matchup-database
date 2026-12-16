import json
import unittest

from research.matchup30.render import BANDS, LANES, INTERVALS, render


class TestRender(unittest.TestCase):
    def setUp(self):
        self.doc = dict(cells=[dict(depth=d, lane=l, targets=0, completions=0,
                                    color="insufficient") for d in BANDS for l in LANES],
                        target_count=4, unknown_destination=4, numerical_weight=0,
                        projection_ready=False)

    def test_gray_missing_and_provenance(self):
        out = render(json.dumps(self.doc).encode(), "Source <fixture>", 15)
        self.assertEqual(out.count("<td"), 30)
        self.assertEqual(out.count("#e5e7eb"), 31)
        self.assertIn("Source &lt;fixture&gt;", out)
        self.assertIn("Unknown destination: 4/4", out)
        self.assertIn("[0, 5)", out)
        self.assertEqual(len(set(INTERVALS)), 10)

    def test_rejects_wrong_denominator_and_duplicate_cell(self):
        self.doc["target_count"] += 1
        with self.assertRaisesRegex(ValueError, "denominator"):
            render(json.dumps(self.doc).encode(), "Source fixture", 15)
        self.doc["target_count"] -= 1
        self.doc["cells"][1] = self.doc["cells"][0]
        with self.assertRaisesRegex(ValueError, "unique"):
            render(json.dumps(self.doc).encode(), "Source fixture", 15)

    def test_descriptive_colors_derive_from_ratio_not_input_label(self):
        for cell, ratio in zip(self.doc["cells"], [0.85, 0.86, 1.15, 1.35]):
            cell.update(targets=12, completions=8, league_ypt=7,
                        relative_ypt=ratio, color="trust-me")
        self.doc["target_count"] += 48
        out = render(json.dumps(self.doc).encode(), "Source fixture", 15)
        for color in ("#d1fae5", "#fef9c3", "#ffedd5", "#fee2e2"):
            self.assertIn(color, out)
        self.assertNotIn("trust-me", out)
