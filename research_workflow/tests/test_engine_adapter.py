import hashlib
import io
from contextlib import redirect_stderr
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from personnel.ledger import build_snapshot
from personnel.tests.test_ledger import evidence, player
from research_workflow import engine_adapter as A
from research_workflow.runner import WorkflowError


class AdapterTests(unittest.TestCase):
    game = "2026_13_KC_LA"
    cutoff = "2026-12-03"
    unavailable = "00-0000001"
    workload_player = "00-0000002"

    def setUp(self):
        ctx = tempfile.TemporaryDirectory()
        self.addCleanup(ctx.cleanup)
        base = Path(ctx.name)
        self.root, self.out = base / "repo", base / "runs"
        self.board = self.root / "dashboard" / "data" / f"{self.game}.json"
        self.board.parent.mkdir(parents=True)
        self.board.write_text(json.dumps({
            "game": {"away": "KC", "home": "LA", "date": self.cutoff, "kickoff_et": "20:15"},
            "generated_utc": "2026-12-02T17:00:00Z", "sources": {},
        }))
        self.personnel = base / "input.json"
        self.scen = {"label": "fixture only", "evidence": ["mock evidence"],
                     "workload": {self.workload_player: {"carry_share": 0.0}},
                     "exclude_add": [self.unavailable]}
        self.personnel.write_text(json.dumps({self.game: self.scen}))
        self.request = {"game_id": self.game, "revision": "a" * 40, "cutoff": self.cutoff,
                        "as_of": "2026-12-02T18:00:00Z", "kickoff_utc": "2026-12-04T01:15:00Z",
                        "board_sha256": self.sha(self.board), "personnel_sha256": self.sha(self.personnel),
                        "timeout": 60}
        self.addCleanup(patch.stopall)
        patch.object(A, "_checked_git").start()
        patch.object(A, "_check_contract").start()

    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def mock_command(self, argv, root, log, timeout, *, reject_spatial=False,
                     wrong_hash=False, include_unavailable=False, bias_only=False):
        dest = Path(argv[argv.index("--out") + 1])
        log.write_text("TEST FIXTURE: no simulation was invoked")
        common = {"game_id": self.game, "source_cutoff": self.cutoff, "trial_count": A.TRIALS,
                  "player_id": self.unavailable if include_unavailable else self.workload_player}
        if dest.name == "sim_v7":
            meta = {"game": {"board_sha256": self.request["board_sha256"],
                             "personnel_scenario": self.scen,
                             "exclude": [self.unavailable]}}
            rows = [{**common, "method": m, "scenario": s, "execution_status": "OK"}
                    for m in (["bias"] if bias_only else ["mc", "gr", "bias"]) for s in A.PRIMARY]
            suffix = "sim_v7"
        else:
            self.assertEqual(Path(argv[argv.index("--frozen") + 1]), dest.parent / "sim_v7")
            if dest.name == "spatial" and reject_spatial:
                raise WorkflowError("ENGINE_STAGE_TIMEOUT", "fixture generated no Spatial result")
            sim_sha = self.sha(dest.parent / "sim_v7" / f"{self.game}.sim_v7.json")
            meta = {"projection_ready": False, "frozen_input_sha256": "0" * 64 if wrong_hash else sim_sha}
            checks = {"KC": {"targets_conserved": True, "excluded_players_modeled": []}}
            if dest.name == "spatial":
                meta["invariants"] = checks
                suffix = "sp"
            else:
                meta["per_variant"] = {"mock": {"invariants": checks}}
                self.assertEqual(argv[-2:], ["--keep", ""])
                suffix = "dooe"
            rows = [{**common, "projection_ready": False}]
        artifact = dest / f"{self.game}.{suffix}.json"
        artifact.write_text(json.dumps({"meta": meta, "records": rows}, sort_keys=True))
        if suffix == "dooe":
            (dest / f"{self.game}.dooe_receipt.json").write_text(json.dumps({"output_sha256": self.sha(artifact)}))

    def test_opt_in_orchestrates_all_commands_and_reuses_only_sealed_receipts(self):
        with patch.object(A, "_invoke", side_effect=self.mock_command) as call:
            one = A.execute(self.root, self.out, self.personnel, self.request)
            self.assertEqual(call.call_count, 3)
            two = A.execute(self.root, self.out, self.personnel, self.request)
            self.assertEqual(call.call_count, 3)
        self.assertEqual(one, two)
        self.assertFalse(one["projection_ready"])
        self.assertNotIn("bias", one["independent_methods"])
        root = self.out / one["run_id"]
        path = root / one["stages"][0]["artifact"]
        path.write_text(path.read_text() + "\n")
        with patch.object(A, "_invoke") as call, self.assertRaises(WorkflowError) as exc:
            A.execute(self.root, self.out, self.personnel, self.request)
        call.assert_not_called()
        self.assertEqual(exc.exception.classification, "ENGINE_RECEIPT_INVALID")

    def test_stage_that_produced_no_output_stays_failed_and_resumes_without_rerunning_sim(self):
        with patch.object(A, "_invoke", side_effect=lambda *a: self.mock_command(*a, reject_spatial=True)):
            with self.assertRaises(WorkflowError) as exc:
                A.execute(self.root, self.out, self.personnel, self.request)
            self.assertEqual(exc.exception.classification, "ENGINE_STAGE_TIMEOUT")
            self.assertFalse(list(self.out.glob("*/engine-manifest.json")))
        with patch.object(A, "_invoke", side_effect=self.mock_command) as call:
            A.execute(self.root, self.out, self.personnel, self.request)
            self.assertEqual([a.args[0][2] for a in call.call_args_list],
                             ["engines.spatial.slate", "engines.dooe.slate"])

    def test_missing_engine_artifact_is_not_synthesized(self):
        with patch.object(A, "_invoke"), self.assertRaises(WorkflowError) as exc:
            A.execute(self.root, self.out, self.personnel, self.request)
        self.assertEqual(exc.exception.classification, "ENGINE_ARTIFACT_MISSING")
        self.assertFalse(list(self.out.glob("*/engine-manifest.json")))

    def test_unbound_or_unsupported_inputs_are_rejected_before_invocation(self):
        self.request["kickoff_utc"] = "2026-12-04T01:00:00Z"
        with patch.object(A, "_invoke") as call, self.assertRaises(WorkflowError) as exc:
            A.execute(self.root, self.out, self.personnel, self.request)
        call.assert_not_called()
        self.assertEqual(exc.exception.classification, "ENGINE_BOARD_MISMATCH")

    def test_frozen_hash_mismatch_and_excluded_player_refuse_manifest(self):
        for kwargs in ({"wrong_hash": True}, {"include_unavailable": True}, {"bias_only": True}):
            with self.subTest(kwargs=kwargs), tempfile.TemporaryDirectory() as tmp:
                with patch.object(A, "_invoke", side_effect=lambda *a: self.mock_command(*a, **kwargs)):
                    with self.assertRaises(WorkflowError) as exc:
                        A.execute(self.root, Path(tmp), self.personnel, self.request)
                self.assertEqual(exc.exception.classification, "ENGINE_RECEIPT_INVALID")
                self.assertFalse(list(Path(tmp).glob("*/engine-manifest.json")))

    def test_canonical_ledger_is_normalized_and_tampered_fingerprint_refused(self):
        kc = player(player_id=self.workload_player)
        la = player(player_id=self.unavailable, team_id="LA",
                    evidence=(evidence("team-la", "team_id", "LA"),
                              *[item for item in kc.evidence if item.field != "team_id"]))
        document = build_snapshot((kc, la), as_of=self.request["as_of"]).to_dict()
        for tamper in (False, True):
            body = dict(document)
            if tamper:
                body["fingerprint"] = "0" * 64
            self.personnel.write_text(json.dumps({self.game: {**self.scen, "ledger_snapshot": body}}))
            self.request["personnel_sha256"] = self.sha(self.personnel)
            if tamper:
                with self.assertRaisesRegex(WorkflowError, "fingerprint mismatch"):
                    A._check_plan(self.root, self.request, self.personnel)
                continue
            _, scen = A._check_plan(self.root, self.request, self.personnel)
            self.assertEqual(scen["exclude_add"], [self.unavailable])
            self.assertEqual(scen["workload"], self.scen["workload"])
            self.assertEqual(scen["ledger_fingerprint"], document["fingerprint"])

    def test_cli_cannot_default_to_executing_engines(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            A.main(["--engine-root", str(self.root), "--out", str(self.out), "--personnel", str(self.personnel),
                    *[str(opt) for k, v in self.request.items() for opt in ("--" + k.replace("_", "-"), v)]])
        self.assertEqual(exc.exception.code, 2)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
