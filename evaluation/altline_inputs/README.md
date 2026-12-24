# Frozen inputs for the alt-line & target-markets readiness gate

Built 2026-12-23 for evaluation/altline_readiness.py. Research only; projection_ready stays false.

| File | Contents | Source |
| --- | --- | --- |
| packet_baseline_w10_15.json.gz | Pregame packet baseline projections (grading/results player_projection rows, W10-15), packet opponent factor, the player's own prior game log (log weeks < game week), actuals | grading/results/2026_1*.jsonl plus the original packet version in git history named by each row's projection.source. All 88 packets were generated before kickoff. |
| simv7_replay_w10_15.json.gz | 101-quantile grids per player-game-market from a leak-free walk-forward replay of origin/main sim_v7 (mc/gr/bias mixture, 4,000 trials each), including paired rush+rec combined yards (trial-by-trial sum) | 2026-12-23 error-audit replay (inputs dated before each game) |
| simv7_replay_games_w10_15.json.gz | Game total and home-margin quantile grids and final scores from the same replay | same |
| gauge_w10_15.json.gz | College DropOut Share & Efficiency Gauge predictive quantiles (MC_vol) and season/L5/L10 baseline quantiles, W10-15 | rerun of the gauge scripts; end-to-end output identical to College DropOut's saved run |
| approved_book_quotes_w10_15.json.gz | Latest pre-kickoff pregame/direct_lines snapshot per game that carries alt ladders, approved books only (FanDuel, DraftKings, Pinnacle, BetMGM) | every version of pregame/direct_lines in git history; retrieved_utc < kickoff enforced |

Known coverage limits: Week 10 has archived direct_lines for only 1 game (LAC@BAL). Alt passing-yards ladders start in Week 13.
No alternate combined-yards (rush+rec) ladder is archived; only the two-sided main rush_rec_yards line exists. Player alt ladders are
FanDuel over-only rungs. Three W10-11 games have no sim_v7 replay because QB identity was unresolved:
2026_10_LA_ARI, 2026_10_MIA_IND, 2026_11_ARI_KC.
