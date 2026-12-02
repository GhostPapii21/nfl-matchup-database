# Data Gaps — latest Phase 10 source run

Run: 2026-11-30T13:01:41.169676+00:00

All source families are checked independently. Historical/stale evidence is retained but cannot satisfy current mandatory checks.

| Source | Fetch | Parsed observations | Freshness | Gaps |
| --- | --- | --- | --- | --- |
| espn_win_rates | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| sharp_position | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| sharp_scheme | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| sharp_tendencies | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| sharp_advanced | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| raiders_cb | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| statrankings_explosive_rate | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| statrankings_explosive_count | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| statrankings_adot | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| statrankings_perimeter | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| hashtag_discovery | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |

Detailed gap records and raw snapshot paths are in external_sources_status.json and SQLite external_gaps. No-source and missing metric cells remain INSUFFICIENT DATA.

Latest provider snapshots and original masters are separate. The profile links label season aggregates as scouting context, not game measurements. Full Phases 1–10 green-card readiness is not certified by this pipeline.


## Audit notes — 2026-11-30

- At the run timestamp above, all 11 registered source requests failed with a DNS resolution error (`[Errno 8] nodename nor servname provided, or not known`). No raw snapshots, new observations, or game/team links were produced. Existing MASTER history was unchanged; source freshness, headers, and parser behavior could not be revalidated during this run.
- A web search index displayed the StatRankings page [Explosive Reception Rate Allowed](https://statrankings.com/nfl/advanced/players/cb/explosive-reception-rate-allowed) as updated Nov. 29, 2026, with data through Nov. 27 and a 24–36 hour update claim. The same result said it could not update and was showing previously loaded results. This was not a direct page fetch; treat it as a discovery signal only. No rows were ingested and no freshness status was upgraded.
- Sunday Nov. 29 game-final and postponement status could not be independently confirmed because the registered scoreboard/source requests were unavailable. No game polling was started.
