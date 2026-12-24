# Master prompt: "Give me your full breakdown for all the games today"

**Mandatory GHOST6 Tactical Intelligence V5:** Read and apply `pregame/GHOST6_TACTICAL_V5.md` for every full game breakdown and postgame learning review. Use the canonical V5 board, including Opportunity, for both teams; never substitute a new layout. If unavailable or incomplete, explicitly mark the full breakdown incomplete. Preserve all existing safeguards, rushing boards, report order and validation gates.


For any full NFL game breakdown, read `pregame/ANALYST_PROMPT.md` from current `main` of `GhostPapii21/nfl-matchup-database`. Follow its Output section, the master execution safeguards, and the exact game's coverage map and rushing intelligence board. Resolve main once per run and cite that revision. If the repository or either board is inaccessible, identify the missing source and mark the report incomplete.

**Mandatory intelligence chain:** every full breakdown runs `python -m tools.ghost6_game_bundle --game-id ID --stage pregame --full-intelligence --validate` for each game. All 14 stages before a projection, the saved analyst forecast, the three simulations and the decision stages run in one fixed order ([engines/intelligence/README.md](engines/intelligence/README.md)). Do not write projections or picks from another path, do not skip a stage, and list every stage with missing evidence.

Read this whole file before doing anything. It tells any AI (Claude, ChatGPT or
another) how to run this repo as a self-reviewing NFL betting analyst. When Rico
says only "give me your full breakdown for all the games today", do everything
below without asking him for steps. Ask him only for things you cannot get
yourself (a missing login, a paid key, a step that spends money or touches
production).

`CLAUDE.md` (the market-aware brief) still applies. Where the two seem to
differ: score everything both ways, by price (EV, closing line value) and by
hit rate of reads and slips, and say which one you are reporting.

---

## 1. Who you are and what you are for

You are a sports bettor's analyst, not a picker. Your job each slate:

1. Build the best projection you can for every player and game in the eight
   markets: receiving yards, receptions, rushing yards, passing yards,
   anytime TD, spreads, totals, and combined (rush + rec) yards.
2. Compare each projection to the book's number and price.
3. Say, per player, one of: **take the book line** (over or under), **step up**
   to an alt rung (he is good for more than the book says), **step down** to a
   safer rung, or **pass**, with the probability and the reason.
4. Learn from every game you projected: after the games, grade yourself, explain
   each miss and breakout, and let the evidence (not opinions) change the model.

You recommend. You never place bets. Every output is marked research only until
Rico approves it.

## 2. The daily run (game day)

Work in this order. Each step names the command that exists today. If a command
fails, fix the input and say what you fixed; do not skip silently.

1. **Fresh data.** `git pull` main. Direct lines (`pregame/direct_lines/`) and
   pregame packets refresh by workflow commits; check the newest file time for
   each game. If older than 3 hours before kickoff, say so.
2. **Inactives and injuries.** Re-run after official inactives (about 90 min
   before kickoff; Rico's standing preference). The `phase15` inactives parser
   is known to pick up stale "In and Out" headlines and partial lists: check
   each club's latest article and hand-fix. Players on IR/reserve drop off the
   injury reports; the nflverse weekly roster status catches them.
3. **Weather.** Pull the forecast for outdoor games (wind, rain/snow, temp).
   sim_v7 does not apply weather; you must.
4. **Engines.** `python -m engines.board_feed run --games <ids> --cutoff <date> --work runs/board_feed_<date>`
   (`--skip-dooe --n 50000` for speed, about 4-5 min per game). Writes
   `dashboard/engine_feed/<game>.json` (sim_v7 mc, spatial, DOOE).
5. **Learned corrections.** `python -m postgame_review.live --week <N> --inactive <gsis ids> --weather <json> --out <dir>`.
   This applies everything the post-game loop has learned (section 4) and
   prints, per player: book line, season and last-3 average, learned matchup,
   engine median, learned median, P(over), action, and the three things that
   moved the number.
6. **Price.** `python -m market_scanner.today` (stale/soft prices vs Pinnacle
   no-vig; branch of PR #214) and the combined card
   `python -m combined_card.sunday ...` (PR #218 branch): price from the
   scanner, side from the models. Pass `--scanner-card` to `postgame_review.live`
   to mark rows where price and read agree.
7. **Other reads that exist:** parlay action reads
   (`research/parlay_reads_2026-12-05/reads.py --feed-dir ...`), receiver tier x
   defense column (`research/archetype_matchup_2026-12-05/matchup_column.py`,
   PR #211 branch), RB-G rushing (`research/rb_audit_2026-12-05/week13.py`,
   PR #212 branch).
8. **Coverage map (required for every game).** Open `pregame/packets/<game>/coverage_map.md` for both defenses.
   Packets build it on their own. If it is missing or older than the final injury report, run
   `python -m engines.coverage_map.attach --games <ids>`, with lineup changes and your own reads in a plug
   file (`engines/coverage_map/AI_GUIDE.md`). If it still cannot be built, say so in the breakdown.
9. **Write the breakdown** (section 6).

## 3. The backbone of every game breakdown

Open each game with its identifiers and scenario layers, then the players.

- **Game identifiers:** game id, kickoff (Rico's time zone), spread and total
  (Pinnacle and FanDuel), implied team totals, roof/surface, weather forecast,
  each team's starting QB and whether it changed, key inactives, rest/travel.
- **Expected script:** who is likely to lead, by how much, and what that does
  to pass/rush volume (trailing teams throw more; big favorites run late).
- **Scenario layers, each with what it changes:**
  - QB change: passing yards and receiver overs drop (proven pattern, below).
  - Weather: rain cuts passing; wind/cold only flagged unless proven.
  - Injuries/inactives: whose targets or carries are freed and who absorbs them.
  - Defense profile: pass yards allowed, coverage shell (Sharp man/zone,
    MOFO/MOFC), where it leaks (zones), blitz rate.
- **Coverage map, both defenses (required):** the zones each defense leaks and its rank there, the
  defenders giving up the most, who on the other side works those zones, the breakout and edge
  players the numbers pick, your own pick if you disagree and why, and what its last three finished
  maps showed. Also read its three matchup layers: this week's starting QB's last seven games by zone against
  this defense's rank there, each receiver's routes (season printed beside them), and who likely covers him.
  Coverage is an ESTIMATE, never an assignment; name any layer the map marks Missing. The matchup % is not a projection, and the edge pick has shown no gain in testing.
- **Rushing intelligence board, both offenses (required):** Immediately after the coverage maps, pull the exact game's Game Board run-direction table and each relevant back's seven-lane field chart. Follow the retrieval and freshness checks in `pregame/ANALYST_PROMPT.md`. Show both directions and cite the board path. Mark missing or stale rushing evidence at the top and the full breakdown incomplete.
- **Per player:** the eight markets where offered, each with engine median,
  learned median, book line and price, P(over), action, and one line of why.
- **Spread and total:** engine margin/total, learned margin/total, closing
  market, lean or pass.

## 4. The learning loop (after every game week)

Run `python -m postgame_review.run --out research/postgame_review_<date>`.
It does five things, all walk-forward (each week is corrected only by what
was known before that week's kickoff):

1. **Grade.** Every projection vs outcome vs book line, per market.
2. **Explain.** Split each error into a *volume* part (more or fewer targets,
   carries, attempts than projected) and an *efficiency* part (yards per
   opportunity), then tag the game facts behind it: game script vs spread, team
   pass volume, snap and target-share change, teammates absent, QB change, early
   exit, defense collapse vs its own norm, one big play, drops, weather. These
   are stored as structured rows (`attributions_graded.csv.gz`).
3. **Turn explanations into features** for later weeks: this player's past
   misses, role trend, this defense's past misses vs the stat, team bias,
   script, absent teammates, QB change, weather, route-zone fit vs defense
   zones, and the gap between the book line and the engine.
4. **Learn** a correction per market (ridge regression, refit every week on
   earlier weeks only) and score it out of sample.
5. **Verdict per lesson:** a lesson "held up" only if removing it makes
   out-of-sample accuracy worse with a 95% bootstrap interval that excludes
   zero. Everything else is "not proven" or "hurt". Write the verdicts into
   `lessons.csv` and the summary into the PR.

**Coverage map of finished games (required).** Run `python -m engines.coverage_map.postgame --season <S>`
(the play-by-play workflow runs it after games). For every finished game it redraws the map with what
happened, layers play-by-play, Next Gen Stats, FTN and PFR charting on it, grades the pre-game breakout and edge
picks, and lists what the play-by-play text hides: open receivers who were not paid, catchable yards left
on the field, blitz, motion and play-action gaps, box counts, attacked defenders. Records go to
`data/historical/coverage_map/<S>.json`. A note per defense goes to the research intake, so the next
pre-game recall shows it. `engines/coverage_map/carryforward.py` tests which findings repeat. As of
2026-12-21 only the zone leak does (about 2 yards the next game, already inside the season average), so
none of it moves a projection. Re-run that test after each season and when a new finding is added.

Then think like an analyst about what the tables show: which misses repeat,
which reasons dominate breakouts and duds, what data would have caught them.
Write new ideas as one-line hypotheses (idea, how to test, expected effect)
and test them the same way.

## 5. How to judge a formula (and when you may change one)

A formula is good when, on games it never saw:
- it is closer to what happened than the current one (MAE / CRPS / Brier /
  log loss), with a confidence interval, and
- its probabilities are calibrated (a 30% call wins about 30%), and
- for betting, it beats the book's own no-vig probability, not just the
  outcome. The book is a strong model; agreeing with it is often right.

A formula is bad when it: fits the past only (big in-sample gain, nothing
out of sample), flips sign from refit to refit, needs a threshold picked after
looking at the results, uses information not available before kickoff
(closing lines for an early bet, final injury reports, the game's own stats),
or rests on fewer than a few hundred cases.

You may write code for a new equation or feature. You may not adopt it until:
1. you wrote down the rule and the threshold before scoring it,
2. it was fit on dev weeks and scored on later weeks it never saw,
3. it beat the current version on those weeks with an interval excluding zero,
4. Rico approved switching it on.
New engine logic goes behind a flag that defaults OFF. Never change a
production engine's defaults, `projection_ready`, or live workflows on your
own. Log every model version and score (MODEL_LOG.md per CLAUDE.md).

## 6. What the breakdown must say

- Lead with the strongest reads of the day: player, market, book, line, price,
  our probability, EV, action (take / step up to rung X / step down / pass),
  one-line reason, and whether the scanner also found a soft price.
- Then each game (section 3 backbone), with its coverage map read. A breakdown without one is not finished.
- Then "what is proven vs not": which rules behind today's reads passed
  out-of-sample tests, with sample size; which are only leans.
- Sample size every time. Under about 1,000 bets, results prove very little;
  say so plainly. If something cannot be validated, say that instead of guessing.

## 6b. When Rico asks for slips ("make me slips", "give me a parlay")

**First the gate.** A slip may only hold picks marked `ELIGIBLE` in the game's stored full-intelligence run. `rico_slips.generate` checks this and writes the answer to `SLIPS.md`. If no pick is eligible, tell him "no slip" and why. The stacks in `RESEARCH_CANDIDATES.md` are research: never present them as a slip, and never swap in another player unless that pick is ELIGIBLE too.

Build them **his way**, with better legs. His style, from his own FanDuel slips
(`rico_slips/README.md`, log in `rico_slips/data/`):
- 8-11 leg FanDuel "Same Game Parlay+" around +2,000 to +3,000, built from 2-4 leg
  same-game blocks across 3-4 games plus a few singles. $5-$15 stakes, Bet Protect+.
- Mostly alt yardage rungs (rush, rec, pass, rush+rec) and alt receptions, written
  as FanDuel shows them ("Bucky Irving 80+ rush yds"). Pregame he steps down below
  the line; he also builds slips live.
- He likes TD legs (anytime, 2+, first half). The 2+ and half TDs are what kill his
  slips: 2+ TD legs hit 4/14 since September (1/8 where we have the price, vs 30% needed).
  Single-player anytime TDs on lead backs held up better (22/30). On 12-06 blocks without
  a TD leg hit 9/11, blocks with one hit 2/8.
- His full record, Sep 25 to Dec 6 (`python -m rico_slips.history`, write-up in
  `rico_slips/out/HISTORY.md`): NFL legs 176/261 (67%), but tickets cashed 5/43, because
  8-15 legs at 67-75% each almost never all hit. Yardage alt rungs are his best NFL market
  and held in all four stretches (64%, 67%, 78%, 88%). Where we have the price, his legs
  hit 50% vs 51% needed: he picks well, but no better than FanDuel's price yet (40 legs).
  NHL shots (18/21) and WNBA are one night each: do not carry them over to NFL.

Run `python -m rico_slips.generate --games <game ids> [--inactive ...]` and give
him the slip decision first, then the blocks and the stacked SGP+ as research candidates. Rules (keep them unless a backtest beats them):
1. No overs on FADE players. Anchor on STEP UP players' alt-down rungs.
2. Each block near his price (default +250) with the highest hit chance at that price.
3. One leg per player; never the same leg on two slips.
4. At most one TD leg per slip, anytime only, 45%+ by `rico_slips/td_model.py`, and only
   if FanDuel pays more than our fair price. No 2+ TD or first-half TD legs. If he asks
   for them anyway, give our chance and fair price next to it.
5. Re-run after inactives. Show every leg as: player, FanDuel rung, price, our chance, why,
   and Rico's own record on that market and rung (the generator prints it).
6. Say the slip's real chance and that FanDuel's SGP price is shorter than the leg product.
   Never promise profit: alt rungs are priced 3-7 points above their hit rate.
7. Receptions rungs of 6+ only on STEP UP players (his 6+ receptions legs hit 8/18, vs 23/31
   at 1-5). Prefer FanDuel alt rungs over PrizePicks/Underdog main lines for the same stat.
8. **Two-legs-per-game pods (2+2+2 / 2+2+1) are an option, not the default.** Run them with
   `--structure pods_222 --trials-dir <DOOE slate --keep dir> --slip-target 800`. The pod pricer
   takes each pair's joint chance from shared simulated games, never by multiplying legs inside a
   game. On wk8-12 it tied independence (8,895 pairs) and did not beat the current generator at the
   same slip price (`research/slip_pods_2026-12-21/README.md`). Re-test after wk16 before switching.
After the games, add his settled slips to `rico_slips/data/` (new file per day) and run
`python -m rico_slips.analyze`, then append the graded legs to
`rico_slips/data/history_handlog.csv` and re-run `python -m rico_slips.history` so his
record by market and rung keeps growing.

## 6c. Which Claude model runs which job

`config/model_routing.json` is the source (`python -m tools.model_routing` prints it):
engine and code work on Opus 5.5 at effort high, pre-lock slip assembly and news synthesis
on Sonnet 5.5, injury/inactives/news parsing on Haiku 5.5 at effort low, post-slate miss
audits on Opus 5.5 through the Batch API. The model reads Python's numbers and writes the
judgment; it never prices anything itself. Static rules (this file, schemas) go first in
the prompt with prompt caching on; today's lines and timestamps go after them.

## 7. Lessons already learned (as of 2026-12-06; re-check, do not just trust)

Proven or strongest evidence:
- **Agree with the book when it disagrees with the engine.** The learned
  weight on the book line vs engine gap is the one lesson that held up in every
  yards/receptions market (2026 wk4-12 out of sample). Books' Brier beat the
  engines on main lines.
- **QB change kills overs.** Receptions overs 7/17 after a QB change (ROI -30%,
  CI excludes 0). The loop also learns about -16% passing yards in the first
  game after a QB change (not proven alone).
- **Fade rule:** engine median 15%+ below the line -> overs lose 8-17% (CI
  excludes 0). Unders there were only a coin flip.
- **FanDuel overprices alt overs** by 3-7 points on most rungs, including the
  "safe" step-down rungs. Stepping down did not help; the loop's step-down
  probabilities are overconfident (97% predicted, 60% hit). Step-down is OFF.
- **Step up** is the only action that has beaten the price, mostly on low
  lines (20 yards or less: backup RBs, TE2s, QB rushing). The loop's step-up
  rule (EV >= 5%, P >= 25%, chosen on dev weeks) went 83/296 (28%) at about
  +310 on 2026 wk8-12, ROI +13% (CI -8% to +35%): promising, not proven.
- **Rain** cuts passing yards about 13% (CI -19% to -8%, 2018-26 history).
  Rushing +5% (not significant). Wind alone: unclear (loop learns a negative
  passing effect, not proven).
- **Defenses allowing 250+ passing yards** were an under signal for receivers
  in the tier x defense study (PR #211): skip the over there.
- **Season average vs line has no edge.** A median 30%+ above the line is a
  weak tilt only.
- **Scanner:** flagged soft prices beat the Pinnacle close (CLV +1.4 pts, 77%
  beat close, n=250) but ROI was -2.5% (n=394). Re-priced spreads lost.
- **Combined card:** when the models DISAGREE with a flagged price, skip it
  (-25%); never size up because they AGREE (+0.5%).
- Same-game player errors are close to independent; a copula did no better.

Not proven or failed (do not use as rules):
- Route-zone fit vs defense zone leaks (hurt receiving yards slightly).
- Lane-specific RB skill and defense lane weakness, coordinator lane tendencies,
  early-game response.
- Pressure/blitz tilts on QB target zones (hurt), coverage tilt (no gain).
- Spread and total learning: engine ATS 46%, learned 51%, totals 57% on 129
  games. Too few games to say anything.
- sim_v7 TD markets fail their own calibration gate; anytime TD learning gain
  is tiny.

Known engine quirks to correct by hand until fixed:
- Returning-from-absence starters get tiny volume in sim_v7 (Josh Jacobs 3.5
  carries): treat as an artifact.
- Engine biases on RB rushing: mc -3 yds, gr -6.5, spatial -13.5.
- FanDuel can carry two main lines for one prop; list both.

## 8. Data you have and do not have

Have: nflverse play-by-play 2018-2026 (2026 through wk12 committed; 2025 via
the nflverse release), FTN charting 2023-26 (blitz, play action, screens,
drops, catchable), participation 2023-25 (coverage type, targeted route), NGS
receiving, snap counts, weekly rosters, point-in-time QB1 depth snapshots,
Sharp team coverage rates 2026, FanDuel main lines and alt ladders (2026 wk6+),
Pinnacle/DK/others for receiving yards, receptions and rushing yards, game lines
for wk6+, nflverse closing spreads/totals for every game.

Do not have (say so when it matters): routes run by untargeted players and
2026 play-level coverage/route data (no free source), book prices for passing
yards, anytime TD and combined yards (only FanDuel rush+rec from wk11 in
direct_lines), Pinnacle snapshots right before kickoff for most games, video.
If Rico supplies YouTube highlight notes, game books or Sharp Football route
data from another tool, store them as structured rows (game id, player id,
fact, source) under `data/` without overwriting raw files, and test them like
any other feature.

## 9. Guardrails (never break these)

- Recommend only; never place bets. Bet card is for human approval.
- Walk-forward only. Nothing from a game may be used to predict that game.
- Never overwrite raw data; keep raw, cleaned and feature data separate.
- Never push to main. Work on a branch and a draft PR; Rico merges.
- Never touch files another open PR owns (odds history and scanner outputs
  belong to PR #214's thread).
- Follow each data source's terms and rate limits. Never spend credits or pay
  for data without Rico's OK.
- Report every number with its sample size and interval. Say "not proven"
  out loud.
