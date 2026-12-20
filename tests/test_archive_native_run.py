"""Offline bare-Git archive round trip includes a competing append."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from hashlib import sha256
from unittest.mock import patch

from tools import archive_native_run as mod


def call(cwd, *args):
    return subprocess.check_output(["git", "-C", str(cwd), *args], stderr=subprocess.DEVNULL).decode().strip()


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        self.art = self.tmp / "artifacts"
        self.art.mkdir()
        self.remote = self.tmp / "remote.git"
        self.remote.mkdir()
        call(self.remote, "init", "--bare")
        self.seed = self.tmp / "seed"
        self.seed.mkdir()
        call(self.seed, "init", "-b", mod.BRANCH)
        call(self.seed, "-c", "user.name=test", "-c", "user.email=test@example.org",
             "commit", "--allow-empty", "-m", "seed")
        call(self.seed, "push", str(self.remote), mod.BRANCH)
        self.env = mod.token_env("fake-local-test-token")

    def manifest(self, run="run-1", paths=None):
        path = self.art / "2026_15_MIN_NE/native_receipt.json"
        path.parent.mkdir(exist_ok=True)
        result = "2026_15_MIN_NE/sim_v7/2026_15_MIN_NE.sim_v7.json"
        dst = self.art / result
        dst.parent.mkdir(exist_ok=True)
        dst.write_text('{"data":1}')
        path.write_text(json.dumps({"schema":"nfl-week15-native-orchestration/1",
                                     "game_id":"2026_15_MIN_NE",
                                     "stages": {"sim_v7":{"status":"EXECUTED","path":result,
                                                         "sha256":sha256(dst.read_bytes()).hexdigest()},
                                                **{k:{"status":"REFUSED"} for k in ("spatial","dooe")}}}))
        paths = paths or ["2026_15_MIN_NE/native_receipt.json", "2026_15_MIN_NE/sim_v7/2026_15_MIN_NE.sim_v7.json"]
        rows = [{"path": p, "sha256": sha256((self.art / p).read_bytes()).hexdigest()} for p in paths]
        data = json.dumps({"schema": "nfl-native-run-archive/1", "run_id": run,
                           "native_receipt": "2026_15_MIN_NE/native_receipt.json", "files": rows}).encode()
        (self.art / "manifest.json").write_bytes(data)
        return sha256(data).hexdigest()

    def bundle(self, run="run-1", pin=None):
        return mod.validated_bundle(self.art, run, "manifest.json", pin or self.manifest(run))

    def test_roundtrip_and_no_overwrite(self):
        payload = self.bundle()
        commit = mod.archive(payload, "run-1", str(self.remote), self.env)
        self.assertEqual(call(self.remote, "rev-parse", mod.BRANCH), commit)
        for name, data in payload.items():
            self.assertEqual(call(self.remote, "show", f"{commit}:runs/run-1/{name}"), data.decode())
        with self.assertRaisesRegex(ValueError, "already exists"):
            mod.archive(payload, "run-1", str(self.remote), self.env)
        self.assertEqual(call(self.remote, "rev-parse", mod.BRANCH), commit)

    def test_race_refuses_without_overwriting(self):
        payload = self.bundle()
        original = mod.git
        competing_commit = []

        def race(args, cwd, env):
            if args[0] == "push":
                call(self.seed, "-c", "user.name=test", "-c", "user.email=test@example.org",
                     "commit", "--allow-empty", "-m", "concurrent write")
                call(self.seed, "push", str(self.remote), mod.BRANCH)
                competing_commit.append(call(self.seed, "rev-parse", "HEAD"))
            return original(args, cwd, env)

        with patch.object(mod, "git", side_effect=race), self.assertRaisesRegex(ValueError, "concurrent"):
            mod.archive(payload, "run-1", str(self.remote), self.env)
        self.assertEqual(call(self.remote, "rev-parse", mod.BRANCH), competing_commit[0])

    def test_bad_manifest_or_artifact_hash(self):
        pin = self.manifest()
        with self.assertRaisesRegex(ValueError, "manifest SHA"):
            self.bundle(pin="0"*64)
        (self.art / "2026_15_MIN_NE/sim_v7/2026_15_MIN_NE.sim_v7.json").write_text("bad")
        with self.assertRaisesRegex(ValueError, "artifact SHA"):
            self.bundle(pin=pin)

    def test_duplicate_or_missing_receipt_and_unreviewed_log(self):
        for paths, message in ((["2026_15_MIN_NE/sim_v7/2026_15_MIN_NE.sim_v7.json"], "not in"), (["2026_15_MIN_NE/native_receipt.json"]*2, "duplicate")):
            with self.subTest(paths=paths), self.assertRaisesRegex(ValueError, message):
                self.bundle(pin=self.manifest(paths=paths))
        (self.art / "output.log").write_text("never archive stdout")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            self.bundle(pin=self.manifest(paths=["2026_15_MIN_NE/native_receipt.json", "output.log"]))

    def test_path_symlink_and_size_refusal(self):
        (self.art / "link.json").symlink_to(self.tmp / "secret.json")
        (self.tmp / "secret.json").write_text("secret")
        with self.assertRaisesRegex(ValueError, "symlinked"):
            self.bundle(pin=self.manifest(paths=["2026_15_MIN_NE/native_receipt.json", "link.json"]))
        with self.assertRaisesRegex(ValueError, "relative"):
            mod.safe_name("../outside.json")
        with patch.object(mod, "MAX_BYTES", 8), self.assertRaisesRegex(ValueError, "budget"):
            self.bundle()

    def test_auth_outputs_not_emitted_and_execute_pin_checked(self):
        self.assertNotIn("LEARNING_STATE_TOKEN", self.env)
        self.assertNotIn("fake-local-test-token", str(self.env["GIT_CONFIG_VALUE_0"]))
        self.manifest()
        name = "2026_15_MIN_NE/native_receipt.json"
        data = json.loads((self.art / name).read_text())
        data["stages"]["sim_v7"]["sha256"] = "0"*64
        (self.art / name).write_text(json.dumps(data))
        manifest = self.art / "manifest.json"
        doc = json.loads(manifest.read_text())
        doc["files"][0]["sha256"] = sha256((self.art / name).read_bytes()).hexdigest()
        manifest.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "receipt stage output SHA"):
            self.bundle(pin=sha256(manifest.read_bytes()).hexdigest())
