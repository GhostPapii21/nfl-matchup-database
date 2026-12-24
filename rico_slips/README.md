# rico_slips: learn Rico's slip style, grade it, build better slips (research only, 2026-12-06)

**A slip needs an eligible pick.** `eligibility.py` is the only door: it reads the game's stored [full-intelligence run](../engines/intelligence/README.md), checks its receipts, and returns picks marked `ELIGIBLE`. Everything else is saved as `RESEARCH_CANDIDATES.md` with the reason in `SLIPS.md`. Today no pick can be eligible, because no probability has been calibrated.

| Status | Reasons |
|---|---|
| BLOCKED | Missing evidence, stale price (over 6 hours), projection not certified, uncalibrated probability, missing simulation, player unavailable, exposure not checked |
| REJECTED | Not enough work, unrealistic production, unsupported efficiency, fragile or conflicting game script, engines disagree, price worse than the estimate |
| REVIEW_REQUIRED | Same player or same opportunity again, shared failure, contradictory volume, coaching conflict, history against it |

`exposure.py` links each pick to the assumptions it needs and measures how often two picks fail together. To check your own open slips, pass `--owner-tickets FILE` to the game bundle with `{"tickets": {"slip 1": ["2026_16_HOU_PHI:00-0036912:receptions:under:4.5"]}}`; the pick ids are in the run's `slip_eligibility` stage.

Rico sent 11 FanDuel "My Bets" screenshots (Dec 6, week 13). This package logs every slip and leg, grades them, and
builds new slips in his style with better leg selection. **It recommends only; it never places bets.**
Sample size is tiny (5 slips, 48 legs, one Sunday). Nothing here proves an edge; it describes one day of betting
and applies rules that were tested elsewhere in this repo.

## Files
| file | what |
|---|---|
| `data/slips_2026-12-06.csv` | **Raw log**, typed from the screenshots: slip, block (SGP or single), game, player, market, rung, side, single-leg odds, screenshot status/actual, image. Never overwrite; add new days as new files. |
| `boxscore.py` | ESPN public summary JSON -> actual stats + first-half TD scorers (cached raw in `data/boxscores/`). |
| `prices.py` | Last FanDuel/Pinnacle snapshot before kickoff from `pregame/direct_lines` git history; FanDuel ladders and main lines. |
| `td_model.py` | Usage-based anytime / 2+ / 1st-half TD model, fit on 2024, scored on 2025 (`data/td_validation.json`). |
| `boost.py` | What a profit boost does to a ticket, and which game, half and quarter legs cost least against Pinnacle. |
| `coach.py` | `before FILE` checks tickets for repeated mistakes. `after` grades the saved slips and splits losses into bad picks and bad luck -> `out/LESSONS.md`. |
| `data/slips_2026-12-24.csv` | 28 slips from Nov 16 to Dec 3 (22 NFL, 6 NBA), no money amounts. |
| `analyze.py` | Grades the log -> `out/legs_graded.csv`, `out/summary.json`. |
| `generate.py` | Slip generator in Rico's style -> `out/SLIPS.md`, `out/candidate_legs.csv`. |
| `data/reads_w13/` | Copies of the week-13 engine reads used (parlay reads Sat/1 PM/late; post-game-loop live reads). |

Run: `pip install pyarrow` then
`python -m rico_slips.analyze --refresh` and
`python -m rico_slips.generate --games 2026_13_HOU_PIT 2026_13_DAL_SEA [--inactive "Name" ...] [--target 250 --legs 4]`.
Tests: `python -m pytest rico_slips/tests`.

## 1. Rico's style (what the screenshots show)
- **5 slips: four 8-11 leg "Same Game Parlay+" at +2,305 to +2,761, and one 10-leg TD-only slip at +51,337.**
- Each slip stacks **3-6 blocks**: 2-4 leg same-game SGPs plus a few single legs. One slip per block is the unit he builds.
- Stakes **$5-$15**, always with **Bet Protect+** (3% fee; it voided two Gibbs legs when Gibbs got hurt). One slip cashed out
  ($10.73 back on $11.50) while waiting on a Bucky Irving 2+ TD leg.
- Leg mix (48 known legs): **yardage 26 (alt rush, rec, pass, rush+rec), receptions 7, TD 15 (31%)**:
  10 anytime, 2 two-plus, 2 first-half, 1 "either player".
- **Three of five slips were built live** (S2 placed 5:12 PM, S3 2:41 PM; S1's block prices are far below the pregame
  prices of its legs, so it was live too). Live legs are often players already near the rung (Jefferson 175+, Cousins 300+).
  We have no saved live prices, so live legs are graded on results only.
- Pregame (S4), he **steps down** below the line on yardage: Bijan 80+ (line 86.5), Gibbs 90+ (103.5), Bucky 80+ (93.5),
  Fields 20+ (42.5), Nabers 25+ (58.5). That matches the backtested "alt-down anchor" idea.
- He **repeats the same leg across slips** (Waddle 6+ receptions on both open slips) and **stacks one player** (Gibbs 1H TD +
  Gibbs 90+; Bucky anytime TD + Bucky 80+).

## 2. How the slips miss
| leg type | hit (settled legs) |
|---|---|
| receiving yards | 9/9 |
| rushing yards | 10/12 |
| passing yards | 2/2 |
| rush + rec yards | 1/2 |
| receptions | 4/6 |
| anytime TD (incl. either-player) | 5/8 |
| first-half TD | 0/2 |
| 2+ TD | 0/1 (Cook 2+ still live at 1) |

- **Same-game blocks with no TD leg hit 9/11. Blocks with a TD leg hit 2/8.**
- Of the 11 losing legs, **6 were TD legs**. The TD-only slip lost four TD legs (Jacobs, Bijan, Gibbs 1H, Pollard).
- The pregame slip (S4) died on Gibbs 1H TD, Bijan 80+ rush (18 yds; ATL fell behind and threw) and Hampton 70+ rush+rec (49).
- Both open slips died on the **same** leg: Waddle 6+ receptions (finished with 5).
- Injury exposure: Gibbs left early; Bet Protect+ voided his 90+ and anytime legs, but **his 1H TD leg still lost**.

## 3. Value of his leg types (pregame FanDuel price vs our read)
Read = the validated alt-rung model from `research/parlay_reads_2026-12-05` (FanDuel price tilted by our engine gap;
calibrated within ~2 pts out of sample on 9,082 rungs). TD chances from `td_model.py`.
- **Yardage and receptions rungs: our read sits 3-4 points under FanDuel's break-even on average** (that is FanDuel's alt-rung
  margin). Hitting a lot live does not change the price you paid pregame; it means the leg was nearly done when bet.
- **TD model, out of sample on 2025 (2,616 player-games):** anytime calibrated within ~2-6 pts, log loss 0.569 vs 0.590 flat.
  Even top backs sit near 45-65% anytime, 2+ TD is about 15-30% for the best backs (the model runs high above 30%), and 1st-half TD tops out near 35-50%.
  **A 10-leg TD slip at +51,337 had about a 0.05% chance by our model (pays like 0.19%): about 28 cents back per dollar long-run.**
- FanDuel TD prices are not saved anywhere in the repo, so we cannot say his TD legs were overpriced. We can say they are
  the low-probability legs that decide his slips.

## 4. The generator (his style, better legs)
Same shape: 2-4 leg same-game blocks stacked into a multi-game SGP+, alt rungs, optional TD leg. Changes:
1. **No overs on FADE players** (engine median 15%+ under the line): overs lost 8-17% in the 12-05 backtest.
2. **Anchors = STEP UP players' alt-down rungs** (anchor 3-leg slips hit 17/22 in the 12-05 backtest; small n).
3. **Each block hits a target price (default +250) with the highest chance at that price** (DP over players x rungs).
   Leg floor 55% in blocks, 70% for anchors, no legs shorter than -700 (they add nothing to the payout).
4. **One leg per player, one block per game, never the same leg on two slips.**
5. **Max one TD leg, anytime only, only at 45%+ by our model and only if FanDuel pays more than our fair price.**
   No 2+ TD and no 1st-half TD legs.
6. `--inactive` drops players ruled out; re-run after inactives (~90 min before kickoff).
FanDuel's real SGP price is shorter than the product of leg prices it shows here: check the app.

Sample for HOU @ PIT and DAL @ SEA: `out/SLIPS.md` (copy in project files `rico-slips-2026-12-06/`).

## 5. What is not proven
- 48 legs from one day. Hit rates above are descriptive, not evidence of skill or of an edge.
- Receptions reads are not backtested (the generator uses FanDuel's de-vigged price with no engine tilt for them).
- Same-game correlation: earlier tests found same-game residual correlations near zero, so slips are priced as independent.
- Live betting: no saved live prices, so live legs cannot be graded on value.
- No parlay structure beats the vig on its own. Every alt rung we have measured is priced 3-7 points above its hit rate,
  and an 8-leg slip compounds that. These slips are built to **hit more often than his current ones**, not to profit.

## 6. His history, Sep 25 to Dec 6 (added 12-07)
`python -m rico_slips.history` grades every leg we can find from his old slips (Mr. Pay to Play board, ATL@NO ticket text,
postmortems, wk8 playlog, CAR-TB 11-30 screenshots, 12-06) by sport, market, rung, book, timing and leg count.
Full write-up: [out/HISTORY.md](out/HISTORY.md). Data: `data/history_*.csv`; tables: `out/history_*.csv`.
- NFL legs 176/261 (67%); NFL tickets cashed 5/43. Leg count, not leg picking, is the leak.
- Yardage alt rungs held in all four stretches (72% overall). 2+ TD 4/14. Receptions 6+ 8/18.
- Against the price (40 legs with a saved pregame price): 50% hit vs 51% needed.
- NHL (28/33) and WNBA (7/10) are one night each: not used.
Builder changes from it: receptions 6+ rungs only on STEP UP players; each leg shows his record on that market and rung.
