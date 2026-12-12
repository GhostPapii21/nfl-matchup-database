# Week 1–13 team-style memory and Week 14 matchup review

Tracking: NFL-60 (SIM V7 integration and validation).

This is a point-in-time, descriptive research artifact from the checked-in nflverse 2026 regular-season play-by-play extract through Week 13. It is separate from the production lesson ledger: it does not modify projection weights, create active lessons, or set `projection_ready`.

## Contents

- `../team_style_memory_2026_w1_13.json.gz`: gzip-compressed JSON with per-team offense, QB, RB, receiving-pair and defense summaries for all 32 teams, samples and source hashes. `engines.sunday_breakdown --team-style` reads the compressed JSON directly.
- `week14_sunday_games.json`: the 13 Sunday matchups to render.
- `week14_matchups.json.gz`: gzip-compressed machine-readable matchup cards joining each offense to the opposing defense.
- `week14_matchups.md`: readable descriptive review for all 13 games.
- `sunday_breakdown_2026-12-13.json.gz`: compressed integrated Week 14 packet (13 Sunday games plus Monday night), including each side's valid recall receipt and descriptive team-style evidence.

## Rebuild

```bash
PYTHONPATH=.:/path/to/pyarrow-dependencies python -m engines.team_style_memory \
  --pbp data/historical/nflverse/pbp_2026_w1_13_pulled_20261208T1827ET.parquet \
  --roster data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet \
  --ftn-blitz data/historical/derived_tables/nfl-team-blitz-2025-2026.csv \
  --pulled-at 2026-12-08T18:27:00-05:00 \
  --as-of 2026-12-12T11:43:16Z \
  --out research/team_style_memory_2026_w1_13.json \
  --matchups-json research/team_style_memory_2026_w1_13/week14_sunday_games.json \
  --cards-out research/team_style_memory_2026_w1_13/week14_matchups.json \
  --report-out research/team_style_memory_2026_w1_13/week14_matchups.md
```

The checked-in machine-readable snapshots are compressed with gzip to keep repository transfers compact. To rebuild the Sunday breakdown from the snapshot, pass `--team-style research/team_style_memory_2026_w1_13.json.gz` to `engines.sunday_breakdown`.

The Sunday correlation lesson prompt is restored at `workflows/prompts/sunday_correlation_lesson/PROMPT.md` from its original repository revision (`49d5cac74663018b7f5e167971e71d8d9d0b9ce2`). Its content is validated by `engines.learning_quarantine.load_prompt`; the Sunday packet records the prompt hash. Projection readiness remains false.

The checked-in roster extract covers Weeks 1–12, while PBP runs through Week 13. Week 13 player-position joins can therefore be unknown and are excluded from position-specific defense aggregation rather than guessed. Missing roster matches are represented by counts.

## Definitions and limits

- Offensive pass/run style uses nflverse `play_type`; pass location/depth uses recorded `pass_location` and `pass_length`; shotgun is the PBP `shotgun` flag on QB dropbacks. Under-center is only the complement when that flag is observed.
- The as-of cutoff is explicit. Because PBP `game_date` has date precision only, games on the as-of calendar date and later dates are excluded; the artifact also retains the original pull timestamp.
- Explosive threshold is fixed for this descriptive report: pass gains 20+ yards and rush gains 10+ yards. These are counts/rates, not forecasts.
- Script splits are based on offense score differential at the play; `leading`, `tied`, and `trailing` are descriptive, not causal.
- Receiver pairs share a game only when both players have recorded target rows. The file does not label players as inactive or active-zero-target in such games.
- Defense position is joined by GSIS player ID and same-week roster position. Unmatched/unknown position is not assigned by name or tackler.
- The source does not contain play-action, blitz call, route participation, first-read status, slot/outside alignment, shells, or individual coverage assignments. These fields are null/unavailable; no such values are fabricated.
- Sacks and QB hits are recorded event counts, not a charted pressure rate. Team rates are not opponent-adjusted, and ordinal ranks are raw descriptive comparisons across teams.
- An older FTN blitz table in `data/historical/derived_tables/nfl-team-blitz-2025-2026.csv` says its 2026 slice covers Weeks 1–4 only. It is too stale to present as current Week 14 behavior and is kept separate from the current Weeks 1–13 profile.
- For transparency, that FTN 2026 Weeks 1–4 blitz rate is included in a separate `early_season_ftn_blitz_context` field with its own source hash, four-game sample and stale label. It is not treated as the current Weeks 1–13 rate or as charted pressure.
- Forecasts and projection distributions are not generated here. The Sunday breakdown can attach these cards as explanatory evidence; its `projection_effect` remains `none`.
