"""Regression: sunday/jobs.py handed one queued job to two workers when they raced between SELECT and UPDATE."""
from datetime import datetime, timezone

from sunday.jobs import JobStore


def test_second_worker_does_not_receive_a_job_leased_to_the_first(tmp_path):
    now = datetime(2026, 12, 20, 16, 0, tzinfo=timezone.utc)
    a, b = JobStore(tmp_path / "j.sqlite"), JobStore(tmp_path / "j.sqlite")
    a.enqueue(game_id="G", window="research", idempotency_key="k1")
    real_execute = b.conn.execute
    state = {"raced": False}

    class Wrapped:
        """b's SELECT sees the job queued, then a claims it before b's UPDATE runs."""

        def __getattr__(self, name):
            return getattr(b_conn, name)

        def execute(self, sql, *args):
            res = real_execute(sql, *args)
            if sql.strip().startswith("SELECT * FROM jobs WHERE status = 'queued'") and not state["raced"]:
                state["raced"] = True
                row = res.fetchone()
                res.close()  # release the read so worker-a can write
                assert a.claim("worker-a", now)["lease_owner"] == "worker-a"
                return type("Seen", (), {"fetchone": staticmethod(lambda: row)})()
            return res

    b_conn = b.conn
    b.conn = Wrapped()
    got = b.claim("worker-b", now)
    assert got is None  # before the fix: the row leased to worker-a was returned to worker-b
    b.conn = b_conn
