# Learning loop grader

`diagnostics/learning_loop_grader.py` is a report-only readiness and theory-review utility.
It does not write lessons, production weights, calibration artifacts, or
`projection_ready`. Missing evidence produces `BLOCKED`/`UNAVAILABLE`; it is
never interpreted as zero residual or successful validation.

## Run

From the repository root:

```sh
python3 -m unittest -v diagnostics.tests.test_learning_loop_grader
python3 -m diagnostics.learning_loop_grader \
  --manifest research/learning_memory/learning_loop_readiness_manifest.json \
  --json /tmp/learning_loop_readiness.json \
  --markdown /tmp/LEARNING_LOOP_READINESS.md
```

The manifest must contain evidence references for any gate marked `PASS`.
Gates 1–6 determine only `projection_ready_eligible`; the report can set its
reported `projection_ready` true only if the incoming state is true and all six
gates pass. An operator or the model must not use this report to bypass the
repository's existing acceptance controls.

## Intelligence score

For each domain, the requested formula is evaluated as
`100 * (0.30 * activation_ratio + 0.40 * clip(delta_skill / tau, 0, 1)
+ 0.30 * bias_certification)`. `delta_skill` is defined as baseline loss minus
lesson loss on a chronological OOS sample. If activation denominator, OOS
delta, or bias certification is missing, that domain score is unavailable and
the overall score is unavailable. The report never substitutes zero.

## Theory review helpers

The module provides:

- Lesson schema and evidence-to-activation chronology checks.
- Bayesian log-odds updates with a caller-supplied MDL/BIC complexity penalty.
- Bernoulli KL information gain.
- Required hypothesis, null hypothesis and confounder records.
- Four-pass digestion: pregame facts/missingness; mechanism; adversarial
  confounders and regime results; then a promotion recommendation.

Promotion recommendations are non-mutating. `active` requires pre-registration,
valid chronology, sample threshold, OOS improvement, bias certification, and
positive replication across every supplied independent regime. Otherwise the
result stays `shadow` or `quarantined` with named blockers.

## Current snapshot

`learning_loop_readiness_manifest.json` records the source main revision and
its retrieved lesson inventory: 53 total, 2 marked active and 51 quarantined.
The main chronology does not carry the requested domain/target/creation and full
activation timeline fields, so the grader audits all 53 rows as structurally
incomplete. PR #269 reports eight separate Week 14 research lessons, still
quarantined in that draft intake. No lesson is promoted by this utility.

The generated `LEARNING_LOOP_READINESS.md` and `learning_loop_readiness.json`
are a point-in-time assessment, not proof of hosted persistence, complete
recall coverage, or out-of-sample improvement. Refresh the manifest from
verified source artifacts before each new assessment.
