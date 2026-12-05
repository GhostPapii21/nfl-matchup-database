"""Local handoff tests; synthetic engines are intentionally not real evidence."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from research_workflow import engine_adapter as engines, local_chain as chain, runner


class LocalChainTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "checkout"
        gid = "2026_13_KC_LA"
        self.board = self.root / "dashboard" / "data" / (gid + ".json")
        self.board.parent.mkdir(parents=True)
        self.packet = self.base / "packet.json"
        self.out = self.base / "output"
        self.personnel = self.base / "personnel.json"
        self.personnel.write_text(json.dumps({gid: {"label": "fixture", "evidence": ["fixture only"]}}))
        game = {"game_id": gid, "away": "KC", "home": "LA", "season": 2026, "week": 13,
                "date": "2026-12-03", "kickoff_et": "20:15"}
        self.doc = {k: {} for k in chain.SHARED} | {
            "game": game, "generated_utc": "2026-12-02T16:00:00Z"}
        self.packet.write_text(json.dumps(self.doc))
        self.board.write_text(json.dumps(self.doc | {"board_built_utc": "2026-12-02T17:00:00Z"}))
        self.req = {"game_id": gid, "revision": "a" * 40, "cutoff": "2026-12-03", "timeout": 60,
                    "as_of": "2026-12-02T18:00:00Z", "kickoff_utc": "2026-12-04T01:15:00Z",
                    "board_sha256": engines._seal(self.board), "personnel_sha256": engines._seal(self.personnel)}
        git = patch.object(engines, "_checked_git")
        git.start()
        self.addCleanup(git.stop)

    def run_chain(self, **kw):
        return chain.execute(self.root, self.out, self.packet, self.personnel, self.req,
                             **({"packet_sha256": engines._seal(self.packet)} | kw))

    def test_packet_is_sealed_before_engine_and_incomplete_run_can_resume(self):
        with patch.object(engines, "execute", side_effect=runner.WorkflowError("TIMEOUT", "fixture")):
            with self.assertRaisesRegex(runner.WorkflowError, "fixture"):
                self.run_chain()
        [packet_receipt] = self.out.glob("chains/*/packet.receipt.json")
        self.assertTrue(packet_receipt.is_file())
        self.assertFalse(any(self.out.glob("chains/*/chain.receipt.json")))
        with patch.object(engines, "execute", return_value={"run_id": "fixture", "stages": []}):
            result = self.run_chain()
        self.assertFalse(result["projection_ready"])
        self.assertFalse(result["freshness_or_independent_lineage_verified"])
        packet_receipt.write_text("{}")
        with patch.object(engines, "execute") as fn, self.assertRaisesRegex(
                runner.WorkflowError, "sealed checkpoint"):
            self.run_chain()
        fn.assert_not_called()

    def test_tampered_or_unassociated_packet_stops_before_engine(self):
        with patch.object(engines, "execute") as fn:
            with self.assertRaisesRegex(runner.WorkflowError, "explicit pin"):
                self.run_chain(packet_sha256="f" * 64)
            self.packet.write_text(json.dumps(self.doc | {"market": {"changed": True}}))
            with self.assertRaisesRegex(runner.WorkflowError, "mirrored fields"):
                self.run_chain()
        fn.assert_not_called()

    def test_reaudit_rejects_unpinned_outputs_without_calling_engine(self):
        with patch.object(engines, "execute") as fn, self.assertRaisesRegex(
                runner.WorkflowError, "four explicit artifact hashes"):
            self.run_chain(reuse=self.base)
        fn.assert_not_called()

    def test_reaudit_rejects_changed_engine_receipt(self):
        path = self.base / "dooe" / (self.req["game_id"] + ".dooe_receipt.json")
        path.parent.mkdir()
        path.write_text("changed")
        pins = {stage: "0" * 64 for stage in (*engines.STAGES, "dooe_receipt")}
        with patch.object(engines, "_verify", side_effect=lambda stage, *args, **kwargs:
                          {"stage": stage, "sha256": "0" * 64}), patch.object(engines, "execute") as fn:
            with self.assertRaisesRegex(runner.WorkflowError, "differ from explicit pins"):
                self.run_chain(reuse=self.base, pins=pins)
        fn.assert_not_called()
