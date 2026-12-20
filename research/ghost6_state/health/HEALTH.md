# Ghost6 health (2026-12-20T17:20:37Z)

Deployment: ghost6 0.1.0, ghost6-graphql/v1, git 9ec4fbf9c7, target github_actions.

## Games

- Awaiting research (no frozen forecast yet): 29 ['2026_15_CIN_CAR', '2026_15_MIA_GB', '2026_15_JAX_HOU', '2026_15_CLE_NYG', '2026_15_BAL_PIT', '2026_15_NO_TB', '2026_15_IND_TEN', '2026_15_ATL_WAS', '2026_15_NYJ_ARI', '2026_15_DAL_LA', '2026_15_DEN_LV', '2026_15_DET_MIN', '2026_15_NE_KC', '2026_16_HOU_PHI', '2026_16_GB_CHI', '2026_16_BUF_DEN', '2026_16_LA_SEA', '2026_16_CIN_IND', '2026_16_WAS_MIN', '2026_16_TB_ATL', '2026_16_CLE_BAL', '2026_16_LAC_MIA', '2026_16_ARI_NO', '2026_16_NE_NYJ', '2026_16_CAR_PIT', '2026_16_TEN_LV', '2026_16_SF_KC', '2026_16_JAX_DAL', '2026_16_NYG_DET']
- Awaiting recall receipt: 29
- Awaiting grading (final, not in native ledger): 17 ['2026_14_TB_BAL', '2026_14_NO_CAR', '2026_14_ATL_CLE', '2026_14_TEN_DET', '2026_14_CHI_MIA', '2026_14_DEN_NYJ', '2026_14_IND_PHI', '2026_14_HOU_WAS', '2026_14_KC_CIN', '2026_14_LAC_LV', '2026_14_NYG_SEA', '2026_14_LA_SF', '2026_14_BUF_GB', '2026_14_PIT_JAX', '2026_15_SF_LAC', '2026_15_SEA_PHI', '2026_15_CHI_BUF']
- Awaiting film: 17
- Learning complete: 0

## Learning memory

- Lessons persisted 54, recall receipts 7107, applications 206, weeks graded [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (evidence `research/learning_memory/ledger.json`)
- Lessons fully verified on all 14 fields: 0 of 54; missing: {'source_plays': 54, 'original_forecast': 54, 'recall_status': 38, 'source_game': 1, 'application_history': 2}
- Ghost6 memory ok=True records={'continuity_marker': 32, 'external_evidence': 3, 'external_lesson': 49, 'lesson_version': 103, 'postgame_experience': 452, 'recall_receipt': 5}

## Continuity

- Verdict: **VERIFIED**; 
- State branch `data/learning-state` exists: True

## Jobs

- no jobs recorded

## Stale data

- `research/learning_memory/ledger.json` last commit 2026-12-13T14:37:40Z (170.7 h) STALE
- `research/positional_memory_2026.json` last commit 2026-12-13T14:45:08Z (170.6 h) STALE
- `data/historical/pbp_log/coverage.json` last commit 2026-12-20T16:12:03Z (1.1 h)
- `dashboard/data` last commit 2026-12-16T22:41:45Z (90.6 h) STALE
- `data/odds_history` last commit 2026-12-12T19:01:50Z (190.3 h) STALE

## GraphQL probes

- schemaVersion: ok (0.7 ms)
- game: ok (1.3 ms)
- relevantLessons: ok (178.4 ms)
- learningStatus: ok (73.1 ms)

## Orphaned intelligence

- ['lesson_chronology', 'team_style_memory']
- Only on unmerged branches: ['research_intake_pr290', 'research_intake_pr291_saints', 'defense_role_cards', 'film_intake_notes', 'week14_highlights']

## Production readiness: NOT READY

- ODDS_API_KEY not_configured in this environment
- YOUTUBE_API_KEY not_configured in this environment
- GEMINI_API_KEY not_configured in this environment
- LEARNING_STATE_TOKEN not_configured in this environment
- XAI_API_KEY not_configured in this environment
- 17 final games not graded in the native ledger
