# Prop-betting theories vs our model, and the season-average gap test (2026-12-05)

Research only. Nothing here changes the board, `projection_ready` or any engine default. 2026 weeks 13-16 (lockbox) are never loaded
(`MAX_WEEK = 12` in every script; the fresh nflverse injuries file has week 13 rows and they are dropped).

Rico's questions:
1. Is there other published betting thinking we should layer into the WR/TE receiving model? (RBs come next.)
2. Grok's table: season average (and median) receiving yards / receptions vs the FanDuel line. When the book sits well below the
   average, does the over win, and does the *reason* the line is low matter?

## Short answer

- **Season average vs the line: no edge.** With the line 10+ yards under the season average, the over hit 51.6% (159 bets,
  90% CI 45-58%), ROI −3.6%. On held-out weeks the best dev threshold went 48.8% (166 bets, ROI −8%). FanDuel is not "missing"
  these. The average is the wrong anchor, because one or two big games drag it up.
- **Season median vs the line is the version that holds up, weakly.** Median 30%+ above the line: dev 58% (77 bets), held-out
  56% (73 bets, ROI +6%, CI −10 to +24). Median 15+ yards above the line (the PR 208 lead): 66% over 62 bets across weeks 8-12, but
  the 10-15 yd bucket right next to it hit only 34%, so the exact 15-yd cut is probably lucky. Treat "median well above the line" as
  a small, real tilt, not a 72% system.
- **The reason the line is low mostly doesn't separate winners.** Two things stood out, and both point the same way, which is
  that the book usually has a reason:
  - **QB change** is the one to respect. Receptions overs went 41% (17 bets, ROI −30%, CI excludes 0) and yards overs 46.5% (n=43).
  - **No visible reason** was the worst yards group (43.5%, n=23). When we can't see why the line is low, the book knows something we don't.
  - Slump and role drop leaned slightly toward the over (54-71%, all CIs include 50%), which fits the market over-reacting to recent form. That needs more data.
- **Web theories:** most of what credible sources recommend we already do, or already tested and rejected. The ones worth adding
  are listed under "Worth testing" below. The biggest one is data we don't have: routes run / route participation, plus
  early-line timing and CLV logging.

## Data (`build_gap_table.py` → `gap_table.csv`, 1,130 lines)

| Weeks | Market | Source | Lines |
|---|---|---|---|
| 8-9 | rec yds | FanDuel alt-over ladder (Odds API, T−90 min). The rung priced nearest even is used as the line. Over price only. | 348 |
| 10-12 | rec yds + receptions | FanDuel two-sided main line, last pre-kick snapshot (~2.5 h). From `pregame/direct_lines` git history via PR 208's `rows.csv`. | 782 |

- Stats as of each game come from nflverse 2026 pbp, snaps and rosters (pull `w1_12_20261201`), using only weeks before the bet. A player needs 3+ prior games, and players who did not play are voided.
- Season average and median include only games the player took offensive snaps in.
- "Why was it low" flags (`analyze_gap.py`), computed for every line:
  - `r_injury`: Questionable/Doubtful on that week's nflverse injury report, or missed the team's last game.
  - `r_qb_change`: this game's starting QB (most attempts) differs from the QB in most of the player's games.
  - `r_role_drop`: L3 snap% at least 10 points under the season, or L3 target share under 80% of the season.
  - `r_slump`: L3 under 75% of the season.
  - `r_tough_def`: the opponent is a top-8 defense vs the position (yds or rec allowed per game, to date).
  - `r_low_team_total`: implied team total under 20.
  - `r_comp_returns`: a teammate WR/TE with a 15%+ target share who missed one of the last 3 games is back.
  - `r_avg_inflated`: the median is at or below the line.
- Two flags use the actual game, not pregame news: the QB starter, and whether the returning teammate played. Both are almost always known after inactives (~90 min pre-kick).
- Splits: rec yds dev = wk 8-10, held-out = wk 11-12. Receptions dev = wk 10-11, held-out = wk 12. CIs are 90% game-cluster bootstraps. ROI is at FanDuel's actual price. Wk8-9 overs are at an alt-ladder price, which carries extra hold.
- Caveat: wk 10-12 were also the discovery data for PR 208's median lead. Weeks 8-9 are the only fully fresh check of it (median 15+: 30 bets, 60%).

## Results (`gap_analysis.log`, `gap_results.json`)

**Rec yds, over, by gap to the season average** (all weeks; FanDuel no-vig said 50% in every bucket):

| avg − line | n | Over hit | ROI |
|---|---|---|---|
| −15 to −5 | 72 | 41.7% [32, 51] | −21% |
| −5 to +5 | 342 | 46.8% [42, 52] | −11% |
| +5 to +10 | 158 | 51.3% | −4% |
| +10 to +15 | 78 | 52.6% | −1% |
| +15 to +25 | 73 | 50.7% | −6% |
| +25+ | 7 | 57% | +8% |

**Rec yds, over, by gap to the season median:**

| median − line | n | Over hit | ROI |
|---|---|---|---|
| ≤ −15 | 43 | 37.2% [25, 50] | −29% |
| −5 to +5 | 341 | 45.7% | −14% |
| +5 to +10 | 80 | 52.5% | −1% |
| +10 to +15 | 44 | **34.1%** | −36% |
| +15 to +25 | 44 | **68.2%** [59, 78] | +28% |
| +25+ | 15 | 66.7% | +25% |

The +10-15 / +15-25 flip is why the 15-yd cut is not trusted. The relative version is smoother:

| median ≥ 30% above line | n | Over hit | ROI |
|---|---|---|---|
| dev wk 8-10 | 77 | 58.4% [47, 69] | +8% |
| held-out wk 11-12 | 73 | 56.2% [48, 65] | +6% [−10, +24] |
| **average** ≥ 30% above line, held-out | 143 | 48.3% | −9% |

**Receptions:** average 1+ above the line: 44 bets, 59% (book said 54%), ROI +3%. The dev-picked threshold failed held-out (wk12 overs 42%, ROI −27%).

**Line 10+ yds under the season average, over, by reason** (159 bets, 51.6% overall):

| Reason present | n | Over hit | ROI |
|---|---|---|---|
| QB change | 43 | 46.5% | −13% |
| Tough defense (top 8) | 57 | 50.9% | −5% |
| Teammate target competitor back | 56 | 50.0% | −7% |
| Low team total (<20) | 50 | 54.0% | +2% |
| Role drop | 37 | 54.1% | +2% |
| Slump (L3 < 75% of season) | 33 | 54.5% | +2% |
| Injury tag / missed last game | 15 | 53.3% | −3% |
| Median at/below line (one big game) | 16 | 56.3% | +6% |
| **No reason found** | 23 | **43.5%** | −21% |

Receptions with the line 1+ under the average: QB change 7/17 (ROI −30%, CI −51 to −4). Without a QB change it was 19/27 (70%, ROI +23%, CI −2 to +52).
Slump 12/17 and role drop 10/14 lean over. Everything else is under 20 bets.

**Unders bias** (`quick_theory_checks.py`, wk 10-12 two-sided lines): rec yds unders 50.8% (n=392). Star lines (60+) unders 45.5%.
Receptions unders 53.3% vs 50.8% no-vig, ROI −2.6%. Receptions **overs** −12.3% (CI −21 to −5). So there is no general
"bet unders" edge at FanDuel. Receptions overs are the market to avoid.

## Web theories vs what we have

Ratings: **covered** = already in the model or already tested; **test** = worth a backtest; **no** = not useful for us.

| Theory | What the sources say | Our status | Rating |
|---|---|---|---|
| Median vs mean / right skew | Yardage is right-skewed and the median sits below the mean. Sources disagree on whether books set lines at the median or the mean ([FTN](https://ftnfantasy.com/nfl/betting-nfl-props-using-math-week-1), [SBR forum](https://www.sportsbookreview.com/forum/handicapper-think-tank/560581-nba-nfl-props-thoughts-and-questions)). | Engines are full distributions. This test shows the median carries a little information and the mean carries none. | **covered**. Use median gap, never average gap. |
| Target share / TPRR / route participation stickiness | Targets per route run is the stickiest receiver usage stat, correlating ~0.81 with fantasy points per route ([SportsLine/Gibbs](https://sportsline.com/insiders/fantasy-football-2024-why-targets-per-route-run-is-they-key-to-unlocking-wide-receiver-production-and-breakouts)). Efficiency stats like yards per target are less stable ([CBS](https://www.cbssports.com/fantasy/football/news/fantasy-football-2024-using-yards-per-route-run-data-to-pinpoint-wide-receiver-breakouts-sleepers-more)). | Target share is in. Routes run are **blocked**: there is no free source for untargeted routes (route-coverage memo). PR 208 found the line beats us on volume. | **test, if we buy route data**. This is the biggest missing input. |
| Recency overreaction | Peer-reviewed evidence that NFL bettors over-weight recent results, including QB absences ([J. Behav. Exp. Finance, 2003-17](https://www.x-mol.com/paperRedirect/1406325402255175680)). Props-specific evidence is anecdotal. | PR 208: target-spike fade 62% (n=34), and the market-anchored fit gives target trend a negative weight. Here slumps lean over. | **test**. Combine spike-fade and slump-buy into one "regress L3 to season" rule on the no-vig anchor. |
| Unders bias / shading popular overs | PFF found prop unders hit 55% in 2017-19 but ~50% in 2020 ([PFF](https://www.pff.com/news/bet-nfl-betting-2020-divisional-round-player-props-saturday-games)). Totals research shows overs are over-bet at high totals ([Paul & Weinbach](https://www.researchgate.net/publication/227358040_Market_Efficiency_and_a_Profitable_Betting_Rule_Evidence_From_Totals_on_Professional_Football)). | Tested here: no blanket under edge at FanDuel. Receptions overs lose. The board already hides under leans because they were a coin flip. | **covered**. No blanket rule, but avoid receptions overs. |
| Market timing / injury-news timing | Peabody: bet overs early and unders late, because books drift lines up near kickoff ([The Ringer](https://www.theringer.com/2022/9/28/23375387/gamblers-super-bowl-episode-3-rufus-peabody)). More recently he waits for the market to form ([VSiN](https://vsin.com/the-vsin-daily/inside-the-mind-of-sharpest-of-the-super-bowl-prop-sharps/)). | PR 208: our CLV is positive at the early line (+1.3 to +1.5 pts) and the model loses at the close. Inactives re-runs are already scheduled. | **covered**. Next step: log the open price for every lean. |
| Alt-ladder pricing | Alt rungs take less money and carry heavier, growing margin ([Statz](https://statz.ai/nfl/betting/alternate-lines-and-spreads)). Price rungs off your own distribution ([Unabated](https://unabated.com/post/nfl-props-primer)). | Parlay-reads: FanDuel overprices every alt-over rung by 3-7 pts. Only STEP-UP alt-down anchors beat price. | **covered** |
| SGP correlation | Books discount positively correlated legs such as QB yards with the game total ([Caesars guide](https://www.caesars.com/sportsbook-and-casino/oh/betting-guide/same-game-parlay)). Whether that discount is too small isn't public. | Parlay-reads: same-game residual correlations ~0, and a copula did no better than independence. | **covered**. Correlation is not an edge for our legs. |
| Weather / wind | Team pass yards fall ~7% at 15-19 mph and more past 20 mph ([Sharp Football](https://www.sharpfootballanalysis.com/?p=128473), [Covers](https://www.covers.com/nfl/how-weather-affects-betting)). | Env backtest: wind ≥15 mph is −17 team rec yds and the only real environment factor. Cold, rest and travel had no value. | **covered** |
| Pace / neutral PROE | Neutral PROE × projected plays drives pass volume ([ETR](https://establishtherun.com/pass-rate-over-expectation/), [Fantasy Life](https://www.fantasylife.com/articles/redraft/what-is-pass-rate-over-expected)). | DOOE engine and the spatial script hinge model pass rate and volume. Team run-when-ahead slopes gave no OOS gain. | **covered** |
| Man/zone coverage splits | Mostly a long-term evaluation tool. Man is only ~24% of snaps, so samples are thin ([SportsLine](https://www.sportsline.com/insiders/fantasy-football-2024-using-man-coverage-data-to-predict-future-fantasy-success)). | Coverage tilt: +0.0005 nats, not significant. Position-vs-defense tilt rejected. A man/zone flag was just added to the tier scorer on main. | **no** as a bet driver. Keep it as display only. |
| Books misprice discrete stats (receptions, TDs) | PFF: books struggle more with discrete props ([PFF](https://www.pff.com/news/bet-nfl-betting-2020-divisional-round-player-props-saturday-games)). | Our receptions results are the opposite: FanDuel's receptions line beats our volume model (MAE 1.44 vs 1.55). | **no** for receptions. TDs untested. |
| Prop markets are softer on secondary players | Thin markets, less sharp attention ([Wizard of Odds](https://wizardofodds.com/article/player-props-understanding-the-math-behind-the-lines/)). | Parlay-reads: STEP UP only won on lines ≤20 (backup RB/TE2). PR 208's median wins include depth WRs with a median of 0. | **test**. Split every rule by line ≤25 vs >25 and report both. |
| "Why is the line low" checklist | Check for role change before trusting a number ([SBR](https://www.sportsbookreview.com/forum/handicapper-think-tank/560581-nba-nfl-props-thoughts-and-questions)). | Tested here. A QB change means don't take the over. No visible reason means don't take the over. | **covered** (this PR). Add a QB-change veto to over leans. |

Academic coverage of player props specifically is thin. The peer-reviewed work found is on sides and totals. The prop-specific
claims above are practitioner or self-reported. That is why every "test" item should go through our own dev/held-out split before it touches the board.

### RB-specific ideas (for the RB pass)
- **Rushing unders and explosive dependence:** PFF's columns lean unders, and the fastest way to an over is one explosive run ([PFF](https://www.pff.com/news/bet-nfl-week-12-rb-best-player-props-kamara-wilson)). This matches our boom-signals finding: the 30+ run rate is noise, and the per-carry Gamma tail is too thin. Fix the tail first, then test unders on low-explosive backs.
- **RYOE (rush yards over expected):** this is the efficiency angle PFF bets on. Test it as a shrunk per-carry shift, because efficiency is less sticky than volume.
- **Carry share × game script:** sources build overs from carry share plus favorite status. Boom-signals found lead-RB carries follow the *realized* margin (0.67-1.0), not the pregame spread, so the spread adds little. Test spread only through the implied team total.
- **RB route participation / receiving role:** the same data gap as WR routes. Use target share and snap share until route data exists.
- **Season median vs line for rushing yards:** rerun this exact table for `rushing_yards`. The wk8-12 FanDuel ladders and main lines already hold rush markets. Rushing is even more skewed, so the median should matter more.

## What to do with this
1. **Drop the season average from any edge rule.** Show the median gap instead. On the board, "median ≥30% above line" can be a
   small over tilt (+6-8% ROI so far, CI includes 0). It is not a standalone bet.
2. **Add a QB-change veto:** no over lean when the starting QB differs from the one the player's numbers came from.
3. **Flag "low line, no visible reason" as check the news**, not as a lean.
4. Keep the PR 208 median-15 rule on the live tracker, but grade it next to the 10-15 bucket. If it doesn't hold at 10-15 as well, it is a cut artifact.
5. Lockbox wk 13-16 is the first fair test of rules 1-3.

## Files
- `build_gap_table.py <injuries_2026.parquet> [rows.csv]`: builds `gap_table.csv`. The injuries file is from the nflverse `injuries` release, and `rows.csv` is PR 208's file.
- `analyze_gap.py`: bucket, reason and held-out tables. Writes `gap_results.json` and `gap_table_scored.csv`. Run log: `gap_analysis.log`.
- `quick_theory_checks.py`: unders-bias checks (`quick_theory_checks.log`).
