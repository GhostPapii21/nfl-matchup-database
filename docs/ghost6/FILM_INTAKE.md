# External film intake for Gemini (and any authorized outside analyst)

Gemini does not need repository access. It submits JSON in one of two ways:

1. GraphQL mutation with an `analyst` token:
   ```graphql
   mutation($i: FilmSubmissionInput!) {
     submitFilmObservations(input: $i) { submissionId accepted quarantined status source injectionFlags
                                         results { index status reason matchedPlay } }
   }
   ```
2. Rico saves the JSON and runs `python -m ghost6 film-submit --file notes.json --principal gemini`.

Schema: `ghost6/film_submission.schema.json`. Required per submission: `gameId`, `videoId`,
`officialSourceUrl` (https YouTube or NFL.com; the YouTube `v=` must equal `videoId`), `analystName`,
`modelVersion`, `watchedAt`. Required per observation: `quarter`, `gameClock` (MM:SS), `videoStartS`,
`videoEndS`, `player`, `observation`, `confidence` (0-1), `visibilityLimitations`, `supportingEvidence`;
optional `playId`, `offense`, `yards`.

## What happens to a submission

* Only whitelisted fields are stored. Nothing in a submission can set a status, a weight or a flag.
* Text that reads like instructions (ignore previous instructions, run/execute, git push, tokens, passwords,
  set status, approve) is flagged and that observation is quarantined. It is stored as data and never followed.
* Each observation is reconciled against official nflverse play-by-play: same quarter, clock within 30 s,
  the player named in that play, yards within 3, and the play id when given. Otherwise quarantined with a reason.
* The record is `source=external_analyst`, `visual_input_processed_by_ghost6=false`,
  `trust=untrusted_external`. Status `EXTERNAL_ANALYST_RECONCILED` needs 60%+ matched and no injection flags.
  It never counts as Ghost6 having watched the video.
* Stored append-only as `film_observation` in Ghost6 memory; `to_pr292_note()` converts it to PR 292's
  `research/film_intake` template so its comprehension exam can run on it too.

Tested on the real Week 14 NO@CAR log: Tremble's 58-yard TD (Q2 7:49) reconciles; an invented Q3 catch is
quarantined; an injected instruction is quarantined.

## Prompt to give Gemini

> Watch this official NFL video: <URL>. Game id <GAME_ID>. Report only what you can see. Use null for anything
> you cannot read. Return only JSON matching the schema at ghost6/film_submission.schema.json: one
> observation per visible play with quarter, game clock, the video start/end seconds, the player, what
> happened, yards if visible, your confidence 0-1, what limited your view, and what on screen supports it.
> Put guesses nowhere: if it is not visible, leave it out.
