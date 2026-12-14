"""Durable, replayable job runner for the pregame and postgame loops.

State is an append-only stream of ``job_event`` records in Ghost6 memory, so it survives
service restarts, redeploys and runner interruptions, and it travels with the rest of the
memory between GitHub Actions and Render. The runner owns reliability only: business logic
lives in the handlers (Codex's pregame orchestrator, the PR #292 final-status watcher, the
statistical grader, the film pipeline).

Provided here: idempotency keys, leases with fencing, heartbeats (lease renewal), automatic
retries with exponential backoff, a dead-letter state, stalled-job detection and recovery,
dependency readiness, credential-missing parking (retried when the credential appears,
never dead-lettered for it), and a reconcile pass for scheduled runs.

Game steps: ``plan_game_jobs`` turns an observed kickoff / final status into jobs. Film and
statistical grading are separate jobs with no dependency on each other, so a failing film
job can never hold up grading, and a pending film job is retried automatically.
"""
from __future__ import annotations

import random
from datetime import timedelta

from ghost6.core import Ghost6Error, backoff_seconds, content_hash, iso, parse_ts, utcnow
from ghost6.leases import FileLease, LeaseHeld

TERMINAL = {"succeeded", "dead_letter", "cancelled"}


class MissingCredential(Ghost6Error):
    """Raise from a handler when a required secret is not configured. The job is parked as
    ``waiting_credential`` and retried on later reconciles; it is never dead-lettered for this."""

    code = "MISSING_CREDENTIAL"


class JobQueue:
    def __init__(self, store, leases=None, owner: str = "local", jitter=None):
        self.store = store
        self.leases = leases or FileLease(store.root / "leases")
        self.owner = owner
        self._jitter = jitter if jitter is not None else (lambda: random.random() * 0.2)

    # -- events -------------------------------------------------------------------
    def _event(self, key, event, now, **fields):
        seq = len(self.store.query("job_event", key=key)) + 1  # orders events that share a timestamp
        body = {"job": key, "event": event, "seq": seq, "at": iso(now), "owner": self.owner, **fields}
        return self.store.put("job_event", key, body, available_at=now, recorded_at=now)

    def events(self, key):
        return sorted((r["body"] for r in self.store.query("job_event", key=key)), key=lambda b: (b.get("seq", 0), b["at"]))

    def state(self, key) -> dict | None:
        evs = self.events(key)
        if not evs:
            return None
        s = {"key": key, "status": "queued", "attempts": 0, "errors": [], "history": len(evs)}
        for e in evs:
            ev = e["event"]
            if ev == "enqueued":
                s.update(kind=e["kind"], game_id=e.get("game_id"), payload=e.get("payload") or {},
                         requires=e.get("requires") or [], not_before=e.get("not_before"),
                         max_attempts=e.get("max_attempts", 6), deadline=e.get("deadline"), enqueued_at=e["at"])
            elif ev == "started":
                s.update(status="running", attempts=e["attempt"], fence=e["fence"], started_at=e["at"],
                         lease_expires_at=e.get("lease_expires_at"))
            elif ev == "succeeded":
                s.update(status="succeeded", result=e.get("result"), finished_at=e["at"])
            elif ev == "failed":
                s["errors"].append(e.get("error"))
                s.update(status="retry_wait", retry_at=e.get("retry_at"))
            elif ev == "abandoned":
                s["errors"].append(e.get("reason"))
                s.update(status="retry_wait", retry_at=e["at"])
            elif ev == "waiting_credential":
                s.update(status="waiting_credential", retry_at=e.get("retry_at"), missing=e.get("missing"))
            elif ev == "dead_letter":
                s.update(status="dead_letter", reason=e.get("reason"))
            elif ev == "requeued":
                s.update(status="queued", attempts=0, retry_at=None)
            elif ev == "cancelled":
                s.update(status="cancelled")
        return s

    def all_states(self):
        return [self.state(k) for k in self.store.keys("job_event")]

    # -- enqueue --------------------------------------------------------------------
    def enqueue(self, kind, *, idempotency_key=None, game_id=None, payload=None, requires=(), not_before=None,
                max_attempts=6, deadline=None, now=None) -> dict:
        now = parse_ts(now) if now else utcnow()
        key = idempotency_key or f"{kind}:{game_id or content_hash(payload or {})[:16]}"
        existing = self.state(key)
        if existing:
            return {**existing, "duplicate": True}
        self._event(key, "enqueued", now, kind=kind, game_id=game_id, payload=payload or {}, requires=list(requires),
                    not_before=iso(not_before) if not_before else None, max_attempts=max_attempts,
                    deadline=iso(deadline) if deadline else None)
        return {**self.state(key), "duplicate": False}

    def requeue_dead_letter(self, key, now=None, reason="operator requeue"):
        s = self.state(key)
        if not s or s["status"] != "dead_letter":
            raise Ghost6Error(f"{key} is not in the dead-letter state")
        self._event(key, "requeued", parse_ts(now) if now else utcnow(), reason=reason)
        return self.state(key)

    # -- readiness ------------------------------------------------------------------
    def _due(self, s, now):
        if s["status"] in TERMINAL or s["status"] == "running":
            return False
        if s.get("not_before") and parse_ts(s["not_before"]) > now:
            return False
        if s.get("retry_at") and parse_ts(s["retry_at"]) > now:
            return False
        return True

    def blocked_by(self, s) -> list[str]:
        out = []
        for dep in s.get("requires") or []:
            d = self.state(dep)
            if not d or d["status"] != "succeeded":
                out.append(dep)
        return out

    # -- recovery ---------------------------------------------------------------------
    def recover_stalled(self, now=None) -> list[str]:
        """A running job whose lease expired without a heartbeat crashed (restart, redeploy,
        cancelled runner). Mark it abandoned so the next pass retries it."""
        now = parse_ts(now) if now else utcnow()
        out = []
        for s in self.all_states():
            if s and s["status"] == "running" and s.get("lease_expires_at") and parse_ts(s["lease_expires_at"]) <= now:
                cur = self.leases.current(f"job:{s['key']}") if hasattr(self.leases, "current") else None
                if cur and cur.get("owner") and cur.get("fence") == s.get("fence") and parse_ts(cur["expires_at"]) > now:
                    continue  # heartbeat renewed the lease; the job is alive
                self._event(s["key"], "abandoned", now, attempt=s["attempts"], reason="lease expired without heartbeat (stalled)")
                if s["attempts"] >= s.get("max_attempts", 6):
                    self._event(s["key"], "dead_letter", now, reason="stalled on final attempt")
                out.append(s["key"])
        return out

    # -- run ------------------------------------------------------------------------
    def run_due(self, handlers: dict, now=None, lease_ttl_s=600, kinds=None) -> list[dict]:
        now = parse_ts(now) if now else utcnow()
        self.recover_stalled(now)
        outcomes = []
        for s in self.all_states():
            if not s or (kinds and s.get("kind") not in kinds) or not self._due(s, now):
                continue
            if s.get("deadline") and parse_ts(s["deadline"]) <= now and s["status"] == "queued" and s["attempts"] == 0:
                self._event(s["key"], "dead_letter", now, reason="deadline passed before first attempt (not run late)")
                outcomes.append(self.state(s["key"]))
                continue
            waiting = self.blocked_by(s)
            if waiting:
                outcomes.append({**s, "status": "waiting_dependency", "waiting_on": waiting})
                continue
            handler = handlers.get(s["kind"])
            if handler is None:
                outcomes.append({**s, "status": "no_handler"})
                continue
            outcomes.append(self._run_one(s, handler, now, lease_ttl_s))
        return outcomes

    def _run_one(self, s, handler, now, lease_ttl_s):
        key = s["key"]
        try:
            lease = self.leases.acquire(f"job:{key}", self.owner, ttl_s=lease_ttl_s, now=now)
        except LeaseHeld as exc:
            return {**s, "status": "leased_elsewhere", "detail": str(exc)}
        attempt = s["attempts"] + 1
        self._event(key, "started", now, attempt=attempt, fence=lease.fence, lease_expires_at=lease.expires_at)

        def heartbeat(at=None):
            nonlocal lease
            lease = self.leases.renew(lease, ttl_s=lease_ttl_s, now=at or utcnow())
            return lease

        job = {**s, "attempt": attempt, "fence": lease.fence, "now": iso(now)}
        try:
            result = handler(job, heartbeat)
        except MissingCredential as exc:
            retry = now + timedelta(hours=1)
            self._event(key, "waiting_credential", now, attempt=attempt, missing=exc.details.get("missing") or str(exc),
                         retry_at=iso(retry))
            self.leases.release(lease)
            return self.state(key)
        except Exception as exc:  # noqa: BLE001 - isolation is the contract; the error is recorded, never swallowed
            err = f"{type(exc).__name__}: {exc}"[:500]
            if attempt >= s.get("max_attempts", 6):
                self._event(key, "failed", now, attempt=attempt, error=err, retry_at=None)
                self._event(key, "dead_letter", now, reason=f"max attempts ({attempt}) reached", last_error=err)
            else:
                retry = now + timedelta(seconds=backoff_seconds(attempt, jitter=self._jitter()))
                self._event(key, "failed", now, attempt=attempt, error=err, retry_at=iso(retry))
            self.leases.release(lease)
            return self.state(key)
        # fencing: refuse to record success if the lease was lost meanwhile (paused / stale worker)
        try:
            self.leases.renew(lease, ttl_s=5, now=now)
        except LeaseHeld:
            self._event(key, "abandoned", now, attempt=attempt, reason="lease lost before completion; result discarded")
            return self.state(key)
        self._event(key, "succeeded", now, attempt=attempt, fence=lease.fence, result=_safe_result(result))
        self.leases.release(lease)
        return self.state(key)

    # -- reports --------------------------------------------------------------------
    def reconcile(self, now=None) -> dict:
        now = parse_ts(now) if now else utcnow()
        stalled = self.recover_stalled(now)
        states = [s for s in self.all_states() if s]
        by = {}
        for s in states:
            by.setdefault(s["status"], []).append(s["key"])
        return {"checked_at": iso(now), "stalled_recovered": stalled, "by_status": by,
                "dead_letter": [{"key": s["key"], "reason": s.get("reason"), "errors": s["errors"][-3:]}
                                for s in states if s["status"] == "dead_letter"],
                "waiting_credential": [{"key": s["key"], "missing": s.get("missing")} for s in states
                                       if s["status"] == "waiting_credential"]}


def _safe_result(result):
    if result is None or isinstance(result, (str, int, float, bool)):
        return result
    if isinstance(result, dict):
        return {k: v for k, v in result.items() if "token" not in k.lower() and "secret" not in k.lower() and "key" != k.lower()}
    return str(result)[:2000]


# -- game workflow ---------------------------------------------------------------------
PREGAME_LEAD = timedelta(minutes=90)


def plan_game_jobs(queue: JobQueue, game, *, status: str, now=None) -> list[dict]:
    """Create the jobs one game needs given its OBSERVED status.

    status: 'scheduled' | 'in_progress' | 'final' (from the official feed, e.g. ESPN STATUS_FINAL
    via PR #292's watcher, or nflverse scores as recovery). Postgame jobs are created only from a
    final status, never from the clock, so a delayed or rescheduled game cannot be graded early.
    """
    now = parse_ts(now) if now else utcnow()
    gid = game.game_id
    out = []
    if game.kickoff_utc:
        ko = parse_ts(game.kickoff_utc)
        out.append(queue.enqueue("pregame_recall", idempotency_key=f"pregame_recall:{gid}", game_id=gid,
                                 not_before=ko - PREGAME_LEAD, deadline=ko, now=now,
                                 payload={"kickoff": game.kickoff_utc, "slot": game.slot}))
    if status == "final":
        out.append(queue.enqueue("statistical_grading", idempotency_key=f"statistical_grading:{gid}", game_id=gid, now=now))
        out.append(queue.enqueue("film_analysis", idempotency_key=f"film_analysis:{gid}", game_id=gid, now=now,
                                 max_attempts=12))
        out.append(queue.enqueue("learning_cycle", idempotency_key=f"learning_cycle:{gid}", game_id=gid, now=now,
                                 requires=[f"statistical_grading:{gid}"]))
    return out
