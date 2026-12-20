import copy
import unittest
from hashlib import sha256
import json

from tools.postinactive_preflight import check

GOOD = {
    "schema": "nfl-official-inactives-attestation/1",
    "game_id": "2026_15_MIN_NE", "kickoff_utc": "2026-12-20T18:00:00Z",
    "status": "official_final", "published_at": "2026-12-20T16:30:00Z",
    "retrieved_at": "2026-12-20T16:31:00Z", "source": "https://www.nfl.com/news/matchup-inactives",
    "club_inactives": {"MIN": ["One Player"], "NE": []},
}


def invoke(doc=GOOD, game="2026_15_MIN_NE", kickoff="2026-12-20T18:00:00Z",
           now="2026-12-20T16:40:00Z", budget=900, pin=None):
    data = json.dumps(doc).encode()
    return check(game, kickoff, now, data, pin or sha256(data).hexdigest(), budget)


class PostInactivePreflightTests(unittest.TestCase):
    def test_valid_no_dispatch(self):
        result = invoke()
        self.assertEqual(result["status"], "ELIGIBLE_READ_ONLY")
        self.assertIs(result["dispatch_performed"], False)
        self.assertIs(result["projection_ready"], False)

    def test_wrong_pin(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            invoke(pin="a"*64)

    def test_wrong_game(self):
        with self.assertRaisesRegex(ValueError, "kickoff"):
            invoke(game="2026_15_SF_LAC")

    def test_missing_other_club(self):
        doc = copy.deepcopy(GOOD)
        doc["club_inactives"].pop("NE")
        with self.assertRaisesRegex(ValueError, "both club"):
            invoke(doc)

    def test_false_official_host(self):
        doc = dict(GOOD, source="https://www.nfl.com.example.org/inactives")
        with self.assertRaisesRegex(ValueError, "NFL source"):
            invoke(doc)

    def test_future_publication_or_fetch(self):
        for change in ("published_at", "retrieved_at"):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "chronology"):
                invoke(dict(GOOD, **{change:"2026-12-20T17:00:00Z"}))

    def test_clock_and_timezone(self):
        with self.assertRaisesRegex(ValueError, "cutoff"):
            invoke(now="2026-12-20T18:00:00Z")
        with self.assertRaisesRegex(ValueError, "aware"):
            invoke(now="2026-12-20T16:40:00")
        self.assertEqual(invoke(now="2026-12-20T11:40:00-05:00")["status"], "ELIGIBLE_READ_ONLY")

    def test_runtime_limits(self):
        with self.assertRaisesRegex(ValueError, "runtime"):
            invoke(budget=901)
        with self.assertRaisesRegex(ValueError, "reserve"):
            invoke(now="2026-12-20T17:44:00Z")

    def test_fake_final_and_duplicate(self):
        with self.assertRaisesRegex(ValueError, "final"):
            invoke(dict(GOOD,status="projected"))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            invoke(dict(GOOD,club_inactives={"MIN":[" Player", "player "],"NE":[]}))
