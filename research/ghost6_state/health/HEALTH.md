# Ghost6 health (2026-12-16T19:27:48Z)

Deployment: ghost6 0.1.0, ghost6-graphql/v1, git 5161698424, target github_actions.

## Games

- Awaiting research (no frozen forecast yet): 17 ['2026_15_SEA_PHI', '2026_15_CHI_BUF', '2026_15_CIN_CAR', '2026_15_MIA_GB', '2026_15_JAX_HOU', '2026_15_CLE_NYG', '2026_15_BAL_PIT', '2026_15_NO_TB', '2026_15_IND_TEN', '2026_15_ATL_WAS', '2026_15_NYJ_ARI', '2026_15_DAL_LA', '2026_15_DEN_LV', '2026_15_DET_MIN', '2026_15_NE_KC', '2026_16_HOU_PHI', '2026_16_GB_CHI']
- Awaiting recall receipt: 17
- Awaiting grading (final, not in native ledger): 15 ['2026_14_MIN_NE', '2026_14_TB_BAL', '2026_14_NO_CAR', '2026_14_ATL_CLE', '2026_14_TEN_DET', '2026_14_CHI_MIA', '2026_14_DEN_NYJ', '2026_14_IND_PHI', '2026_14_HOU_WAS', '2026_14_KC_CIN', '2026_14_LAC_LV', '2026_14_NYG_SEA', '2026_14_LA_SF', '2026_14_BUF_GB', '2026_14_PIT_JAX']
- Awaiting film: 15
- Learning complete: 0

## Learning memory

- Lessons persisted 54, recall receipts 7107, applications 206, weeks graded [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (evidence `research/learning_memory/ledger.json`)
- Lessons fully verified on all 14 fields: 0 of 54; missing: {'source_plays': 54, 'original_forecast': 54, 'recall_status': 38, 'source_game': 1, 'application_history': 2}
- Ghost6 memory ok=True records={'continuity_marker': 12, 'external_evidence': 3, 'external_lesson': 36, 'lesson_version': 93, 'postgame_experience': 398, 'recall_receipt': 4}

## Continuity

- Verdict: **VERIFIED**; 
- State branch `data/learning-state` exists: True

## Jobs

- no jobs recorded

## Stale data

- `research/learning_memory/ledger.json` last commit 2026-12-13T14:37:40Z (76.8 h)
- `research/positional_memory_2026.json` last commit 2026-12-13T14:45:08Z (76.7 h)
- `data/historical/pbp_log/coverage.json` last commit 2026-12-16T13:57:12Z (5.5 h)
- `dashboard/data` last commit 2026-12-16T07:01:34Z (12.4 h)
- `data/odds_history` last commit 2026-12-12T19:01:50Z (96.4 h)

## GraphQL probes

- schemaVersion: ok (0.7 ms)
- game: ok (1.1 ms)
- relevantLessons: ok (170.2 ms)
- learningStatus: ok (72.6 ms)

## Orphaned intelligence

- ['lesson_chronology', 'team_style_memory']
- Only on unmerged branches: ['research_intake_pr290', 'research_intake_pr291_saints', 'defense_role_cards', 'film_intake_notes', 'week14_highlights']

## Production readiness: NOT READY

- ODDS_API_KEY not_configured in this environment
- YOUTUBE_API_KEY not_configured in this environment
- GEMINI_API_KEY not_configured in this environment
- LEARNING_STATE_TOKEN not_configured in this environment
- XAI_API_KEY not_configured in this environment
- 15 final games not graded in the native ledger
