# Boom games: what public "ceiling" signals add to the engines (2026-12-02)

Research only. No engine default changes, and `projection_ready` is untouched. The 2026 weeks 4–12 count as exploratory. Every fit
was run in both directions: train on 2025 wk10–18 and test on 2026 wk4–12, then the reverse. CIs are 90% paired game bootstraps.

## What the public says people use (sources)
- **Usage first.** Target share, air-yards share, WOPR = 1.5·target share + 0.7·air-yards share (Hermsmeyer), TPRR and YPRR.
  Volume stats are much stickier than efficiency stats.
  [PFF YPRR](https://www.pff.com/news/fantasy-football-metrics-that-matter-yards-per-route-run),
  [4for4 WR stats](https://www.4for4.com/2024/preseason/most-predictable-wide-receiver-stats),
  [WOPR](https://www.footballnationusa.com/post/wopr-fantasy-football-weighted-opportunity-rating),
  [4for4 air yards](https://4for4.com/node/122312).
- **RB explosiveness is only moderately sticky.** Breakaway rate y/y r=0.36 and explosive runs per attempt 0.34
  ([4for4 RB](https://www.4for4.com/2024/preseason/most-predictable-running-back-stats)). Explosive-run % y/y R²≈0.03
  ([Sharp Football](https://www.sharpfootballanalysis.com/fantasy/running-back-stats-that-matter-fantasy-football-2024/amp/)).
  RB performance on NGS RYOE is "somewhat stable" (Lopez, via
  [PFF](https://www.pff.com/news/nfl-running-backs-dont-matter-a-dive-back-into-the-popular-nfl-analytics-phrase)). Missed tackles
  and yards after contact (PFF Elusive Rating) are paid data we don't have.
- **Game environment.** Implied team totals ([Fantasy Footballers](https://www.thefantasyfootballers.com/dfs/nfl-dfs-vegas-report-for-week-13-fantasy-football-3/)).
  Trailing teams pass about 65% vs 50%, and the effect grows late in games
  ([Fantasy Points](https://fantasypoints.com/nfl/articles/2022/2021-consistency-review-gamescript-dependency),
  [PFF situational](https://pff.com/news/situational-play-calling),
  [PFF game script](https://www.pff.com/news/fantasy-football-metrics-that-matter-gamescript-dependent)).
- **Fat tails.** Skew-t for run-play yardage ([JSA 2022](https://content.iospress.com/articles/journal-of-sports-analytics/jsa220657)),
  spliced Pareto tails for return yardage ([AWS/GluonTS](https://aws.amazon.com/blogs/machine-learning/predict-football-punt-and-kickoff-return-yards-with-fat-tailed-distribution-using-gluonts)),
  and RB yardage judged as distributions, not averages ([Lopez](https://statsbylopez.netlify.com/post/assessing-running-back-performance-using-distributions/)).
- **Light / stacked boxes** ([4for4 NGS guide](https://www.4for4.com/2025/preseason/understanding-nfl-next-gen-stats-2025)). We only have
  box counts for 2023–25 (participation). 2026 has none, so this is untestable on current games.
- **Books** charge more vig on alt-yardage rungs ([Prediction Hunt](https://www.predictionhunt.com/blog/alt-receiving-yards-what-it-means-and-how-to-use-it)).
  This matches our own −13% on alt-ladder value rungs (research/book_edge_backtest_2026-12-01).

No public source shows a validated way to call a specific blow-up game. The public toolkit is volume, environment and wide distributions.

## Results on our rows (`evaluate.py`, `per_play_tail.py`, `stability.py`; logs alongside)

1. **The rushing tail law is the real gap.** sim_v7 draws rush yards as a sum of iid shifted Gammas (`engines/sim_v7/engine.py:298`).
   I held actual carries fixed (10+ carries, 930 RB games). Backs that the Gamma law put under 2% reached 100+ 1.8–4.5% of the time,
   against 0.6–0.7% priced. I replaced the Gamma draws with league empirical per-carry draws plus a shared game-level shift.
   That cut log loss by 0.010–0.018 in both directions; the 2026→2025 CI excludes 0 (EG −0.0175 [−0.036, −0.002]).
   On the full engine rows, the rush P(100+) logit recalibration slope is 0.58–0.65 both ways, so it is overconfident at both ends.
2. **Breakaway is not a player trait you can measure in-season.** Split-half reliability of the 30+ run rate is 0.02. The 15+ rate is 0.22,
   and its year-to-year r is 0.19. Breakaway, explosive-10 and the opponent's explosive-rush rate had positive coefficients but no held-out gain.
3. **Volume decides most blow-ups.** Given the actual volume, Hubbard (25 carries) had 55% to reach 100 and Coker (6 catches) had 20% to reach 90.
   The "0.2–0.3%" in the review was the probability of reaching the exact 198 and 162 yards they finished with, not the probability of reaching the ceiling line.
   Lead-RB carries vs expected run 0.67 in 14+ losses and 1.0 in 7+ wins. The pregame spread barely moves them (0.84 to 0.91).
   Realized script matters, and the sim should tie carries and targets to its own simulated margin.
4. **The receiver per-catch law is fine.** With receptions held fixed (2,956 games), the Gamma per-catch law is calibrated, and an
   empirical or explosive per-catch mixture (the "Equation W" idea) gave no gain.
5. **Receiving add-ons to the engine blend (90+).** aDOT, deep-target rate, aDOT × opponent explosiveness and YAC over expected were
   neutral or hurt. WOPR and air-yards share helped 2025→2026 only. The game total and implied team total had positive coefficients
   in all four fits and were significant in the 2026→2025 direction.

Recommendations were sent to the thread building Equations W and X. Use a league-level heavy per-carry tail with a game shift,
add margin-conditioned volume, and consider the market total as a ceiling covariate. Skip player aDOT/deep-rate/breakaway add-ons.

Reproduce: `python research/boom_signals_2026-12-02/features.py && python research/boom_signals_2026-12-02/evaluate.py`,
`python research/boom_signals_2026-12-02/per_play_tail.py`, `python research/boom_signals_2026-12-02/stability.py` (needs pyarrow,
scipy, scikit-learn; ~20 s total).
