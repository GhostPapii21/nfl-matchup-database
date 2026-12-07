# Player type, QB, defense and offense splits for slip legs (2026-12-07)

Rico's question: are we treating every RB, WR and TE the same? If Amon-Ra St. Brown, Savion Williams and Tre Tucker all go
on a slip at 50+ receiving yards, in three games with three different defenses, QBs and offenses, the slip should miss,
because nothing gauges what each player can do in that matchup.

## Short answer

**Half right.** A flat 50 for everyone is the real problem, and it is a big one. But once each leg is set from the
player's own FanDuel line (which the sweet-spot board already does), splitting players by type, QB, defense or offense
structure does not make the reads more accurate on seasons the splits never saw. The line already carries that
information.

## 1. The flat 50-yard slip

Hit rate of 50+ receiving yards by the player's FanDuel main line, 2024-26 (6,205 player-games):

| FanDuel line | n | 50+ hit |
|---|---|---|
| 20.5 or lower | 2,761 | 8% |
| 21-30.5 | 1,326 | 21% |
| 31-40.5 | 1,079 | 33% |
| 41-50.5 | 748 | 43% |
| 51-60.5 | 548 | 54% |
| 61-70.5 | 414 | 69% |
| 71+ | 329 | 77% |

Rico's example in 2026: Amon-Ra (avg line 78.5) hit 50+ in 6 of 9, Tre Tucker (39.5) 3 of 8, Savion Williams (17.7)
0 of 6. A 50/50/50 slip of those three is about 0.77 x 0.33 x 0.08, roughly **2%**. The same three at line minus 15
hit 67%, 88% and 83% this season (Savion's line-15 is below FanDuel's lowest rung, so his real leg is 10+).

Inside a line bucket the player type barely moves the 50+ rate (31-40.5 line: 32-36% for every type from lead back to
deep WR; out/flat50_by_line_role.csv). So the line is already "gauging what the player can do".

**How the board handles it today:** it never builds a flat-number slip. Every rung is the player's line plus or minus
10/15 yards (or 1/2 catches), and the tiered slip rule takes each player's over rung closest to his line that still
reads 70%+. A flat 50 only shows up when a slip is built by hand.

## 2. Do splits improve the rung reads? (held out)

Setup: the board's read (line + FanDuel price; same model as sweetspot/confidence.py) is a fixed starting point, and each
family of splits is added on top, fitted on earlier seasons and scored on a season it never saw: **fit 2024 -> score 2025**
(28,326 rungs) and **fit 2024-25 -> score 2026 wk1-13** (14,698 rungs). Rungs -15, -10, main, +10, +15 yards and
-2..+2 catches. 95% intervals from resampling whole games.

Families (all point-in-time, last 8 games before kickoff; features.py):
- **Player type**: WR alpha / deep / short / mid, TE1 / TE2, RB lead / committee / backup, pass-catching back,
  catch rate, drop rate (FTN charting), game-to-game volatility.
- **QB**: starting QB's EPA per dropback (shrunk to league average for new starters), sack rate, catchable-ball rate
  (FTN), QB change.
- **Defense**: EPA/dropback and EPA/carry allowed, 20+ yd completions and 10+ yd runs allowed, sack rate, yards
  allowed to the player's position. Man/zone rate (2024-25 only; no 2026 coverage data exists).
- **Offense structure**: neutral pass rate, plays per game, implied team total.
- **Matchup interactions**: deep WR x explosive passes allowed, alpha/short WR and TE x pass EPA allowed, lead back x
  rush EPA allowed, pass-catching back x pass EPA allowed, WR x QB EPA, deep WR x QB catchable rate.

Change in log loss vs the board (negative = the split helps):

| family | 2025 held out | 2026 held out |
|---|---|---|
| player type | +0.0026 (hurts) | +0.0012 (no effect) |
| QB | +0.0010 (hurts) | +0.0009 (no effect) |
| defense | +0.0015 (hurts) | +0.0008 (no effect) |
| defense man/zone | +0.0016 (hurts) | n/a |
| offense structure | +0.0004 (no effect) | -0.0000 (no effect) |
| matchup interactions | +0.0008 (no effect) | +0.0004 (no effect) |
| all together | +0.0083 (hurts) | +0.0021 (no effect) |

No family helps in either season, in any market (rec yds, receptions, rush yds; out/split_scores.csv). Several make the
reads worse: they learn patterns from one season that turn around in the next.

**Player-type rules found on 2025 and checked on 2024 and 2026** (holdout_checks.py): 11 cells where the board missed
a player type by 5+ points in 2025 (n 100+), for example "board over-rates deep WRs' receptions" (-8 pts at the main
line) and "over-rates committee backs' receiving step-ups" (-6). **None held in both other seasons**; most flipped sign
in 2024 (out/role_rules.csv).

**The 42 graded games with the engine number** (596 props matched, 2,703 rungs): adding any family to the board's
engine read changes log loss by -0.002 to +0.002, all inside noise. Legs the tiered rule takes at 70%+ hit 73% with
the board alone; 72-73% with any split added.

**Slips (2026 held out, 3-leg tiered, one leg per game, 4,000 sampled slips):** board 70% floor 40.8% (said 41.5%);
with splits 34.6-41.9%. At the 80% floor 58.5% (said 59.0%), with splits 51.6-63.2%. Differences go both ways and
track the noise in the leg-level test, not a real gain (out/slips_2026.csv).

**PR 211's "defense allowing 250+ pass yds -> unders" rule** (archetype work, 2026 wk8-12): rec-yds main-line overs vs
those defenses were 53% in 2024, 53% in 2025 and 49% in 2026 overall (44.6% in 2026 wk8-12 alone). A 2026 pocket, not
a lasting effect (out/pass_d_250.log).

PR 224's PFR contact/coverage data was already tested as learner features in that thread (not proven, 2026 wk8-12),
so it isn't repeated here; the per-defender coverage data starts too late to build a three-season split.

## What this means for the slip builder

- No change to the board's reads: no split holds up out of sample.
- The one rule that matters is already in the board: set every leg from the player's own line, never a flat number
  across players. Hand-built slips should do the same (e.g. 50+ is a safe leg for a 78.5-line WR and a 1-in-12 shot for
  an 18-line WR).
- Why the splits fail: FanDuel's line already moves for role, QB, matchup and pace. A deep WR vs a leaky secondary
  gets a higher line, so his over at that line is no more likely than anyone else's. The splits explain who gets big
  lines, not who beats them.

## Re-run

Inputs as in research/breakout_triggers_2026-12-07 (copy to /tmp/bt with git show: pbp_2025 and wk13 ESPN logs from
the pbp-log branch, quotes_props.csv.gz from the odds-history branch), `pip install pyarrow scikit-learn`, then:

    python research/breakout_triggers_2026-12-07/build.py               # rows.parquet (~15 s)
    python research/player_type_splits_2026-12-07/features.py           # rows_splits.parquet (~2 s)
    python research/player_type_splits_2026-12-07/splits.py             # held-out family test, role calibration, slips, flat 50 (~5 min)
    python research/player_type_splits_2026-12-07/holdout_checks.py     # role rules on 3 seasons + 42 graded games
    python research/player_type_splits_2026-12-07/pass_d_250_check.py   # PR 211 rule on 3 seasons
