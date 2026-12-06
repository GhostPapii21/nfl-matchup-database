# Official NFL game summaries

Postgame research inputs. Each game lives at `data/gamebooks/{season}/wk{week}/{nflverse_game_id}/`.

The PDF and the `pdftotext -layout` text are the source. `parsed/` holds tidy CSVs produced by `parse_nfl_game_summary.py` (Python standard library only). Printed numbers are copied as text. The parser does not change model weights, formulas, simulators, or `projection_ready`.

2026 Week 9 is `data/gamebooks/2026/wk09/`. `MANIFEST.csv` is the owner fetch list (nflverse game id, NFL.com Game Center PDF URL, sha256, pages, final score). `combined/` is one CSV per table for all 15 games. The game id column is `nflverse_game_id`.

| Game | nflverse id | Final |
| --- | --- | --- |
| Thu Nov 5, Jacksonville at Baltimore | `2026_09_JAX_BAL` | 33–10 |
| Sun Nov 8, Cincinnati at Atlanta (Madrid, Bernabéu) | `2026_09_CIN_ATL` | 34–17 |
| Sun Nov 8, Denver at Carolina | `2026_09_DEN_CAR` | 26–21 |
| Sun Nov 8, Dallas at Indianapolis | `2026_09_DAL_IND` | 27–23 |
| Sun Nov 8, NY Jets at Kansas City | `2026_09_NYJ_KC` | 12–35 |
| Sun Nov 8, Detroit at Miami | `2026_09_DET_MIA` | 19–9 |
| Sun Nov 8, Cleveland at New Orleans (overtime) | `2026_09_CLE_NO` | 22–23 |
| Sun Nov 8, NY Giants at Philadelphia | `2026_09_NYG_PHI` | 19–11 |
| Sun Nov 8, LA Rams at Washington | `2026_09_LA_WAS` | 20–13 |
| Sun Nov 8, Houston at LA Chargers | `2026_09_HOU_LAC` | 44–22 |
| Sun Nov 8, Las Vegas at San Francisco | `2026_09_LV_SF` | 17–38 |
| Sun Nov 8, Green Bay at New England | `2026_09_GB_NE` | 45–27 |
| Sun Nov 8, Arizona at Seattle | `2026_09_ARI_SEA` | 3–17 |
| Sun Nov 8, Tampa Bay at Chicago | `2026_09_TB_CHI` | 24–27 |
| Mon Nov 9, Buffalo at Minnesota | `2026_09_BUF_MIN` | 23–6 |

The gamebook prints ARZ, BLT, CLV, HST, LA, and WAS where the nflverse id uses ARI, BAL, CLE, HOU, LA, and WAS. `team_abbr` keeps the printed code. Cincinnati at Atlanta is the Madrid game: the PDF title line is `2026 Madrid Game`, and the venue is Bernabéu Stadium.

NFL game summaries are media-use documents. Read the README in each game folder before reuse.

## 2026 regular season coverage and refresh (through Week 13, Thu Dec 3)

Source: official NFL Game Summary (game book) PDFs. Each is the "Download Game Book (PDF)" link on the public NFL.com game page `https://www.nfl.com/games/{away}-at-{home}-2026-reg-{week}`, hosted at `static.www.nfl.com/.../gamecenter/<id>.pdf`. No login, no workaround for any block. Schedule and final scores come from the nflverse `schedules/games.csv` release.

- Coverage: every completed 2026 regular-season game, Weeks 1–12 (179 games) plus Week 13 KC at LA (1 game) = **180 of 180 completed games, 180 PDFs, 0 missing**. Unplayed Week 13 games (Dec 6–7) are fetched on the next run. Check the current count in `2026/MANIFEST_ALL.csv`.
- Size: 180 PDFs = 61.0 MB; the PDFs, `pdftotext -layout` text, per-game parsed CSVs and manifests together are about 101 MB; `2026/combined/` adds about 11 MB. All committed as ordinary files (the repo does not use Git LFS).
- `2026/MANIFEST_ALL.csv`: one row per completed game: `gid, week, away, home, source_url, pulled_at_et, pulled_at_precision, sha256, bytes, status, reason`. `sha256` and `bytes` are computed from the stored PDF. `pulled_at_et` is the fetch time for games pulled by `tools/pull_gamebooks.py` (`precision=datetime`); for the 179 games ingested earlier only the ingest date was recorded (`precision=date`). It is not reconstructed. `status` is FOUND, MISSING, NOT_FOUND (page or link unreachable; reason holds the error), PDF_ONLY_UNPARSED or SHA_MISMATCH.
- `2026/wkNN/MANIFEST.csv`: the per-week list written by `fetch_gamebooks.py` (unchanged format).
- `2026/combined/{table}.csv`: the 25 parsed tables for all 180 games stacked, with `nflverse_game_id` on every row. Tables: game_meta (venue, roof, printed weather, attendance, toss), officials, quarter_scores, scoring_plays, field_goals, lineups (starters), participation (substitutions, not_active, did_not_play), rushing, passing, receiving, interceptions, punting, returns, fumbles, defense, team_stats, drives, drive_notes, time_of_possession, quarter_summaries, play_by_play, touchdown_units, player_scoring, possession_detail, parse_gaps.
- `2026/PARSE_COVERAGE.csv`: per game, row count of every parsed table, the parse_gaps counts, and whether the printed final score equals the nflverse score. All 180 match.

Parse limits (copied text only; nothing is invented):
- `parse_gaps` has 2,321 rows over 180 games: 2,108 `note` (printed-format facts, for example "first half defense is a printed subset", "reversed text kept verbatim") and 213 `gap`.
- "Ten Longest Plays" is not parsed (180 games, `longest_plays_unparsed`); about 27 drive-summary rows have blank yard lines (`drive_blank_yardlines`); lateral plays are not reallocated; overtime summaries are a separate scope.
- Weather is only what the PDF prints: temperature is blank in 19 games, wind in 18, and the weather line in 46 (dome or unprinted). Team codes keep the printed form (ARZ, BLT, CLV, HST) in `team_abbr`.
- `play_by_play.description` is the printed text. It is not split into player or yardage fields.

Refresh (re-runnable, fetches only games not already stored, 3 second pause between games):

```
python tools/pull_gamebooks.py                  # all completed 2026 REG games not yet stored
python tools/pull_gamebooks.py --weeks 13       # one week
python tools/pull_gamebooks.py --manifest-only  # rebuild MANIFEST_ALL.csv, combined/ and PARSE_COVERAGE.csv offline
```

Needs pandas and poppler-utils. A game whose page or PDF link is not reachable is listed as NOT_FOUND with the reason and retried next run.
