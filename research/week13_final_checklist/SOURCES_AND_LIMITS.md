# Week 13 checklist: evidence and release limits

## Branch assembly

The research candidate combines the verified engine integration (PRs #201/#202),
Thursday and five Sunday conditional-case receipts, Sunday six-feed rebuilds,
CAR–MIN and LAC–TB repairs, the provisional Sunday skill-player census, and
the isolated PR #197 research workflow checkpoint/adapter. Existing frozen
forecasts, production feed paths, and model parameters are unchanged.

Codex's exact local commit `88b6661909d05ad98361e57d809e60be5195fedd` is not
published and is not in this tree. The author-reported exact W/X rejection,
strict readiness audit, and Codex regression counts are not reproduced by
testing this candidate. The original Codex Git bundle or authenticated publish
is needed for final combined integration.

## Historical evidence, not a gate override

The pinned cohort commit `bddb124fdc6528857926a689e1d40daf977b2d27` contains 62
files (31 LOCK and 31 SCORE) covering 19 distinct games. The official archived
NFL gamebooks were recovered and checked against file byte length, SHA-256
and actual gamebook Start Time; the independent score check matched each
final and regulation quarter pair. See history/VERIFIED_GAMEBOOKS.tsv.
Those facts do not automatically qualify existing scores. The two Week 10 game
books fill formerly absent kickoff evidence without rewriting frozen LOCK/SCORE.

The exact two Week 10 LOCK blobs appear at [PR #19's](https://github.com/GhostPapii21/nfl-matchup-database/pull/19)
server-timestamped merge (20:04:41Z Nov 12), before both actual kickoffs.
One NYJ–LAC lock entered Git at 21:08Z, after its 21:05Z actual start on
Nov 22, and cannot be made prospective. Earlier records for the same game
are not automatically substituted. A verifiable Git commit signature timestamp
does not, by itself, establish first public availability of a branch.

Counting each game once, this cohort cannot satisfy 30 even if every game
qualified. Do not mix retrospective/backfilled forecasts into the prospective
count. No record has been newly certified eligible by the unpublished strict
Codex validator. `projection_ready=false`.

## Defensive data coverage and engine input parity

[Official NFL Next Gen Trends](https://www.nfl.com/stats/ngs/trends) fills
team-level aggregate gaps: 32 teams, 12 values each. It does not publish the
precise games-through window or denominators for these identity measures; the
retrieval snapshot is not admissible as a historical model feature. It does not
supply measured play-level pressure or player coverage assignments.

The original KC–LA packet references the newer assets below. Spatial still
reads the older pinned versions in `engines/spatial/data.py`,
`DATA_MANIFEST.json`, and `params_spatial.json`. No pin was changed in this
candidate. An isolated input refresh requires a new, versioned research
replay with source parity verification; do not retroactively change forecasts.

| Data | New observed upstream | Actual Spatial pin | Week 12 coverage |
|---|---|---|---|
| [FTN charting](https://github.com/nflverse/nflverse-data/releases/download/ftn_charting/ftn_charting_2026.parquet) | `f44b71f97812d6ce2a593364285a59057aa50fda18c32ec35d74cf297930aaf6` | `a6675e49550bddc0ea40202c339fcbe4934a2ca5e54ce53880eac04607fd19a6` | 16 games vs 5; 2,688 charted plays vs 841 |
| [NGS receiving](https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/ngs_receiving.parquet) | `51cf88adc8eb741c3df50ee3fd0e44e3db36b4fa68a7f5886b6f350c95bb4785` | `70d728d91ac99bf4fd1ea78006f90b71e2ac1bcc9156820a9e0dbf82190c088f` | 71 qualified receiving rows vs 22 |

The FTN update does not add measured pressure or routes; NGS cushioning and
separation are qualified receiver aggregates, not alignment or eligibility.

## Operational status

The unified workflow was tested for packet-backed execution, local checkpoints,
hash-based resume and fail-closed validation. The live authoritative-source
collector, autonomous Render runtime/scheduler and durable cross-instance
checkpoint storage are not deployed or claimed ready. No release integration
to the default branch, deployment, Actions dispatch or paid service was used.

### Independent pregame publication checks

- NE–LAC: exact lock commit `be3bbe4e92a41aa5feb3a198bd65f6a49947edcf`
  appeared as the prior `main` head in GitHub PushEvent 28784213868 at
  20:52:50Z on Nov 29 (actual kickoff 21:05Z).
- BAL–CAR and JAX–NYG shared exact commit `08b92cb1ba597c5240066808d1784f1191af0968`.
  GitHub's pre-existing [push receipt](https://github.com/GhostPapii21/nfl-matchup-database/actions/runs/45031139313)
  names that commit on `main` at 14:08:00Z Nov 22, before both games.
- DEN–PIT exact commit `09555ad92e2c2bee90ca94adaa15b8f82d3daa32`
  has a [PR head receipt](https://github.com/GhostPapii21/nfl-matchup-database/actions/runs/45989681800)
  before kickoff. Its default-branch PR #141 merge came after kickoff.
  The two facts are not interchangeable.
- Of 31 LOCKs, 30 commit timestamps predate kickoff, 19 LOCKs have a pregame
  GitHub signature-verification timestamp, 11 of the predated records are
  unsigned. A committer timestamp alone is not a server publication receipt.
- The late NYJ–LAC LOCK’s introducing SHA is
  `dfce2fa622c0d4d4429a2d18a129e82e8eea88fc`. Do not substitute candidates.
