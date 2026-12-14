# Ghost6 GraphQL and service contract (`ghost6-graphql/v1`)

No GraphQL existed in either repository before this (checked with `git grep -i graphql`). It is built on
the repo's own stack: Python, `graphql-core` 3.2 (pure Python, schema-first), stdlib HTTP server. In-process
Python consumers call `ghost6.services` directly; network GraphQL is only for outside consumers (Grok's MCP
bridge, Gemini film submissions, dashboards).

* Schema (SDL): `ghost6/gql/schema.graphql` (also `GET /schema.graphql`, `python -m ghost6 schema`)
* Executor: `ghost6/gql/api.py` · HTTP: `ghost6/gql/server.py` · Services: `ghost6/services.py`
* Run: `GHOST6_GRAPHQL_TOKENS_FILE=/path/tokens.json python -m ghost6 serve --host 127.0.0.1 --port 8080`

## Rules every resolver follows

| Rule | How |
|---|---|
| Point-in-time | historical fields require `asOf`; memory queries use `available_at < asOf`; mutable files (boards) are read from the newest **commit** before `asOf` (`ghost6/pit.py`); grades are empty until `kickoff + 4h` |
| No leakage | a final guard walks every payload and raises `POINT_IN_TIME_LEAKAGE` on any `availableAt >= asOf` |
| Nullability | missing evidence is `null` plus `unavailable { field reason }`; nothing is back-filled |
| Provenance | `provenance { path commit committedAt sourceRef rid }`, `contentHash` per payload |
| Freshness | `freshness { asOf newestEvidenceAt servedAt stale staleReason }` |
| Auth | bearer token; only sha256 hashes are configured (`{"<sha256>": {"principal": "grok", "roles": ["reader"]}}`) |
| Authorization | roles `reader` (queries), `operator` (`operationalStatus`), `analyst` (film submission only). No production mutations exist |
| Limits | depth 10, complexity 5000 (`first` multiplies), 120 req/min per principal, batch <= 20 |
| Errors | `extensions.code`: UNAUTHENTICATED, FORBIDDEN, RATE_LIMITED, QUERY_TOO_DEEP, QUERY_TOO_COMPLEX, NOT_FOUND, BAD_USER_INPUT, POINT_IN_TIME_LEAKAGE, GRAPHQL_VALIDATION_FAILED; internal errors never leak messages |
| Caching | per-request resolver cache shared across a batch (`extensions.cacheHits`) |
| Pagination | Relay-style connections (`first`, `after`, `pageInfo`, `totalCount`) |

## Resolver inventory

| Field | Source of truth | Point-in-time basis |
|---|---|---|
| `game`, `games` | nflverse schedule (`ghost6/schedule.py`), ET->UTC with DST, slots incl. TNF/MNF/SNF/Saturday/holiday/international/playoff | schedule is pregame knowledge |
| `gameIntelligence` | pregame board at commit < asOf: QB profiles, offensive/defensive identity (pass zones, rushing lanes, coverage, defenders), matchup edges, injuries + practice + returns, receiver roles, roster moves/depth chart, weather | git commit time and board stamps |
| `relevantLessons` | native ledger lessons (via Ghost6 lesson index) + external research lessons for both teams | `available_at` |
| `lessons`, `lessonVerification` | native ledger, versioned; 14-field verification | `available_at` |
| `learningStatus` | pbp log, gamebooks, native grades, film verification, recall receipts | current state |
| `frozenForecasts` | `data/historical/blueprint_ledger/theses` | `created_at` < min(asOf, kickoff) |
| `forecastGrades` | native ledger grades | after `kickoff + 4h` |
| `simulationRuns` | `runs/**/<game>*.json` with a generation stamp | stamp < asOf |
| `marketPrices` | board `books` block at commit < asOf | `retrieved_utc` < asOf |
| `modelCalibration` | `sim/calibration_dev.json`, held-out backtest, blend weights | static files |
| `recallPreflight`, `recallHistory` | `ghost6.recall` | receipt `as_of` |
| `operationalStatus` | memory integrity, jobs, credentials (configured / not, never values), continuity | now |
| `intelligenceManifest` | `ghost6/registry.py` | now |
| `submitFilmObservations` | `ghost6/film_intake.py` | stored at submission time |

Fields the mission lists with **no structured source on main** return `null` + reason today:
contract incentives (only in PR 291 text, unreconciled), coaching tendencies, player situational trust
(PR 292 `usage_reliance` once merged), defense role cards (PR 292), injury-return profiles beyond the
board's `returning` block, joint player distributions (sim archives are local-only).

## The three contract queries

```graphql
query GameIntelligence($gameId: ID!, $asOf: DateTime!) {
  gameIntelligence(gameId: $gameId, asOf: $asOf) {
    quarterbackProfiles { team starter quarterbacks backupContext }
    offensiveIdentity { team produced rank passZones rushingLanes }
    defensiveIdentity { team allowed rank coverage rushingLanesAllowed }
    matchupCompatibility { offense defense edges }
    applicableLessons { lessonId mechanism validationStatus activationStatus availableAt }
    externalLessons { lessonId mechanism mandatory correctedDistinction }
    injuryContext { team offense defense returning officialInactives }
    evidenceCompleteness { score present missing lessonsRecalled }
    unavailable { field reason }
    provenance { path commit committedAt }
    freshness { newestEvidenceAt stale }
    contentHash
  }
}

query RelevantLessons($gameId: ID!, $asOf: DateTime!) {
  relevantLessons(gameId: $gameId, asOf: $asOf, first: 100) {
    totalCount
    edges { node {
      ... on Lesson { lessonId mechanism supportingEvidence counterexamples applicability confidence
                      validationStatus activationStatus verification { passed of missing notes } }
      ... on ExternalLesson { lessonId mechanism supportingEvidence counterexamples applicability
                              confidenceLabel validationStatus activationStatus mandatory correctedDistinction }
    } }
  }
}

query LearningStatus($gameId: ID!) {
  learningStatus(gameId: $gameId) {
    playByPlayReconciled forecastsGraded filmAnalyzed comprehensionVerified
    lessonsPersisted recallVerified outstandingBlockers
  }
}
```

## Contract for Grok (Phase 10)

Use these, in-process (`from ghost6 import services`) or over GraphQL with a `reader` token. All take `asOf`.

| Need | Interface |
|---|---|
| Frozen forecasts | `frozenForecasts(gameId, asOf)` / `services.frozen_forecasts` |
| Validated historical grades | `forecastGrades(gameId, asOf)` |
| Market prices + timestamps | `marketPrices(gameId, asOf)` (`retrievedAt`, provenance commit) |
| Matchup compatibility, roles, QB | `gameIntelligence(...)` |
| Relevant lessons, evidence quality | `relevantLessons(...)`, `gameIntelligence.evidenceCompleteness` |
| Calibration | `modelCalibration` |
| Strong-read / slip inputs | board `best_bets` and `watch` are inside `gameIntelligence` sections; the slip generator now runs the mandatory recall guard and refuses stale reads |
| Simulation trial distributions, joint outcomes | `simulationRuns` lists committed runs; paired-draw parquet archives are local-only today, so joint distributions are **not** served yet |

Provenance from a slip candidate back to its forecast: every GraphQL payload carries `contentHash` and the
commit/path it came from; recall receipts (`<out>/ghost6_recall/<game>.json`) carry `receipt_id`. Grok
should stamp both onto each candidate.

## Integration contract with PR 292 (not merged; its files are untouched here)

* `final_watch` should enqueue its steps through `ghost6.jobs.plan_game_jobs(queue, game, status=...)`
  and pass `status="final"` only from ESPN `STATUS_FINAL` / nflverse result. Its handlers stay its own.
* Film: keep PR 292's file intake; Ghost6 adds the GraphQL submission path with the same reconciliation
  rules and `to_pr292_note()` produces its TEMPLATE format.
* After merge, add `research/ghost6_state/journal` to the commit paths of `nfl-final-watch.yml` and
  `nfl-pregame-packets.yml` so recall receipts and job events written there persist.
