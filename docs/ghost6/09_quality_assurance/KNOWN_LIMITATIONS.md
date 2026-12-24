# Known limitations, December 24, 2026

**Needs the owner**

1. **Board look.** Not approved. The references are partly covered screenshots and the original source was never in this repository.
2. **Film.** `GEMINI_API_KEY` and `YOUTUBE_API_KEY` are not set in GitHub Actions secrets, so no highlight is analyzed.
3. **Play data must be pinned every week.** Simulations read through week 15 since December 23 (pull request 376). Week 17 is refused until week 16 is archived and pinned: `python -m tools.build_input_manifest pin`. The saved calibration predates this engine, so probabilities stay uncalibrated.
4. **Raw price captures.** Only the newest per source stay in the current tree (`RAW_KEEP` in `pregame/sportsbooks.py`); older ones exist only in git history.

**Not proven**

5. **Learning does not measurably help yet.** One lesson ever moved a graded forecast: Brier change −0.0020, 95% interval −0.0046 to +0.0006.
6. **No lesson changes a Week 16 simulation.** None of the 107 lessons has an approval and activation record, so the protected run holds all of them. Even with that record, the simulator reads only one lesson signal. Pull request 378 also disabled the 35 "comes back" lessons, so four active lessons remain, all on defense.
7. **No calibration for the current engine version.** Its probabilities are research only.
8. **ChatGPT rendering** has not been demonstrated.

**Missing evidence**

9. 136 of 224 finished games have no original forecast that can be proven. They are not reconstructed.
10. No blocker-level line grades. Coaching tendencies are measured since December 24, but testing did not prove they improve a forecast, so they change no number.
11. No lessons on game script, coaching, quarterback decisions, opportunity redistribution, personnel changes, breakouts, successful projections, simulation calibration or slip construction.
12. Reviewed spatial and game-state opportunity evidence does not exist, so no breakdown can be certified.
13. **Game Randomness cannot always fill a rare script.** For BUF at DEN on December 23 the "underdog chases" script came up too rarely to accept 100,000 games. The engine leaves that cell empty and the bundle says `PARTIAL_SCENARIO_RARE`.
14. **No pick can be eligible for a slip yet.** The gate needs calibrated probabilities and complete evidence. Neither exists, so the slip step abstains for every game.
15. **Decision stages 16 to 23 are not computed again by `audit --deep`.** They are protected by their hashes and by the write-once copy on `data/learning-state`.
16. **Exposure only sees tickets it is given** with `--owner-tickets`. Sportsbook accounts are not read. Same-game parlay prices and pressure-conditioned chances are not available.
17. **Postgame decision learning starts with Week 16.** No earlier game has a full-intelligence run saved before kickoff. It needs the week's play data to be pinned first.
18. **The decision board's design** is waiting for the owner's approval.
