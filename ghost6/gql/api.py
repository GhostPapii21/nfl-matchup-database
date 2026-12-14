"""GraphQL execution for Ghost6 (graphql-core 3.2, schema-first).

Request pipeline (``execute_request``):
  authenticate (bearer token -> principal + roles) -> rate limit (token bucket per principal)
  -> parse -> validate (spec rules + depth limit + complexity limit) -> execute with a per-request
  cache -> structured errors (extensions.code) -> extensions {schemaVersion, complexity, ms}.
Batching: a JSON list of operations is executed in order and returns a list.
Resolver caching: identical (resolver, args) pairs inside one request (or one batch) share one
result. There is no cross-request cache, so every request sees current memory.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import threading
import time
from pathlib import Path

from graphql import (GraphQLError, GraphQLScalarType, build_schema, parse, specified_rules, validate,
                     execute as gql_execute)
from graphql.language import FieldNode, FragmentSpreadNode, InlineFragmentNode, OperationDefinitionNode
from graphql.validation import ValidationRule

from ghost6 import GRAPHQL_SCHEMA_VERSION, schedule
from ghost6.core import Ghost6Error, iso, parse_ts, utcnow

SDL = (Path(__file__).with_name("schema.graphql")).read_text()
MAX_DEPTH = int(os.environ.get("GHOST6_GQL_MAX_DEPTH", 10))
MAX_COMPLEXITY = int(os.environ.get("GHOST6_GQL_MAX_COMPLEXITY", 5000))
RATE_PER_MIN = int(os.environ.get("GHOST6_GQL_RATE_PER_MIN", 120))
MAX_BATCH = 20
ROLE_FOR_MUTATION = {"submitFilmObservations": "analyst"}
OPERATOR_FIELDS = {"operationalStatus"}


# -- scalars -------------------------------------------------------------------------------
def _dt_parse(value):
    try:
        return iso(parse_ts(value))
    except (ValueError, TypeError) as exc:
        raise GraphQLError(f"DateTime must be ISO-8601 with a timezone: {exc}") from exc


def _dt_literal(node, _vars=None):
    return _dt_parse(getattr(node, "value", None))


def _json_literal(node, _vars=None):
    raise GraphQLError("JSON literals are not accepted; pass JSON through variables")


SCHEMA = build_schema(SDL)
SCHEMA.type_map["DateTime"].serialize = lambda v: iso(v) if v else None
SCHEMA.type_map["DateTime"].parse_value = _dt_parse
SCHEMA.type_map["DateTime"].parse_literal = _dt_literal
SCHEMA.type_map["JSON"].serialize = lambda v: v
SCHEMA.type_map["JSON"].parse_value = lambda v: v
SCHEMA.type_map["JSON"].parse_literal = _json_literal
SCHEMA.type_map["AnyLesson"].resolve_type = lambda obj, *_: "Lesson" if "nativeLessonId" in obj else "ExternalLesson"
assert isinstance(SCHEMA.type_map["DateTime"], GraphQLScalarType)


# -- auth ----------------------------------------------------------------------------------
class AuthError(Ghost6Error):
    code = "UNAUTHENTICATED"


class Forbidden(Ghost6Error):
    code = "FORBIDDEN"


class RateLimited(Ghost6Error):
    code = "RATE_LIMITED"


def load_tokens() -> dict:
    """{sha256(token): {"principal": name, "roles": [...]}} from GHOST6_GRAPHQL_TOKENS (JSON) or
    GHOST6_GRAPHQL_TOKENS_FILE. Only hashes are stored; raw tokens never touch disk or logs."""
    raw = os.environ.get("GHOST6_GRAPHQL_TOKENS")
    path = os.environ.get("GHOST6_GRAPHQL_TOKENS_FILE")
    if not raw and path and Path(path).exists():
        raw = Path(path).read_text()
    return json.loads(raw) if raw else {}


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def authenticate(authorization: str | None, tokens: dict | None = None) -> dict:
    tokens = load_tokens() if tokens is None else tokens
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError("missing bearer token")
    h = token_hash(authorization.split(" ", 1)[1].strip())
    for known, who in tokens.items():
        if hmac.compare_digest(known, h):
            return {"principal": who["principal"], "roles": set(who.get("roles", ["reader"]))}
    raise AuthError("unknown token")


class RateLimiter:
    def __init__(self, per_min=RATE_PER_MIN):
        self.per_min = per_min
        self.buckets: dict[str, tuple[float, float]] = {}
        self.lock = threading.Lock()

    def take(self, who: str, now=None):
        now = now if now is not None else time.monotonic()
        with self.lock:
            tokens, last = self.buckets.get(who, (float(self.per_min), now))
            tokens = min(self.per_min, tokens + (now - last) * self.per_min / 60.0)
            if tokens < 1:
                raise RateLimited(f"rate limit {self.per_min}/min exceeded for {who}")
            self.buckets[who] = (tokens - 1, now)


LIMITER = RateLimiter()


# -- depth / complexity ----------------------------------------------------------------------
def _measure(selection_set, fragments, variables, depth=1, seen=()):
    max_depth, cost = depth, 0
    for sel in selection_set.selections if selection_set else []:
        if isinstance(sel, FieldNode):
            mult = 1
            for arg in sel.arguments or []:
                if arg.name.value in ("first",):
                    v = getattr(arg.value, "value", None)
                    if v is None and getattr(arg.value, "name", None):
                        v = (variables or {}).get(arg.value.name.value)
                    try:
                        mult = max(1, min(int(v), 500))
                    except (TypeError, ValueError):
                        mult = 1
            if sel.selection_set:
                d, c = _measure(sel.selection_set, fragments, variables, depth + 1, seen)
                max_depth = max(max_depth, d)
                cost += 1 + mult * c
            else:
                cost += 1
        elif isinstance(sel, InlineFragmentNode):
            d, c = _measure(sel.selection_set, fragments, variables, depth, seen)
            max_depth, cost = max(max_depth, d), cost + c
        elif isinstance(sel, FragmentSpreadNode):
            name = sel.name.value
            if name in seen or name not in fragments:
                continue
            d, c = _measure(fragments[name].selection_set, fragments, variables, depth, seen + (name,))
            max_depth, cost = max(max_depth, d), cost + c
    return max_depth, cost


def measure(document, variables=None):
    frags = {d.name.value: d for d in document.definitions if d.kind == "fragment_definition"}
    out = []
    for d in document.definitions:
        if isinstance(d, OperationDefinitionNode):
            out.append(_measure(d.selection_set, frags, variables))
    return (max((o[0] for o in out), default=0), sum(o[1] for o in out))


# -- resolvers ------------------------------------------------------------------------------
def _cursor(i):
    return base64.urlsafe_b64encode(f"o:{i}".encode()).decode()


def _offset(after):
    if not after:
        return 0
    try:
        return int(base64.urlsafe_b64decode(after.encode()).decode().split(":")[1]) + 1
    except Exception as exc:  # noqa: BLE001
        raise Ghost6Error("bad cursor", code="BAD_USER_INPUT") from exc


def connection(items, first, after):
    first = max(0, min(int(first or 50), 500))
    start = _offset(after)
    page = items[start:start + first]
    return {"edges": [{"cursor": _cursor(start + i), "node": n} for i, n in enumerate(page)],
            "pageInfo": {"hasNextPage": start + first < len(items), "endCursor": _cursor(start + len(page) - 1) if page else None},
            "totalCount": len(items)}


def _game_node(g):
    d = g.to_dict()
    return {"gameId": d["game_id"], "season": d["season"], "week": d["week"], "gameType": d["game_type"],
            "away": d["away"], "home": d["home"], "kickoffUtc": d["kickoff_utc"], "slot": d["slot"],
            "isPlayoff": d["is_playoff"], "location": d["location"], "stadium": d["stadium"],
            "resultAvailableAt": d["result_available_at"], "isFinal": d["is_final"]}


def _receipt_node(r):
    return {"receiptId": r.get("receipt_id"), "gameId": r["game_id"], "asOf": r.get("as_of"), "entrypoint": r["entrypoint"],
            "trigger": r.get("trigger"), "slot": r.get("slot"), "kickoff": r.get("kickoff"), "state": r["state"],
            "blockers": r.get("blockers", []), "degraded": r.get("degraded", []),
            "checks": [{"source": c["source"], "status": c["status"], "mandatory": c["mandatory"],
                        "detail": {k: v for k, v in c.items() if k not in ("source", "status", "mandatory")}}
                       for c in r.get("checks", [])],
            "nativeLessonCount": len(r.get("native_lessons", [])), "externalLessons": r.get("external_lessons", []),
            "postgameExperiences": r.get("postgame_experiences", []),
            "silentBypass": r.get("silent_bypass", False)}


class Root:
    """Root resolvers. ``info.context`` carries principal, store and a per-request cache."""

    @staticmethod
    def _cached(info, name, fn, *args):
        cache = info.context.setdefault("cache", {})
        key = (name, json.dumps(args, default=str, sort_keys=True))
        if key not in cache:
            cache[key] = fn(*args)
        else:
            info.context["cache_hits"] = info.context.get("cache_hits", 0) + 1
        return cache[key]

    def schemaVersion(self, info):
        return GRAPHQL_SCHEMA_VERSION

    def game(self, info, gameId):
        g = schedule.game(gameId)
        return _game_node(g) if g else None

    def games(self, info, season, week=None, first=50, after=None):
        return connection([_game_node(g) for g in schedule.season_games(season, week)], first, after)

    def gameIntelligence(self, info, gameId, asOf):
        from ghost6 import services
        gi = self._cached(info, "gi", services.game_intelligence, gameId, asOf, info.context.get("store"))
        return {**gi, "game": _game_node(schedule.game(gameId)),
                "provenance": [{**p, "committedAt": p.get("committed_at"), "timeBasis": p.get("time_basis")} for p in gi["provenance"]]}

    def relevantLessons(self, info, gameId, asOf, first=100, after=None):
        from ghost6 import services
        rl = self._cached(info, "rl", services.relevant_lessons, gameId, asOf, info.context.get("store"))
        return connection(rl["external"] + rl["native"], first, after)

    def lessons(self, info, asOf, status=None, includeSuperseded=False, first=100, after=None):
        from ghost6.lessons import ingest_native_ledger, lessons_as_of
        st = info.context["store"]
        ingest_native_ledger(st)
        rows = []
        for r in lessons_as_of(st, asOf, include_superseded=includeSuperseded):
            les = r["body"]["lesson"]
            if status and les.get("status") != status:
                continue
            rows.append({"lessonKey": r["key"], "nativeLessonId": les["lesson_id"], "claim": les.get("claim"),
                         "signalId": les.get("signal_id"), "engine": les.get("engine"), "subjectId": les.get("subject_id"),
                         "status": les.get("status"), "weight": les.get("weight"), "superseded": r["superseded"],
                         "version": r["version"], "versions": r["versions"], "availableAt": r["available_at"]})
        return connection(rows, first, after)

    def lessonVerification(self, info, first=100, after=None):
        from ghost6.lessons import verification_report
        rep = self._cached(info, "lv", verification_report)
        return connection([{"lessonId": r["lesson_id"], "lessonKey": r["lesson_key"], "status": r["status"],
                            "passed": r["passed"], "of": r["of"], "missing": r["missing"], "notes": r["notes"],
                            "recall": r["recall"]} for r in rep["lessons"]], first, after)

    def learningStatus(self, info, gameId):
        from ghost6 import services
        return services.learning_status(gameId, info.context.get("store"))

    def frozenForecasts(self, info, gameId, asOf):
        from ghost6 import services
        return services.frozen_forecasts(gameId, asOf)

    def forecastGrades(self, info, gameId, asOf, first=200, after=None):
        from ghost6 import services
        return connection(services.forecast_grades(gameId, asOf), first, after)

    def simulationRuns(self, info, gameId, asOf):
        from ghost6 import services
        return services.simulation_runs(gameId, asOf)

    def marketPrices(self, info, gameId, asOf):
        from ghost6 import services
        return services.market_prices(gameId, asOf)

    def modelCalibration(self, info):
        from ghost6 import services
        return services.model_calibration()

    def recallPreflight(self, info, gameId, asOf):
        from ghost6.recall import mandatory_recall
        return _receipt_node(mandatory_recall(gameId, asOf, entrypoint="graphql.recall_preflight",
                                              store=info.context.get("store"), persist=False))

    def recallHistory(self, info, gameId, first=50, after=None):
        st = info.context["store"]
        rows = [r["body"] for r in st.query("recall_receipt") if r["body"].get("game_id") == gameId]
        return connection([_receipt_node(r) for r in rows], first, after)

    def operationalStatus(self, info):
        from ghost6.health import operational_status
        return operational_status(info.context.get("store"))

    def intelligenceManifest(self, info, first=200, after=None):
        from ghost6.registry import manifest
        rows = self._cached(info, "manifest", manifest)
        return connection(rows, first, after)

    def submitFilmObservations(self, info, input):
        from ghost6.film_intake import submit
        return submit(dict(input) | {"observations": [dict(o) for o in input["observations"]]},
                      principal=info.context["principal"], store=info.context.get("store"))


def _field_resolver(source, info, **args):
    if source is ROOT_VALUE:
        return getattr(ROOT_VALUE, info.field_name)(info, **args)
    if isinstance(source, dict):
        return source.get(info.field_name)
    return getattr(source, info.field_name, None)


ROOT_VALUE = Root()


def _error_dict(err: GraphQLError):
    orig = err.original_error
    code = getattr(orig, "code", None) or ("GRAPHQL_VALIDATION_FAILED" if orig is None else "INTERNAL_SERVER_ERROR")
    msg = err.message if orig is None or isinstance(orig, Ghost6Error) else "internal error (logged)"
    d = {"message": msg, "extensions": {"code": code}}
    if err.path:
        d["path"] = list(err.path)
    if isinstance(orig, Ghost6Error) and orig.details:
        d["extensions"]["details"] = orig.details
    return d


def execute_one(body: dict, ctx: dict) -> dict:
    t0 = time.perf_counter()
    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        return {"errors": [{"message": "query is required", "extensions": {"code": "BAD_USER_INPUT"}}]}
    variables = body.get("variables") or {}
    try:
        doc = parse(query)
    except GraphQLError as e:
        return {"errors": [{"message": e.message, "extensions": {"code": "GRAPHQL_PARSE_FAILED"}}]}
    errs = validate(SCHEMA, doc, specified_rules)
    if errs:
        return {"errors": [{"message": e.message, "extensions": {"code": "GRAPHQL_VALIDATION_FAILED"}} for e in errs]}
    depth, cost = measure(doc, variables)
    if depth > MAX_DEPTH:
        return {"errors": [{"message": f"query depth {depth} exceeds {MAX_DEPTH}", "extensions": {"code": "QUERY_TOO_DEEP"}}]}
    if cost > MAX_COMPLEXITY:
        return {"errors": [{"message": f"query complexity {cost} exceeds {MAX_COMPLEXITY}", "extensions": {"code": "QUERY_TOO_COMPLEX"}}]}
    roles = ctx.get("roles", set())
    for d in doc.definitions:
        if isinstance(d, OperationDefinitionNode):
            if d.operation.value == "mutation":
                for sel in d.selection_set.selections:
                    need = ROLE_FOR_MUTATION.get(getattr(sel, "name", None) and sel.name.value)
                    if need is None or need not in roles:
                        return {"errors": [{"message": "mutation not permitted for this token",
                                            "extensions": {"code": "FORBIDDEN"}}]}
            elif d.operation.value == "subscription":
                return {"errors": [{"message": "subscriptions are not supported", "extensions": {"code": "FORBIDDEN"}}]}
            for sel in d.selection_set.selections:
                if getattr(sel, "name", None) and sel.name.value in OPERATOR_FIELDS and "operator" not in roles:
                    return {"errors": [{"message": "operator role required", "extensions": {"code": "FORBIDDEN"}}]}
    res = gql_execute(SCHEMA, doc, root_value=ROOT_VALUE, context_value=ctx, variable_values=variables,
                      operation_name=body.get("operationName"), field_resolver=_field_resolver)
    out = {"data": res.data}
    if res.errors:
        out["errors"] = [_error_dict(e) for e in res.errors]
    out["extensions"] = {"schemaVersion": GRAPHQL_SCHEMA_VERSION, "depth": depth, "complexity": cost,
                         "durationMs": round((time.perf_counter() - t0) * 1000, 1),
                         "cacheHits": ctx.get("cache_hits", 0), "servedAt": iso(utcnow())}
    return out


def execute_request(payload, *, authorization=None, tokens=None, store=None, limiter=LIMITER):
    """Full pipeline. ``payload`` is one operation dict or a list (batch)."""
    try:
        who = authenticate(authorization, tokens)
        limiter.take(who["principal"])
    except (AuthError, RateLimited) as exc:
        return {"errors": [{"message": str(exc), "extensions": {"code": exc.code}}]}
    if store is None:
        from ghost6.memory import MemoryStore
        store = MemoryStore()
    ctx = {"principal": who["principal"], "roles": who["roles"], "store": store, "cache": {}}
    if isinstance(payload, list):
        if len(payload) > MAX_BATCH:
            return {"errors": [{"message": f"batch larger than {MAX_BATCH}", "extensions": {"code": "QUERY_TOO_COMPLEX"}}]}
        return [execute_one(p, ctx) for p in payload]  # shared ctx: batched operations share the resolver cache
    return execute_one(payload, ctx)


def sdl() -> str:
    return SDL
