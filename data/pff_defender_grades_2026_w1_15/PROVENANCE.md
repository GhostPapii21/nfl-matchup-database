# PFF 2026 CB / S / LB season grades: provenance

Added 2026-12-24 by Blitz on Rico's approval to pull the free, unlocked 2026 PFF data (relayed by Ghost6). Draft PR only; not merged.

## Rights

The repo owner (Rico) states he holds written permission to publish PFF content, as recorded in `data/pff_captures_w1_8/README_PUSH.md`. That permission is not independently verified here.

## Files

| File | Pos | Player rows | Columns | Download file time (ET) | SHA256 | Source page |
|---|---|---|---|---|---|---|
| `nfl-grades-cb-2026.csv` | CB | 109 | 21 | 2026-12-24 00:54:44 ET | `89a52d30725b00d2656455a903610dbead57880ceef09e7d6849fbd063c8c954` | https://www.pff.com/grades/nfl/cb |
| `nfl-grades-s-2026.csv` | S | 99 | 21 | 2026-12-24 00:54:45 ET | `f54c854f25c9ada5f2d1fa68de5d82e7d29331f4ea8e94eb741ada1453141cea` | https://www.pff.com/grades/nfl/s |
| `nfl-grades-lb-2026.csv` | LB | 83 | 21 | 2026-12-24 00:14:15 ET | `3840afe9351d8020e4040d33e962a3c3ebc743f582948e63c941b1ccd6fd51bb` | https://www.pff.com/grades/nfl/lb |

- Downloaded by another worker into `/home/box/Downloads/` on 2026-12-24 and copied here byte-for-byte. The LB file is byte-identical to a fresh re-download (`nfl-grades-lb-2026-1.csv`, same SHA256).
- Season view of the public PFF grades pages. These are season-to-date grades covering games through Week 15, not a week-by-week split. No week column exists in the files.
- Columns (21): `RANK, NAME, TEAM, #, Grades DEF, Grades COV, Grades RDEF, Grades PRSH, Snaps DEF, Snaps COV, Snaps RDEF, Snaps PRSH, AGE, RS, HT, WT, SP, COLLEGE, YEAR, R#, P#`.
- Coverage grades (`Grades COV`) are filled on every row: CB 109, S 99, LB 83 player rows. No duplicate players.
- Note: the download handoff described these as 108 / 98 / 82 players. The files on disk contain 109 / 99 / 83 data rows (ranks run 1..109, 1..99, 1..83), and those counts are recorded here.
- `manifest.csv` has the same details in machine-readable form.
