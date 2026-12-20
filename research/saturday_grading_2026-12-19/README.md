# Week 15 Saturday grading: SEA @ PHI (25-17) and CHI @ BUF (28-34)

Graded against the official NFL gamebooks (`data/gamebooks/2026/wk15/*/parsed/`). Re-run with `python3 research/saturday_grading_2026-12-19/grade.py`.
The reads came from the morning engine run (sim_v7 + spatial, 50k, cutoff 2026-12-19) and the FanDuel snapshot from 13:34Z. The post-inactive re-runs gave the same engine medians.

## Reads (41)

| bucket | legs | hit | avg our chance |
|---|---|---|---|
| Strong alt-down overs (AGREE, 65%+ rung) | 11 | **10** | 71% |
| Step-up / flyer legs | 4 | 2 | 53% |
| FADE -> main-line UNDER | 18 | **8** | 55% |
| Flagged engine artifacts (engine ~0 or QB rush) | 6 | 1 | 58% |

- AGREE players finished over their FanDuel main line 9 of 11 times. FADE players finished over it 15 of 24 times.
- Non-artifact engine medians ran **15 yards below** the actual result on average (median 13, n=33). Both games went over the total (SEA-PHI 42 vs 39.5, CHI-BUF 62 vs 55.5).
- Only strong miss: Swift 30+ rush (25 yards).
- The artifact flags were right to skip those legs. Allen (engine 10 vs 47 actual), Caleb (4 vs 48), Milton (0 vs 34), Ertz (0 vs 12) and E. Wilson rec (0 vs 37) all went over.
- `phase15.official_inactives` listed Joe Milton III and Tanner McKee as PHI inactives. Both played: Milton rushed for 34 yards and McKee for 20. The parser still trusts the wrong part of the club article.

## Slips

| slip | legs | price | result |
|---|---|---|---|
| 1 SEA-PHI strong (Lemon 15+, Barner 10+, Saquon 30+) | 3 | +123 | **HIT** |
| 2 SEA-PHI strong (DeVonta 40+, Wilson 25+, Kupp 10+) | 3 | +167 | **HIT** |
| 3 CHI-BUF strong (Swift 30+ rush, Swift 10+ rec, Cook 70+) | 3 | +138 | miss (Swift rush 25) |
| 4 CHI-BUF strong (Odunze 40+, Burden 40+, Z. Thomas 5+) | 3 | +169 | **HIT** |
| 5 CHI-BUF unders | 4 | +1106 | miss |
| 6 CHI-BUF unders (post-inactive version) | 5 | +1513 | miss |
| 7 SEA-PHI unders | 5 | +2280 | miss |
| 8 flyers (Horton 1+, R. Davis 3+) | 2 | +285 | miss (Davis -3) |
| Generator block SEA-PHI (Kupp 15+, Wilson 20+, Lemon 15+, Saquon 25+) | 4 | +241 | **HIT** |
| Generator block CHI-BUF (Swift 2+ rec, Cook 60+, Odunze 4+ rec, Z. Thomas 5+) | 4 | +247 | **HIT** |
| Generator block SEA-PHI post-inactives (DeVonta 4+ rec, Wilson 30+, Lemon 15+, Saquon 30+) | 4 | +244 | **HIT** |

## Lessons (research only, weight 0, n = 2 games)

1. AGREE alt-down legs (one or two rungs below the line, 65-73%) are the core that hits: 10 of 11 here, 17 of 22 in the 12-05 backtest. Keep the slip core there.
2. FADE does not mean bet the under. Unders hit 8 of 18 here, and FADE overs finished over the main line 15 of 24. The engine runs low (by 15 yards here), so FADE is a veto on overs, not a leg.
3. Engine-zero and QB-rush reads are artifacts. Skip them as legs and read them as "engine missing this player".
4. Same-team, multi-prop legs on one RB (Swift rush and rec) produced the only strong-slip miss. That's one case, not a rule.
5. Don't trust the inactives parser's PHI QB list. Check the club article by hand before you use `--inactive`.
