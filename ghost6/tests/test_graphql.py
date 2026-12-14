"""Acceptance 1, 2, 3, 12, 13: schema/resolvers, point-in-time, leakage, film intake, unauthorized mutation."""
import pytest

from ghost6 import services
from ghost6.core import LeakageError
from ghost6.gql.api import SCHEMA, RateLimiter, execute_request, measure, token_hash
from graphql import parse

TOKENS = {token_hash("reader-token"): {"principal": "grok", "roles": ["reader"]},
          token_hash("analyst-token"): {"principal": "gemini", "roles": ["analyst"]},
          token_hash("ops-token"): {"principal": "ops", "roles": ["reader", "operator"]}}


def run(store, query, variables=None, token="reader-token", limiter=None):
    return execute_request({"query": query, "variables": variables or {}}, authorization=f"Bearer {token}",
                           tokens=TOKENS, store=store, limiter=limiter or RateLimiter(10_000))


def test_schema_builds_and_every_query_field_has_a_resolver():
    from ghost6.gql.api import Root
    for name in SCHEMA.query_type.fields:
        assert hasattr(Root, name), name
    for name in SCHEMA.mutation_type.fields:
        assert hasattr(Root, name), name


def test_requires_a_known_token(store):
    r = execute_request({"query": "{ schemaVersion }"}, authorization=None, tokens=TOKENS, store=store)
    assert r["errors"][0]["extensions"]["code"] == "UNAUTHENTICATED"
    r = execute_request({"query": "{ schemaVersion }"}, authorization="Bearer wrong", tokens=TOKENS, store=store)
    assert r["errors"][0]["extensions"]["code"] == "UNAUTHENTICATED"


def test_reader_cannot_mutate_and_operator_field_needs_operator(store):
    m = ('mutation { submitFilmObservations(input: {gameId: "2026_14_NO_CAR", videoId: "abc", '
         'officialSourceUrl: "https://www.nfl.com/videos/x", analystName: "x", modelVersion: "y", '
         'watchedAt: "2026-12-14T00:00:00Z", observations: []}) { status } }')
    assert run(store, m)["errors"][0]["extensions"]["code"] == "FORBIDDEN"
    assert run(store, "{ operationalStatus { generatedAt } }")["errors"][0]["extensions"]["code"] == "FORBIDDEN"
    ok = run(store, "{ operationalStatus { generatedAt memory continuity } }", token="ops-token")
    assert "errors" not in ok and ok["data"]["operationalStatus"]["continuity"]["verdict"] != "VERIFIED"


def test_depth_and_complexity_limits(store, monkeypatch):
    import ghost6.gql.api as api
    monkeypatch.setattr(api, "MAX_DEPTH", 3)
    r = run(store, '{ gameIntelligence(gameId: "2026_14_NO_CAR", asOf: "2026-12-13T17:00:00Z") { game { gameId } } }')
    assert "errors" not in r
    r = run(store, '{ relevantLessons(gameId: "2026_14_NO_CAR", asOf: "2026-12-13T17:00:00Z") { edges { node { ... on Lesson { verification { passed } } } } } }')
    assert r["errors"][0]["extensions"]["code"] == "QUERY_TOO_DEEP"
    monkeypatch.setattr(api, "MAX_DEPTH", 10)
    monkeypatch.setattr(api, "MAX_COMPLEXITY", 50)
    r = run(store, '{ games(season: 2026, first: 500) { edges { node { gameId slot kickoffUtc } } } }')
    assert r["errors"][0]["extensions"]["code"] == "QUERY_TOO_COMPLEX"
    assert measure(parse("{ a { b { c } } }"))[0] == 3


def test_rate_limit(store):
    lim = RateLimiter(per_min=2)
    assert "errors" not in run(store, "{ schemaVersion }", limiter=lim)
    assert "errors" not in run(store, "{ schemaVersion }", limiter=lim)
    assert run(store, "{ schemaVersion }", limiter=lim)["errors"][0]["extensions"]["code"] == "RATE_LIMITED"


def test_batching_and_pagination(store):
    res = execute_request([{"query": '{ games(season: 2026, week: 15, first: 5) { totalCount pageInfo { hasNextPage endCursor } edges { node { gameId } } } }'},
                           {"query": "{ schemaVersion }"}], authorization="Bearer reader-token", tokens=TOKENS, store=store)
    assert isinstance(res, list) and len(res) == 2
    page1 = res[0]["data"]["games"]
    assert page1["totalCount"] == 16 and page1["pageInfo"]["hasNextPage"]
    cur = page1["pageInfo"]["endCursor"]
    page2 = run(store, '{ games(season: 2026, week: 15, first: 20, after: "%s") { edges { node { gameId } } pageInfo { hasNextPage } } }' % cur)
    ids1 = [e["node"]["gameId"] for e in page1["edges"]]
    ids2 = [e["node"]["gameId"] for e in page2["data"]["games"]["edges"]]
    assert len(ids2) == 11 and not set(ids1) & set(ids2)


def test_structured_error_for_unknown_game_and_bad_datetime(store):
    r = run(store, '{ learningStatus(gameId: "2026_15_XXX_YYY") { gameId } }')
    assert r["errors"][0]["extensions"]["code"] == "NOT_FOUND"
    r = run(store, '{ gameIntelligence(gameId: "2026_14_NO_CAR", asOf: "2026-12-13 17:00") { asOf } }')
    assert r["errors"][0]["extensions"]["code"] in ("GRAPHQL_VALIDATION_FAILED", "INTERNAL_SERVER_ERROR")


Q_GI = '''query($t: DateTime!) { gameIntelligence(gameId: "2026_14_NO_CAR", asOf: $t) {
  asOf provenance { path commit committedAt } freshness { newestEvidenceAt stale } contentHash
  evidenceCompleteness { score missing } unavailable { field reason } quarterbackProfiles { team starter } } }'''


def test_point_in_time_board_is_the_pregame_commit_not_the_rebuilt_file(store):
    """The NO@CAR board was rebuilt at 19:39Z, after the 18:00Z kickoff. A pregame question must not see it."""
    pre = run(store, Q_GI, {"t": "2026-12-13T17:59:00Z"})["data"]["gameIntelligence"]
    board = [p for p in pre["provenance"] if p["path"] == "dashboard/data/2026_14_NO_CAR.json"]
    if not board:
        pytest.skip("checkout history does not reach the pregame board commit (shallow clone)")
    assert board[0]["committedAt"] < "2026-12-13T18:00:00"
    post = run(store, Q_GI, {"t": "2026-12-13T21:00:00Z"})["data"]["gameIntelligence"]
    assert post["contentHash"] != pre["contentHash"]


def test_no_lesson_or_evidence_after_the_cutoff(store):
    as_of = "2026-11-12T00:00:00Z"
    rl = services.relevant_lessons("2026_11_NO_CHI", as_of, store=store)
    assert all(x["availableAt"] < "2026-11-12T00:00:00Z" for x in rl["native"] + rl["external"])
    later = services.relevant_lessons("2026_11_NO_CHI", "2026-12-14T00:00:00Z", store=store)
    assert len(later["native"]) > len(rl["native"])  # lessons written later exist but were not leaked


def test_final_leakage_guard_rejects_late_payloads():
    with pytest.raises(LeakageError):
        services._assert_pit({"a": [{"availableAt": "2026-12-14T00:00:00Z"}]}, "2026-12-13T00:00:00Z")


def test_grades_are_null_before_the_result_exists(store):
    q = '{ forecastGrades(gameId: "2026_13_GB_NO", asOf: "%s") { totalCount } }'
    assert run(store, q % "2026-12-06T12:00:00Z")["data"]["forecastGrades"]["totalCount"] == 0
    assert run(store, q % "2026-12-14T00:00:00Z")["data"]["forecastGrades"]["totalCount"] > 0


def test_unavailable_evidence_is_null_with_a_reason(store):
    d = run(store, Q_GI, {"t": "2026-12-20T12:00:00Z"})  # NO_CAR board exists; ask about a missing section
    gi = d["data"]["gameIntelligence"]
    fields = {u["field"] for u in gi["unavailable"]}
    assert {"contractIncentives", "coachingTendencies"} <= fields
    assert all(u["reason"] for u in gi["unavailable"])


def test_relevant_lessons_contract_shape(store):
    q = '''{ relevantLessons(gameId: "2026_15_NO_TB", asOf: "2026-12-20T12:00:00Z", first: 100) { totalCount edges { node {
       __typename ... on Lesson { lessonId mechanism supportingEvidence counterexamples applicability confidence validationStatus activationStatus }
       ... on ExternalLesson { lessonId mechanism supportingEvidence counterexamples applicability confidence validationStatus activationStatus mandatory } } } } }'''
    r = run(store, q)
    assert "errors" not in r, r.get("errors")
    nodes = [e["node"] for e in r["data"]["relevantLessons"]["edges"]]
    assert nodes and all(n["lessonId"] and n["validationStatus"] for n in nodes)


def test_learning_status_contract(store):
    q = '''{ learningStatus(gameId: "2026_14_NO_CAR") { playByPlayReconciled forecastsGraded filmAnalyzed
        comprehensionVerified lessonsPersisted recallVerified outstandingBlockers } }'''
    r = run(store, q)["data"]["learningStatus"]
    assert r["outstandingBlockers"] and r["filmAnalyzed"] is False
    # External analyst notes can support comprehension, but do not mean Ghost6 processed visual frames.
    if r.get("externalFilmAnalysisAvailable"):
        assert r["comprehensionVerified"] is True


def test_recall_preflight_does_not_persist(store):
    r = run(store, '{ recallPreflight(gameId: "2026_15_NO_TB", asOf: "2026-12-20T12:00:00Z") { state silentBypass checks { source status } } }')
    assert r["data"]["recallPreflight"]["silentBypass"] is False
    assert store.query("recall_receipt") == []


def test_recall_preflight_exposes_prior_game_episodes(store):
    store.put("postgame_experience", "NO", {"game_id": "2026_14_NO_CAR", "evidence_hash": "sha256:x",
                                            "activation_status": "episodic_recall_only", "numerical_weight": 0},
              available_at="2026-12-14T20:00:00Z", recorded_at="2026-12-14T20:00:00Z")
    r = run(store, '{ recallPreflight(gameId: "2026_15_NO_TB", asOf: "2026-12-20T12:00:00Z") { postgameExperiences } }')
    eps = r["data"]["recallPreflight"]["postgameExperiences"]
    assert [e["game_id"] for e in eps] == ["2026_14_NO_CAR"]
    assert eps[0]["activation_status"] == "episodic_recall_only" and eps[0]["numerical_weight"] == 0


def test_manifest_lists_orphans(store):
    r = run(store, "{ intelligenceManifest(first: 100) { totalCount edges { node { artifactId exists orphaned } } } }")
    nodes = {e["node"]["artifactId"]: e["node"] for e in r["data"]["intelligenceManifest"]["edges"]}
    assert nodes["native_learning_ledger"]["orphaned"] is False
    assert nodes["defense_role_cards"]["exists"] is False
