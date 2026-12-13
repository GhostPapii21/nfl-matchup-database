# Week 10/13 exact market recovery — audit only

Executed 2026-12-10 against the exact-market verifier in #262. This is a postgame regrade, not a new pregame forecast or acceptance credit. No canonical grades, LOCK, SCORE, market gates, or readiness settings were changed.

## Week 10 byte-for-byte recovery and official finals

| Game | LOCK code revision | Exact packet SHA-256 | ESPN event | Official kickoff (UTC) | Final (home–away) |
|---|---|---|---|---|---|
| WAS–NYG | 79f0ca78ebbd0c4bc2aba0467f5530bd88c9b152 | 895013ca2fed0df9f2f05761c57756d7a3952d8857a97cca953f2a888d5231fb | 401873052 | 2026-11-13T01:15Z | 21–24 |
| BUF–NYJ | a7a1a9fddff2abdd9b2278d02f695d088b517a1a | 41b37f3cba003143c608b2530559f9ee777ad49f08468379f682cb0ee887187e | 401873054 | 2026-11-15T18:00Z | 12–31 |

Raw official summary hashes: WAS–NYG `f4e853c9543884e22d80a1476be74d33fb60da59361e877191234490ee46dec5` (existing archived ESPN summary); BUF–NYJ `7d70e359b9eb8033ba5f602fac83d1c18b159336b6d2af281a64a9102063c778` (dry live ESPN capture, no write). Kickoffs exactly equal LOCK clocks, final IDs and scores agree with SCORE.

WAS–NYG: **48** distinct exact dry-run candidates: 16 receiving yards, 16 receptions, 6 rushing yards, 4 passing yards, 3 carries and one each spread/total/moneyline. BUF–NYJ: **4** distinct exact candidates: two spread, one total, one moneyline. No BUF–NYJ props. Its LOCK explicitly says PACKET_TWO_BOOK_NOT_FOUR_BOOK, with no independent freeze SHA. These are candidates, not newly admitted spots.

Reproduction on a checkout containing #262 and both hydrated immutable commits: load each LOCK; use `git show <code_commit>:pregame/packets/<game_id>/packet.json` and check SHA before parsing. Use `grading.espn.fetch_summary(game_id, event, offline=<archived WAS–NYG>, save=False)` and `ESPNActuals`; assert known final, equal event/teams/scores, and independently observed kickoff == LOCK kickoff. Call `grading.grade.grade_game(game_id, packet, "git:<sha>:<path>", packet["generated_utc"], official_kickoff, actuals, packet_snapshots(packet, source), [])`; select flagged_prop/team_market with `evaluation.market_evidence._match_market`, exact numeric price with magnitude >=100 and win/loss, deduplicate kind/market/player/book/side/line/price. This tests diagnostic replay only.

Before any admission: review an append-only audited grade source and official kickoff supplemental receipt, independently freeze its exact bytes, apply the same timing and market checks, and retain original SCORE files. Both legacy SCORE objects lack `kickoff_espn_utc`; existing canonical grades do not necessarily use the elected packet. Never substitute canonical SCORE or silently reinterpret an old grade. Independently check quote freshness, withdrawal, and BUF–NYJ price status under existing protocol.

## Week 13 packets still missing

| Game | Generated UTC | LOCK UTC | Required packet SHA-256 |
|---|---|---|---|
| CAR–MIN | Dec 6 20:10:49 | Dec 6 20:28:03 | 9de97c9f9c0b1660e71b5ba5af8f669d1a43908198c6301a243b75391edceef1 |
| HOU–PIT | Dec 7 00:12:01 | Dec 7 00:37:32 | 7ee5c7d294bf864677d470274901467eca29995359301c88ce29968bd91ebb00 |

Original code refs (`9663e396`, `abed1db2`) predate generation. Computed packet hashes for both files from each adjacent/ref publication commit `2abc3585`, `e1528c27`, `6266f85e`, `7a6eab55`, `801080af`: **0/10** exact matches. The two game-day publication commits include a LOCK, sim arrays/metadata and separate archived price files but do not publish the LOCK-matching packet at its declared path. The adjoining price artifacts do not substitute for that packet. This is bounded to checked commits, not a statement about all possible storage. Next source: original game-day runner archived working directory/artifacts from Dec 6 20:10:49Z / Dec 7 00:12:01Z, plus independently preserved time-of-publication provenance. Do not regenerate or use a nearby packet.
