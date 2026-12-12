# Receiver tiers × defense matchup: when to take the under, FanDuel's line, or the over (2026-12-05)

Rico's ask: stop treating every receiver as the same. Put each WR/TE in a tier (volume, deep boom-bust, short/YAC, ...), read
the defense he faces (yards allowed, what it gives up in his lane, coverage, injuries, game total, weather), and have the
model pick **under / FanDuel line / over or alt over**. Then answer "how do we make the model *think* instead of average?"

Research only. No engine defaults changed, `projection_ready` untouched. 2026 wk13-16 lockbox: nothing here is fitted on it;
the wk13 calls below are the first live test.

## Data
- **494 FanDuel receiving-yards main lines** for WR/TE with a tier, 2026 wk8-12 (59 games), from `prop-theories-2026-12-05/gap_table.csv`
  (wk8-9 = alt rung nearest the main line, over price only; wk10-12 two-sided). **4,754 alt-over rungs** from the PR 209 ladders.
- Dev = wk8-10 (239 lines), held-out = wk11-12 (255). Unders can only be priced on wk10-12. CIs are 90% game bootstraps.
- Everything for week W uses 2026 games before W only (`features.py`):
  - **Tiers** (min 12 targets): ALPHA 24%+ target share and 7+ tgt/g; DEEP aDOT 12.5+ or a third of targets 15+ air yds;
    SHORT aDOT 7.5 or less; MID everything else. Wk13: 21 ALPHA, 59 DEEP, 48 MID, 69 SHORT (tables in `sunday_w13/reads_matchup.csv`).
  - **Defense**: pass yds/g allowed, WR/TE/RB yds and receptions per game allowed, pass attempts faced, yds/target by depth
    (deep 15+ air, short <10), explosive (20+) rate, YAC allowed. "Lane softness" = how soft the defense is where the tier lives
    (deep yds/target + explosives for DEEP, short yds/target + YAC for SHORT, volume and yds/target for ALPHA/MID).
  - **Secondary/LB outs**: CB/S/LB who played 60%+ of snaps in 2 of the last 3 games and did not play this one (snap counts =
    the inactives list; wk13 uses Friday's injury report).
  - **Coverage**: opponent man/zone and 1-high/2-high (Sharp, season to date: a snapshot, so slightly ahead of time for wk8-12)
    × the receiver's own 2024-25 yds/target vs man/zone and single-/two-high (NGS participation + nflverse pbp, shrunk 40 targets).
  - **Game**: total, spread, implied team total, dome. 2026 wind/rain isn't in `games.csv`, so weather is not backtested here
    (2018-25 fits in `research/weather`: rain −10-17% yds/attempt, wind 10+ −8%). Wk13 shows the NWS forecast.

## What the backtest says (`analyze.log`, `eval_rules.log`, `honest_rules.log`)
1. **Tiers matter.** ALPHA overs hit 56% (52% dev / 59% held) and **ALPHA unders lost 26-37%** (CI clear of zero). DEEP and MID overs
   hit 46% in both halves. A line 10%+ under the season average was an over signal for **SHORT** (60%; 66% / 55%) and ALPHA (61%,
   n33), but **not for DEEP** (50%) or MID (46%). Deep guys' averages ride on a few long catches.
2. **The "defense allows 230+" idea runs backwards.** Against the top fifth of pass-yards-allowed defenses (250+/g), overs hit
   **33%** (30% dev / 36% held, n108) and unders **64%, +21% ROI** (n64, CI +5..+36%). Every alt rung lost (line−20 72% vs 85% priced).
   FanDuel sets these lines at 94% of the player's average vs 82% elsewhere: **it already raises lines against bad pass defenses,
   and raises them too far.** It holds whether the defense's team is favored (34%) or an underdog (31%), at cutoffs 240-260, and in
   the receptions market. Related, same theme: game total 46.5+ overs 42%; defense that faces the most pass attempts overs 40%.
3. **Secondary/LB injuries alone did not move anything** (1+ starting CB/S out: overs 46%). The book prices the news.
4. **Within tiers, lane matters for MID only**: MID vs soft lane overs 61% (59/62), vs tough lane 41% (44/39). Coverage fit was weak
   (bad-fit third 45% overs vs ~51%) and added nothing beyond the other rules.
5. **Multiple testing:** 52 tier × condition cells were looked at (~5 false "hits" expected at 90%). So the rules were re-derived the
   honest way: search on wk8-10 only, freeze, grade wk11-12. That gives **overs 56% (+5%, n129) and unders 60.5% (+14%, CI +1..+28%, n114)**.
   Of 22 rules found on wk8-10, 18 pointed the same way on wk11-12. The "250+ pass yds → under" rule was found from both directions.

## "How do we make the model think?" Four approaches on the same held-out lines (wk11-12, `model.log`, `grade_analyst.log`)
| Approach | Bets | Hit | ROI (90% CI) |
|---|---|---|---|
| Every over / every under | 255 / 255 | 47% / 53% | −11% / 0% |
| PR 209 engine actions (step up / fade) | 123 | 54% | +1% (−11..+14%) |
| Interaction logistic (tier × every feature, regularised) | 151 | 50% | −5% (−17..+5%) |
| Gradient boosting (all features) | 187 | 47% | −11% (−25..+2%) |
| **Tier × defense rules, searched on wk8-10 only** | 243 | 58% | **+9%** (unders +14%, CI excl. 0) |
| Tier × defense rules as frozen in `rules.py` (designed on all weeks: optimistic) | 146 | 64% | +22% |
| **Blind AI analyst** (a fresh Claude reading each pre-game dossier, no outcomes) | 75 | 57% | **+8%** (−8..+26%) |
| Rules and analyst agree | 21 | 67% | +26% (−2..+51%) |

- **Throwing every feature into a flexible model made it worse than FanDuel** (log loss 0.71-0.76 vs FanDuel's 0.693). 240 lines per
  fold is too few to learn hundreds of interactions; it memorised noise. This is why the earlier "add one more layer" tests found nothing.
- **What works is reasoning *relative to the book*:** "what does FanDuel already know, and where does it over- or under-react?"
  The book over-reacts to big yards-allowed totals, high game totals and DEEP receivers' averages, and under-reacts to SHORT
  possession guys with a low line. The rules encode that, and they held up out of sample.
- **The AI analyst also beat the price out of sample**, picking few bets (75 of 253). It read context the rules can't (QB injuries,
  role changes). Its weak spot: it leaned on recent slumps and weather, which the book already prices. In the backtest, SHORT receivers
  in a slump with a low line hit the over **82% (n17)**. Where it and the rules disagreed it was right 45%.
- **No ML model gets "smarter" from 500 lines.** More graded weeks are what will make it smarter: the lockbox wk13-16 grades these calls live.
  The weekly FanDuel ladder capture adds ~100 receiver lines a week.

## Sunday wk13 (`sunday_w13/`)
- `reads_matchup.csv`: the PR 209 reads sheet + tier, profile (tgt/rec/yds per game, avg and median, gap to each), last 3 games,
  defense numbers and ranks, coverage and the player's splits, outs/questionable, total/implied team total, weather, **matchup_call**,
  **final_call** (matchup + engine action), **analyst_call** and **consensus**. `MATCHUP_READS.md` explains each one in plain words.
- Tee Higgins (DEEP): line 50.5 vs average 87 / median 78. The line is low for real reasons. He missed wk12 (hamstring, questionable,
  full practice). Burrow is questionable (ankle, limited). He had 3 targets in his last game. CLE plays the 2nd-most man (43%) and 73% single-high, and Higgins
  has been 1.2 yds/target worse vs man and 0.9 worse vs single-high. Rain chance up to 97% with 22 mph gusts. **Call: PASS / take FanDuel's
  number.** For DEEP receivers a line under the season average hit the over only 50%. No alt overs. The analyst agreed independently.

## Run it after each re-run of the reads sheet (post-inactives)
```
python3 research/archetype_matchup_2026-12-05/matchup_column.py --reads <reads dir> --week 13 \
    [--analyst research/archetype_matchup_2026-12-05/sunday_w13] [--injuries <fresh injuries parquet>] --out <dir>
```
Coverage splits are saved in `coverage_splits_2024_25.csv` (rebuilt from nflverse pbp 2024-25 + NGS participation when those files sit in `/tmp/dl/pbp/`).
Backtest: `build_rows.py` → `analyze.py` → `eval_rules.py` → `honest_rules.py` → `model.py` → `dossier.py` + analyst picks → `grade_analyst.py`.
