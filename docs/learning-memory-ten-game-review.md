# Ten-game lesson review

Every eligible postgame result remains an immutable grade and diagnosis. One game
can explain what happened and contribute a win or a miss, but it cannot change a
lesson's lifecycle state.

`review_lesson()` evaluates paired Brier and log-loss differences for a lesson on
unique games where its recall receipt says the lesson was applied. A review needs
at least ten unique games, at least two observed non-unknown game regimes, and
verified outcome source hashes. The evidence is grouped by game so multiple
player rows from the same contest do not inflate the sample. Legacy grades that
do not preserve outcome-source provenance are excluded from lifecycle decisions.

A quarantine recommendation requires both mean losses to worsen and a one-sided
exact sign test at `p <= 0.05`. Otherwise the lesson remains in its current state
and the report says to keep reviewing. The review stores positive and negative
cases, regime labels, source hashes, per-game deltas and its deterministic hash.
Quarantine and retirement revisions must reference that append-only review.

This is a research-memory safeguard. It does not promote a lesson, modify model
weights, set `projection_ready`, or authorize a production forecast change.
