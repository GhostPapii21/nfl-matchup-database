# Ghost6 predictive intelligence

Isolated decision layer for strong reads, mechanism projections, script checks, beneficiary allocation, challenger protocol, simulation checks, prices, slips, joint probability, and postgame grades.

It consumes existing engine outputs. It does not rebuild Monte Carlo, spatial, DOOE, the possession sim, learning memory, or `slips/joint.py`.

## Rules that are enforced

- A mean above the sportsbook number is not a strong read.
- No confidence percentage is emitted.
- Bias is a recalibration, not a second simulation.
- Missing prices are not invented. Stale and mismatched quotes are rejected.
- A requested 4- or 5-leg slip is a cap. If two candidates qualify, two are returned.
- Joint probability comes from paired trials. Marginal probabilities are not multiplied.
- Rushing plus receiving uses paired trial sums, not added percentiles.
- Scenario weights must be historical. Missing rates are refused.
- Unmeasured beneficiaries are withheld instead of being dumped on the star.
- A challenger cannot be tuned twice on the same holdout.
- Completing 100,000 trials does not certify predictive accuracy.
- A winning leg whose stated assumption failed is favorable variance, not confirmation.
- The generator can recommend no action. It does not place a bet.
- Banned wording: guaranteed, risk-free, certain winner.

`shared_yard_factor` copies the published replacement rule in `engines/sim_v7/shared_intelligence.py` (cap 0.08, one application per player and feature). It is a contract check, not a second production tilt.

## Not done in this pass

- The authenticated pregame forecast archive was not replayed, so no season MAE, RMSE, CRPS, or closing-line score is claimed.
- Original Week 14 pregame packets were not recovered for Carnell Tate, Amon-Ra St. Brown, Jameson Williams, Zay Flowers, Nico Collins, Chuba Hubbard, James Cook, Matthew Golden, Jaxon Smith-Njigba, Cade Otton, DeVonta Smith, Josh Downs, Emeka Egbuka, Bijan Robinson, Derrick Henry, Khalil Shakir, or Mark Andrews. Those names stay an open diagnostic queue. No yardage adjustment was fit to them.
- No challenger was promoted.
- Grades are records. They are not written into the learning database.

## Run

```bash
cd research/ghost6_predictive_intelligence
python3 -m unittest test_decision.py
```
