# PFF 2026 Week 14 recap captures (structured)

- Expected games (ESPN 2026 schedule): 15. Captured: 15. Missing: none.
- Source: public GitHub Pages mirror `https://markchichester.github.io/PFF_Chichester/week-14_<away>-<away score>_at_<home>-<home score>_v4.html` (same bytes as `raw.githubusercontent.com/markchichester/PFF_Chichester/main/`). Retrieved 2026-12-24 00:52 ET by plain curl.
- Per game under `games/`: `<game_key>_recap-data.json.gz` (the exact `<script id="recap-data">` JSON embedded in the source page), `<game_key>_defender-coverage.csv` (Box Score Breakdown Coverage rows for both defenses), `<game_key>_metadata.json` (source URL, source HTML sha256, checks).
- `defender_coverage.csv`: all Week 14 coverage rows combined (345 rows).
- Raw source HTML is not committed (about 170 KB per game, fully represented by the extracted JSON); its sha256 is in each metadata file.
