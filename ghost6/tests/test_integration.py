"""Acceptance 17 + 18: full pregame-to-postgame flow on durable state, regular season and playoffs."""
from ghost6 import recall, schedule, services
from ghost6.jobs import JobQueue, MissingCredential, plan_game_jobs


def _handlers(store, film_ok):
    def pregame(job, hb):
        r = recall.mandatory_recall(job["game_id"], job["now"],
                                    entrypoint="ghost6.jobs.pregame_recall", store=store)
        assert r["state"] != "BLOCKED", r["blockers"]
        return {"receipt_id": r["receipt_id"], "state": r["state"]}

    def film(job, hb):
        if not film_ok["ok"]:
            raise MissingCredential("no video credentials", details={"missing": "GEMINI_API_KEY"})
        return "film via external analyst"

    return {"pregame_recall": pregame, "statistical_grading": lambda j, hb: "graded",
            "film_analysis": film, "learning_cycle": lambda j, hb: "lessons written"}


def _flow(store, gid, pre_time, final_time, later_time):
    g = schedule.game(gid)
    film_ok = {"ok": False}
    jq = JobQueue(store, owner="svc", jitter=lambda: 0.0)
    plan_game_jobs(jq, g, status="scheduled", now=pre_time)
    out = jq.run_due(_handlers(store, film_ok), now=pre_time)
    assert out[0]["status"] == "succeeded", out
    assert services.learning_status(gid, store)["recallVerified"] is True
    # restart the service between kickoff and final
    jq2 = JobQueue(store, owner="svc-restarted", jitter=lambda: 0.0)
    plan_game_jobs(jq2, g, status="final", now=final_time)
    jq2.run_due(_handlers(store, film_ok), now=final_time)
    jq2.run_due(_handlers(store, film_ok), now=final_time)
    st = {s["key"].split(":")[0]: s["status"] for s in jq2.all_states() if s["game_id"] == gid}
    assert st == {"pregame_recall": "succeeded", "statistical_grading": "succeeded",
                  "film_analysis": "waiting_credential", "learning_cycle": "succeeded"}
    film_ok["ok"] = True
    jq2.run_due(_handlers(store, film_ok), now=later_time)
    assert jq2.state(f"film_analysis:{gid}")["status"] == "succeeded"
    # replaying the whole plan is a no-op (idempotency keys)
    before = len(store.query("job_event"))
    plan_game_jobs(jq2, g, status="final", now=later_time)
    assert len(store.query("job_event")) == before


def test_full_regular_season_flow(store):
    _flow(store, "2026_15_NO_TB", "2026-12-20T16:45:00Z", "2026-12-20T21:30:00Z", "2026-12-20T23:00:00Z")


def test_full_playoff_flow(store, extra_schedule):
    _flow(store, "2026_19_HOU_BUF", "2027-01-16T20:15:00Z", "2027-01-17T01:00:00Z", "2027-01-17T03:00:00Z")


def test_health_report_is_honest(store):
    from ghost6.health import health_report, to_markdown
    rep = health_report(store, probe_graphql=True)
    assert rep["productionReady"] is False
    assert rep["continuity"]["verdict"] == "UNVERIFIED"
    assert all(v["ok"] for v in rep["graphql"].values()), rep["graphql"]
    assert "NOT READY" in to_markdown(rep)
