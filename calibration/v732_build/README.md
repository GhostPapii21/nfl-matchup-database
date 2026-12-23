# How the frozen inputs were built

These scripts produced `calibration/outputs/v732/inputs/*.csv.gz`. They are a provenance record, not a pipeline.
They use absolute paths on the build box and will not run elsewhere. `calibration/v732_walkforward.py` needs only the
committed inputs plus files already in this repository.

| Script | What it does |
|---|---|
| `replay.py` | Replays `sim_v7.3.2` with inputs dated before each game (4,000 trials; Monte Carlo, Game Read, Bias) |
| `repcheck.py` | Repeats that replay on this base commit for six games and compares every array |
| `dl.py` | Reads every version of `pregame/direct_lines` from git history, approved books only, before kickoff |
| `build.py` | Joins quotes, replays and outcomes into the prop and alternate rushing tables |
| `gametab.py` | Builds the spread and first-half winner tables |
| `sims.py` | Builds the outcome-distribution table for MAE, CRPS and interval checks |
| `inputs.py` | Writes the frozen, compressed inputs |

Inputs from outside the repository: `FD_PROPS_HIST_2024_2025` (2025 FanDuel two-sided closing props) and the
replay arrays and join tables from the 2026-12-23 error audit.

**Not committed on purpose:** the 5,160 priced 2025 FanDuel rows used in fitting. They came from a paid feed and this
repository is public. The calibrators fitted on them are committed. Without that file, `check` still reproduces every held-out
result and skips the refit and the blend diagnostic. With it (`V732_DEV25=<path>`), `check` repeats everything.
