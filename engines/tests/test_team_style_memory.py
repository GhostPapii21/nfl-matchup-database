import unittest
import pandas as pd

from engines.team_style_memory import _event_rate, _sum, build_memory, build_matchup_cards


def fixture():
    base = {
        "game_id": "2026_01_AAA_BBB", "week": 1, "season": 2026,
        "game_date": "2026-09-10",
        "posteam": "AAA", "defteam": "BBB", "play_type": "pass", "yards_gained": 22,
        "play_deleted": 0, "passer_player_id": "qb1", "passer_player_name": "QB One",
        "qb_dropback": 1, "pass_attempt": 1, "complete_pass": 1, "sack": 0, "qb_hit": 0,
        "qb_scramble": 0, "shotgun": 1, "pass_location": "middle", "pass_length": "deep",
        "air_yards": 18, "yards_after_catch": 4, "receiving_yards": 22, "passing_yards": 22,
        "receiver_player_id": "wr1", "receiver_player_name": "Receiver One", "rushing_yards": None,
        "rusher_player_id": None, "rusher_player_name": None, "rush_attempt": 0,
        "score_differential": 0, "epa": 1.2, "success": 1, "down": 3,
        "third_down_converted": 1, "yardline_100": 18, "td_team": None,
        "run_location": None, "run_gap": None,
    }
    second = dict(base, play_id=2, receiver_player_id="wr2", receiver_player_name="Receiver Two", pass_location="left", yards_gained=12, receiving_yards=12)
    rush = dict(base, play_id=3, play_type="run", yards_gained=-2, rushing_yards=-2, rusher_player_id="rb1", rusher_player_name="Back One", rush_attempt=1, qb_dropback=0, pass_attempt=0, complete_pass=0, receiver_player_id=None, receiver_player_name=None, pass_location=None, pass_length=None, run_location="left", run_gap="end", air_yards=None, yards_after_catch=None)
    rows = pd.DataFrame([dict(base, play_id=1), second, rush])
    roster = pd.DataFrame([
        {"gsis_id": "qb1", "week": 1, "position": "QB", "team": "AAA", "full_name": "QB One"},
        {"gsis_id": "wr1", "week": 1, "position": "WR", "team": "AAA", "full_name": "Receiver One"},
        {"gsis_id": "wr2", "week": 1, "position": "TE", "team": "AAA", "full_name": "Receiver Two"},
        {"gsis_id": "rb1", "week": 1, "position": "RB", "team": "AAA", "full_name": "Back One"},
    ])
    return rows, roster


class TeamStyleMemoryTests(unittest.TestCase):
  def test_descriptive_counts_and_unavailable_fields_are_explicit(self):
    rows, roster = fixture()
    doc = build_memory(rows, roster, teams=["AAA", "BBB"], as_of="2026-12-12T11:14:39Z")
    self.assertEqual(doc["source_game_count"], 1)
    self.assertFalse(doc["projection_ready"])
    self.assertEqual(doc["teams"]["AAA"]["offense"]["shotgun_dropback_rate"], 1.0)
    self.assertEqual(doc["teams"]["AAA"]["offense"]["third_down_conversion_rate"], 1.0)
    self.assertEqual(doc["teams"]["AAA"]["offense"]["explosive_pass_20plus"]["count"], 1)
    self.assertEqual(doc["teams"]["AAA"]["quarterbacks"][0]["target_records_by_roster_position"], {"WR": 1, "TE": 1})
    self.assertEqual(doc["teams"]["AAA"]["quarterbacks"][0]["short_depth_RB_target_records"], 0)
    self.assertTrue(doc["teams"]["AAA"]["offense"]["not_measured"]["play_action"])
    self.assertIsNone(doc["teams"]["BBB"]["defense"]["blitz_rate"])
    self.assertEqual(doc["teams"]["BBB"]["defense"]["positional_receiving_allowed"]["WR"]["receptions"], 1)
    self.assertEqual(doc["teams"]["BBB"]["defense"]["positional_receiving_allowed"]["TE"]["receptions"], 1)


  def test_receiver_pair_is_limited_to_joint_target_game_evidence(self):
    rows, roster = fixture()
    doc = build_memory(rows, roster, teams=["AAA"], as_of="2026-12-12T11:14:39Z")
    duos = doc["teams"]["AAA"]["receiver_duos"]
    self.assertEqual(len(duos), 1)
    self.assertEqual(duos[0]["shared_target_games"], 1)
    self.assertIn("not evaluated", duos[0]["zero_target_claim"])


  def test_negative_rushing_yards_and_matchup_cards_are_preserved(self):
    rows, roster = fixture()
    doc = build_memory(rows, roster, teams=["AAA", "BBB"], as_of="2026-12-12T11:14:39Z")
    rb = doc["teams"]["AAA"]["running_backs"][0]
    self.assertEqual(rb["yards"], -2)
    card = build_matchup_cards(doc["teams"], [("g", "AAA", "BBB")])
    self.assertFalse(card["projection_ready"])
    self.assertEqual(card["games"][0]["away_style"]["team"], "AAA")

  def test_duplicate_game_play_key_fails_closed(self):
    rows, roster = fixture()
    duplicate = pd.concat([rows, rows.iloc[[0]]], ignore_index=True)
    with self.assertRaisesRegex(ValueError, "duplicate game_id/play_id"):
      build_memory(duplicate, roster, as_of="2026-12-12T11:14:39Z")

  def test_same_day_and_future_games_are_excluded(self):
    rows, roster = fixture()
    future = rows.iloc[[0]].copy()
    future["game_id"] = "same-day"
    future["game_date"] = "2026-12-12"
    combined = pd.concat([rows, future], ignore_index=True)
    doc = build_memory(combined, roster, teams=["AAA"], as_of="2026-12-12T11:14:39Z")
    self.assertEqual(doc["source_game_count"], 1)

  def test_early_ftn_blitz_is_kept_separate_and_marked_stale(self):
    rows, roster = fixture()
    blitz = pd.DataFrame([{"defteam": "BBB", "season": 2026, "games": 4, "dropbacks": 40,
                           "blitz_rate": .25, "note": "2026 FTN weeks 1-4 only"}])
    doc = build_memory(rows, roster, teams=["BBB"], blitz_frame=blitz, as_of="2026-12-12T11:14:39Z")
    ctx = doc["teams"]["BBB"]["defense"]["early_season_ftn_blitz_context"]
    self.assertEqual(ctx["status"], "stale_early_season")
    self.assertEqual(ctx["blitz_rate"], .25)
    self.assertEqual(ctx["games"], 4)
    self.assertIn("not the current", ctx["use"])

  def test_missing_numeric_evidence_remains_unknown_not_zero(self):
    values = pd.Series([None, float("nan")])
    self.assertIsNone(_sum(values))
    self.assertIsNone(_event_rate(values))


if __name__ == "__main__":
    unittest.main()
