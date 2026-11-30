import csv
import gzip
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"research"))
from defensive_spatial_refresh import run, spatial_zone
from defensive_spatial_refresh import build_existing_boxscore_profiles


FIELDS = ["game_id", "week", "season", "home_team", "away_team", "posteam", "defteam",
          "play_type", "passer_player_id", "receiver_player_id", "receiver_player_position",
          "pass_location", "air_yards", "complete_pass", "receiving_yards", "yards_gained",
          "pass_touchdown", "yards_after_catch", "epa", "qb_dropback", "qb_hit", "sack",
          "qb_scramble", "rushing_yards"]


def row(**kwargs):
    base = {x: "" for x in FIELDS}
    base.update({"game_id": "2026_01_BUF_NE", "week": "1", "season": "2026",
                 "home_team": "NE", "away_team": "BUF", "posteam": "BUF", "defteam": "NE",
                 "play_type": "pass", "passer_player_id": "QB1", "qb_dropback": "1",
                 "complete_pass": "0", "qb_hit": "0", "sack": "0", "qb_scramble": "0"})
    base.update(kwargs)
    return base


class SpatialRefreshTests(unittest.TestCase):
    def test_zone_boundaries_keep_missing_unknown(self):
        self.assertEqual(spatial_zone("left", -1), ("left", "behind_los"))
        self.assertEqual(spatial_zone("middle", 9), ("middle", "air_0_9"))
        self.assertEqual(spatial_zone("right", 10), ("right", "air_10_19"))
        self.assertEqual(spatial_zone("right", 20), ("right", "air_20_plus"))
        self.assertEqual(spatial_zone("", None), ("unknown", "unknown"))

    def test_existing_boxscore_baseline_is_nonspatial_and_uses_exact_team_ids(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); db=root/"source.sqlite"; out=root/"out"; cache=root/"cache"
            c=sqlite3.connect(db)
            c.executescript("CREATE TABLE games(game_id TEXT,date TEXT,status TEXT,data TEXT);"
                            "CREATE TABLE external_rosters(team_id TEXT,player_id TEXT,position TEXT);"
                            "CREATE TABLE player_stats(game_id TEXT,team TEXT,player_id TEXT,category TEXT,data TEXT);")
            event={"season":{"year":2026},"week":{"number":1},"competitions":[{"competitors":[
                {"homeAway":"home","team":{"id":"26","abbreviation":"SEA"}},
                {"homeAway":"away","team":{"id":"17","abbreviation":"NE"}}]}]}
            c.execute("insert into games values(?,?,?,?)",("g1","2026-09-10","STATUS_FINAL",json.dumps(event)))
            c.execute("insert into external_rosters values(?,?,?)",("26","p1","WR"))
            c.execute("insert into player_stats values(?,?,?,?,?)",("g1","26","p1","receiving",json.dumps({
                "receivingTargets":"2","receptions":"1","receivingYards":"21","receivingTouchdowns":"1","longReception":"21"})))
            c.commit(); c.close()
            coverage=build_existing_boxscore_profiles(db,out,2026,cache)
            self.assertEqual((coverage["games_processed"],coverage["teams_with_games"]),(1,2))
            doc=json.loads((out/"boxscore_position_profiles.json").read_text())
            row=next(x for x in doc["rows"] if x["team"]=="NE" and x["position"]=="WR" and x["split"]=="season")
            self.assertEqual((row["targets"],row["receptions"],row["receiving_yards"],row["receiving_touchdowns"]),(2,1,21,1))
            self.assertIsNone(row["explosive_reception_count"])
            self.assertIsNone(row["zone_metrics"])

    def test_final_game_processes_both_defenses_and_position_target_outcomes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); pbp = root / "pbp.csv.gz"; out = root / "out"
            rows = [
                row(receiver_player_id="WR1", receiver_player_position="WR", pass_location="left",
                    air_yards="12", complete_pass="1", receiving_yards="24", yards_gained="24",
                    pass_touchdown="1", yards_after_catch="12", epa="2.1"),
                row(posteam="NE", defteam="BUF", passer_player_id="QB2", receiver_player_id="TE2",
                    receiver_player_position="TE", pass_location="middle", air_yards="-2",
                    complete_pass="0", qb_hit="1", epa="-0.5"),
            ]
            with gzip.open(pbp, "wt", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
            final = {(1, "BUF", "NE", "2026-09-10")}
            cov = run(pbp, out, 2026, final, {"source_id": "test"})
            self.assertEqual(cov["games_processed"], 1)
            self.assertEqual(cov["teams_with_verified_final_pbp"], 2)
            profiles = json.loads((out / "defensive_profiles.json").read_text())
            buf = next(x for x in profiles["rows"] if x["team"] == "BUF" and x["position"] == "TE"
                       and x["side"] == "middle" and x["depth"] == "behind_los" and x["split"] == "season")
            # Missed target remains a target with 0 catches and zero receiving yards.
            self.assertEqual((buf["targets"], buf["receptions"], buf["receiving_yards"]), (1, 0, 0))
            ne = next(x for x in profiles["rows"] if x["team"] == "NE" and x["position"] == "WR"
                      and x["side"] == "left" and x["depth"] == "air_10_19" and x["split"] == "season")
            self.assertEqual((ne["targets"], ne["receptions"], ne["receiving_yards"], ne["receiving_touchdowns"]),
                             (1, 1, 24, 1))
            self.assertEqual(cov["last_final_week_seen"], 1)
            self.assertTrue((out / "ne_heatmap.svg").exists())
            # Checkpointed rerun with the same hash is idempotent.
            run(pbp, out, 2026, final, {"source_id": "test"})
            state = json.loads((out / "checkpoint.json").read_text())
            self.assertEqual(len(state["completed_game_ids"]), 1)
            self.assertEqual(len(state["game_summaries"]), 2)


if __name__ == "__main__":
    unittest.main()
