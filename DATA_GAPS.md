# Data Gaps — latest Phase 10 source run

Run: 2026-12-21T12:57:35.243571+00:00

All source families are checked independently. Historical/stale evidence is retained but cannot satisfy current mandatory checks.

| Source | Fetch | Parsed observations | Freshness | Gaps |
| --- | --- | --- | --- | --- |
| espn_win_rates | OK | 144 | STALE | FRESHNESS_STALE; PARTIAL_LEADERBOARD; REQUESTED_COLUMNS_MISSING |
| sharp_position | OK | 160 | STALE | FRESHNESS_STALE |
| sharp_scheme | OK | 128 | STALE | FRESHNESS_STALE |
| sharp_tendencies | OK | 128 | STALE | FRESHNESS_STALE |
| sharp_advanced | OK | 84 | STALE | FRESHNESS_STALE; GAME_ID_UNRESOLVED; GAME_ID_UNRESOLVED; REQUESTED_COLUMNS_MISSING |
| raiders_cb | FETCH_ERROR | 0 | UNKNOWN | FETCH_ERROR |
| statrankings_explosive_rate | OK | 5 | FRESH | PARTIAL_PAID_METRICS |
| statrankings_explosive_count | OK | 5 | FRESH | PARTIAL_PAID_METRICS |
| statrankings_adot | OK | 5 | FRESH | PARTIAL_PAID_METRICS |
| statrankings_perimeter | OK | 5 | FRESH | PARTIAL_PAID_METRICS |
| hashtag_discovery | OK | 0 | UNKNOWN | FRESHNESS_UNKNOWN; DISCOVERY_ONLY |

Detailed gap records and raw snapshot paths are in external_sources_status.json and SQLite external_gaps. No-source and missing metric cells remain INSUFFICIENT DATA.

Latest provider snapshots and original masters are separate. The profile links label season aggregates as scouting context, not game measurements. Full Phases 1–10 green-card readiness is not certified by this pipeline.

## Weekly audit — December 21, 2026

ESPN's scoreboard for December 20 lists all 12 Sunday games as final, with no postponement. The registered ESPN win-rate article identifies its sample as through Week 14. All four Sharp pages and ESPN exceed 48 hours. Sharp positional headers separately identify YPT Allowed Outside and YPT Allowed Slot. Lower YPT allowed indicates stronger coverage. Two Sharp advanced-box identity gaps remain.

Four StatRankings public CB tables supplied 20 new observations. Their page timestamps are within 48 hours, but the game cutoff and sample denominators are unverified; the explosive-rate page contains a last-loaded-results warning. Treat these as partial season observations; Week 15 coverage cannot be certified. Raiders Rundown returned HTTP 429. Hashtag remains discovery-only. No new official ESPN canonical URL was identified.

Verified all raw hashes, all new observation IDs in SQLite, and unique IDs across the 10,787-line MASTER. There are 640 new profile links and no season-only observation marked as a measured game. The profile export contains 320 cards. Individual coverage assignments remain unmeasured. Ten collector tests passed.

Scoreboard: https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261220

## Weekly source audit — 2026-12-14

Official NFL schedule review confirms all 13 Sunday, December 13 Week 14 games are final. It lists Steelers at Jaguars for Monday, December 14 at 8:15 PM ET; no Sunday postponement is listed.

The Phase 10 collector was run at 2026-12-14 13:05 UTC across all six source families. Every registered fetch failed DNS resolution; all 32 roster identity requests failed for the same reason. It produced zero new observations and zero new profile links. SQLite integrity remained `ok`, `profiles_with_external` contains 10,686 rows, `external_observations_MASTER.jsonl` remains at 10,123 rows, and original MASTER files were unchanged. `external_sources_status.json` records those per-source errors.

Browser rediscovery found Sharp positional coverage, coverage schemes, defensive tendencies, and advanced box-score pages readable with visible December 8 updates; the advanced box-score page still identifies Week 13. These snapshots exceed the 48-hour freshness threshold, so no values were ingested. Headers remain YPT Allowed WR/TE/RB/Outside/Slot; Man/Zone/Middle Closed/Open; Blitz/Light Box/Heavy Box/Sub Package; advanced box columns include EPA/play, success rate, explosive plays, pressure rate allowed, and points/drive. ESPN still returned a JavaScript/robot challenge, so no new canonical ESPN URL was verified and the registry was not changed.

Individual defender sources remain unavailable or stale: Raiders Rundown was inaccessible; StatRankings CB pages displayed stale cached results with “Couldn’t update” notices (CB YPT date metadata also conflicts across retrievals); Hashtag Football was updated November 30 and visibly covers Weeks 1–12, with tackles/playmakers only. No browser output was saved as a raw source snapshot, so these checks are discovery/freshness metadata only; no CB values, coverage assignments, or player-level claims were normalized. Detailed evidence is in `external_browser_audit_2026-12-14.json`.

## Prior public audit history (preserved)

## Audit notes — 2026-11-30

- At the run timestamp above, all 11 registered source requests failed with a DNS resolution error (`[Errno 8] nodename nor servname provided, or not known`). No raw snapshots, new observations, or game/team links were produced. Existing MASTER history was unchanged; source freshness, headers, and parser behavior could not be revalidated during this run.
- A web search index displayed the StatRankings page [Explosive Reception Rate Allowed](https://statrankings.com/nfl/advanced/players/cb/explosive-reception-rate-allowed) as updated Nov. 29, 2026, with data through Nov. 27 and a 24–36 hour update claim. The same result said it could not update and was showing previously loaded results. This was not a direct page fetch; treat it as a discovery signal only. No rows were ingested and no freshness status was upgraded.
- Sunday Nov. 29 game-final and postponement status could not be independently confirmed because the registered scoreboard/source requests were unavailable. No game polling was started.

## Audit notes — 2026-12-07

- Collector run at 2026-12-07T12:57:34Z and one retry returned DNS resolution errors for all 11 registered source URLs and all 32 ESPN roster endpoints. Both runs added 0 observations and 0 profile links; the existing external observation count remained 10,123. No registry URL was changed and no parser/header check could be performed by the collector. The statuses are `FETCH_ERROR`, so these are access failures, not evidence that the metrics were zero or unchanged.
- Sunday 2026 Week 13 games on Dec. 6 were final on the official NFL Week 13 schedule. Cowboys–Seahawks is listed for Monday Dec. 7 at 8:15 PM ET and was not treated as a Sunday final; no postponed game was shown on the schedule. Source: https://www.nfl.com/schedules/2026/by-week/week-13 (reviewed 2026-12-07).
- Browser-only source audit (reviewed 2026-12-07; these pages were not saved as raw local snapshots and were not ingested): ESPN's registered 2026 win-rate article returned a JavaScript/bot verification challenge. Search surfaced third-party syndication, not a verified new canonical ESPN season URL; registry unchanged.
- Sharp positional coverage (`https://www.sharpfootballanalysis.com/stats-nfl/nfl-coverage-stats-by-position/`), coverage schemes (`https://www.sharpfootballanalysis.com/stats-nfl/nfl-coverage-schemes/`), defensive tendencies (`https://www.sharpfootballanalysis.com/stats-nfl/nfl-defensive-tendencies/`), and advanced box scores (`https://www.sharpfootballanalysis.com/stats-nfl/nfl-advanced-box-scores/`) were readable in browser research. Their visible update date was Dec. 1; positional/coverage/tendency pages do not expose an explicit data-through date, and the advanced box page still showed Week 12. All exceed the 48-hour freshness limit; none was ingested. Positional headers explicitly include YPT Allowed WR/TE/RB/Outside/Slot; lower YPT allowed is stronger coverage. Coverage headers include Man/Zone and Middle Closed/Open; tendency headers include Blitz, Light Box, Heavy Box and Sub Package rates.
- Raiders Rundown's registered CB yards-per-target URL remained inaccessible to the browser research fetch; collector DNS failure also prevented a fresh retrieval. No new access or freshness evidence.
- StatRankings search snippets appeared to advertise a Dec. 6 update, but the direct explosive-reception-rate page states “Last updated 11/14/26” and “Couldn't update, showing the last loaded results.” Its visible values are therefore stale/contradictory, not current Week 13 evidence. Other StatRankings player tables also lacked a verified current-through timestamp in the direct page view. No values were normalized.
- Hashtag discovery found a concrete defensive-playmaker table at `https://hashtagfootball.com/nfl-idp-playmakers`, with fields including tackles, tackle share, stops, tackle depth, sacks, TFL and takeaways; page states “Updated: 15 November 2026.” This is a stale individual-defender box-score/tackle source, not individual coverage responsibility or route assignment evidence. It does not support those inferred metrics. No local snapshot, parser validation or observations were produced; retain discovery-only treatment pending a verified fresh snapshot and source-contract review.

- Parser/header check used the latest previously captured provider snapshots (retrieved 2026-11-16), not fresh 2026-12-07 fetches. Sharp positional headers remained Team/YPT Allowed WR/TE/RB/Outside/Slot; scheme headers Team/Man Rate/Zone Rate/Middle Closed Rate/Middle Open Rate; defensive-tendency headers Team/Blitz Rate/Light Box Rate/Heavy Box Rate/Sub Package Rate; advanced-box headers included EPA/play, success rate, explosive plays, pressure rate allowed, and points/drive. Current browser-visible headers matched those names. ESPN captured tables still use `Rank, Name, Team, Wins, Plays, PRWR/PBWR/RSWR` and StatRankings captured tables use `Rank #, Player, Team, Position, 2026, Last 1/3/5/10, Home, Away`; no new source header change was found, but all snapshots are stale.
- Historical Sharp advanced parser check: the Nov. 16 run recorded 0 parsed rows and 32 `GAME_ID_UNRESOLVED` gaps for its Week 9 table, plus the missing requested-metric list. Replaying that same stale raw capture read-only against today's SQLite resolved 90 team-game observations after the matching historical game records existed. This does not establish current freshness and was not ingested; preserve the original run result and investigate the point-in-time identity-join gap separately.
