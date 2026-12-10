# research/film_archive

Index of the archived game-film videos (NFL 2026 highlights/full games/segments/player clips, 2024-2025 NFL, NBA clips, misc clips). **228 files, 22.16 GB.**

- Storage: **private** GitHub repo `GhostPapii21/nfl-film-archive`, as **release assets** (tags: `nfl-2026-film`, `nfl-2024-2025-film`, `nba-film`, `misc-clips`). Not committed to git; the repo is private because the footage is copyrighted.
- Index: `manifest.csv` / `manifest.json` (one row per asset: asset name, release tag, API + browser URL, size, sha256, sport, season, week, teams, game_id, type, upload time ET, original local path).
- Join to the closed-loop film index: the manifest column `game_id` matches `film_index.csv` in the rcv-layer (`rcv-layer/closed_loop/film_index/film_index.csv`, local box path). `film_index_matches` is the number of film_index rows for that game and `film_index_ref` is `<path>#game_id=<id>`. Currently 158 of 228 assets join to 79 games. The rest are non-NFL, unidentified, or games not in the index.

## Learning loop

`engines/film_archive.py` is what the research learning cycle reads. `tools/run_learning_cycle.py` attaches `learning_access()` to every cycle receipt.

That call does not download a video, does not watch one, and does not write a lesson or a weight. It tells the loop which week-1-through-12 games have an archived highlight and which do not. `resolve(game_id)` returns the release tag, asset name, and sha256 so a later step can fetch that one file.

Coverage against the 2026 regular-season schedule, weeks 1 through 12 (179 games):

- 58 games have a highlight. Those games are in weeks 1 through 9 only.
- Weeks 10, 11, and 12 have no archived film. The loop reports that gap. It does not invent highlights for them.
- Week 13 film exists in the archive and is outside this window, so the week-1-through-12 access does not use it.

The written highlight notes in `research/film_learning_2026/w01_w12_evidence.json` are a separate, older input. This archive does not replace them and does not feed a forecast.

## How an AI or agent fetches a video
Needs the GitHub CLI logged in with access to the private repo.
```
# lookup by game / week / team, downloads to ~/.cache/nfl-film-archive (or $FILM_CACHE_DIR), verifies sha256
python research/film_archive/fetch_film.py --list --week 13
python research/film_archive/fetch_film.py --game 2026_05_BUF_LA
python research/film_archive/fetch_film.py --week 9 --team DEN --type highlight
# direct
gh release download -R GhostPapii21/nfl-film-archive <tag> -p <asset_name> -D <dir>
```
Team codes are nflverse style (Rams = LA). The manifest `sha256` is the integrity check; every upload was downloaded back and matched before the local copy was removed.

## Rules (standing)
Film is **research-only, post-game, lagged and shadow-only**. This folder is availability and indexing only: no model change, no new lesson, no formulas, weights, calibration flags or projection_ready changes, and **nothing here feeds sim numbers**. Use film only through the existing closed-loop film index / shadow process, as retrospective evidence, never as authenticated pregame input.

## Notes
- Duplicates: 4 pairs of assets share a sha256 (same content, different local paths).
- `mnf12/film/full/<game>/seg_NNN.mp4` are ~15 min splits of the full game files (stream copy). Unidentified `user/v.mp4` and `user/seg/s_*` have season/teams unknown.
- Unknown values in the manifest mean the path/filename did not say; they were not guessed.
