"""Interactive dual-board index: game selector embedding both canonical boards."""
import base64
import gzip
import hashlib
import json
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from tools import dual_board_interactive as I

FROZEN = I.REPO / "fixtures/dual_board_week16"
AS_OF = "2026-12-24T20:00:00+00:00"      # after the frozen boards were built, before the first kickoff


class InteractiveIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        boards = Path(cls.tmp.name) / "repo/dashboard/data"
        boards.mkdir(parents=True)
        for f in FROZEN.glob("*.json.gz"):
            (boards / f.name[:-3]).write_bytes(gzip.decompress(f.read_bytes()))
        games = I.week_games(16, repo=Path(cls.tmp.name) / "repo")
        patch = mock.patch.object(I, "week_games", lambda *a, **k: games)
        patch.start()
        cls.addClassCleanup(patch.stop)
        cls.out = Path(cls.tmp.name) / "wk16"
        cls.manifest = I.build(16, cls.out, as_of=AS_OF)

    def index_data(self):
        raw = (self.out / "index.html").read_text()
        m = re.search(r'<script type="application/json" id="ghost6-index-data">(.*?)</script>', raw, re.S)
        return raw, json.loads(m.group(1))

    def test_every_week16_game_has_both_boards(self):
        games = I.week_games(16)
        self.assertEqual(len(games), 16)
        self.assertEqual(self.manifest["game_count"], len(games))
        self.assertEqual(self.manifest["both_boards_ready"], len(games))
        self.assertFalse(self.manifest["projection_ready"])

    def test_index_embeds_exact_canonical_board_bytes(self):
        raw, data = self.index_data()
        self.assertIn('id="game"', raw)
        self.assertIn('data-board="tactical_v5"', raw)
        self.assertIn('data-board="rushing_v4"', raw)
        self.assertEqual({g["game_id"] for g in data["games"]}, {g["game_id"] for g in I.week_games(16)})
        for g in data["games"]:
            for key, fn in I.BOARD_FILES.items():
                embedded = gzip.decompress(base64.b64decode(g["boards"][key]))
                disk = (self.out / "games" / g["game_id"] / fn).read_bytes()
                self.assertEqual(embedded, disk, (g["game_id"], key))
                marker = "ghost6_tactical_intelligence_v5" if key == "tactical_v5" else "ghost6_rushing_intelligence_v4"
                self.assertIn(marker.encode(), embedded)

    def test_manifest_hashes_match_files(self):
        m = json.loads((self.out / "manifest.json").read_bytes())
        self.assertEqual(m["index"]["sha256"], hashlib.sha256((self.out / "index.html").read_bytes()).hexdigest())
        for g in m["games"]:
            for a in g["artifacts"].values():
                self.assertEqual(a["sha256"], hashlib.sha256((self.out / a["path"]).read_bytes()).hexdigest())

    def test_index_script_json_cannot_close_script_tag(self):
        raw, _ = self.index_data()
        blob = re.search(r'id="ghost6-index-data">(.*?)</script>', raw, re.S).group(1)
        self.assertNotIn("<", blob)

    def test_sim_forecasts_reconcile_combined_yards(self):
        sim_doc = {"unconditional_records": [
            {"player_id": "00-1234567", "method": "mc", "market": "rush_yds", "distribution": {"mean": 50.25}},
            {"player_id": "00-1234567", "method": "mc", "market": "rec_yds", "distribution": {"mean": 10.25}},
            {"player_id": "00-1234567", "method": "mc", "market": "rush_rec_yds", "distribution": {"mean": 61.0}},
            {"player_id": "00-1234567", "method": "gr", "market": "rush_yds", "distribution": {"mean": 99.0}},
        ]}
        p = Path(self.tmp.name) / "sim.json"
        p.write_text(json.dumps(sim_doc))
        fc = I.sim_forecasts(str(p), {"players": {"00-1234567": {"team": "SF"}}})
        m = fc["00-1234567"]["metrics"]
        self.assertEqual(m["rush_yds"], 50.25)
        self.assertAlmostEqual(m["rush_yds"] + m["receiving_yds"], m["combined_yds"])

    def test_browser_game_selector_and_board_switch(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright unavailable")
        exe = next((c for c in ("/usr/bin/chromium", "/usr/bin/google-chrome") if Path(c).exists()), None)
        if not exe:
            self.skipTest("Chromium unavailable")
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 844})
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto((self.out / "index.html").as_uri() + "#2026_16_HOU_PHI/rushing_v4")
            pg.wait_for_timeout(1500)
            self.assertEqual(pg.locator("#game option").count(), self.manifest["game_count"])
            self.assertIn("HOU @ PHI", pg.locator("#game option:checked").inner_text())
            fr = pg.frame_locator("#view")
            self.assertIn("RUSHING INTELLIGENCE V4", fr.locator("body").inner_text())
            fr.get_by_role("tab", name="DEF weakness", exact=True).click()
            self.assertEqual(fr.get_by_role("tab", name="DEF weakness", exact=True).get_attribute("aria-selected"), "true")
            pg.click('[data-board="tactical_v5"]')
            pg.wait_for_timeout(1000)
            fr = pg.frame_locator("#view")
            self.assertIn("TACTICAL INTELLIGENCE V5", fr.locator("body").inner_text())
            fr.get_by_role("tab", name="QB", exact=True).click()
            self.assertEqual(fr.get_by_role("tab", name="QB", exact=True).get_attribute("aria-selected"), "true")
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
            self.assertFalse(errors)
            b.close()


class LiveBoardsTest(unittest.TestCase):
    def test_live_boards_render_until_kickoff_and_are_refused_after(self):
        from tools.dual_board_gate import prepare
        now = datetime.now(timezone.utc).replace(microsecond=0)
        with tempfile.TemporaryDirectory() as tmp:
            for g in I.week_games(16):
                kickoff = datetime.fromisoformat(f"{g['date']}T{g['kickoff_et']}").replace(tzinfo=ZoneInfo("America/New_York"))
                got = prepare(g, tmp, as_of=now.isoformat(), repo=str(I.REPO))
                self.assertEqual(got["renderer_ready"], now < kickoff, (g["game_id"], got["issues"]))


if __name__ == "__main__":
    unittest.main()
