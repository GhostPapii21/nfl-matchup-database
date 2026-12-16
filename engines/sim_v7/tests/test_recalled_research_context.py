from engines.sim_v7.matchup_intelligence import attach_recalled_research


def lesson(ident, teams, **overrides):
    return dict(lesson_key=ident, rid=ident, intake_id=ident, teams=teams,
                source_type="reconciled_research_intake_v1",
                activation_status="quarantined", numeric_weight=0,
                mechanism="Observed role distribution", supporting_evidence=["ledger"],
                caveats=["Alignment unavailable"], source_ref="ledger") | overrides


def test_recalled_research_is_consumed_as_context_only():
    receipt = {"external_lessons": [
        lesson("lac-receiver-role-w1-14", ["LAC", "SF"]),
        lesson("dal-receiver-role-w1-14", ["DAL", "SF"]),
        lesson("sea-receiver-role-w1-14", ["SEA"]),
        lesson("unsafe", ["SF"], numeric_weight=0.1),
    ]}
    report = {}
    context = attach_recalled_research(report, receipt, "LAC", "SF")
    assert report["recalled_research_context"] == context
    assert [x["use"] for x in context] == ["current_opponent_role_context", "historical_counterexample"]
    assert context[0]["offense"] == "SF"
    assert all(x["numeric_weight"] == 0 for x in context)
