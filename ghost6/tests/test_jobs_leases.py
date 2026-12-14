"""Acceptance 6, 7, 15, 17: leases, crash recovery, provider outage, retries, dead letters, game workflow."""
import subprocess

import pytest

from ghost6 import schedule
from ghost6.jobs import JobQueue, MissingCredential, plan_game_jobs
from ghost6.leases import FileLease, GitLease, LeaseHeld

T0 = "2026-12-20T20:00:00Z"


def q(store, owner="worker-a"):
    return JobQueue(store, owner=owner, jitter=lambda: 0.0)


def test_file_lease_is_exclusive_expires_and_fences(tmp_path):
    L = FileLease(tmp_path)
    a = L.acquire("job:x", "a", ttl_s=60, now="2026-12-20T00:00:00Z")
    with pytest.raises(LeaseHeld):
        L.acquire("job:x", "b", ttl_s=60, now="2026-12-20T00:00:30Z")
    b = L.acquire("job:x", "b", ttl_s=60, now="2026-12-20T00:01:01Z")  # a's lease expired
    assert b.fence == a.fence + 1
    with pytest.raises(LeaseHeld):
        L.renew(a, now="2026-12-20T00:01:02Z")  # stale holder cannot renew


def _bare(tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    return str(remote)


def test_git_lease_compare_and_swap_between_two_environments(tmp_path):
    """Real git CAS against a local bare repository (stand-in for GitHub; not a mock)."""
    remote = _bare(tmp_path)
    gh, render = GitLease(remote), GitLease(remote)
    a = gh.acquire("learning-cycle", "github_actions", ttl_s=600, now="2026-12-20T00:00:00Z")
    with pytest.raises(LeaseHeld):
        render.acquire("learning-cycle", "render", ttl_s=600, now="2026-12-20T00:05:00Z")
    b = render.acquire("learning-cycle", "render", ttl_s=600, now="2026-12-20T00:11:00Z")
    assert b.fence == a.fence + 1
    with pytest.raises(LeaseHeld):
        gh.renew(a, now="2026-12-20T00:12:00Z")


def test_idempotency_key_returns_existing_job(store):
    jq = q(store)
    a = jq.enqueue("statistical_grading", game_id="G", idempotency_key="grade:G", now=T0)
    b = jq.enqueue("statistical_grading", game_id="G", idempotency_key="grade:G", now=T0)
    assert not a["duplicate"] and b["duplicate"]
    assert len(store.query("job_event", key="grade:G")) == 1


def test_provider_outage_retries_with_backoff_then_succeeds(store):
    jq = q(store)
    jq.enqueue("pull", idempotency_key="pull:1", now=T0)
    calls = {"n": 0}

    def flaky(job, hb):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("ESPN 503")
        return "ok"

    s = jq.run_due({"pull": flaky}, now=T0)[0]
    assert s["status"] == "retry_wait" and s["retry_at"] == "2026-12-20T20:00:30Z"  # 30 s
    assert jq.run_due({"pull": flaky}, now="2026-12-20T20:00:10Z") == []  # not due yet
    s = jq.run_due({"pull": flaky}, now="2026-12-20T20:00:31Z")[0]
    assert s["status"] == "retry_wait" and s["retry_at"] == "2026-12-20T20:01:31Z"  # 60 s (exponential)
    s = jq.run_due({"pull": flaky}, now="2026-12-20T20:02:00Z")[0]
    assert s["status"] == "succeeded" and s["attempts"] == 3 and len(s["errors"]) == 2


def test_dead_letter_after_max_attempts_and_requeue(store):
    jq = q(store)
    jq.enqueue("pull", idempotency_key="pull:dead", max_attempts=2, now=T0)
    boom = {"pull": lambda job, hb: (_ for _ in ()).throw(RuntimeError("bad payload"))}
    jq.run_due(boom, now=T0)
    s = jq.run_due(boom, now="2026-12-20T21:00:00Z")[0]
    assert s["status"] == "dead_letter"
    assert jq.reconcile(now="2026-12-20T21:00:00Z")["dead_letter"][0]["key"] == "pull:dead"
    assert jq.requeue_dead_letter("pull:dead", now="2026-12-20T22:00:00Z")["status"] == "queued"


def test_stalled_job_after_crash_is_recovered_by_a_restarted_service(store):
    jq = q(store, owner="crashed-worker")
    jq.enqueue("film_analysis", idempotency_key="film:G", now=T0)

    def crash(job, hb):
        raise SystemExit("process killed")  # BaseException: escapes the handler like a hard kill

    with pytest.raises(SystemExit):
        jq.run_due({"film_analysis": crash}, now=T0, lease_ttl_s=60)
    assert jq.state("film:G")["status"] == "running"
    restarted = q(store, owner="new-worker")  # new process after restart/redeploy, same durable state
    assert restarted.recover_stalled(now="2026-12-20T20:00:30Z") == []  # lease still valid
    assert restarted.recover_stalled(now="2026-12-20T20:02:00Z") == ["film:G"]
    s = restarted.run_due({"film_analysis": lambda j, hb: "watched"}, now="2026-12-20T20:02:00Z")[0]
    assert s["status"] == "succeeded" and s["attempts"] == 2


def test_heartbeat_keeps_long_job_alive(store):
    jq = q(store)
    jq.enqueue("long", idempotency_key="long:1", now=T0)
    seen = {}

    def long(job, hb):
        lease = hb(at=schedule.parse_ts("2026-12-20T20:00:50Z"))
        seen["fence"] = lease.fence
        return "done"

    assert jq.run_due({"long": long}, now=T0, lease_ttl_s=60)[0]["status"] == "succeeded"


def test_missing_credential_parks_without_dead_letter(store):
    jq = q(store)
    jq.enqueue("film_analysis", idempotency_key="film:x", max_attempts=1, now=T0)

    def need_key(job, hb):
        raise MissingCredential("GEMINI_API_KEY not configured", details={"missing": "GEMINI_API_KEY"})

    s = jq.run_due({"film_analysis": need_key}, now=T0)[0]
    assert s["status"] == "waiting_credential" and s["missing"] == "GEMINI_API_KEY"
    s = jq.run_due({"film_analysis": lambda j, hb: "watched"}, now="2026-12-20T21:00:01Z")[0]
    assert s["status"] == "succeeded"


def test_final_status_controls_postgame_and_film_failure_never_blocks_grading(store):
    g = schedule.game("2026_14_NO_CAR")
    jq = q(store)
    jobs = plan_game_jobs(jq, g, status="in_progress", now="2026-12-13T19:00:00Z")
    assert {j["key"] for j in jobs} == {"pregame_recall:2026_14_NO_CAR"}  # no grading from the clock alone
    plan_game_jobs(jq, g, status="final", now="2026-12-13T21:30:00Z")
    handlers = {
        "statistical_grading": lambda j, hb: "graded",
        "film_analysis": lambda j, hb: (_ for _ in ()).throw(MissingCredential("no keys", details={"missing": "YOUTUBE_API_KEY"})),
        "learning_cycle": lambda j, hb: "learned",
        "pregame_recall": lambda j, hb: "late",
    }
    out = {s["key"]: s for s in jq.run_due(handlers, now="2026-12-13T21:31:00Z")}
    assert out["pregame_recall:2026_14_NO_CAR"]["status"] == "dead_letter"  # deadline (kickoff) passed: never run late
    assert out["statistical_grading:2026_14_NO_CAR"]["status"] == "succeeded"
    assert out["film_analysis:2026_14_NO_CAR"]["status"] == "waiting_credential"
    # learning_cycle depends only on grading; run order may need a second pass
    jq.run_due(handlers, now="2026-12-13T21:32:00Z")
    assert jq.state("learning_cycle:2026_14_NO_CAR")["status"] == "succeeded"
    # pending film resumes automatically once the credential exists
    s = jq.run_due({"film_analysis": lambda j, hb: "watched"}, now="2026-12-13T23:00:00Z")[0]
    assert s["status"] == "succeeded"


def test_learning_cycle_waits_for_grading(store):
    jq = q(store)
    g = schedule.game("2026_14_NO_CAR")
    plan_game_jobs(jq, g, status="final", now="2026-12-13T21:30:00Z")
    out = jq.run_due({"learning_cycle": lambda j, hb: "x"}, now="2026-12-13T21:31:00Z", kinds={"learning_cycle"})
    assert out[0]["status"] == "waiting_dependency" and out[0]["waiting_on"] == ["statistical_grading:2026_14_NO_CAR"]


def test_playoff_games_plan_the_same_jobs(store, extra_schedule):
    g = schedule.game("2026_22_DEN_PHI")
    assert g.is_playoff and g.slot == "playoff_super_bowl"
    jobs = plan_game_jobs(q(store), g, status="final", now="2027-02-08T03:00:00Z")
    assert {j["kind"] for j in jobs} == {"pregame_recall", "statistical_grading", "film_analysis", "learning_cycle"}
