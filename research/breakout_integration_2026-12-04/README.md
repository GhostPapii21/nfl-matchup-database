# NFL-60 breakout integration review

The review is opt-in and research-only. It changes no historical forecast,
market calibration, SIM V7 weights, default roster allocation, or readiness flag.

## Upstream audit

Latest main inspected: 760a816d584716a044130281993987411cba3fcd.
Base release candidate: 8a23e3be1b3bc5fab9afe8a6df35f7b5b30064eb.
The named PRs do not form an unattended production chain:

| PR | Verified implementation/entry point |
|---|---|
| [#161](https://github.com/GhostPapii21/nfl-matchup-database/pull/161) | Open. Evolved equivalent Sunday player board is present, invoked via sunday.stack; it does not power the regular game-day brief. |
| [#170](https://github.com/GhostPapii21/nfl-matchup-database/pull/170) | Merged; top-side ceiling data is called by dashboard.build. |
| [#179](https://github.com/GhostPapii21/nfl-matchup-database/pull/179), [#181](https://github.com/GhostPapii21/nfl-matchup-database/pull/181), [#183](https://github.com/GhostPapii21/nfl-matchup-database/pull/183) | Merged through stacked branches; engine code present on main and candidate. No unattended sequential run from the examined pregame entry point. |
| [#189](https://github.com/GhostPapii21/nfl-matchup-database/pull/189) | Open research draft; breakout predictors not on main or candidate at base. No unvalidated predictor enabled. |
| [#201](https://github.com/GhostPapii21/nfl-matchup-database/pull/201) | Open. Changes in candidate ancestry; original head not in main ancestry. |

SIM V7 team_context takes the eight receivers and four rushers with most
positive usage in the last three team games, with an older positive-use
exception for selected returners. The cache key does not include these limits.
The Sunday board has minimum eight historical targets or carries for its
separate production estimate. Dashboard's legacy target split uses the
last two games. All are distinct from presentation-only caps. The breakout
census on this review path is not filtered by usage. Sparse players are
reported with explicit unknowns when their opportunity evidence is missing.

The archived [Chiefs–Rams brief](https://github.com/GhostPapii21/nfl-matchup-database/blob/9cff0472/research/briefs/2026/2026_13_KC_LA/BRIEF.md)
actually listed Josh Downs under 3.5 catches. That example is an opportunity
distribution miss, not simply a missing name. Team shell rates and outcome
numbers cannot establish that Kelce was bracketed on a specific play.

## Code and mechanisms

- Observed player routes per true dropback with 11/12/13 and inline, slot,
  and wide detail. Role-conditioned empirical-Bayes TPRR/YPRR shrinkage
  uses peer observations rather than assigning a zero-rate rookie or a
  position-only snap proxy. No fitted YPRR is a production weight.
- Per-trial Dirichlet-Multinomial allocation using designated receiver
  targets, or attempts minus measured no-target attempts. The optional
  allocator's paired, zero-sum transfer is a sensitivity, not learned
  bracket attribution. Its receiving-yard law is continuous, nonnegative
  and does not model negative gains or lateral settlement.
- All skill identities in a verified two-team ledger census remain on the
  breakout surface, including zero prior box-score volume, excluded,
  conditional and unsupported roles. Availability is not a snap promise.
  Targets can be reported independently from yards and matchup uncertainty.
- Retrieved, time-matched same-game stable-ID lines are required for
  market +20/+30 tails. No quote from after cutoff is used. The separate
  brief reads the evidence hash without inserting breakout leans into the
  existing picks or replacing a locked forecast.

## Data and acceptance boundary

[nflverse participation definitions](https://nflreadr.nflverse.com/articles/dictionary_participation.html)
describe the primary receiver route, whole-play formation/personnel and
coverage. They do not provide every player's route-run indicator, route
alignment, progression order, assignment, or bracket decisions. The pinned
participation archive ends with 2025, and its 2026 endpoint returned 404 at
verification time. Public 2026 charting, selected targeted-route images
and team aggregates cannot fill those gaps. Teams' route/snap measures
are not interchangeable. Do not replace absent route data with a guessed
position, share or defensive suppression effect.

The current saved SIM V7 distribution artifacts do not contain a same-trial
designated-receiver team budget separate from unassigned/no-target attempts.
The ephemeral team-target count currently equals QB attempts; its residual
can include both unmodeled receivers and no-target throws. A future
passed and hash-bound producer must export designated targets and explicit
non-target attempts per accepted trial, with game/team/method/scenario
identity and stable order. Marginal player and team counts cannot recreate
native pairing. Use qualified full-route evidence from an authorized source,
valid allocation parameters, and audited per-book lines before using the
result as an actual pregame calibration input.

## Entry points and receipts

Run the optional sidecar for a verified upcoming game and an independently
prepared source-pinned input, in an unused output directory:

```sh
python -m sunday game --game GAME_ID --out /path/to/new/report-dir \
  --breakout-input /path/to/research-input.json
python -m dashboard.brief --game GAME_ID --offline \
  --breakout-board /path/to/new/report-dir/breakout_research.json \
  --breakout-board-sha256 EXPECTED_SHA256
```

The second command writes the separate BRIEF-BREAKOUT/brief-breakout artifacts
and does not edit the standard brief. A partial sidecar can present independently
valid team output and explicit unknowns while exiting nonzero for the incomplete
whole-game research request. Missing or corrupt evidence does not cause a
simulator call for the affected team. The integrated sidecar does not enable a
bracket transfer coefficient by default because no eligible live study/effect
was verified. An isolated stress test of the transfer API checks the mechanism.

- Independent focused regression: 148 tests and 8 subtests passed (includes
  board rendering, sidecar, ledger, and existing dashboard/Sunday checks).
- Actual Chiefs–Rams post-kickoff command refused before reading a nonexistent
  input, emitted only a refusal sidecar, and exited 2. No retrospective forecast.
- [100,000-trial synthetic fixture](SYNTHETIC_STRESS_RECEIPT.json) passed exact
  target conservation for baseline and a controlled primary-suppression case.
  It is not a game forecast, fitted effect, or held-out acceptance result.
