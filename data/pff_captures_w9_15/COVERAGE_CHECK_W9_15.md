# PFF 2026 Weeks 9-15 recap coverage check

Research data only. Not validated for betting. `projection_ready` unchanged.

Expected games come from the ESPN 2026 regular-season schedule (ESPN core API, weeks 9-15, pulled 2026-12-24 ET). Captured recaps are the public files on `https://markchichester.github.io/PFF_Chichester/`.

| Week | Expected games (ESPN) | Captured recaps | Missing games | Score mismatches vs ESPN | Coverage rows | CB rows | S rows | LB rows |
|---|---|---|---|---|---|---|---|---|
| 9 | 15 | 15 | none | none | 354 | 107 | 92 | 81 |
| 10 | 14 | 14 | none | none | 329 | 99 | 87 | 73 |
| 11 | 13 | 13 | none | none | 312 | 90 | 83 | 69 |
| 12 | 16 | 16 | none | none | 374 | 104 | 99 | 93 |
| 13 | 14 | 14 | none | none | 321 | 89 | 91 | 82 |
| 14 | 15 | 15 | none | none | 345 | 97 | 95 | 82 |
| 15 | 16 | 16 | none | none | 376 | 105 | 100 | 91 |
| **9-15** | **103** | **103** | **none** | **none** | **2411** | **691** | **647** | **571** |

All 103 scheduled Weeks 9-15 games have a recap. No game is missing, and no extra or duplicate game was found. Every recap's teams and final score match ESPN, and every recap's embedded `meta.week` / `meta.season` match the filename week and 2026.

## Section check against `data/pff_captures_w1_8/`

All 103 recaps contain the same 7 sections: Game Overview, Team Rushing Reports, Team Passing Reports, Quarterback Comparison, Player Participation & Snap Counts, Initial PFF Grades (top 5 offense + top 5 defense), and Box Score Breakdown. Every recap has 2 Box Score Breakdown Coverage groups (one per defense). Every coverage row carries yards allowed (`P YDS ALL`), coverage targets (`CTGT`), receptions allowed (`REC ALL`), completion % (`COMP%`), INT, PBU and passer rating allowed (`RTG`), the same fields as the W1-8 transcripts.

Format difference: W1-8 are PDF/text transcripts of the rendered recap. W9-15 source pages are a redesigned HTML recap with the same data embedded as JSON in `<script id="recap-data" type="application/json">`. The committed files are that JSON (gzip), parsed coverage CSVs, and metadata. Raw HTML is not committed; its SHA256 is recorded per game.

## Before / after defender coverage counts (W1-8 vs W1-15)

| Window | Games | Coverage rows (all pos.) | CB rows | CB players | S rows | S players | LB rows | LB players |
|---|---|---|---|---|---|---|---|---|
| Before: W1-8 | 121 | 2833 | 836 | 167 | 720 | 153 | 645 | 134 |
| Added: W9-15 | 103 | 2411 | 691 | 166 | 647 | 148 | 571 | 141 |
| After: W1-15 | 224 | 5244 | 1527 | 197 | 1367 | 171 | 1216 | 166 |

Rows are defender-game rows from the recap Coverage tables (both defenses; includes ED/DI rows). Player counts are distinct displayed names.

## Flags (kept as displayed, not corrected)

- Week 11 Miami Dolphins 9 at Buffalo Bills 26: Shaq Thompson's coverage row has position `<e2><80><94>` (literal text in the source, an encoding artifact for a dash). Not reclassified.
- W1-8 game 30614: Travis Hunter is listed as WR in the Jaguars coverage table. Kept as displayed.
- W1-8 game 30714 BAL@BUF uses `?` instead of `-` in its Coverage headers; it is included.
- Negative yards allowed appear in some W1-8 rows (e.g. -1, -2, -3). Kept as displayed.
