import unittest
from sunday.grinder import evaluate, redistribute

ASOF = "2026-12-03T23:00:00Z"
KO = "2026-12-04T01:15:00Z"

def sample():
    return {"market": {"source":"fixture","book":"DK","opening_book":"DK",
                        "opening_at":"2026-12-01T00:00:00Z","latest_at":ASOF,
                        "opening_total":47.5,"closing_total":45,"spread":-3},
            "teams": {t: {"source":"fixture","as_of":ASOF,
                          "epa_per_play_allowed_rank":20,
                          "explosive_play_rate_allowed_rank":20,
                          "neutral_script_run_rate_rank":20,
                          "light_box_percentile":0.5} for t in ("KC","LA")}}

def run(x):
    return evaluate(x,as_of=ASOF,kickoff=KO)

class GrinderTest(unittest.TestCase):
    def test_exact_drop(self):
        r=run(sample())
        self.assertIs(r["grinder_game_flag"],True)
        self.assertEqual(r["total_delta"],-2.5)
        self.assertFalse(r["adjustments_applied"])
    def test_defensive_or_per_team(self):
        x=sample()
        x["market"].update(opening_total=43,closing_total=43)
        x["teams"]["KC"]["epa_per_play_allowed_rank"]=12
        x["teams"]["LA"]["explosive_play_rate_allowed_rank"]=12
        self.assertIs(run(x)["trigger_conditions"]["defensive_suppression"],True)
    def test_run_box_opponent(self):
        x=sample()
        x["market"].update(opening_total=43.5,closing_total=43.5,spread=-4.5)
        x["teams"]["KC"]["neutral_script_run_rate_rank"]=10
        x["teams"]["LA"]["light_box_percentile"]=.75
        self.assertIs(run(x)["trigger_conditions"]["run_light_box"],True)
        x["teams"]["LA"]["light_box_percentile"]=.74
        self.assertIs(run(x)["grinder_game_flag"],False)
    def test_future_and_cross_book(self):
        x=sample()
        x["market"]["latest_at"]=KO
        self.assertIsNone(run(x)["grinder_game_flag"])
        x=sample()
        x["market"]["opening_book"]="FD"
        self.assertIsNone(run(x)["total_delta"])
    def test_missing_unknown(self):
        self.assertIsNone(run({})["grinder_game_flag"])
    def test_conserve_residual(self):
        out=redistribute([.2,.3],[1,0],.5)
        self.assertAlmostEqual(sum(out),.5)
        self.assertGreater(out[0],.2)
        self.assertEqual(redistribute([.2,.3],[1,0],0),[.2,.3])
    def test_no_invalid_weights(self):
        with self.assertRaises(ValueError):
            redistribute([.8,.8],[1,0],.5)

if __name__ == "__main__":
    unittest.main()
