"""Opt-in, append-only transport for reviewed native artifacts; not a forecast runner."""
import argparse
import base64
import json
import os
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile

BRANCH = "data/native-run-archive"
REMOTE = "https://github.com/GhostPapii21/nfl-matchup-database.git"
MAX_BYTES = 32 * 1024 * 1024
MAX_MANIFEST = 65536
MAX_FILES = 24
MAX_GIT_SECS = 60
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def safe_name(name):
    if not isinstance(name, str):
        raise ValueError("invalid relative artifact path")
    path = PurePosixPath(name)
    if (path.is_absolute() or not path.parts or path.as_posix() != name
            or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", p)
                   for p in path.parts)):
        raise ValueError("invalid relative artifact path")
    return path


def bounded_read(root, name, cap):
    if cap < 0:
        raise ValueError("archive size budget exceeded")
    path = root.joinpath(*safe_name(name).parts)
    if path.resolve() != path or not path.is_file():
        raise ValueError("missing, non-regular, or symlinked artifact")
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    if len(data) > cap:
        raise ValueError("archive size budget exceeded")
    return data


def validated_bundle(root, run_id, manifest, pin):
    if not isinstance(run_id, str) or not ID.fullmatch(run_id):
        raise ValueError("invalid run ID")
    if not isinstance(pin, str) or not DIGEST.fullmatch(pin):
        raise ValueError("invalid manifest SHA-256")
    root = root.resolve(strict=True)
    raw = bounded_read(root, manifest, MAX_MANIFEST)
    if sha256(raw).hexdigest() != pin:
        raise ValueError("manifest SHA-256 mismatch")
    doc = json.loads(raw)
    files = doc["files"]
    if (doc["schema"] != "nfl-native-run-archive/1" or doc["run_id"] != run_id
            or not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES):
        raise ValueError("invalid manifest identity or inventory")
    data = {"archive-manifest.json": raw}
    receipt_path = doc["native_receipt"]
    if PurePosixPath(receipt_path).name != "native_receipt.json":
        raise ValueError("native receipt must be explicitly named")
    remaining = MAX_BYTES - len(raw)
    for row in files:
        name = row["path"]
        safe_name(name)
        if name in data or name == manifest:
            raise ValueError("duplicate or reserved artifact path")
        # Artifact data only. Never upload process logs, environment, archives,
        # scripts or arbitrary source material through this transport.
        if PurePosixPath(name).suffix not in {".json", ".csv", ".npz", ".parquet"}:
            raise ValueError("unsupported artifact type")
        payload = bounded_read(root, name, remaining)
        if sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError("artifact SHA-256 mismatch")
        data[name] = payload
        remaining -= len(payload)
    if receipt_path not in data:
        raise ValueError("native receipt is not in the pinned inventory")
    receipt = json.loads(data[receipt_path])
    if receipt.get("schema") != "nfl-week15-native-orchestration/1":
        raise ValueError("unsupported native receipt")
    game = receipt["game_id"]
    if not re.fullmatch(r"20\d{2}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}", game):
        raise ValueError("invalid receipt game identity")
    if receipt_path != f"{game}/native_receipt.json":
        raise ValueError("receipt path does not match game")
    stages = receipt["stages"]
    if set(stages) != {"sim_v7", "spatial", "dooe"}:
        raise ValueError("incomplete native receipt stage census")
    names = {"sim_v7": "sim_v7.json", "spatial": "sp.json", "dooe": "dooe.json"}
    expected_files = {"archive-manifest.json", receipt_path}
    for key, stage in stages.items():
        if stage["status"] == "EXECUTED":
            expected = f"{game}/{key}/{game}.{names[key]}"
            if stage.get("path") != expected or expected not in data:
                raise ValueError("receipt references missing or unexpected stage output")
            expected_files.add(expected)
            if stage.get("sha256") != sha256(data[expected]).hexdigest():
                raise ValueError("receipt stage output SHA-256 mismatch")
        elif stage["status"] != "REFUSED":
            raise ValueError("unknown native stage status")
    recall = receipt.get("ghost6_recall")
    if recall and recall.get("path"):
        name = recall["path"]
        if (not name.startswith(game + "/") or name not in data
                or recall.get("sha256") != sha256(data[name]).hexdigest()):
            raise ValueError("receipt recall SHA-256 mismatch")
        expected_files.add(name)
    if set(data) != expected_files:
        raise ValueError("inventory contains files not referenced by the native receipt")
    return data


def git(args, cwd, env):
    result = subprocess.run(["git", *args], cwd=cwd, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=MAX_GIT_SECS, check=False)
    if result.returncode:
        return None
    return result.stdout.decode("utf-8").strip()


def archive(bundle, run_id, remote, env):
    # remote injection is intentionally only available to repository tests;
    # the executable uses the exact existing authorized HTTPS repository.
    with tempfile.TemporaryDirectory(prefix="native-archive-") as folder:
        work = Path(folder) / "repo"
        if git(["clone", "--quiet", "--depth", "1", "--single-branch", "--branch", BRANCH,
                "--", remote, str(work)], folder, env) is None:
            raise ValueError("archive branch or authorized clone unavailable")
        directory = work / "runs" / run_id
        if (work / "runs").is_symlink() or directory.exists() or directory.is_symlink():
            raise ValueError("archive destination already exists or is unsafe")
        directory.mkdir(parents=True)
        for name, payload in sorted(bundle.items()):
            destination = directory / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(payload)
        commands = [
            ["add", "--", f"runs/{run_id}"],
            ["-c", "user.name=Ghost6 Render Archive", "-c", "user.email=ghost6-archive@users.noreply.github.com",
             "commit", "-qm", f"Archive native research run {run_id}"],
        ]
        for cmd in commands:
            if git(cmd, work, env) is None:
                raise ValueError("could not prepare append-only commit")
        commit = git(["rev-parse", "HEAD"], work, env)
        if not commit:
            raise ValueError("could not verify prepared commit")
        if git(["push", "--quiet", "origin", f"HEAD:refs/heads/{BRANCH}"], work, env) is None:
            raise ValueError("archive push refused (auth or concurrent branch update); no retry")
        return commit


def token_env(token):
    # Passing a scoped extraHeader via environment keeps credentials out of
    # argv, remotes, submitted artifacts, and process output. Strip inherited
    # git trace/config overrides so provider diagnostics do not echo headers.
    safe = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and
            k not in {"LEARNING_STATE_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"}}
    return dict(safe, GIT_CONFIG_COUNT="3",
                GIT_CONFIG_KEY_0="http.https://github.com/.extraHeader",
                GIT_CONFIG_VALUE_0="Authorization: Basic " +
                base64.b64encode(("x-access-token:" + token).encode()).decode(),
                GIT_CONFIG_KEY_1="credential.helper", GIT_CONFIG_VALUE_1="",
                GIT_CONFIG_KEY_2="http.followRedirects", GIT_CONFIG_VALUE_2="false",
                GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                GIT_TERMINAL_PROMPT="0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    a = parser.parse_args()
    if os.environ.get("NATIVE_ARCHIVE_ENABLE") != "1" or not os.environ.get("LEARNING_STATE_TOKEN"):
        print(json.dumps({"status": "REFUSED", "reason": "archive opt-in and authorized credential required"}))
        return 2
    try:
        bundle = validated_bundle(a.artifact_root, a.run_id, a.manifest, a.manifest_sha256)
        commit = archive(bundle, a.run_id, REMOTE, token_env(os.environ["LEARNING_STATE_TOKEN"]))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, subprocess.TimeoutExpired):
        # Raw exceptions and Git responses never enter provider logs.
        print(json.dumps({"status": "REFUSED", "reason": "invalid evidence, archive conflict, or transport failure"}))
        return 2
    print(json.dumps({"status": "ARCHIVED", "branch": BRANCH, "commit": commit,
                      "run_id": a.run_id, "manifest_sha256": a.manifest_sha256}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
