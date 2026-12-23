# Amendments to the pre-registration

## 1. Quarterback rushing removed (made after the held-out weeks had been scored once)

**Why.** The replay calls the engine without the quarterback-scramble input that production adds, so Monte Carlo and Bias
gave every quarterback exactly 0 rushing yards. Those rows are a missing forecast, not a GHOST6 opinion. The error was found
from an implausible rushing Brier score (Monte Carlo .3384), after the first scoring.

**What changed.** Quarterback rows are dropped from rushing and alternate rushing, in both the fit and the test. Everything is
refitted by the same rules. No filter, threshold, family list or test week changed. The earlier error audit used the same exclusion.

**What this costs.** The rushing results are no longer a first look. The first-run files are kept as
`RESULTS_BEFORE_AMENDMENT_1.json` and `SELECTION_BEFORE_AMENDMENT_1.json` so both can be compared.

## 2. Additions that do not change any pre-registered test

- Stress tests were added for the best-looking cells of the first run (first-half winner FLOOR3, spread FLOOR3, rushing STABLE).
- The locked possession-engine benchmark was added as a separate section.
  Its calibration was fitted on 2026 Weeks 4-9 and scored on the locked Week 10+ snapshots. It is exploratory.

## 3. Paid 2025 prices left out of the repository

The 2025 FanDuel rows used in fitting moved to a local file, because this repository is public. Every result reproduced after the move.
