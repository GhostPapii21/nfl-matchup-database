# Week 12 pregame-lock recovery, research grades only

Ten additional game IDs recovered from the exact declared [PR #134](https://github.com/GhostPapii21/nfl-matchup-database/pull/134) cohort
at `0779603f310da7fdb0ffda27f3ac4ed815980428`. The other five games in the draft
are duplicates of the 19-game canonical archive. Original immutable LOCK/NPZ
checksums were verified before/after grading; nothing was fitted, rerun, or
substituted. Team-level score distributions only, not a player-prop score or a
calibration acceptance test.

Source: official NFL gamebook first-page final and regulation quarter tables,
including OT when printed, and actual reported kickoff (not schedule).
`official_gamebooks.tsv` records URL and SHA-256 per game. The script also
verifies identity, final score accounting, chronological ordering, and frozen
inputs. It supplies official full team names to the original scorer to match
the sides in stored market records. All new SCORE files were computed in an
isolated workspace. No original LOCK or outcome bytes were modified.

**Do not count these ten for the strict holdout.** [PR #139](https://github.com/GhostPapii21/nfl-matchup-database/pull/139)
explicitly excludes #134/#135 because those pregame runs missed G0–G7 PASS.
The observed time was not inserted retroactively into the LOCKs. No untouched
freeze, readiness counter, or production setting changed.

The 19 canonical archive game keys are distinct from the twelve further
game keys that show up in the grade-summary/Week 12 dashboard layers. Across
the separate Week 1–9 backfill and Week 10–12 market and research layers, at
least 169 distinct games show some outcome assessment. Pooled research
metrics cannot be adopted as a production holdout or used to evade the 30-game
minimum. Week 9 game-level grades are development scope; draft PR locks are not
automatically qualified; GB–LA and IND–HOU lacked valid original locks.
