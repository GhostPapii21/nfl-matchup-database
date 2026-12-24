# PFF 2026 Weeks 9-15 game recap captures: provenance

Added 2026-12-24 by Blitz on Rico's approval to pull the free, unlocked 2026 PFF data (relayed by Ghost6). Draft PR only; not merged.

## Rights

The repo owner (Rico) states he holds written permission to publish this PFF content, as recorded for `data/pff_captures_w1_8/` in its `README_PUSH.md` (owner-authorized 2026-11-26). That permission is not independently verified here. A separate local note from 2026-12-07 pointed out that PFF's Terms of Use restrict extraction and betting use; Rico's permission decision governs this push.

## Source

- Public mirror: `https://markchichester.github.io/PFF_Chichester/`, GitHub repo `markchichester/PFF_Chichester` (public). URL pattern: `week-<W>_<away-team>-<away score>_at_<home-team>-<home score>_v4.html`, e.g. `https://markchichester.github.io/PFF_Chichester/week-15_new-england-patriots-23_at_kansas-city-chiefs-20_v4.html`.
- Byte-identical copy on `https://raw.githubusercontent.com/markchichester/PFF_Chichester/main/<same file>` (checked on a sample).
- These pages are PFF game recaps republished by a third party. They are not fetched from pff.com. The recap data carries PFF attribution ("Data: Pro Football Focus").
- `queue.json` on that site lists only the latest week's files, so the full W9-15 file list was reconstructed from the repo's commit history (`recaps: N game(s)` commits) and then checked against the ESPN schedule.
- Retrieved 2026-12-24 00:52 ET by plain unauthenticated `curl`. No login, cookies, paywall bypass or hidden API.

## What is committed

- `weekNN/games/<game_key>_recap-data.json.gz`: the exact JSON from `<script id="recap-data" type="application/json">` in the source page (compact re-serialization, gzip).
- `weekNN/games/<game_key>_defender-coverage.csv`: both defenses' Box Score Breakdown Coverage rows.
- `weekNN/games/<game_key>_metadata.json`: source URL, source HTML bytes and SHA256, extracted JSON SHA256, schedule checks, section checks.
- `weekNN/manifest.csv`, `weekNN/defender_coverage.csv`, `weekNN/README.md`.
- `manifest_w9_15.csv`, `defender_coverage_w9_15.csv`: all seven weeks combined.
- `defender_coverage_w1_8_from_existing_captures.csv`: Coverage rows parsed from the existing `data/pff_captures_w1_8/` text transcripts (W1-8 unchanged).
- `defender_coverage_index_w1_15.csv`: combined W1-15 defender-game coverage index.
- `coverage_counts_before_after.json`, `COVERAGE_CHECK_W9_15.md`, `SHA256SUMS`.

## Checks

See `COVERAGE_CHECK_W9_15.md`: 103/103 scheduled games captured, 0 missing, 0 score mismatches, 103/103 with all 7 sections and both Coverage groups.
