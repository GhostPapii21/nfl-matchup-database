"""Execution leases with fencing tokens.

FileLease: one machine, many processes. Lease state lives in a JSON file guarded by flock.
GitLease:  many machines (GitHub Actions + Render). Lease state is a commit on a dedicated
           ref (refs/heads/ghost6-leases/<name>); acquire/renew/release are pushes with
           ``--force-with-lease=<ref>:<expected sha>``, which the git server applies only if the
           ref still points at the sha we read. That is an atomic compare-and-swap, so two
           environments can never both believe they hold the lease.

Both return a monotonically increasing ``fence`` token. Writers must pass it along and the
job layer refuses completions carrying a stale fence (a paused worker that wakes up after
its lease expired cannot overwrite a newer worker's result).
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from ghost6.core import Ghost6Error, iso, parse_ts, utcnow


class LeaseHeld(Ghost6Error):
    code = "LEASE_HELD"


@dataclass
class Lease:
    name: str
    owner: str
    fence: int
    expires_at: str

    def to_dict(self):
        return {"name": self.name, "owner": self.owner, "fence": self.fence, "expires_at": self.expires_at}


class FileLease:
    def __init__(self, directory: Path | str):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, name):
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
        return self.dir / f"{safe}.lease.json"

    def _update(self, name, fn):
        path = self._path(name)
        with open(str(path) + ".lock", "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = json.loads(path.read_text()) if path.exists() and path.stat().st_size else None
            new = fn(state)
            if new is not None:
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(new))
                os.replace(tmp, path)
            return new if new is not None else state

    def acquire(self, name: str, owner: str, ttl_s: int = 300, now=None) -> Lease:
        now = parse_ts(now) if now else utcnow()

        def fn(state):
            if state and state.get("owner") and state["owner"] != owner and parse_ts(state["expires_at"]) > now:
                raise LeaseHeld(f"lease {name} held by {state['owner']} until {state['expires_at']}",
                                details={"holder": state["owner"], "expires_at": state["expires_at"]})
            fence = (state or {}).get("fence", 0) + (0 if state and state.get("owner") == owner and parse_ts(state["expires_at"]) > now else 1)
            return {"owner": owner, "fence": fence, "expires_at": iso(now + timedelta(seconds=ttl_s))}

        s = self._update(name, fn)
        return Lease(name, s["owner"], s["fence"], s["expires_at"])

    def renew(self, lease: Lease, ttl_s: int = 300, now=None) -> Lease:
        now = parse_ts(now) if now else utcnow()

        def fn(state):
            if not state or state.get("owner") != lease.owner or state.get("fence") != lease.fence:
                raise LeaseHeld(f"lease {lease.name} lost (fence {lease.fence})")
            return {**state, "expires_at": iso(now + timedelta(seconds=ttl_s))}

        s = self._update(lease.name, fn)
        return Lease(lease.name, s["owner"], s["fence"], s["expires_at"])

    def release(self, lease: Lease):
        def fn(state):
            if state and state.get("owner") == lease.owner and state.get("fence") == lease.fence:
                return {**state, "owner": None, "expires_at": iso(utcnow())}
            return None

        self._update(lease.name, fn)

    def current(self, name: str):
        p = self._path(name)
        return json.loads(p.read_text()) if p.exists() and p.stat().st_size else None


class GitLease:
    """Distributed lease on a git remote. ``remote`` is a URL or path; credentials come from the
    caller's git configuration / credential helper and are never logged here."""

    def __init__(self, remote: str, prefix: str = "ghost6-leases"):
        self.remote = remote
        self.prefix = prefix

    def _ref(self, name):
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        return f"refs/heads/{self.prefix}/{safe}"

    def _git(self, *args, cwd=None, check=True):
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=env, timeout=60)
        if check and r.returncode != 0:
            raise Ghost6Error("git lease operation failed", code="LEASE_BACKEND_ERROR",
                              details={"stderr": r.stderr[-400:].replace(self.remote, "<remote>")})
        return r

    def _read(self, name):
        r = self._git("ls-remote", self.remote, self._ref(name), check=False)
        if r.returncode != 0:
            raise Ghost6Error("lease remote unreachable", code="LEASE_BACKEND_ERROR")
        line = r.stdout.strip()
        if not line:
            return None, None
        sha = line.split()[0]
        with tempfile.TemporaryDirectory() as d:
            self._git("init", "-q", cwd=d)
            self._git("fetch", "-q", "--depth", "1", self.remote, f"{self._ref(name)}:refs/lease", cwd=d)
            body = self._git("show", "refs/lease:lease.json", cwd=d).stdout
        return sha, json.loads(body)

    def _write(self, name, expected_sha, state):
        with tempfile.TemporaryDirectory() as d:
            self._git("init", "-q", cwd=d)
            Path(d, "lease.json").write_text(json.dumps(state, sort_keys=True))
            self._git("add", "lease.json", cwd=d)
            self._git("-c", "user.name=ghost6-lease", "-c", "user.email=ghost6-lease@users.noreply.github.com",
                      "commit", "-q", "-m", f"lease {name} fence {state['fence']} {state['owner']}", cwd=d)
            expect = expected_sha or ""
            r = self._git("push", "-q", f"--force-with-lease={self._ref(name)}:{expect}", self.remote,
                          f"HEAD:{self._ref(name)}", cwd=d, check=False)
            if r.returncode != 0:
                raise LeaseHeld(f"lease {name} changed under us (compare-and-swap lost)")

    def current(self, name: str):
        return self._read(name)[1]

    def acquire(self, name: str, owner: str, ttl_s: int = 900, now=None) -> Lease:
        now = parse_ts(now) if now else utcnow()
        sha, state = self._read(name)
        if state and state.get("owner") and state["owner"] != owner and parse_ts(state["expires_at"]) > now:
            raise LeaseHeld(f"lease {name} held by {state['owner']} until {state['expires_at']}")
        new = {"owner": owner, "fence": (state or {}).get("fence", 0) + 1, "expires_at": iso(now + timedelta(seconds=ttl_s))}
        self._write(name, sha, new)
        return Lease(name, owner, new["fence"], new["expires_at"])

    def renew(self, lease: Lease, ttl_s: int = 900, now=None) -> Lease:
        now = parse_ts(now) if now else utcnow()
        sha, state = self._read(lease.name)
        if not state or state.get("owner") != lease.owner or state.get("fence") != lease.fence:
            raise LeaseHeld(f"lease {lease.name} lost (fence {lease.fence})")
        new = {**state, "expires_at": iso(now + timedelta(seconds=ttl_s))}
        self._write(lease.name, sha, new)
        return Lease(lease.name, lease.owner, lease.fence, new["expires_at"])

    def release(self, lease: Lease):
        sha, state = self._read(lease.name)
        if state and state.get("owner") == lease.owner and state.get("fence") == lease.fence:
            self._write(lease.name, sha, {**state, "owner": None, "expires_at": iso(utcnow())})
