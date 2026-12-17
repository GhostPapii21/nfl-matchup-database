# 80-yard star gate: which extra inputs help? (2022 to 2026 Week 14)

Question: do any inputs from the pasted Model A/C challengers or earlier follow-ups improve the live WR/TE 80-yard star model
(`dashboard/watch_model.json`, base inputs `l_tgt, l_yds, implied, team_pass, l_ex, g80_pg`)?

Method (bar written before results; see `test_candidates.py` docstring): each of 33 candidates added alone to the base on identical rows;
fit 2022-24, held out 2025-26; need |z|>=2, log loss AND Brier better, log-loss gain in 3 of 4 forward seasons, and a week-clustered
bootstrap 95% interval above zero. 8,873 rows.

## Result
- **KEEP: none.** Nothing cleared the interval test.
- **PROMISING (A, B, C pass, interval includes 0):** `opp_pos_ypg` (z 2.9, gain 0.0011), `ngs_air_share` (z 2.4, gain 0.0012, but only 79% coverage), `is_te` (z -2.1 alone, gain 0.0007).
- Dropped, including most of the challenger ideas: deep rate, 20+/30+ rates, form ratio, prior 100-yard history, separation, cushion, YAC over expected,
  pressure, blitz, pace, weather, QB change, and all five interactions. Several of these had good-looking z but lost on the held-out folds.
- **Base drop-one:** `l_tgt`, `l_yds`, `implied` are real (z 6.3, 5.1, 2.5). `l_ex` adds nothing (z 0.3, removing it changes log loss by -0.00002).
  `team_pass` has a negative sign once `implied` is in (z -2.7) but removing it is not significantly worse. `g80_pg` is borderline (z 1.9).
- **One pre-declared combination** (`combo_test.py`: base minus `l_ex`, plus `opp_pos_ypg`, `is_te`): log loss 0.26386 -> 0.26283, Brier 0.07723 -> 0.07688,
  AUC 0.8169 -> 0.8185, ECE 0.0124 -> 0.0086. Forward folds 2023 -0.0009, 2024 +0.0005, 2025 +0.0011, 2026 +0.0008 (3 of 4). Bootstrap interval
  [-0.0002, +0.0023] includes zero. In the combined fit `is_te` is z 0.55 and `g80_pg` z -0.8, so only `opp_pos_ypg` is doing work.
  Star record on 2025-26 (20 weeks): live 288 stars, 39.9% hit, caught 37.1% of 80-yard games; v2 288 stars, 40.6% hit, caught 37.7%. That is +2 hits.

## Verdict
The current gate is already near what these inputs can give. The improvement on offer is small (about 0.1% log loss, +2 hits over 20 weeks) and not statistically distinguishable from zero,
so by the repo keep-rule **nothing is adopted and `watch_model.json` is untouched.** The leading lead to keep watching is opponent yards allowed to the position (`opp_pos_ypg`).
Re-test it after Week 18 when another ~6 weeks are held out. Reproduce: `python3 test_candidates.py && python3 combo_test.py`.

## Caveats
- Man/zone rate could not be tested (2026 Sharp weeks 1-10 only). NGS covers 79% of rows.
- `opp_blitz` uses FTN charting; uncharted placeholder rows may read as zero blitz, so that null result is weaker than the others.
- 33 tests: expect one or two chance passes of |z|>=2, which is why the interval and fold checks exist.
